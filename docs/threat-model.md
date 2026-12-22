# Crate — Threat Model

A concise STRIDE / OWASP Top 10 threat model for Crate's zero-storage streaming architecture.

## Assets & Trust Boundaries

| Component | Trust Level | Notes |
| --- | --- | --- |
| User browser (`frontend/`) | Untrusted input source | Sends URLs, search queries, and `TrackMeta` payloads. Stores local history only in `localStorage`. |
| Reverse proxy (Caddy / Nginx) | Trusted when `TRUST_PROXY_HEADERS=true` | Terminates TLS and forwards real client IP. |
| FastAPI backend (`backend/app/`) | Trusted server | Stateless; writes no user audio files, ZIP archives, or download history to disk. |
| External services (Spotify, YouTube) | Untrusted responses | Metadata, thumbnails, and media streams treated as untrusted bytes. |
| Subprocesses (`yt-dlp`, `ffmpeg`) | Restricted execution | Invoked via argument arrays (never `shell=True`) with bounded concurrency and cleanup on abort. |

## Key Threats & Mitigations

| ID | Threat (OWASP) | Attack Surface | Mitigation | Verification |
| --- | --- | --- | --- | --- |
| T1 | **SSRF (A10)** | `/api/inspect`, `/api/stream/track`, `/api/stream/video`, `/api/stream/zip`, cover art fetcher | Strict `https://` allowlist (`ALLOWED_HOSTS`), raw IP rejection, redirect disabled for cover art, and re-validation inside `resolve_audio_url()`. | `tests/test_security.py::test_validate_media_url_rejects_disallowed_urls`, `test_resolve_audio_url_blocks_ssrf`, `tests/test_id3.py::test_cover_url_allowlist` |
| T2 | **Argument / Option Injection (A03)** | Passing user-derived URLs into `yt-dlp` | `asyncio.create_subprocess_exec` (no shell) plus `--` end-of-options separator immediately before every URL. | `tests/test_security.py::test_ytdlp_cmd_uses_end_of_options_separator` |
| T3 | **Path Traversal & Unsafe Filenames (A01)** | Output filenames, ZIP member names, static SPA fallback | `sanitize_filename()` strips separators/control chars; `serve_spa()` resolves `_static_root` and checks `candidate.parents`. | `tests/test_security.py::test_sanitize_filename_removes_illegal_chars` |
| T4 | **Resource Exhaustion / DoS (A04)** | Concurrent streams, large playlists, rate-limit bucket growth, orphan processes | `asyncio.Semaphore(MAX_CONCURRENT_STREAMS)`, `MAX_PLAYLIST_TRACKS`, Pydantic `max_length` caps, stale-key pruning in `RateLimiter` (`10,000`-bucket cap), and `terminate() -> kill()` cleanup on disconnect. | `backend/app/security.py`, `backend/app/services/streamer.py` |
| T5 | **Browser Attacks / Missing Headers (A05)** | SPA HTML & API responses | Middleware sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, and a scoped `Content-Security-Policy`. | Live header check against `/` |
| T6 | **Supply Chain & Build Integrity (A06/A08)** | Python & Node dependencies, container image | Reproducible `npm ci` from `package-lock.json`, non-root Docker user, weekly CI security scans (`Bandit`, `pip-audit`, `npm audit`). | `.github/workflows/security.yml` |
| T7 | **Information Disclosure (A09)** | Error responses from subprocesses | `format_stream_error()` maps known upstream errors to plain messages and returns a generic fallback instead of raw `stderr`. | `backend/app/services/streamer.py` |

## Out of Scope / Deployment Responsibilities

- **TLS / HTTPS termination** should be handled by a reverse proxy (Caddy/Nginx).
- **Access control** is intentionally omitted for open self-hosting; private deployments should enable authentication at the proxy layer.
