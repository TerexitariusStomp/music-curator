#!/usr/bin/env python3
"""Sync downloaded music to Jellyfin."""
import os, re, shutil, sys
from pathlib import Path

SRC = os.environ.get("DOWNLOAD_DIR", "downloads/music")
DST = os.environ.get("JELLYFIN_MUSIC_PATH", "/opt/jellyfin/media/music/artists")

def main():
    copied = 0
    for ext in ('.mp3', '.flac', '.m4a', '.opus', '.wav'):
        for f in Path(SRC).glob(f"*{ext}"):
            name = os.path.splitext(f.name)[0]
            cleaned = re.sub(r'^\[\d+\]\s*', '', name)
            parts = cleaned.split(' - ', 1)
            artist = parts[0].strip() if len(parts) == 2 else "Unknown"
            track = parts[1].strip() if len(parts) == 2 else cleaned.strip()
            artist_dir = re.sub(r'[<>:"/\\|?*]', '_', artist)[:100]
            dest = Path(DST) / artist_dir
            dest.mkdir(parents=True, exist_ok=True)
            final = dest / f"{track}{f.suffix}" if len(track) > 3 else dest / f.name
            if not final.exists():
                shutil.copy2(f, final)
                copied += 1
    print(f"Synced {copied} files to {DST}")

if __name__ == "__main__":
    main()
