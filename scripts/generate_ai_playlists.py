#!/usr/bin/env python3
"""
Generate AI-themed playlists from Jellyfin library and push them to Jellyfin.
Runs on local machine.
"""
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import requests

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

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def api_get(endpoint, params=None):
    url = f"{JELLYFIN_URL}{endpoint}"
    p = params or {}
    p['api_key'] = JELLYFIN_API_KEY
    try:
        r = requests.get(url, params=p, timeout=20)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log(f"API GET error: {e}")
        return {}

def api_post(endpoint, params=None, json_data=None):
    url = f"{JELLYFIN_URL}{endpoint}"
    p = params or {}
    p['api_key'] = JELLYFIN_API_KEY
    try:
        r = requests.post(url, params=p, json=json_data, timeout=20)
        r.raise_for_status()
        return r.json() if r.text else {}
    except Exception as e:
        log(f"API POST error: {e}")
        return {}

def get_user_id():
    users = api_get('/Users')
    if users and isinstance(users, list):
        return users[0]['Id']
    return None

def get_all_tracks(user_id):
    """Fetch all audio tracks from library."""
    tracks = []
    start_index = 0
    batch = 500
    while True:
        data = api_get(f'/Users/{user_id}/Items', {
            'IncludeItemTypes': 'Audio',
            'Recursive': 'true',
            'Limit': batch,
            'StartIndex': start_index,
            'Fields': 'Genres,Tags,Artists,AlbumArtist,Album,Name,Id,Path,RunTimeTicks'
        })
        items = data.get('Items', [])
        if not items:
            break
        tracks.extend(items)
        start_index += len(items)
        if start_index >= data.get('TotalRecordCount', 0):
            break
    log(f"Fetched {len(tracks)} tracks from library")
    return tracks

def extract_mood_score(track):
    """Heuristic mood scoring based on track + artist + album names."""
    text = f"{track.get('Name','')} {track.get('Album','')} {track.get('AlbumArtist','')}"
    text = text.lower()

    chill_words = ['chill', 'dream', 'sleep', 'slow', 'peace', 'calm', 'quiet',
                   'night', 'moon', 'star', 'ambient', 'downtempo', 'relax',
                   'soft', 'gentle', 'fade', 'float', 'drift', 'zen', 'meditation',
                   'tranquil', 'serene', 'lullaby', 'nocturnal', 'twilight']
    energy_words = ['energy', 'fire', 'run', 'jump', 'dance', 'beat', 'drop',
                    'bass', 'fast', 'power', 'hard', 'heavy', 'strong', 'pump',
                    'bounce', 'thump', 'drive', 'rush', 'explode', 'wild',
                    'crazy', 'party', 'club', 'rave']
    upbeat_words = ['sun', 'day', 'light', 'happy', 'joy', 'smile', 'love',
                    'bright', 'warm', 'gold', 'shine', 'summer', 'morning',
                    'rise', 'hope', 'free', 'fly', 'high', 'good', 'sweet',
                    'beautiful', 'life', 'alive', 'fresh']
    dark_words = ['dark', 'black', 'shadow', 'ghost', 'dead', 'death', 'grave',
                  'sorrow', 'pain', 'hurt', 'broken', 'lost', 'fear', 'evil',
                  'demon', 'hell', 'blood', 'cold', 'empty', 'void', 'sad']

    score = {'chill': 0, 'energy': 0, 'upbeat': 0, 'dark': 0}
    for word in chill_words:
        score['chill'] += text.count(word)
    for word in energy_words:
        score['energy'] += text.count(word)
    for word in upbeat_words:
        score['upbeat'] += text.count(word)
    for word in dark_words:
        score['dark'] += text.count(word)
    return score

def create_playlist(name, track_ids, user_id):
    if not track_ids:
        log(f"Skipping empty playlist: {name}")
        return None
    # Jellyfin max ids in one request is around 200; chunk if needed
    chunk_size = 200
    playlist_id = None
    for i in range(0, len(track_ids), chunk_size):
        chunk = track_ids[i:i+chunk_size]
        if i == 0:
            resp = api_post('/Playlists', json_data={
                'Name': name,
                'Ids': chunk,
                'UserId': user_id,
                'MediaType': 'Audio'
            })
            playlist_id = resp.get('Id')
            if playlist_id:
                log(f"Created playlist '{name}' with {len(chunk)} tracks (id: {playlist_id})")
            else:
                log(f"Failed to create playlist '{name}'")
                return None
        else:
            api_post(f'/Playlists/{playlist_id}/Items', {
                'UserId': user_id,
                'Ids': ','.join(chunk)
            })
            log(f"Added {len(chunk)} more tracks to '{name}'")
    return playlist_id

def delete_existing_playlists(user_id):
    """Remove old AI playlists so we don't duplicate."""
    playlists = api_get(f'/Users/{user_id}/Items', {
        'IncludeItemTypes': 'Playlist',
        'Recursive': 'true'
    })
    removed = 0
    for pl in playlists.get('Items', []):
        name = pl.get('Name', '')
        if name.startswith('AI: ') or name in ['Discovery Mix', 'Chill Vibes',
                                                   'High Energy', 'Deep Cuts',
                                                   'Artist Spotlight', 'Mood: Dark',
                                                   'Feel-Good Flow']:
            api_post(f'/Items/{pl["Id"]}', params={'UserId': user_id})
            # Jellyfin delete is DELETE /Items/{id}
            try:
                requests.delete(f"{JELLYFIN_URL}/Items/{pl['Id']}", params={'api_key': JELLYFIN_API_KEY}, timeout=10)
                removed += 1
            except Exception as e:
                log(f"Could not delete playlist {name}: {e}")
    if removed:
        log(f"Removed {removed} old AI playlists")

def generate_playlists(user_id, tracks):
    if not tracks:
        log("No tracks available")
        return

    random.seed(int(time.time()))

    # Build useful indexes
    artist_counts = Counter()
    album_to_tracks = defaultdict(list)
    for t in tracks:
        artist = t.get('AlbumArtist') or (t.get('Artists', [None])[0] if isinstance(t.get('Artists'), list) and len(t.get('Artists', [])) > 0 else 'Unknown')
        if artist:
            artist_counts[artist] += 1
        album = t.get('Album', 'Unknown')
        album_to_tracks[album].append(t['Id'])

    top_artists = [a for a, _ in artist_counts.most_common(20)]
    all_ids = [t['Id'] for t in tracks]

    # 1. Discovery Mix - diverse random selection
    discovery = random.sample(all_ids, min(50, len(all_ids)))
    create_playlist("AI: Discovery Mix", discovery, user_id)

    # 2. Chill Vibes - low energy / ambient feel
    chill_ids = []
    scored = [(t, extract_mood_score(t)) for t in tracks]
    scored.sort(key=lambda x: x[1]['chill'], reverse=True)
    chill_ids = [t['Id'] for t, _ in scored[:50] if _['chill'] > 0]
    if not chill_ids:
        # fallback: slow/long tracks (higher RunTimeTicks often = slower)
        long_tracks = sorted(tracks, key=lambda x: x.get('RunTimeTicks', 0), reverse=True)
        chill_ids = [t['Id'] for t in long_tracks[:50]]
    create_playlist("AI: Chill Vibes", chill_ids, user_id)

    # 3. High Energy - energetic feel
    energy_ids = []
    scored.sort(key=lambda x: x[1]['energy'], reverse=True)
    energy_ids = [t['Id'] for t, _ in scored[:50] if _['energy'] > 0]
    if not energy_ids:
        # fallback: short/fast tracks
        short_tracks = sorted(tracks, key=lambda x: x.get('RunTimeTicks', 999999999))
        energy_ids = [t['Id'] for t in short_tracks[:50]]
    create_playlist("AI: High Energy", energy_ids, user_id)

    # 4. Deep Cuts - tracks from artists with fewest tracks (underrepresented)
    artist_to_tracks = defaultdict(list)
    for t in tracks:
        artist = t.get('AlbumArtist') or (t.get('Artists', [None])[0] if isinstance(t.get('Artists'), list) and len(t.get('Artists', [])) > 0 else 'Unknown')
        if artist:
            artist_to_tracks[artist].append(t['Id'])
    # Pick one random track from each underrepresented artist
    rare_artists = [a for a, ids in artist_to_tracks.items() if len(ids) <= 2]
    deep_cuts = []
    random.shuffle(rare_artists)
    for artist in rare_artists[:50]:
        deep_cuts.append(random.choice(artist_to_tracks[artist]))
    create_playlist("AI: Deep Cuts", deep_cuts, user_id)

    # 5. Artist Spotlight - top artists
    spotlight_ids = []
    for artist in top_artists[:5]:
        spotlight_ids.extend(artist_to_tracks[artist][:5])
    random.shuffle(spotlight_ids)
    create_playlist("AI: Artist Spotlight", spotlight_ids[:50], user_id)

    # 6. Feel-Good Flow - upbeat positive
    scored.sort(key=lambda x: x[1]['upbeat'], reverse=True)
    upbeat_ids = [t['Id'] for t, _ in scored[:50] if _['upbeat'] > 0]
    if not upbeat_ids:
        upbeat_ids = random.sample(all_ids, min(50, len(all_ids)))
    create_playlist("AI: Feel-Good Flow", upbeat_ids, user_id)

    # 7. Mood: Dark - dark/intense
    scored.sort(key=lambda x: x[1]['dark'], reverse=True)
    dark_ids = [t['Id'] for t, _ in scored[:50] if _['dark'] > 0]
    if dark_ids:
        create_playlist("AI: Mood: Dark", dark_ids, user_id)

def main():
    log("Starting AI playlist generation")
    if not JELLYFIN_API_KEY:
        log("JELLYFIN_API_KEY not set")
        sys.exit(1)

    user_id = get_user_id()
    if not user_id:
        log("Could not get user ID")
        sys.exit(1)

    tracks = get_all_tracks(user_id)
    if not tracks:
        log("No tracks in library")
        sys.exit(1)

    delete_existing_playlists(user_id)
    generate_playlists(user_id, tracks)
    log("Done.")

if __name__ == '__main__':
    main()
