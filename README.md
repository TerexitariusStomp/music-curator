# Music Curator 🎵

**AI-powered music discovery and download system.** Analyzes your existing music library, discovers similar artists, searches Soulseek/torrents, downloads, and syncs to Jellyfin — all on autopilot.

## How It Works

```
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│  YOUR LIBRARY    │    │   AI DISCOVERY   │    │  DOWNLOAD PIPELINE│
│                  │    │                  │    │                  │
│ Jellyfin Music   │───▶│ web_search for   │───▶│ Soulseek search  │
│ AudioMuse-AI     │    │ similar artists  │    │ Torrent fallback │
│ sonic analysis   │    │ + top tracks     │    │ Queue & download │
│ genre/mood data  │    │                  │    │                  │
└──────────────────┘    └──────────────────┘    └────────┬─────────┘
                                                          │
                                                          ▼
                                                  ┌──────────────────┐
                                                  │  SYNC TO JELLYFIN│
                                                  │                  │
                                                  │ auto-organize by │
                                                  │ artist folder    │
                                                  │ trigger scan     │
                                                  └──────────────────┘
```

## Features

- **Fully dynamic** — no hardcoded artist lists. Reads your actual library every run
- **AI-powered discovery** — uses web_search to find artists similar to what you listen to
- **Multi-source download** — Soulseek (primary), SoundCloud (scdl), torrents (Jackett)
- **Sonic fingerprinting** — optional AudioMuse-AI integration for audio-based similarity
- **Jellyfin auto-sync** — organizes downloads into artist folders and triggers library scan
- **Weekly schedule** — runs every Monday at 6AM UTC (configurable)
- **Self-hosted** — all services run locally via Docker, no external dependencies

## Quick Start

### Prerequisites

- Docker + Docker Compose
- Python 3.8+
- A [Soulseek](https://www.slsknet.org/) account (free)
- Jellyfin server (or just a music directory)

### 1. Clone & Setup

```bash
git clone https://github.com/TerexitariusStomp/music-curator.git
cd music-curator
cp .env.example .env
```

Edit `.env` with your Soulseek credentials and paths.

### 2. Start Services

```bash
docker compose up -d
bash scripts/setup.sh
```

This starts:
- **qBittorrent** — Torrent downloader (port 8070)
- **Soulseek (slskd)** — P2P music network (port 5000)
- **Jackett** — Torrent indexer aggregator (port 9117)
- **FlareSolverr** — Cloudflare bypass for private trackers (port 8191)
- **SABnzbd** — Usenet downloader (port 8075)

### 3. Configure Jackett

Open http://localhost:9117 → **Add Indexer** → check public trackers:
- 1337x, KickAssTorrents, LimeTorrents, The Pirate Bay, TorrentGalaxy

### 4. Optional: AudioMuse-AI (Sonic Analysis)

For audio-based similarity (analyzes actual sound, not just metadata):

```bash
docker compose -f deployment/audiomuse-docker-compose.yml up -d
```

Then visit http://localhost:8002 to run the Setup Wizard.

### 5. Run Discovery

The weekly cron job handles this automatically, but you can trigger it manually:

```bash
# AI discovers similar artists + their top tracks
# (this runs as part of the cron with web_search)
# Then download:
python3 scripts/curator.py
```

## Architecture

### Services

| Service | Container | Port | Purpose |
|---------|-----------|------|---------|
| qBittorrent | `mc-qbittorrent` | 8070 | Torrent client |
| Soulseek | `mc-slskd` | 5000 | P2P music sharing |
| Jackett | `mc-jackett` | 9117 | Torrent indexers |
| FlareSolverr | `mc-flaresolverr` | 8191 | Cloudflare bypass |
| SABnzbd | `mc-sabnzbd` | 8075 | Usenet client |
| AudioMuse Redis | `audiomuse-redis` | 6380 | Task queue |
| AudioMuse Postgres | `audiomuse-postgres` | 5433 | Analysis DB |
| AudioMuse Flask | `audiomuse-flask` | 8002 | Web UI + API |
| AudioMuse Worker | `audiomuse-worker` | — | Sonic analysis |

### File Layout

```
music-curator/
├── docker-compose.yml               # Core download services
├── .env.example                     # Configuration template
├── config/
│   └── slskd.yml.example            # Soulseek config template
├── scripts/
│   ├── curator.py                   # Main download pipeline
│   ├── sync_to_jellyfin.py          # Jellyfin sync utility
│   └── setup.sh                     # One-command setup
├── deployment/
│   └── audiomuse-docker-compose.yml # AudioMuse-AI services
└── downloads/
    └── music/                       # Downloaded tracks land here
```

## Cron Job

Set up weekly auto-discovery with:

```bash
# Every Monday 6AM - discovers new music, downloads, syncs
0 6 * * 1 cd /path/to/music-curator && python3 scripts/curator.py
```

The discovery phase (AI web_search for similar artists) integrates with cron runners that support web search.

## How Discovery Works

1. **Scan** — Reads your Jellyfin library to find top artists by track count
2. **Analyze** — If AudioMuse-AI is deployed, uses sonic clustering to identify genres/moods
3. **Search** — For each top artist, web searches for "artists similar to X" 
4. **Curate** — Builds a list of 8–12 new candidate artists
5. **Track hunt** — Finds each artist's 2–3 most popular tracks
6. **Download** — Searches Soulseek (primary) for each track, queues best match
7. **Sync** — Copies organized files to Jellyfin, triggers library scan

## Supported Sources

| Source | Status | Best For |
|--------|--------|----------|
| **Soulseek** (slskd) | ✅ Primary | Obscure/niche electronic, world, downtempo |
| **SoundCloud** (scdl) | ✅ Fallback | Indie, emerging artists |
| **Torrents** (Jackett) | ✅ Fallback | Mainstream/popular albums |
| **Usenet** (SABnzbd) | ✅ Available | Lossless FLAC archives |

## Troubleshooting

**Soulseek not connecting:**
```bash
docker logs mc-slskd | grep -i "logged in"
# Should say: "Logged in to the Soulseek server as YOUR_USERNAME"
```

**Jackett "Challenge detected":**
FlareSolverr is configured automatically by `setup.sh`. Verify:
```bash
docker logs mc-jackett | grep FlareSolverr
```

**No results from discovery:**
The cron job uses web_search — ensure the system running it has internet access and web_search capability.

## License

MIT

## Acknowledgements

- [AudioMuse-AI](https://github.com/NeptuneHub/AudioMuse-AI) by NeptuneHub
- [slskd](https://github.com/slskd/slskd) by jpdillingham
- [Jackett](https://github.com/Jackett/Jackett)
- [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr)
