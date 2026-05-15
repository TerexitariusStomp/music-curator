#!/usr/bin/env python3
"""
Music Curator — Searches Soulseek for tracks from the discovery queue
and syncs downloads to Jellyfin.
"""
import json, os, re, sys, time, requests, urllib.parse
from pathlib import Path

DOWNLOAD_DIR = "downloads/music"
JELLYFIN_DIR = os.environ.get("JELLYFIN_MUSIC_PATH", "/opt/jellyfin/media/music/artists")
SOULSEEK_BASE = "http://127.0.0.1:5000/api/v0"
QUEUE_FILE = os.environ.get("QUEUE_FILE", "discovery_queue.json")
MAX_TRACKS = int(os.environ.get("MAX_TRACKS", "20"))

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def search_soulseek(query):
    try:
        r = requests.post(f"{SOULSEEK_BASE}/searches", json={
            "searchText": query, "filter": {"minimumSize": 100000}
        }, timeout=15)
        if not r.ok:
            return []
        search = r.json()
        sid = search.get("id")
        for _ in range(9):
            time.sleep(10)
            r2 = requests.get(f"{SOULSEEK_BASE}/searches/{sid}", timeout=10)
            if r2.ok and "Completed" in r2.json().get("state", ""):
                break
        r3 = requests.get(f"{SOULSEEK_BASE}/searches/{sid}/responses", timeout=10)
        if not r3.ok:
            return []
        results = []
        for resp in r3.json():
            for f in resp.get("files", []):
                ext = os.path.splitext(f.get("filename", ""))[1].lower()
                if ext in ('.mp3', '.flac', '.m4a'):
                    results.append({
                        "user": resp["username"],
                        "file": f["filename"],
                        "size": f["size"],
                        "slot": resp.get("hasFreeUploadSlot", False),
                        "queue": resp.get("queueLength", 99),
                        "bitrate": f.get("bitRate", 0),
                    })
            for f in resp.get("lockedFiles", []):
                ext = os.path.splitext(f.get("filename", ""))[1].lower()
                if ext in ('.mp3', '.flac', '.m4a'):
                    results.append({
                        "user": resp["username"],
                        "file": f["filename"],
                        "size": f["size"],
                        "slot": False,
                        "queue": 99,
                        "bitrate": f.get("bitRate", 0),
                        "locked": True,
                    })
        return results
    except Exception as e:
        log(f"  Search error: {e}")
        return []

def queue_download(user, filename, size):
    try:
        payload = [{"filename": filename, "size": size}]
        r = requests.post(
            f"{SOULSEEK_BASE}/transfers/downloads/{urllib.parse.quote(user)}",
            json=payload, timeout=15
        )
        return r.ok
    except Exception as e:
        log(f"  Queue error: {e}")
        return False

def already_have(track_name):
    safe = re.sub(r'[^a-zA-Z0-9]', '', track_name)[:25].lower()
    for ext in ('.mp3', '.flac', '.m4a'):
        for d in [DOWNLOAD_DIR, JELLYFIN_DIR]:
            p = Path(d)
            if p.exists() and list(p.rglob(f"*{safe}*.{ext}")):
                return True
    return False

def sync_to_jellyfin():
    import shutil
    copied = 0
    for ext in ('.mp3', '.flac', '.m4a'):
        for f in Path(DOWNLOAD_DIR).glob(f"*{ext}"):
            name = os.path.splitext(f.name)[0]
            cleaned = re.sub(r'^\[\d+\]\s*', '', name)
            parts = cleaned.split(' - ', 1)
            artist = parts[0].strip() if len(parts) == 2 else "Unknown"
            track = parts[1].strip() if len(parts) == 2 else cleaned.strip()
            artist_dir = re.sub(r'[<>:"/\\|?*]', '_', artist)[:100]
            dest_dir = Path(JELLYFIN_DIR) / artist_dir
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / f"{track}{f.suffix}" if len(track) > 3 else dest_dir / f.name
            if not dest.exists():
                shutil.copy2(f, dest)
                copied += 1
    return copied

def main():
    log("=" * 60)
    log("MUSIC CURATOR")
    
    if not os.path.exists(QUEUE_FILE):
        log(f"No queue file found at {QUEUE_FILE}")
        log("Run the AI discovery phase first to generate track recommendations.")
        return {"downloaded": 0}
    
    with open(QUEUE_FILE) as f:
        queue = json.load(f)
    
    log(f"Queue has {len(queue)} tracks")
    
    downloaded = 0
    for item in queue:
        if downloaded >= MAX_TRACKS:
            break
        
        artist = item.get("artist", "")
        track = item.get("track", "")
        query = f"{artist} {track}" if artist else track
        
        if already_have(query):
            log(f"  Already have: {query}")
            continue
        
        log(f"  Searching: {query}")
        results = search_soulseek(query)
        
        if results:
            best = max(results, key=lambda r: (
                10 if r.get('file', '').lower().endswith('.mp3') else 8,
                r.get('bitrate', 0),
                5 if r.get('slot') else 0,
                -r.get('queue', 99)
            ))
            if queue_download(best['user'], best['file'], best['size']):
                log(f"    Queued: {Path(best['file']).name} from {best['user']}")
                downloaded += 1
            else:
                log(f"    Queue failed")
        else:
            log(f"    No Soulseek results")
        
        time.sleep(5)
    
    synced = sync_to_jellyfin()
    log(f"Downloaded: {downloaded}, Synced to Jellyfin: {synced}")
    return {"downloaded": downloaded, "synced": synced}

if __name__ == "__main__":
    main()
