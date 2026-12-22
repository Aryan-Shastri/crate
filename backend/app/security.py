from __future__ import annotations

import ipaddress
import re
import time
import unicodedata
from collections import defaultdict, deque
from urllib.parse import urlparse

from fastapi import HTTPException, Request

from app.models import SourceType

ALLOWED_HOSTS: dict[str, SourceType] = {
    "open.spotify.com": "spotify",
    "spotify.link": "spotify",
    "music.youtube.com": "youtube_music",
    "youtube.com": "youtube",
    "www.youtube.com": "youtube",
    "m.youtube.com": "youtube",
    "youtu.be": "youtube",
}

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WHITESPACE_RUN = re.compile(r"\s+")
_SPOTIFY_PATH_RE = re.compile(r"^/(?:intl-[a-z]{2}(?:-[a-z]{2})?/)?(track|album|playlist)/([A-Za-z0-9]+)(?:/|$)")
_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


def validate_media_url(raw_url: str) -> tuple[str, SourceType]:
    """Validate URL against an explicit allowlist to prevent SSRF."""
    url = raw_url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="Paste a Spotify or YouTube Music link.")

    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise HTTPException(status_code=400, detail="Only https:// links are supported.")

    host = (parsed.hostname or "").lower()
    if not host:
        raise HTTPException(status_code=400, detail="Invalid URL.")

    # Reject raw IP addresses defensively.
    try:
        ipaddress.ip_address(host)
        raise HTTPException(status_code=400, detail="IP-based URLs are not allowed.")
    except ValueError:
        pass

    source = ALLOWED_HOSTS.get(host)
    if not source:
        raise HTTPException(
            status_code=400,
            detail="Unsupported link. Paste a Spotify track/album/playlist or YouTube Music URL.",
        )

    if host == "open.spotify.com":
        if not _SPOTIFY_PATH_RE.match(parsed.path):
            raise HTTPException(
                status_code=400,
                detail="Spotify link must point to a track, album, or playlist.",
            )
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        if parsed.path not in {"/watch", "/playlist"}:
            raise HTTPException(
                status_code=400,
                detail="YouTube link must point to a song (/watch) or playlist (/playlist).",
            )
    elif host == "youtu.be":
        vid = parsed.path.strip("/")
        if not _YT_ID_RE.match(vid):
            raise HTTPException(status_code=400, detail="Invalid youtu.be link.")

    return url, source


def parse_spotify_url(url: str) -> tuple[str, str] | None:
    parsed = urlparse(url)
    if (parsed.hostname or "").lower() != "open.spotify.com":
        return None
    match = _SPOTIFY_PATH_RE.match(parsed.path)
    if not match:
        return None
    return match.group(1), match.group(2)


def sanitize_filename(name: str, max_length: int = 120, fallback: str = "track") -> str:
    """Make a safe single-segment filename across Windows, macOS, and Linux."""
    normalized = unicodedata.normalize("NFKC", name or "")
    cleaned = _INVALID_FILENAME_CHARS.sub(" ", normalized)
    cleaned = _WHITESPACE_RUN.sub(" ", cleaned).strip(" .")
    if not cleaned or cleaned in {".", ".."}:
        return fallback
    return cleaned[:max_length].rstrip(" .") or fallback


def build_track_filename(artist: str, title: str, ext: str, index: int | None = None) -> str:
    base = f"{artist} - {title}" if artist and artist.lower() != "unknown artist" else title
    if index is not None:
        base = f"{index:02d} - {base}"
    safe = sanitize_filename(base, max_length=140, fallback="track")
    safe_ext = ext.lower().lstrip(".")
    return f"{safe}.{safe_ext}"


class RateLimiter:
    """Simple sliding-window in-memory rate limiter keyed by client IP with stale-key pruning."""

    _MAX_BUCKETS = 10_000

    def __init__(self, limit_per_minute: int, trust_proxy_headers: bool = False) -> None:
        self.limit = limit_per_minute
        self.trust_proxy_headers = trust_proxy_headers
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, window_start: float) -> None:
        stale = [k for k, dq in self._hits.items() if not dq or dq[-1] < window_start]
        for k in stale:
            del self._hits[k]
        # Hard cap against spoofed/distributed memory exhaustion.
        if len(self._hits) > self._MAX_BUCKETS:
            self._hits.clear()

    def check(self, request: Request) -> None:
        if self.limit <= 0:
            return
        forwarded = request.headers.get("x-forwarded-for", "") if self.trust_proxy_headers else ""
        key = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        now = time.monotonic()
        window_start = now - 60.0
        if len(self._hits) > 512:
            self._prune(window_start)
        bucket = self._hits[key]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= self.limit:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Wait a moment before fetching again.",
            )
        bucket.append(now)
