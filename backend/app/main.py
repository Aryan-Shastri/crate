from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.models import (
    CollectionMeta,
    HealthResponse,
    InspectRequest,
    SearchRequest,
    StreamTrackRequest,
    StreamVideoRequest,
    StreamZipRequest,
)
from app.providers.spotify import SpotifyProvider
from app.providers.youtube_music import YouTubeMusicProvider, search_youtube_tracks
from app.security import RateLimiter, build_track_filename, sanitize_filename, validate_media_url
from app.services.streamer import FORMAT_MEDIA_TYPES, stream_track_bytes
from app.services.video_streamer import stream_video_bytes
from app.services.zip_stream import stream_playlist_zip

app = FastAPI(title="Crate", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    expose_headers=["Content-Disposition", "X-Track-Filename"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if not request.url.path.startswith("/api/"):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data: https://i.scdn.co https://*.spotifycdn.com https://i.ytimg.com https://*.googleusercontent.com https://*.ggpht.com; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'",
        )
    return response

_rate_limiter = RateLimiter(
    settings.rate_limit_per_minute,
    trust_proxy_headers=settings.trust_proxy_headers,
)
_stream_semaphore = asyncio.Semaphore(settings.max_concurrent_streams)
_active_streams = 0
_STREAM_ACQUIRE_TIMEOUT_S = 8.0
_providers = [SpotifyProvider(), YouTubeMusicProvider()]


async def _acquire_stream_slot() -> None:
    """Acquire a bounded stream slot quickly; return HTTP 503 with Retry-After instead of hanging."""
    global _active_streams
    try:
        await asyncio.wait_for(_stream_semaphore.acquire(), timeout=_STREAM_ACQUIRE_TIMEOUT_S)
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            status_code=503,
            detail="Server is busy with other downloads. Please retry in a few seconds.",
            headers={"Retry-After": "5"},
        ) from exc
    _active_streams += 1


def _release_stream_slot() -> None:
    global _active_streams
    _active_streams = max(0, _active_streams - 1)
    _stream_semaphore.release()


def _content_disposition(filename: str) -> str:
    ascii_fallback = filename.encode("ascii", "ignore").decode("ascii").strip() or "download"
    return f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{quote(filename)}"


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        ffmpeg=settings.ffmpeg_available,
        ytdlp=settings.ytdlp_available,
        cookies_configured=settings.cookies_path is not None,
        spotify_server_keys=bool(settings.spotify_client_id and settings.spotify_client_secret),
        active_streams=_active_streams,
        max_concurrent_streams=settings.max_concurrent_streams,
        max_playlist_tracks=settings.max_playlist_tracks,
    )


@app.post("/api/inspect", response_model=CollectionMeta)
async def inspect_url(
    payload: InspectRequest,
    request: Request,
) -> CollectionMeta:
    _rate_limiter.check(request)
    url, _ = validate_media_url(payload.url)

    for provider in _providers:
        if provider.can_handle(url):
            return await provider.inspect(
                url,
                max_tracks=settings.max_playlist_tracks,
                spotify_client_id=(settings.spotify_client_id or "").strip() or None,
                spotify_client_secret=(settings.spotify_client_secret or "").strip() or None,
            )

    raise HTTPException(status_code=400, detail="Unsupported link.")


@app.post("/api/search", response_model=CollectionMeta)
async def search_tracks(payload: SearchRequest, request: Request) -> CollectionMeta:
    _rate_limiter.check(request)
    query = payload.query.strip()
    if len(query) < 2:
        raise HTTPException(status_code=400, detail="Enter at least 2 characters to search.")
    return await search_youtube_tracks(query, limit=8)


@app.post("/api/stream/track")
async def stream_track(payload: StreamTrackRequest, request: Request) -> StreamingResponse:
    _rate_limiter.check(request)
    filename = build_track_filename(payload.track.artist, payload.track.title, payload.format)
    media_type = FORMAT_MEDIA_TYPES[payload.format]

    # Acquire semaphore with bounded timeout and pull first chunk BEFORE returning 200 OK,
    # so busy/upstream errors return proper 503/502 JSON instead of a mid-stream abort.
    await _acquire_stream_slot()
    stream = stream_track_bytes(payload.track, payload.format, payload.bitrate)
    try:
        first_chunk = await anext(stream)
    except StopAsyncIteration:
        _release_stream_slot()
        raise HTTPException(status_code=502, detail="Audio stream returned empty data.")
    except HTTPException:
        _release_stream_slot()
        raise
    except Exception as exc:
        _release_stream_slot()
        detail = str(exc).strip() or "Failed to stream audio from source."
        raise HTTPException(status_code=502, detail=detail) from exc

    async def body() -> AsyncIterator[bytes]:
        try:
            yield first_chunk
            async for chunk in stream:
                if await request.is_disconnected():
                    break
                yield chunk
        finally:
            await stream.aclose()
            _release_stream_slot()

    return StreamingResponse(
        body(),
        media_type=media_type,
        headers={
            "Content-Disposition": _content_disposition(filename),
            "X-Track-Filename": quote(filename),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@app.post("/api/stream/video")
async def stream_video(payload: StreamVideoRequest, request: Request) -> StreamingResponse:
    _rate_limiter.check(request)
    if payload.track.source == "spotify" or not payload.track.source_url:
        raise HTTPException(
            status_code=400,
            detail="MP4 video download is supported for YouTube and YouTube Music links.",
        )

    validate_media_url(payload.track.source_url)
    filename = build_track_filename(payload.track.artist, payload.track.title, "mp4")

    await _acquire_stream_slot()
    stream = stream_video_bytes(payload.track, payload.quality)
    try:
        first_chunk = await anext(stream)
    except StopAsyncIteration:
        _release_stream_slot()
        raise HTTPException(status_code=502, detail="Video stream returned empty data.")
    except HTTPException:
        _release_stream_slot()
        raise
    except Exception as exc:
        _release_stream_slot()
        raise HTTPException(
            status_code=502,
            detail=str(exc).strip() or "Failed to stream video from YouTube.",
        ) from exc

    async def body() -> AsyncIterator[bytes]:
        try:
            yield first_chunk
            async for chunk in stream:
                if await request.is_disconnected():
                    break
                yield chunk
        finally:
            await stream.aclose()
            _release_stream_slot()

    return StreamingResponse(
        body(),
        media_type="video/mp4",
        headers={
            "Content-Disposition": _content_disposition(filename),
            "X-Track-Filename": quote(filename),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@app.post("/api/stream/zip")
async def stream_zip(payload: StreamZipRequest, request: Request) -> StreamingResponse:
    _rate_limiter.check(request)
    if len(payload.tracks) > settings.max_playlist_tracks:
        raise HTTPException(
            status_code=400,
            detail=f"Playlist exceeds the server cap of {settings.max_playlist_tracks} tracks.",
        )

    zip_name = f"{sanitize_filename(payload.title, max_length=100, fallback='crate-playlist')}.zip"

    await _acquire_stream_slot()
    stream = stream_playlist_zip(payload.tracks, payload.format, payload.bitrate)
    try:
        first_chunk = await anext(stream)
    except StopAsyncIteration:
        _release_stream_slot()
        raise HTTPException(status_code=502, detail="Playlist archive returned empty data.")
    except HTTPException:
        _release_stream_slot()
        raise
    except Exception as exc:
        _release_stream_slot()
        raise HTTPException(
            status_code=502,
            detail=str(exc).strip() or "Failed to stream playlist archive.",
        ) from exc

    async def body() -> AsyncIterator[bytes]:
        try:
            yield first_chunk
            async for chunk in stream:
                if await request.is_disconnected():
                    break
                yield chunk
        finally:
            await stream.aclose()
            _release_stream_slot()

    return StreamingResponse(
        body(),
        media_type="application/zip",
        headers={
            "Content-Disposition": _content_disposition(zip_name),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


# Serve built Vite SPA in production (single stateless container).
_static_root = Path(settings.static_dir).resolve()
if _static_root.is_dir():
    _assets = _static_root / "assets"
    if _assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (_static_root / full_path).resolve()
        if full_path and candidate.is_file() and _static_root in candidate.parents:
            return FileResponse(str(candidate))
        return FileResponse(str(_static_root / "index.html"))
