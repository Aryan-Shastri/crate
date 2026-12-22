from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import urlparse

import yt_dlp
from fastapi import HTTPException

from app.config import settings
from app.models import CollectionMeta, SourceType, TrackMeta
from app.providers.base import MediaProvider


def _detect_yt_source(url: str) -> SourceType:
    host = (urlparse(url).hostname or "").lower()
    return "youtube_music" if host == "music.youtube.com" else "youtube"


def _best_thumbnail(entry: dict[str, Any]) -> str | None:
    if entry.get("thumbnail"):
        return str(entry["thumbnail"])
    thumbs = entry.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        best = sorted(thumbs, key=lambda t: int(t.get("width") or 0), reverse=True)[0]
        if isinstance(best, dict) and best.get("url"):
            return str(best["url"])
    return None


def _extract_sync(url: str, max_tracks: int) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "playlistend": max_tracks + 1,
        "socket_timeout": 15,
    }
    if settings.cookies_path:
        opts["cookiefile"] = str(settings.cookies_path)

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        if not info:
            raise ValueError("No metadata returned by yt-dlp.")
        return info


def _normalize_yt_entry(entry: dict[str, Any], index: int, source: SourceType, album_title: str | None) -> TrackMeta:
    video_id = str(entry.get("id") or f"yt-{index}")
    raw_url = entry.get("url") or entry.get("webpage_url")
    if raw_url and str(raw_url).startswith("http"):
        source_url = str(raw_url)
    else:
        base = "https://music.youtube.com/watch?v=" if source == "youtube_music" else "https://www.youtube.com/watch?v="
        source_url = f"{base}{video_id}"

    artist = (
        entry.get("artist")
        or entry.get("uploader")
        or entry.get("channel")
        or "Unknown Artist"
    )
    duration = entry.get("duration")
    duration_ms = int(float(duration) * 1000) if duration else None

    return TrackMeta(
        id=f"yt:{video_id}",
        index=index,
        title=str(entry.get("track") or entry.get("title") or "Untitled Track").strip(),
        artist=str(artist).strip(),
        album=str(entry.get("album")) if entry.get("album") else album_title,
        duration_ms=duration_ms,
        cover_url=_best_thumbnail(entry),
        source=source,
        source_url=source_url,
        needs_search_match=False,
        year=str(entry.get("release_year") or "")[:4] or None,
    )


async def search_youtube_tracks(query: str, limit: int = 8) -> CollectionMeta:
    """Search YouTube via yt-dlp flat extraction and return selectable TrackMeta results."""
    def _run() -> dict[str, Any]:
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
            info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
            if not info:
                raise ValueError("No search results returned.")
            return info

    try:
        info = await asyncio.to_thread(_run)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Search failed. Try again in a moment.") from exc

    entries = [e for e in (info.get("entries") or []) if isinstance(e, dict) and e.get("id")]
    if not entries:
        raise HTTPException(status_code=404, detail="No matching tracks found.")

    tracks = [_normalize_yt_entry(e, idx, "youtube", None) for idx, e in enumerate(entries, start=1)]
    return CollectionMeta(
        id=f"yt:search:{query[:32]}",
        source="youtube",
        collection_type="playlist",
        title=f"Search: {query}",
        creator=f"{len(tracks)} matches",
        cover_url=tracks[0].cover_url if tracks else None,
        source_url="https://music.youtube.com/",
        track_count=len(tracks),
        total_duration_ms=sum(t.duration_ms or 0 for t in tracks),
        truncated=False,
        tracks=tracks,
    )


class YouTubeMusicProvider(MediaProvider):
    def can_handle(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return host in {"music.youtube.com", "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}

    async def inspect(
        self,
        url: str,
        *,
        max_tracks: int,
        spotify_client_id: str | None = None,
        spotify_client_secret: str | None = None,
    ) -> CollectionMeta:
        source = _detect_yt_source(url)
        try:
            info = await asyncio.to_thread(_extract_sync, url, max_tracks)
        except Exception as exc:
            msg = str(exc)
            if "Sign in to confirm" in msg or "bot" in msg.lower():
                raise HTTPException(
                    status_code=502,
                    detail="YouTube requested bot verification. On a VPS, configure YTDLP_COOKIES_FILE in .env.",
                ) from exc
            raise HTTPException(
                status_code=502,
                detail="Could not fetch metadata from YouTube Music. Verify the link is public.",
            ) from exc

        if info.get("_type") == "playlist" or "entries" in info:
            entries = [e for e in (info.get("entries") or []) if isinstance(e, dict)]
            truncated = len(entries) > max_tracks
            if truncated:
                entries = entries[:max_tracks]
            title = str(info.get("title") or "YouTube Playlist").strip()
            creator = info.get("uploader") or info.get("channel")
            tracks = [
                _normalize_yt_entry(e, idx, source, title)
                for idx, e in enumerate(entries, start=1)
            ]
            if not tracks:
                raise HTTPException(status_code=404, detail="Playlist appears empty or private.")
            cover = _best_thumbnail(info) or (tracks[0].cover_url if tracks else None)
            return CollectionMeta(
                id=f"yt:playlist:{info.get('id') or 'list'}",
                source=source,
                collection_type="playlist",
                title=title,
                creator=str(creator) if creator else None,
                cover_url=cover,
                source_url=url,
                track_count=len(tracks),
                total_duration_ms=sum(t.duration_ms or 0 for t in tracks),
                truncated=truncated,
                tracks=tracks,
            )

        track = _normalize_yt_entry(info, 1, source, None)
        return CollectionMeta(
            id=f"yt:track:{info.get('id') or 'video'}",
            source=source,
            collection_type="track",
            title=track.title,
            creator=track.artist,
            cover_url=track.cover_url,
            source_url=url,
            track_count=1,
            total_duration_ms=track.duration_ms or 0,
            truncated=False,
            tracks=[track],
        )
