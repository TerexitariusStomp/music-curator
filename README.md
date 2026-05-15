# Music Curator 🎵

**AI-powered music discovery and download system.** Seed it with your existing library (via CSV export from SoundCloud/Spotify), then it autonomously discovers similar artists, searches Soulseek/torrents, downloads, and syncs to Jellyfin — all on autopilot.

## How It Works

```
     ┌──────────────────┐
     │  SEED YOUR MUSIC │
     │                  │
     │ TuneMyMusic CSV  │── Export your liked tracks from SoundCloud,
     │ (SoundCloud,     │   Spotify, Apple Music, YouTube, etc.
     │  Spotify, etc.)  │   as a CSV file.
     └────────┬─────────┘
              │
              ▼
┌────────────────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│  YOUR EVOLVING LIBRARY     │    │   AI DISCOVERY   │    │  DOWNLOAD PIPELINE│
│                            │    │   (weekly cron)  │    │                  │
│ Jellyfin Music (grows)     │───▶│ web_search for   │───▶│ Soulseek search  │
│ AudioMuse-AI sonic         │    │ similar artists  │    │ Torrent fallback │
│ analysis                   │    │ + top tracks     │    │ Queue & download │
│ genre/mood data            │    │                  │    │                  │
└────────────────────────────┘    └──────────────────┘    └────────┬─────────┘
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

## Quick Start

### Prerequisites

- Docker + Docker Compose
- Python 3.8+
- A [Soulseek](https://www.slsknet.org/) account (free)

### 1. Set Up Jellyfin (Music Server)

Jellyfin is your personal music streaming server. It organizes your library and streams to any device.

**Install via Docker (recommended):**

```bash
mkdir -p /opt/jellyfin/{config,cache,media/music}
docker run -d \
  --name jellyfin \
  --restart unless-stopped \
  -p 8096:8096 \
  -v /opt/jellyfin/config:/config \
  -v /opt/jellyfin/cache:/cache \
  -v /opt/jellyfin/media:/media \
  jellyfin/jellyfin:latest
```

Or add it to your `docker-compose.yml`:

```yaml
  jellyfin:
    image: jellyfin/jellyfin:latest
    container_name: jellyfin
    restart: unless-stopped
    ports:
      - "8096:8096"
    volumes:
      - /opt/jellyfin/config:/config
      - /opt/jellyfin/cache:/cache
      - /opt/jellyfin/media:/media
```

**Install via apt (Linux):**

```bash
# Add Jellyfin repo
curl -fsSL https://repo.jellyfin.org/install.sh | sudo bash
```

**Configure Jellyfin:**

1. Open http://localhost:8096 and complete the setup wizard
2. Add a **Music** library pointing to `/media/music`
3. That's it — your music curator will sync downloaded tracks here

**Mobile Apps:**

Jellyfin has native mobile apps so you can listen anywhere:
- **Android** — [Google Play](https://play.google.com/store/apps/details?id=org.jellyfin.mobile) or [F-Droid](https://f-droid.org/packages/org.jellyfin.mobile/)
- **iOS** — [App Store](https://apps.apple.com/us/app/jellyfin-mobile/id1480192611)
- **Android TV** / **Apple TV** / **Roku** — available via respective app stores
- **Kodi** — Jellyfin addon for Kodi
- **Web** — Any browser at your server's URL

### 2. Clone & Setup

```bash
git clone https://github.com/TerexitariusStomp/music-curator.git
cd music-curator
cp .env.example .env
```

Edit `.env` with your Soulseek credentials and paths.

### 3. Start Services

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

### 4. Seed Your Library (Initial Batch)

Import your existing music taste from SoundCloud, Spotify, Apple Music, etc.:

```bash
# Step 1: Go to https://www.tunemymusic.com/home
# Step 2: Click "Let's Start" → choose source platform (SoundCloud, Spotify, etc.)
# Step 3: Log in and select the tracks/playlists you want to export
# Step 4: Choose destination "Download as CSV" → export the file
# Step 5: Run the seed script:

python3 scripts/seed_from_csv.py ~/Downloads/tunemymusic-export.csv
```

This feeds your liked tracks into the **discovery queue**. The curator will search Soulseek for every track and download what it finds.

```bash
# Then run the download pipeline:
python3 scripts/curator.py
```

### 5. Run AI Discovery & Download

After seeding, the system finds new music you'll like:

```bash
python3 scripts/curator.py
```

The weekly cron job handles this automatically going forward.

### 6. Configure Jackett (Torrent Fallback)

Open http://localhost:9117 → **Add Indexer** → check public trackers:
- 1337x, KickAssTorrents, LimeTorrents, The Pirate Bay, TorrentGalaxy

### 7. Optional: AudioMuse-AI (Sonic Analysis)

For audio-based similarity (analyzes actual sound, not just metadata):

```bash
docker compose -f deployment/audiomuse-docker-compose.yml up -d
```

Then visit http://localhost:8002 to run the Setup Wizard.

## Seeding Your Library (Detailed)

### Why Seed?

The curator needs a starting point — a taste profile of music you like. The easiest way is to export your existing libraries from any music service.

### Supported Sources (via TuneMyMusic)

| Source | Export Format |
|--------|--------------|
| **SoundCloud** | Liked tracks, playlists → CSV |
| **Spotify** | Liked songs, playlists → CSV |
| **Apple Music** | Playlists → CSV |
| **YouTube Music** | Liked videos, playlists → CSV |
| **Deezer** | Favorites, playlists → CSV |
| **Tidal** | Playlists → CSV |
| **Amazon Music** | Playlists → CSV |

### How It Works

1. Go to [TuneMyMusic](https://www.tunemymusic.com/home)
2. Click **"Let's Start"**
3. Pick your source (SoundCloud, Spotify, etc.)
4. Authorize and select the songs/playlists you want
5. Choose **"Download as CSV"** as the destination
6. Save the CSV file
7. Run `python3 scripts/seed_from_csv.py path/to/export.csv`

The script parses the CSV, deduplicates tracks, and adds them to the discovery queue. Then `curator.py` searches Soulseek for each one and downloads what it finds.

### Re-Seeding

You can run the seed script as many times as you like — it appends to the queue and skips duplicates. Over time your taste profile grows richer and the AI discovery makes better recommendations.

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
│   ├── seed_from_csv.py             # Import TuneMyMusic CSV export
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

1. **Seed** — Import your taste via TuneMyMusic CSV (initial) or your Jellyfin library (ongoing)
2. **Scan** — Reads your library to find top artists by track count
3. **Analyze** — If AudioMuse-AI is deployed, uses sonic clustering to identify genres/moods
4. **Search** — For each top artist, web searches for "artists similar to X"
5. **Curate** — Builds a list of 8–12 new candidate artists
6. **Track hunt** — Finds each artist's 2–3 most popular tracks
7. **Download** — Searches Soulseek (primary) for each track, queues best match
8. **Sync** — Copies organized files to Jellyfin, triggers library scan

## Supported Sources

| Source | Status | Best For |
|--------|--------|----------|
| **TuneMyMusic CSV** | ✅ Seed | Importing your existing library from any service |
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

**CSV not parsing:**
```bash
# Check the first few lines to see the column names:
head -5 ~/Downloads/tunemymusic-export.csv
```

## Full Workflow Example

```bash
# 1. Export your SoundCloud/Spotify liked tracks from tunemymusic.com
# 2. Clone and start services
git clone https://github.com/TerexitariusStomp/music-curator.git
cd music-curator
cp .env.example .env
# Edit .env with your Soulseek credentials
docker compose up -d
bash scripts/setup.sh

# 3. Import your taste
python3 scripts/seed_from_csv.py ~/Downloads/tunemymusic-export.csv

# 4. Download everything
python3 scripts/curator.py

# 5. Set up weekly auto-discovery (crontab)
echo "0 6 * * 1 cd \$HOME/music-curator && python3 scripts/curator.py" | crontab -

# 6. (Optional) Deploy AudioMuse for sonic analysis
docker compose -f deployment/audiomuse-docker-compose.yml up -d
```

Your music collection now grows automatically — every Monday it finds new artists similar to what you already have, downloads them, and pops them into Jellyfin.

## License

MIT

## Acknowledgements

- [AudioMuse-AI](https://github.com/NeptuneHub/AudioMuse-AI) by NeptuneHub
- [slskd](https://github.com/slskd/slskd) by jpdillingham
- [Jackett](https://github.com/Jackett/Jackett)
- [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr)
- [TuneMyMusic](https://www.tunemymusic.com/) — Library transfer tool
