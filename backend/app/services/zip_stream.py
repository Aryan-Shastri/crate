from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from stat import S_IFREG

from stream_zip import NO_COMPRESSION_64, async_stream_zip

from app.models import AudioFormat, BitrateOption, TrackMeta
from app.security import build_track_filename
from app.services.matcher import resolve_audio_url
from app.services.streamer import stream_track_bytes


async def _bytes_to_async_iter(content: bytes) -> AsyncIterator[bytes]:
    yield content


async def stream_playlist_zip(
    tracks: list[TrackMeta],
    audio_format: AudioFormat,
    bitrate: BitrateOption,
) -> AsyncIterator[bytes]:
    """Stream multiple tracks as an uncompressed ZIP64 archive with zero server disk writes.

    Pre-resolves track N+1 in the background while track N streams to cut wait times.
    """
    failures: list[str] = []

    async def _safe_resolve(track: TrackMeta) -> str | None:
        try:
            return await resolve_audio_url(track)
        except Exception:
            return None

    async def member_files() -> AsyncIterator[tuple[str, datetime, int, object, AsyncIterator[bytes]]]:
        now = datetime.now(tz=timezone.utc)
        mode = S_IFREG | 0o644
        used_names: set[str] = set()
        next_resolve_task: asyncio.Task[str | None] | None = None

        try:
            for idx, track in enumerate(tracks):
                pos = idx + 1
                filename = build_track_filename(track.artist, track.title, audio_format, index=pos)
                if filename in used_names:
                    stem, dot, ext = filename.rpartition(".")
                    filename = f"{stem} ({pos}){dot}{ext}"
                used_names.add(filename)

                # Consume pre-matched URL for current track (if started during previous track).
                pre_url: str | None = None
                if next_resolve_task is not None:
                    pre_url = await next_resolve_task
                    next_resolve_task = None

                # Kick off background match for track N+1 right away.
                if idx + 1 < len(tracks):
                    next_track = tracks[idx + 1]
                    if next_track.needs_search_match:
                        next_resolve_task = asyncio.create_task(_safe_resolve(next_track))

                stream = stream_track_bytes(track, audio_format, bitrate, pre_resolved_url=pre_url)
                try:
                    first_chunk = await anext(stream)
                except StopAsyncIteration:
                    failures.append(f"{pos:02d}. {track.artist} - {track.title}: empty stream")
                    continue
                except Exception as exc:
                    failures.append(f"{pos:02d}. {track.artist} - {track.title}: {exc}")
                    continue

                async def _combined(first: bytes, rest: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
                    yield first
                    async for part in rest:
                        yield part

                yield (filename, now, mode, NO_COMPRESSION_64, _combined(first_chunk, stream))
        finally:
            if next_resolve_task and not next_resolve_task.done():
                next_resolve_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await next_resolve_task

        if failures:
            report = (
                "Some tracks could not be streamed:\n\n"
                + "\n".join(failures)
                + "\n"
            ).encode("utf-8")
            yield ("_unavailable_tracks.txt", now, mode, NO_COMPRESSION_64, _bytes_to_async_iter(report))

    async for zip_chunk in async_stream_zip(member_files()):
        yield zip_chunk
