#!/usr/bin/env python3
"""
Seed your music library from a TuneMyMusic CSV export.
1. Go to https://www.tunemymusic.com/home
2. Connect SoundCloud / Spotify / Apple Music / etc.
3. Export your liked tracks / playlists as CSV
4. Run: python3 scripts/seed_from_csv.py path/to/export.csv
"""
import csv, json, os, re, sys, time
from pathlib import Path

QUEUE_FILE = os.environ.get("QUEUE_FILE", "discovery_queue.json")

def parse_tunemymusic_csv(path):
    """Parse TuneMyMusic CSV export. Handles multiple formats."""
    tracks = []
    
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # TuneMyMusic column names: "Artist", "Title" or "Artist Name", "Track Name"
            artist = row.get("Artist") or row.get("Artist Name") or row.get("artist") or ""
            track = row.get("Title") or row.get("Track Name") or row.get("title") or row.get("track") or ""
            
            if artist and track:
                tracks.append({"artist": artist.strip(), "track": track.strip()})
    
    return tracks

def deduplicate(tracks):
    """Remove duplicate artist+track combos."""
    seen = set()
    unique = []
    for t in tracks:
        key = f"{t['artist'].lower()}|{t['track'].lower()}"
        if key not in seen:
            seen.add(key)
            unique.append(t)
    return unique

def save_queue(tracks):
    """Save tracks to discovery queue, appending to existing if any."""
    existing = []
    if os.path.exists(QUEUE_FILE):
        with open(QUEUE_FILE) as f:
            existing = json.load(f)
    
    all_tracks = existing + tracks
    all_tracks = deduplicate(all_tracks)
    
    with open(QUEUE_FILE, "w") as f:
        json.dump(all_tracks, f, indent=2)
    
    return len(all_tracks)

def main():
    if len(sys.argv) < 2:
        print("Usage: python3 seed_from_csv.py <path/to/tunemymusic-export.csv>")
        print()
        print("Step 1: Go to https://www.tunemymusic.com/home")
        print("Step 2: Connect SoundCloud, Spotify, Apple Music, etc.")
        print("Step 3: Select tracks/playlists to export")
        print("Step 4: Export as CSV")
        print("Step 5: Run this script with the CSV path")
        sys.exit(1)
    
    csv_path = sys.argv[1]
    if not os.path.exists(csv_path):
        print(f"File not found: {csv_path}")
        sys.exit(1)
    
    print(f"Parsing {csv_path}...")
    tracks = parse_tunemymusic_csv(csv_path)
    print(f"Found {len(tracks)} tracks")
    
    tracks = deduplicate(tracks)
    print(f"After dedup: {len(tracks)} unique tracks")
    
    total = save_queue(tracks)
    print(f"Saved to {QUEUE_FILE} ({total} total in queue)")
    print()
    print("Now run the download pipeline:")
    print("  python3 scripts/curator.py")
    print()
    print("This will search Soulseek for each track and download it.")
    print("Once downloaded, files sync to Jellyfin automatically.")

if __name__ == "__main__":
    main()
