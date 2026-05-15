#!/usr/bin/env bash
set -e

echo "=== Music Curator Setup ==="

# Check prerequisites
for cmd in docker docker-compose curl python3; do
    if ! command -v $cmd &>/dev/null; then
        echo "ERROR: $cmd is required but not installed."
        exit 1
    fi
done

# Create directories
mkdir -p config/jackett config/qbittorrent config/sabnzbd downloads/music

# Copy config templates if not exists
if [ ! -f config/slskd.yml ]; then
    cp config/slskd.yml.example config/slskd.yml
    echo "Edit config/slskd.yml with your Soulseek credentials"
fi

# Check env file
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Edit .env with your settings"
fi

# Start core services
echo "Starting download services..."
docker compose up -d

# Configure Jackett to use FlareSolverr
echo "Waiting for Jackett to start..."
sleep 10
JACKETT_CONFIG=$(find config/jackett -name "ServerConfig.json" 2>/dev/null | head -1)
if [ -n "$JACKETT_CONFIG" ]; then
    python3 -c "
import json
with open('$JACKETT_CONFIG') as f:
    cfg = json.load(f)
cfg['FlareSolverrUrl'] = 'http://mc-flaresolverr:8191'
with open('$JACKETT_CONFIG', 'w') as f:
    json.dump(cfg, f, indent=2)
"
    docker compose restart jackett
    echo "Jackett configured with FlareSolverr"
fi

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Access your services:"
echo "  qBittorret: http://localhost:8070"
echo "  Soulseek:   http://localhost:5000"
echo "  Jackett:    http://localhost:9117"
echo "  SABnzbd:    http://localhost:8075"
echo ""
echo "Next steps:"
echo "  1. Add indexers in Jackett (http://localhost:9117)"
echo "  2. Set qBittorrent password in WebUI"
echo "  3. Run: python3 scripts/curator.py"
echo ""
echo "For AudioMuse-AI (sonic analysis):"
echo "  docker compose -f deployment/audiomuse-docker-compose.yml up -d"
