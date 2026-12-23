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

_URL_LOOKAHEAD = 3
_PREFETCH_MAX_BYTES = 12 * 1024 * 1024  # 12 MiB cap per prefetched track in RAM


async def _bytes_to_async_iter(content: bytes) -> AsyncIterator[bytes]:
    yield content


class _PrefetchedTrack:
    """Starts streaming a track in memory while the previous track is being sent.

    If the track fits under _PREFETCH_MAX_BYTES, it finishes early in RAM; otherwise
    it pauses safely and hands the live async iterator directly to the ZIP writer.
    """

    def __init__(self, stream: AsyncIterator[bytes]) -> None:
        self.stream = stream
        self.chunks: list[bytes] = []
        self.buffered_bytes = 0
        self.eof = False
        self.error: Exception | None = None
        self._task = asyncio.create_task(self._fill())

    async def _fill(self) -> None:
        try:
            while self.buffered_bytes < _PREFETCH_MAX_BYTES:
                chunk = await anext(self.stream)
                self.chunks.append(chunk)
                self.buffered_bytes += len(chunk)
        except StopAsyncIteration:
            self.eof = True
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.error = exc

    async def consume_first(self) -> bytes | None:
        # Wait until at least one chunk is buffered, EOF, or error.
        while not self.chunks and not self.eof and self.error is None and not self._task.done():
            await asyncio.sleep(0.02)
        if self.chunks:
            return self.chunks.pop(0)
        if self.error is not None:
            raise self.error
        return None

    async def iter_rest(self) -> AsyncIterator[bytes]:
        try:
            while not self._task.done() or self.chunks:
                if self.chunks:
                    yield self.chunks.pop(0)
                else:
                    await asyncio.sleep(0.01)
            if self.error is not None and not self.eof:
                raise self.error
            if not self.eof:
                async for chunk in self.stream:
                    yield chunk
        finally:
            await self.close()

    async def close(self) -> None:
        if not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        with contextlib.suppress(Exception):
            await self.stream.aclose()


async def stream_playlist_zip(
    tracks: list[TrackMeta],
    audio_format: AudioFormat,
    bitrate: BitrateOption,
) -> AsyncIterator[bytes]:
    """Stream multiple tracks as an uncompressed ZIP64 archive with zero server disk writes.

    Uses a 3-track URL lookahead and 1-track bounded RAM audio prefetch so track N+1
    starts decoding while track N streams, eliminating cold-start pauses between songs.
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
        url_tasks: dict[int, asyncio.Task[str | None]] = {}
        prefetch_spawn_tasks: dict[int, asyncio.Task[None]] = {}
        prefetched: dict[int, _PrefetchedTrack] = {}

        def _schedule_url_lookahead(current_idx: int) -> None:
            end = min(len(tracks), current_idx + 1 + _URL_LOOKAHEAD)
            for j in range(current_idx + 1, end):
                if j not in url_tasks and tracks[j].needs_search_match:
                    url_tasks[j] = asyncio.create_task(_safe_resolve(tracks[j]))

        async def _take_pre_url(idx: int) -> str | None:
            task = url_tasks.pop(idx, None)
            if task is None:
                return None
            return await task

        async def _start_prefetch(idx: int) -> None:
            if idx >= len(tracks) or idx in prefetched:
                return
            pre_url = await _take_pre_url(idx)
            stream = stream_track_bytes(tracks[idx], audio_format, bitrate, pre_resolved_url=pre_url)
            prefetched[idx] = _PrefetchedTrack(stream)

        try:
            # Kick off lookahead for the first few tracks immediately.
            _schedule_url_lookahead(-1)

            for idx, track in enumerate(tracks):
                pos = idx + 1
                filename = build_track_filename(track.artist, track.title, audio_format, index=pos)
                if filename in used_names:
                    stem, dot, ext = filename.rpartition(".")
                    filename = f"{stem} ({pos}){dot}{ext}"
                used_names.add(filename)

                _schedule_url_lookahead(idx)

                current_pf = prefetched.pop(idx, None)
                if current_pf is None:
                    pre_url = await _take_pre_url(idx)
                    current_pf = _PrefetchedTrack(
                        stream_track_bytes(track, audio_format, bitrate, pre_resolved_url=pre_url)
                    )

                # Immediately start prefetching track N+1 in the background while track N streams.
                if idx + 1 < len(tracks) and (idx + 1) not in prefetch_spawn_tasks:
                    prefetch_spawn_tasks[idx + 1] = asyncio.create_task(_start_prefetch(idx + 1))

                try:
                    first_chunk = await current_pf.consume_first()
                except Exception as exc:
                    await current_pf.close()
                    failures.append(f"{pos:02d}. {track.artist} - {track.title}: {exc}")
                    continue

                if first_chunk is None:
                    await current_pf.close()
                    failures.append(f"{pos:02d}. {track.artist} - {track.title}: empty stream")
                    continue

                async def _combined(first: bytes, pf: _PrefetchedTrack) -> AsyncIterator[bytes]:
                    yield first
                    async for part in pf.iter_rest():
                        yield part

                yield (filename, now, mode, NO_COMPRESSION_64, _combined(first_chunk, current_pf))
        finally:
            for task in prefetch_spawn_tasks.values():
                if not task.done():
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task
            for task in url_tasks.values():
                if not task.done():
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task
            for pf in prefetched.values():
                await pf.close()

        if failures:
            report = (
                "Some tracks could not be streamed:\n\n"
                + "\n".join(failures)
                + "\n"
            ).encode("utf-8")
            yield ("_unavailable_tracks.txt", now, mode, NO_COMPRESSION_64, _bytes_to_async_iter(report))

    async for zip_chunk in async_stream_zip(member_files()):
        yield zip_chunk
