from app.models import TrackMeta
from app.services.id3 import _is_safe_cover_url, build_id3v23_header


def _decode_synchsafe(raw: bytes) -> int:
    return ((raw[0] & 0x7F) << 21) | ((raw[1] & 0x7F) << 14) | ((raw[2] & 0x7F) << 7) | (raw[3] & 0x7F)


def test_build_id3v23_header_with_cover_art() -> None:
    track = TrackMeta(
        id="sp:1",
        index=3,
        title="Baarishein",
        artist="Anuv Jain",
        album="Baarishein",
        year="2016",
        source="spotify",
    )
    fake_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"
    header = build_id3v23_header(track, fake_jpeg, "image/jpeg")

    assert header[:6] == b"ID3\x03\x00\x00"
    declared_size = _decode_synchsafe(header[6:10])
    assert declared_size == len(header) - 10
    for frame in (b"TIT2", b"TPE1", b"TALB", b"TYER", b"TRCK", b"APIC"):
        assert frame in header
    assert fake_jpeg in header


def test_cover_url_allowlist() -> None:
    assert _is_safe_cover_url("https://image-cdn-ak.spotifycdn.com/image/abc")
    assert _is_safe_cover_url("https://i.ytimg.com/vi/abc/hqdefault.jpg")
    assert not _is_safe_cover_url("http://i.scdn.co/image/abc")
    assert not _is_safe_cover_url("https://127.0.0.1/secret.jpg")
    assert not _is_safe_cover_url("https://evil.example.com/pic.jpg")
