#!/usr/bin/env python3
"""
Weekly sync: Download new tracks from Jellyfin library,
upload to Sia, and trigger VPS Jellyfin scan.
Runs on local machine.
"""
import asyncio
import hashlib
import json
import os
import sys
import time
import requests
import subprocess
from pathlib import Path

from sia_storage import (
    Builder,
    AppKey,
    AppMetadata,
    UploadOptions,
    PinnedObject,
    uniffi_set_event_loop,
)

# Load .env
def load_env():
    env_path = Path(__file__).parent.parent / '.env'
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key] = value.strip(chr(34) + chr(39))

load_env()

JELLYFIN_URL = os.environ.get('JELLYFIN_URL', 'https://jellyfin.templeearth.cc')
JELLYFIN_API_KEY = os.environ.get('JELLYFIN_API_KEY', '')
MUSIC_DIR = os.environ.get('MUSIC_DIR', '/home/user/music-curator/music-downloads')
SPOTDL_PATH = os.environ.get('SPOTDL_PATH', 'spotdl')
INDEXER_URL = os.environ.get('INDEXER_URL', 'https://sia.storage')
SIA_KEY = os.environ.get('SIA_KEY', '')
APP_ID = b"\x01" * 32

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def get_user_id():
    url = f"{JELLYFIN_URL}/Users?api_key={JELLYFIN_API_KEY}"
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        users = response.json()
        if users:
            return users[0]['Id']
        else:
            log("No users found")
            return None
    except Exception as e:
        log(f"Error fetching users: {e}")
        return None

def get_tracks_from_library(user_id, limit=100):
    url = f"{JELLYFIN_URL}/Users/{user_id}/Items"
    params = {
        'api_key': JELLYFIN_API_KEY,
        'IncludeItemTypes': 'Audio',
        'Recursive': 'true',
        'Limit': limit,
        'SortBy': 'Random',
        'Fields': 'Artists,AlbumArtist,Name'
    }
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()
        return data.get('Items', [])
    except Exception as e:
        log(f"Error fetching tracks: {e}")
        return []

def extract_artist_track(item):
    artist = item.get('AlbumArtist')
    if not artist and item.get('Artists'):
        artist = item['Artists'][0] if isinstance(item['Artists'], list) and len(item['Artists']) > 0 else None
    if not artist:
        artist = 'Unknown'
    track = item.get('Name')
    if not track:
        track = 'Unknown Track'
    return {
        'artist': artist.strip() if artist else 'Unknown',
        'track': track.strip() if track else 'Unknown Track'
    }

def download_track(artist, track):
    if not artist or artist == 'Unknown' or not track or track == 'Unknown Track':
        log("Skipping invalid track")
        return None
    query = f"{artist} - {track}"
    log(f"Downloading: {query}")
    Path(MUSIC_DIR).mkdir(parents=True, exist_ok=True)
    
    before = set(Path(MUSIC_DIR).glob("*"))
    
    cmd = [SPOTDL_PATH, "download", query, "--output", str(Path(MUSIC_DIR) / "{artist} - {title}.{output-ext}")]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        log(f"Successfully downloaded: {query}")
        
        after = set(Path(MUSIC_DIR).glob("*"))
        new_files = after - before
        if new_files:
            return list(new_files)[0]
        
        safe_query = f"{artist} - {track}"
        for ext in ['.mp3', '.flac', '.m4a', '.opus']:
            candidate = Path(MUSIC_DIR) / f"{safe_query}{ext}"
            if candidate.exists():
                return candidate
        
        log(f"Could not locate downloaded file for: {query}")
        return None
    except subprocess.CalledProcessError as e:
        log(f"Error downloading {query}: {e.stderr}")
        return None

def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    h.update(str(path.resolve()).encode())
    h.update(str(path.stat().st_size).encode())
    h.update(str(path.stat().st_mtime).encode())
    return h.hexdigest()

async def upload_file_to_sia(sdk, file_path: Path):
    try:
        with open(file_path, "rb") as f:
            obj = await sdk.upload(PinnedObject(), f, UploadOptions())
            await sdk.pin_object(obj)
        log(f"  Uploaded to Sia: {file_path.name} ({file_path.stat().st_size:,} bytes)")
        return True
    except Exception as e:
        log(f"  Failed to upload {file_path.name}: {e}")
        return False

async def upload_tracks_to_sia(file_paths):
    if not file_paths:
        return 0
    if not SIA_KEY:
        log("SIA_KEY not set")
        return 0
    
    app_metadata = AppMetadata(
        id=APP_ID,
        name="Jellyfin Music Uploader",
        description="Uploads discovered music to Sia",
        service_url="local",
        logo_url=None,
        callback_url=None,
    )
    
    try:
        uniffi_set_event_loop(asyncio.get_running_loop())
        
        key_hex = SIA_KEY
        if key_hex.startswith("ed25519:"):
            key_hex = key_hex[len("ed25519:"):]
        
        app_key = AppKey(bytes.fromhex(key_hex))
        builder = Builder(INDEXER_URL, app_metadata)
        sdk = await builder.connected(app_key)
        
        if sdk is None:
            log("Could not connect to Sia with saved key")
            return 0
        
        log("Connected to Sia storage")
        uploaded = 0
        for file_path in file_paths:
            if await upload_file_to_sia(sdk, file_path):
                uploaded += 1
        log(f"Uploaded {uploaded}/{len(file_paths)} tracks to Sia")
        return uploaded
    except Exception as e:
        log(f"Error with Sia: {e}")
        return 0

def trigger_vps_scan():
    try:
        url = f"{JELLYFIN_URL}/Library/Refresh?api_key={JELLYFIN_API_KEY}"
        response = requests.post(url, timeout=15)
        if response.status_code in (200, 204):
            log("Triggered Jellyfin library scan on VPS")
            return True
        else:
            log(f"Scan trigger failed: {response.status_code}")
            return False
    except Exception as e:
        log(f"Error triggering scan: {e}")
        return False

def main():
    log("Starting weekly VPS sync: download, upload to Sia, scan")
    if not JELLYFIN_API_KEY:
        log("JELLYFIN_API_KEY not set.")
        sys.exit(1)
    
    Path(MUSIC_DIR).mkdir(parents=True, exist_ok=True)
    
    user_id = get_user_id()
    if not user_id:
        log("Could not determine user ID.")
        sys.exit(1)
    log(f"Found user ID: {user_id}")
    
    items = get_tracks_from_library(user_id, limit=10)
    if not items:
        log("No tracks found in library.")
        return
    log(f"Found {len(items)} tracks from library")
    
    tracks = []
    for item in items:
        try:
            tracks.append(extract_artist_track(item))
        except Exception as e:
            log(f"Error processing item: {e}")
            continue
    
    seen = set()
    unique_tracks = []
    for entry in tracks:
        key = f"{entry['artist'].lower()}|{entry['track'].lower()}"
        if key not in seen:
            seen.add(key)
            unique_tracks.append(entry)
    log(f"After dedup: {len(unique_tracks)} unique tracks")
    
    downloaded_files = []
    for entry in unique_tracks:
        file_path = download_track(entry['artist'], entry['track'])
        if file_path and file_path.exists():
            downloaded_files.append(file_path)
        time.sleep(1)
    
    log(f"Downloaded {len(downloaded_files)} tracks")
    
    if downloaded_files:
        uploaded = asyncio.run(upload_tracks_to_sia(downloaded_files))
        
        deleted = 0
        for file_path in downloaded_files:
            try:
                file_path.unlink()
                log(f"Deleted local file: {file_path.name}")
                deleted += 1
            except Exception as e:
                log(f"Failed to delete {file_path.name}: {e}")
        
        log(f"Uploaded: {uploaded}, Deleted: {deleted}/{len(downloaded_files)}")
        
        if uploaded > 0:
            trigger_vps_scan()
    else:
        log("No new tracks downloaded")
    
    log("Finished.")

if __name__ == "__main__":
    main()
