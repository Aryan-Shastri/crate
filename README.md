# Crate

An open-source, self-hostable web app to inspect, search, select, and stream songs and playlists from **Spotify** and **YouTube Music** directly to your device.

**Zero VPS storage:** audio bytes pipe straight from `yt-dlp` → `ffmpeg` → your browser without writing audio files, ZIP archives, or user download history to the server disk.

![Crate landing page](docs/screenshots/crate-home.png)
![Crate release preview](docs/screenshots/crate-release.png)

## Features

- **Zero-storage streaming:** single tracks stream directly to the browser; playlists support **Direct-to-Folder** saving (Chrome / Edge / Brave via File System Access API) and **Streaming ZIP64 (`STORE`)** for all browsers.
- **Spotify & YouTube Music:** zero-config public link resolution out of the box, with optional Spotify API credentials kept strictly in browser `localStorage` for large playlists.
- **Formats & metadata:** MP3 (`320` / `192` / `128` kbps with ID3v2.3 tags), M4A (AAC), Opus, and FLAC container output via FFmpeg.
- **VPS-safe defaults:** strict HTTPS URL allowlisting (SSRF defense), bounded concurrency (`MAX_CONCURRENT_STREAMS=2`), IP rate limiting, and immediate child-process termination when a client cancels or disconnects.
- **Browser-local history:** download history stays strictly in `localStorage`.

## Local Development

Prerequisites: **Node.js 20+**, **Python 3.12+**, and **FFmpeg** on `PATH`.

```bash
# Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```bash
# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Deploy on Oracle Cloud Free Tier (Docker)

Works on both ARM64 Ampere A1 and AMD Micro instances (single stateless container, no persistent audio volume required):

```bash
git clone <your-repo-url> crate
cd crate
cp .env.example .env
docker compose up -d --build
```

Verify health:

```bash
curl http://127.0.0.1:8000/api/health
```

For HTTPS with a custom domain, put Caddy in front of port `8000` (and set `TRUST_PROXY_HEADERS=true` in `.env`):

```caddyfile
crate.yourdomain.com {
    reverse_proxy 127.0.0.1:8000
}
```

### Keeping `yt-dlp` Updated

YouTube updates its extraction rules frequently. Rebuild the container periodically so `yt-dlp` stays current:

```bash
docker compose build --no-cache && docker compose up -d
```

### Handling YouTube Bot Checks on VPS IPs

Cloud/datacenter IPs are sometimes challenged by YouTube. Export a Netscape-format `cookies.txt` file, uncomment the `volumes` mount in `docker-compose.yml`, and set:

```env
YTDLP_COOKIES_FILE=/app/cookies.txt
```

Then restart with `docker compose up -d`.

## Legal Notice

Crate is an open-source self-hosted utility intended for personal archival use of content you have the right to download. It is not affiliated with Spotify AB or Google/YouTube. Respect platform Terms of Service and copyright laws in your jurisdiction.

## License

MIT — see [LICENSE](./LICENSE).
