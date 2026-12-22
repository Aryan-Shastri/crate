<div align="center">

<h1>Crate</h1>

<p><strong>Stream songs, playlists, and videos straight to disk — zero server storage.</strong></p>

<p>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-ededed?style=flat-square&labelColor=19191b" /></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-ededed?style=flat-square&labelColor=19191b" />
  <img alt="React 19" src="https://img.shields.io/badge/react-19-ededed?style=flat-square&labelColor=19191b" />
  <img alt="Docker ready" src="https://img.shields.io/badge/docker-ready-4cc38a?style=flat-square&labelColor=19191b" />
</p>

<p>
  <a href="#features">Features</a> &middot;
  <a href="#screenshots">Screenshots</a> &middot;
  <a href="#quick-start">Quick Start</a> &middot;
  <a href="#deploy-on-oracle-free-tier">Deploy</a> &middot;
  <a href="#configuration">Configuration</a> &middot;
  <a href="#legal-notice">Legal</a>
</p>

</div>

---

Crate is an open-source, self-hostable web app for inspecting, searching, and downloading tracks, playlists, and videos from **Spotify**, **YouTube Music**, and **YouTube** directly to your device.

Audio and video bytes pipe directly to the browser without persisting user files, ZIP archives, or download history on the server.

## Screenshots

| Home & URL Composer | Release Preview & Format Deck |
| :---: | :---: |
| ![Crate home screen](docs/screenshots/crate-home.png) | ![Crate release preview](docs/screenshots/crate-release.png) |

## Features

| Area | Details |
| --- | --- |
| **Zero-storage streaming** | Audio pipes from `yt-dlp` → `ffmpeg` → HTTP response straight to your device. History stays strictly in browser `localStorage`. |
| **Spotify & YouTube Music** | Zero-config public link resolution out of the box. Optional server-side Spotify API keys supported via `.env`. |
| **Direct song search** | Paste a URL **or** type a song/artist name directly in the composer to pick from top matches. |
| **MP3 with cover art** | `320` / `192` / `128` kbps MP3 with spec-compliant ID3v2.3 text tags (`TIT2`, `TPE1`, `TALB`, `TYER`, `TRCK`) and embedded `APIC` front cover art built in memory. |
| **Additional audio formats** | `M4A` (AAC), `Opus` (Ogg), and `FLAC` container output via FFmpeg. |
| **YouTube MP4 video** | Select `1080p`, `720p`, `480p`, or `360p` MP4. Uses dual POSIX named pipes (FIFOs) on Linux/Docker for zero-disk DASH muxing. |
| **Playlist delivery** | **Direct-to-folder** saving on Chromium (`showDirectoryPicker`), **zero-RAM Streaming ZIP64** (`showSaveFilePicker`), and automatic `Blob` fallback on Firefox/Safari. |
| **Fast playlist queues** | Background pre-matching resolves track `N+1` while track `N` streams. Includes a compact track filter for large playlists. |
| **VPS-safe defaults** | Strict HTTPS URL allowlist (SSRF defense), filename sanitization, bounded concurrency, proxy-aware rate limiting, and immediate child-process cleanup on disconnect. |

## Architecture

```mermaid
flowchart LR
    U[Browser / React SPA] -->|POST /api/inspect| API[FastAPI Backend]
    U -->|POST /api/search| API
    U -->|POST /api/stream/track| API
    U -->|POST /api/stream/video| API
    U -->|POST /api/stream/zip| API
    API --> R{Provider Resolver}
    R -->|Spotify URL| SP[Embed JSON / oEmbed\n+ optional .env API keys]
    R -->|YouTube / YT Music| YT[yt-dlp Metadata Extractor]
    API --> PIPE[yt-dlp stdout\n→ FFmpeg + in-memory ID3v2.3 APIC]
    PIPE --> U
    U -->|Save straight to disk| DISK[(User Device)]
```

## Quick Start

### Prerequisites

- **Python** 3.12+
- **Node.js** 20+ *(also used by `yt-dlp` to solve YouTube JS challenges)*
- **FFmpeg** available on `PATH`

### Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** (or build with `npm run build` and serve everything from **`http://127.0.0.1:8000`**).

### Run Tests

```bash
cd backend && pytest -v
cd frontend && npm run build
```

## Deploy on Oracle Free Tier

Works as a single stateless container on both **ARM64 Ampere A1** and **AMD Micro** instances — no persistent audio volume required.

```bash
git clone https://github.com/<your-username>/<repo-name>.git crate
cd crate
cp .env.example .env
docker compose up -d --build
```

Verify health:

```bash
curl http://127.0.0.1:8000/api/health
```

### HTTPS with Caddy

Set `TRUST_PROXY_HEADERS=true` in `.env`, open ports `80` and `443`, and point your domain to the VPS:

```caddyfile
crate.yourdomain.com {
    reverse_proxy 127.0.0.1:8000
}
```

### YouTube Bot Checks on VPS IPs

Datacenter IPs are occasionally challenged by YouTube. Export a Netscape-format `cookies.txt` file, uncomment the `volumes` mount in [`docker-compose.yml`](docker-compose.yml), and set:

```env
YTDLP_COOKIES_FILE=/app/cookies.txt
```

### Keeping `yt-dlp` Updated

Rebuild periodically to stay current with YouTube extraction changes:

```bash
docker compose build --no-cache && docker compose up -d
```

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `MAX_CONCURRENT_STREAMS` | `2` | Maximum simultaneous active streams (protects low-RAM VPS instances). |
| `MAX_PLAYLIST_TRACKS` | `100` | Maximum tracks returned/streamed per playlist request. |
| `RATE_LIMIT_PER_MINUTE` | `20` | Per-IP sliding-window request cap for inspect/search/stream endpoints. |
| `TRUST_PROXY_HEADERS` | `false` | Set `true` behind Caddy/Nginx so rate limits key off `X-Forwarded-For`. |
| `SPOTIFY_CLIENT_ID` | *(empty)* | Optional Spotify app Client ID for API-backed large playlist lookup. |
| `SPOTIFY_CLIENT_SECRET` | *(empty)* | Optional Spotify app Client Secret. |
| `YTDLP_COOKIES_FILE` | *(empty)* | Optional path to a Netscape-format cookies file for YouTube bot checks. |
| `ALLOWED_ORIGINS` | `http://localhost:5173,...` | Comma-separated CORS origins for local frontend development. |

## Project Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI routes & production SPA mount
│   │   ├── config.py            # Environment settings
│   │   ├── security.py          # SSRF URL allowlist, sanitization, rate limiter
│   │   ├── providers/           # Pluggable Spotify & YouTube Music resolvers
│   │   └── services/            # Streamer, ID3v2.3 cover art, FIFO/MP4 video, ZIP64
│   └── tests/                   # Unit tests (security, providers, ID3, streaming ZIP)
├── frontend/
│   └── src/                     # React 19 + TypeScript + Tailwind v4 studio-deck UI
├── .github/workflows/ci.yml     # Automated pytest + tsc + Vite build checks
├── Dockerfile                   # Multi-stage Node + Python 3.12 + FFmpeg + Node.js
└── docker-compose.yml           # Stateless container with healthcheck & 512m limit
```

## Contributing & Security

- Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
- To report a security issue, see [SECURITY.md](SECURITY.md).

## Legal Notice

Crate is an open-source self-hosted utility intended for personal archival use of content you have the right to download. It is not affiliated with Spotify AB or Google/YouTube. Respect platform Terms of Service and copyright laws in your jurisdiction.

## License

Released under the [MIT License](LICENSE).
