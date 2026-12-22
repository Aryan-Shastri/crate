from __future__ import annotations

import asyncio
import contextlib
import os
import shutil
import sys
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

from app.config import settings
from app.models import TrackMeta, VideoQuality
from app.services.streamer import _terminate_proc, format_stream_error


def _base_ytdlp_cmd() -> list[str]:
    ytdlp_bin = shutil.which("yt-dlp")
    cmd = [ytdlp_bin] if ytdlp_bin else [sys.executable, "-m", "yt_dlp"]
    cmd.extend([
        "--quiet",
        "--no-warnings",
        "--no-playlist",
        "--remote-components",
        "ejs:github",
    ])
    if shutil.which("node"):
        cmd.extend(["--js-runtimes", "node"])
    if settings.cookies_path:
        cmd.extend(["--cookies", str(settings.cookies_path)])
    return cmd


def _video_only_selector(quality: VideoQuality) -> str:
    return (
        f"bestvideo[ext=mp4][vcodec^=avc][height<={quality}]/"
        f"bestvideo[ext=mp4][height<={quality}]/"
        f"bestvideo[height<={quality}]"
    )


def _merged_selector(quality: VideoQuality) -> str:
    return (
        f"bestvideo[ext=mp4][vcodec^=avc][height<={quality}]+bestaudio[ext=m4a]/"
        f"bestvideo[ext=mp4][height<={quality}]+bestaudio[ext=m4a]/"
        f"bestvideo[height<={quality}]+bestaudio/"
        f"best[height<={quality}]"
    )


async def _stream_via_fifos(url: str, quality: VideoQuality, chunk_size: int) -> AsyncIterator[bytes]:
    """Zero-disk DASH muxing on Linux/Docker using two OS named pipes (FIFOs)."""
    tmp_dir = tempfile.mkdtemp(prefix="crate-fifo-")
    v_fifo = os.path.join(tmp_dir, "video.pipe")
    a_fifo = os.path.join(tmp_dir, "audio.pipe")
    os.mkfifo(v_fifo)
    os.mkfifo(a_fifo)

    v_proc: asyncio.subprocess.Process | None = None
    a_proc: asyncio.subprocess.Process | None = None
    ff_proc: asyncio.subprocess.Process | None = None

    try:
        v_cmd = [*_base_ytdlp_cmd(), "-f", _video_only_selector(quality), "-o", v_fifo, "--", url]
        a_cmd = [*_base_ytdlp_cmd(), "-f", "bestaudio[ext=m4a]/bestaudio", "-o", a_fifo, "--", url]
        ff_cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            v_fifo,
            "-i",
            a_fifo,
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-movflags",
            "frag_keyframe+empty_moov+default_base_moof",
            "-f",
            "mp4",
            "pipe:1",
        ]

        v_proc = await asyncio.create_subprocess_exec(*v_cmd, stderr=asyncio.subprocess.PIPE)
        a_proc = await asyncio.create_subprocess_exec(*a_cmd, stderr=asyncio.subprocess.PIPE)
        ff_proc = await asyncio.create_subprocess_exec(
            *ff_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        assert ff_proc.stdout is not None
        yielded_any = False
        while True:
            chunk = await ff_proc.stdout.read(chunk_size)
            if not chunk:
                break
            yielded_any = True
            yield chunk

        await asyncio.gather(v_proc.wait(), a_proc.wait(), ff_proc.wait())
        if not yielded_any:
            err_v = (await v_proc.stderr.read()).decode("utf-8", "ignore") if v_proc.stderr else ""
            err_ff = (await ff_proc.stderr.read()).decode("utf-8", "ignore") if ff_proc.stderr else ""
            raise RuntimeError(format_stream_error(err_v or err_ff))
    finally:
        await _terminate_proc(v_proc)
        await _terminate_proc(a_proc)
        await _terminate_proc(ff_proc)
        shutil.rmtree(tmp_dir, ignore_errors=True)


async def _stream_via_ephemeral_file(url: str, quality: VideoQuality, chunk_size: int) -> AsyncIterator[bytes]:
    """Windows fallback: mux selected resolution in a temporary folder deleted immediately in finally."""
    tmp_dir = tempfile.mkdtemp(prefix="crate-vid-")
    out_template = os.path.join(tmp_dir, "output.%(ext)s")
    proc: asyncio.subprocess.Process | None = None

    try:
        cmd = [
            *_base_ytdlp_cmd(),
            "-f",
            _merged_selector(quality),
            "--merge-output-format",
            "mp4",
            "-o",
            out_template,
            "--",
            url,
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(format_stream_error(stderr.decode("utf-8", "ignore")))

        candidates = list(Path(tmp_dir).glob("output.*"))
        if not candidates:
            raise RuntimeError("Video merge produced no output file.")
        out_file = candidates[0]

        with open(out_file, "rb") as f:
            while True:
                chunk = await asyncio.to_thread(f.read, chunk_size)
                if not chunk:
                    break
                yield chunk
    finally:
        await _terminate_proc(proc)
        with contextlib.suppress(Exception):
            shutil.rmtree(tmp_dir, ignore_errors=True)


async def stream_video_bytes(
    track: TrackMeta,
    quality: VideoQuality,
    chunk_size: int = 128 * 1024,
) -> AsyncIterator[bytes]:
    """Stream exact-resolution YouTube MP4 (1080p/720p/480p/360p)."""
    if not track.source_url:
        raise RuntimeError("Missing video URL.")

    if hasattr(os, "mkfifo"):
        async for chunk in _stream_via_fifos(track.source_url, quality, chunk_size):
            yield chunk
    else:
        async for chunk in _stream_via_ephemeral_file(track.source_url, quality, chunk_size):
            yield chunk
