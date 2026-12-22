from __future__ import annotations

import asyncio
from typing import Any

import yt_dlp

from app.config import settings
from app.models import TrackMeta
from app.security import validate_media_url

_PENALTY_TERMS = ("1 hour", "10 hour", "loop", "slowed", "reverb", "nightcore", "8d audio", "karaoke", "reaction")


def _search_sync(query: str, target_duration_s: float | None) -> str:
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "socket_timeout": 15,
    }
    if settings.cookies_path:
        opts["cookiefile"] = str(settings.cookies_path)

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch3:{query}", download=False)
        entries = [e for e in (info.get("entries") or []) if isinstance(e, dict) and e.get("id")]
        if not entries:
            raise ValueError(f"No audio match found for '{query}'.")

    def score(entry: dict[str, Any]) -> float:
        title = str(entry.get("title") or "").lower()
        penalty = 0.0
        for term in _PENALTY_TERMS:
            if term in title and term not in query.lower():
                penalty += 120.0
        dur = entry.get("duration")
        if target_duration_s and dur:
            return abs(float(dur) - target_duration_s) + penalty
        return penalty

    best = min(entries, key=score)
    return f"https://www.youtube.com/watch?v={best['id']}"


async def resolve_audio_url(track: TrackMeta) -> str:
    """Return a validated YouTube/YouTube Music URL for streaming."""
    if not track.needs_search_match and track.source_url:
        safe_url, source = validate_media_url(track.source_url)
        if source not in {"youtube", "youtube_music"}:
            raise ValueError("Direct audio stream URL must be a YouTube or YouTube Music link.")
        return safe_url
    query = track.search_query or f"{track.artist} - {track.title}"
    target_s = (track.duration_ms / 1000.0) if track.duration_ms else None
    return await asyncio.to_thread(_search_sync, f"{query} audio", target_s)
