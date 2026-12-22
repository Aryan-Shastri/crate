import io
import zipfile
from collections.abc import AsyncIterator
from unittest.mock import patch

import pytest

from app.models import TrackMeta
from app.services.zip_stream import stream_playlist_zip


async def _fake_stream(
    track: TrackMeta,
    audio_format: str,
    bitrate: str,
    pre_resolved_url: str | None = None,
) -> AsyncIterator[bytes]:
    if track.id == "fail":
        raise RuntimeError("Unavailable")
    yield f"audio:{track.title}".encode("utf-8")


@pytest.mark.asyncio
async def test_stream_playlist_zip_builds_valid_archive_in_memory() -> None:
    tracks = [
        TrackMeta(id="1", index=1, title="First", artist="Artist A", source="spotify"),
        TrackMeta(id="fail", index=2, title="Broken", artist="Artist B", source="spotify"),
        TrackMeta(id="3", index=3, title="Third", artist="Artist C", source="spotify"),
    ]
    buf = io.BytesIO()
    with patch("app.services.zip_stream.stream_track_bytes", side_effect=_fake_stream):
        async for chunk in stream_playlist_zip(tracks, "mp3", "320"):
            buf.write(chunk)

    buf.seek(0)
    with zipfile.ZipFile(buf, "r") as zf:
        names = zf.namelist()
        assert "01 - Artist A - First.mp3" in names
        assert "03 - Artist C - Third.mp3" in names
        assert "_unavailable_tracks.txt" in names
        assert zf.read("01 - Artist A - First.mp3") == b"audio:First"
        assert b"Broken" in zf.read("_unavailable_tracks.txt")
