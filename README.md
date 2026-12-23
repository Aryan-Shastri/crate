<p align="center">
  <img src="docs/banner.svg?v=5" alt="Crate — Zero-storage Spotify, YouTube Music &amp; YouTube downloader" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/Aryan-Shastri/crate/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Aryan-Shastri/crate/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="https://github.com/Aryan-Shastri/crate/actions/workflows/security.yml"><img alt="Security" src="https://github.com/Aryan-Shastri/crate/actions/workflows/security.yml/badge.svg" /></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-ededed?style=flat-square&labelColor=19191b" /></a>
  <img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-ededed?style=flat-square&labelColor=19191b" />
  <img alt="React 19" src="https://img.shields.io/badge/react-19-ededed?style=flat-square&labelColor=19191b" />
  <img alt="Docker" src="https://img.shields.io/badge/docker-ready-4cc38a?style=flat-square&labelColor=19191b" />
</p>

<p align="center">
  <a href="https://crate.aryanshastri.in"><strong>Live App</strong></a> &middot;
  <a href="#preview">Preview</a> &middot;
  <a href="#highlights">Highlights</a> &middot;
  <a href="#architecture">Architecture</a> &middot;
  <a href="#quick-start">Quick Start</a> &middot;
  <a href="#deploy">Deploy</a> &middot;
  <a href="#configuration">Config</a>
</p>

<br />

Crate is a free, open-source, self-hosted **Spotify downloader**, **Spotify playlist downloader**, **YouTube Music downloader**, and **YouTube 1080p MP4/MP3 downloader**. Inspect links or search songs directly, then stream tracks and playlists straight to your device — with **zero audio files, ZIP archives, or user history stored on the server**.

## Preview

![Crate — self-hosted Spotify playlist downloader and YouTube MP3/MP4 web interface](docs/screenshots/crate-release.png?v=3)

<details>
<summary><strong>View landing screen</strong></summary>
<br />

![Crate landing page](docs/screenshots/crate-home.png?v=2)

</details>

## Highlights

<table>
  <tr>
    <td width="33%" valign="top">
      <strong>Zero-storage streaming</strong><br />
      Bytes pipe from <code>yt-dlp</code> → <code>ffmpeg</code> → your browser. Download history stays strictly in <code>localStorage</code>.
    </td>
    <td width="33%" valign="top">
      <strong>Spotify &amp; YT Music</strong><br />
      Zero-config public link resolution out of the box, plus direct song/artist search from the same input bar.
    </td>
    <td width="33%" valign="top">
      <strong>Embedded cover art</strong><br />
      MP3 (<code>320</code>/<code>192</code>/<code>128k</code>) with spec-compliant ID3v2.3 tags and <code>APIC</code> album art built purely in memory.
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <strong>1080p MP4 video</strong><br />
      Pick exact <code>1080p</code>, <code>720p</code>, <code>480p</code>, or <code>360p</code> MP4. Uses dual POSIX FIFOs on Linux/Docker for zero-disk muxing.
    </td>
    <td width="33%" valign="top">
      <strong>Playlist delivery</strong><br />
      Direct-to-folder saving (<code>showDirectoryPicker</code>) and zero-RAM Streaming ZIP64 (<code>showSaveFilePicker</code>).
    </td>
    <td width="33%" valign="top">
      <strong>Self-host ready</strong><br />
      Single stateless container, SSRF URL allowlist, bounded concurrency, proxy-aware rate limiting, and disconnect cleanup.
    </td>
  </tr>
</table>

Also supports **`M4A`** (AAC), **`Opus`** (Ogg), and **`FLAC`** container output, background track pre-matching for faster playlists, and an inline track filter for large playlists.

## Architecture

```mermaid
flowchart LR
    U[Browser] -->|inspect / search / stream| API[FastAPI]
    API --> SP[Spotify Embed / API]
    API --> YT[yt-dlp]
    SP --> PIPE[yt-dlp → FFmpeg + ID3v2.3]
    YT --> PIPE
    PIPE -->|stream straight to disk| U
```

## Quick Start

Requires **Python 3.12+**, **Node.js 20+** *(also used by `yt-dlp` for YouTube JS challenges)*, and **FFmpeg** on `PATH`.

```bash
# 1. Backend
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```bash
# 2. Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** *(or build with `npm run build` and serve everything from **`http://127.0.0.1:8000`**)*.

## Deploy

Works as a single stateless Docker container on any Linux server or home lab — no persistent audio volume required.

```bash
git clone https://github.com/Aryan-Shastri/crate.git crate
cd crate
cp .env.example .env
docker compose up -d --build
curl http://127.0.0.1:8000/api/health
```

**HTTPS with Caddy** — set `TRUST_PROXY_HEADERS=true` in `.env`, allow TCP `80`/`443`:

```caddyfile
crate.yourdomain.com {
    reverse_proxy 127.0.0.1:8000
}
```

<details>
<summary><strong>YouTube bot checks &amp; keeping yt-dlp updated</strong></summary>
<br />

If your server IP is challenged by YouTube:
1. Export a Netscape-format `cookies.txt` file to `~/crate/cookies.txt`.
2. Uncomment the `volumes` mount in [`docker-compose.yml`](docker-compose.yml).
3. Set `YTDLP_COOKIES_FILE=/app/cookies.txt` in `.env` and restart with `docker compose up -d`.

Rebuild periodically so `yt-dlp` stays current with YouTube extraction changes:

```bash
docker compose build --no-cache && docker compose up -d
```

</details>

## Configuration

<details>
<summary><strong>Environment variables reference</strong></summary>
<br />

| Variable | Default | Description |
| --- | --- | --- |
| `MAX_CONCURRENT_STREAMS` | `2` | Maximum simultaneous active streams (keeps memory usage bounded). |
| `MAX_PLAYLIST_TRACKS` | `100` | Maximum tracks returned/streamed per playlist request. |
| `RATE_LIMIT_PER_MINUTE` | `20` | Per-IP sliding-window request cap. |
| `TRUST_PROXY_HEADERS` | `false` | Set `true` behind Caddy/Nginx so rate limits key off `X-Forwarded-For`. |
| `SPOTIFY_CLIENT_ID` | *(empty)* | Optional Spotify app Client ID for API-backed large playlists. |
| `SPOTIFY_CLIENT_SECRET` | *(empty)* | Optional Spotify app Client Secret. |
| `YTDLP_COOKIES_FILE` | *(empty)* | Optional path to Netscape-format cookies file. |
| `ALLOWED_ORIGINS` | `http://localhost:5173,...` | Comma-separated CORS origins for local dev. |

</details>

<details>
<summary><strong>Project structure</strong></summary>
<br />

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI routes & production SPA mount
│   │   ├── config.py            # Environment settings
│   │   ├── security.py          # SSRF URL allowlist, sanitization, rate limiter
│   │   ├── providers/           # Spotify & YouTube Music resolvers
│   │   └── services/            # Audio streamer, ID3v2.3 cover art, MP4 video, ZIP64
│   └── tests/                   # pytest suite (23 tests)
├── frontend/
│   └── src/                     # React 19 + TypeScript + Tailwind v4
├── .github/workflows/ci.yml     # Automated pytest + tsc + Vite build
├── Dockerfile                   # Multi-stage Node + Python 3.12 + FFmpeg + Node.js
└── docker-compose.yml           # Stateless container with healthcheck & 512m limit
```

</details>

## FAQ

<details>
<summary><strong>How do I download a Spotify playlist with album cover art?</strong></summary>
<br />
Paste any public <code>open.spotify.com/playlist/...</code> or <code>/track/...</code> link into Crate, pick <strong>MP3 (320 kbps)</strong>, and choose <strong>Direct to folder</strong> or <strong>Stream ZIP</strong>. Crate embeds ID3v2.3 tags and front cover art (<code>APIC</code>) directly in memory without saving files to the server.
</details>

<details>
<summary><strong>Can I download YouTube videos in 1080p MP4 without filling up server disk?</strong></summary>
<br />
Yes. Select <strong>MP4 → 1080p</strong> for any YouTube link or search result. On Linux/Docker, Crate muxes video and audio through two OS named pipes (FIFOs) directly into the HTTP stream so nothing is stored on disk.
</details>

<details>
<summary><strong>Does Crate require a Spotify API key?</strong></summary>
<br />
No. Public Spotify tracks, albums, and playlists work with zero configuration. Optional <code>SPOTIFY_CLIENT_ID</code> and <code>SPOTIFY_CLIENT_SECRET</code> env vars are supported if you self-host for large playlists.
</details>

## Contributing & Security

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), the [Threat Model](docs/threat-model.md), and the [1M Requests Scaling Architecture](docs/scaling-1m-requests.md).

## Legal Notice

Crate is intended for personal archival use of content you have permission to download. It is not affiliated with Spotify AB or Google/YouTube. Respect platform Terms of Service and applicable copyright laws.

<br />

<p align="center">
  <sub>MIT License &middot; Built for clean, zero-storage self-hosting.</sub>
</p>
