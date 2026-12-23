from __future__ import annotations

import asyncio
import contextlib
import logging
import shutil
import sys
from collections.abc import AsyncIterator

from fastapi import HTTPException

from app.config import settings
from app.models import AudioFormat, BitrateOption, TrackMeta
from app.services.id3 import build_id3v23_header, fetch_cover_art
from app.services.matcher import resolve_audio_url

logger = logging.getLogger(__name__)

FORMAT_MEDIA_TYPES: dict[AudioFormat, str] = {
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "opus": "audio/ogg",
    "flac": "audio/flac",
}


def format_stream_error(raw: str) -> str:
    """Translate verbose yt-dlp errors into short actionable messages."""
    text = (raw or "").strip()
    lower = text.lower()
    if "sign in to confirm" in lower or "not a bot" in lower:
        return "YouTube requested bot verification. Configure YTDLP_COOKIES_FILE in .env."
    if "age" in lower and ("restrict" in lower or "confirm your age" in lower):
        return "This track is age-restricted on YouTube and cannot be streamed without cookies."
    if "not available in your country" in lower or "geo" in lower:
        return "This track is region-blocked from the server location."
    if "video unavailable" in lower or "private video" in lower:
        return "The matched YouTube track is private or unavailable."
    if "http error 403" in lower:
        return "Source rejected the stream (HTTP 403). Ensure Node.js is installed and yt-dlp is up to date."
    return "Could not stream audio from source. Please try again."


def _ytdlp_cmd(url: str) -> list[str]:
    ytdlp_bin = shutil.which("yt-dlp")
    base = [ytdlp_bin] if ytdlp_bin else [sys.executable, "-m", "yt_dlp"]
    cmd = [
        *base,
        "--quiet",
        "--no-warnings",
        "--no-playlist",
        "-f",
        "bestaudio/best",
        "--remote-components",
        "ejs:github",
    ]
    if shutil.which("node"):
        cmd.extend(["--js-runtimes", "node"])
    if settings.cookies_path:
        cmd.extend(["--cookies", str(settings.cookies_path)])
    cmd.extend(["-o", "-", "--", url])
    return cmd


def _ffmpeg_cmd(track: TrackMeta, audio_format: AudioFormat, bitrate: BitrateOption) -> list[str]:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        "pipe:0",
        "-vn",
    ]

    # For MP3 we prepend a single spec-compliant ID3v2.3 header with cover art (APIC)
    # in memory, so tell FFmpeg to emit raw MP3 frames with zero duplicate ID3 headers.
    if audio_format == "mp3":
        cmd.extend([
            "-c:a", "libmp3lame",
            "-b:a", f"{bitrate}k",
            "-write_id3v1", "0",
            "-id3v2_version", "0",
            "-f", "mp3",
        ])
    else:
        cmd.extend(["-metadata", f"title={track.title}"])
        if track.artist:
            cmd.extend(["-metadata", f"artist={track.artist}"])
        if track.album:
            cmd.extend(["-metadata", f"album={track.album}"])
        if track.year:
            cmd.extend(["-metadata", f"date={track.year}"])
        if track.index:
            cmd.extend(["-metadata", f"track={track.index}"])

        if audio_format == "m4a":
            cmd.extend([
                "-c:a", "aac",
                "-b:a", f"{bitrate}k",
                "-movflags", "frag_keyframe+empty_moov",
                "-f", "ipod",
            ])
        elif audio_format == "opus":
            cmd.extend(["-c:a", "libopus", "-b:a", f"{min(int(bitrate), 192)}k", "-f", "ogg"])
        elif audio_format == "flac":
            cmd.extend(["-c:a", "flac", "-f", "flac"])

    cmd.append("pipe:1")
    return cmd


async def _terminate_proc(proc: asyncio.subprocess.Process | None) -> None:
    if proc is None or proc.returncode is not None:
        return
    with contextlib.suppress(ProcessLookupError):
        proc.terminate()
    try:
        await asyncio.wait_for(proc.wait(), timeout=2.0)
    except asyncio.TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        with contextlib.suppress(Exception):
            await proc.wait()


async def stream_track_bytes(
    track: TrackMeta,
    audio_format: AudioFormat,
    bitrate: BitrateOption,
    chunk_size: int = 64 * 1024,
    pre_resolved_url: str | None = None,
) -> AsyncIterator[bytes]:
    """Pipe yt-dlp stdout -> ffmpeg stdout with zero files written to disk."""
    if not settings.ffmpeg_available:
        raise HTTPException(status_code=500, detail="FFmpeg is not installed on this server.")

    # Resolve audio URL and (for MP3) fetch cover art concurrently in memory.
    cover_task: asyncio.Task[tuple[bytes | None, str]] | None = None
    if audio_format == "mp3" and track.cover_url:
        cover_task = asyncio.create_task(fetch_cover_art(track.cover_url))

    if pre_resolved_url:
        audio_url = pre_resolved_url
    else:
        try:
            audio_url = await resolve_audio_url(track)
        except Exception:
            if cover_task and not cover_task.done():
                cover_task.cancel()
            raise

    ytdlp_proc: asyncio.subprocess.Process | None = None
    ffmpeg_proc: asyncio.subprocess.Process | None = None
    pump_task: asyncio.Task[None] | None = None

    try:
        ytdlp_proc = await asyncio.create_subprocess_exec(
            *_ytdlp_cmd(audio_url),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        ffmpeg_proc = await asyncio.create_subprocess_exec(
            *_ffmpeg_cmd(track, audio_format, bitrate),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        async def _pump() -> None:
            assert ytdlp_proc is not None and ytdlp_proc.stdout is not None
            assert ffmpeg_proc is not None and ffmpeg_proc.stdin is not None
            try:
                while True:
                    data = await ytdlp_proc.stdout.read(chunk_size)
                    if not data:
                        break
                    ffmpeg_proc.stdin.write(data)
                    await ffmpeg_proc.stdin.drain()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with contextlib.suppress(Exception):
                    ffmpeg_proc.stdin.close()
                    await ffmpeg_proc.stdin.wait_closed()

        pump_task = asyncio.create_task(_pump())

        assert ffmpeg_proc.stdout is not None
        yielded_any = False
        while True:
            chunk = await ffmpeg_proc.stdout.read(chunk_size)
            if not chunk:
                break
            if not yielded_any and audio_format == "mp3":
                cover_bytes, cover_mime = (await cover_task) if cover_task else (None, "image/jpeg")
                id3_header = build_id3v23_header(track, cover_bytes, cover_mime)
                if id3_header:
                    yield id3_header
            yielded_any = True
            yield chunk

        await pump_task
        await ytdlp_proc.wait()
        await ffmpeg_proc.wait()

        if not yielded_any:
            err_yt = (await ytdlp_proc.stderr.read()).decode("utf-8", "ignore") if ytdlp_proc.stderr else ""
            err_ff = (await ffmpeg_proc.stderr.read()).decode("utf-8", "ignore") if ffmpeg_proc.stderr else ""
            raw_err = (err_yt or err_ff).strip()
            if raw_err:
                logger.warning("Stream failed for %s - %s: %s", track.artist, track.title, raw_err[:400])
            raise RuntimeError(format_stream_error(raw_err))
    finally:
        if cover_task and not cover_task.done():
            cover_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await cover_task
        if pump_task and not pump_task.done():
            pump_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await pump_task
        await _terminate_proc(ytdlp_proc)
        await _terminate_proc(ffmpeg_proc)
