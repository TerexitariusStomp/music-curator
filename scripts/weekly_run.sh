#!/bin/bash
# Weekly music sync + AI playlist regeneration
set -e

echo "=== Weekly Music Sync ==="
/usr/bin/python3 /home/user/music-curator/scripts/weekly_vps_sync.py

echo ""
echo "=== AI Playlist Regeneration ==="
/usr/bin/python3 /home/user/music-curator/scripts/generate_ai_playlists.py

echo ""
echo "=== Weekly run complete ==="
