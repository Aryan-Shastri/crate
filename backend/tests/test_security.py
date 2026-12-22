import pytest
from fastapi import HTTPException

from app.security import build_track_filename, parse_spotify_url, sanitize_filename, validate_media_url


@pytest.mark.parametrize(
    "url,expected_source",
    [
        ("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT", "spotify"),
        ("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M?si=abc", "spotify"),
        ("https://open.spotify.com/intl-de/album/1ATL5GLyefJaxhQzSPVrLX", "spotify"),
        ("https://spotify.link/abc123", "spotify"),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ", "youtube_music"),
        ("https://music.youtube.com/playlist?list=PL123456", "youtube_music"),
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "youtube"),
        ("https://youtu.be/dQw4w9WgXcQ", "youtube"),
    ],
)
def test_validate_media_url_accepts_allowed_urls(url: str, expected_source: str) -> None:
    cleaned, source = validate_media_url(url)
    assert cleaned == url
    assert source == expected_source


@pytest.mark.parametrize(
    "url",
    [
        "",
        "http://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT",
        "https://127.0.0.1/track/123",
        "https://localhost:8000/api/health",
        "https://evil.example.com/playlist/123",
        "https://open.spotify.com/user/someone",
        "https://music.youtube.com/channel/UC123",
        "file:///etc/passwd",
    ],
)
def test_validate_media_url_rejects_disallowed_urls(url: str) -> None:
    with pytest.raises(HTTPException):
        validate_media_url(url)


def test_parse_spotify_url() -> None:
    assert parse_spotify_url("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M") == (
        "playlist",
        "37i9dQZF1DXcBWIGoYBM5M",
    )
    assert parse_spotify_url("https://open.spotify.com/intl-fr/track/abc123XYZ") == (
        "track",
        "abc123XYZ",
    )


def test_sanitize_filename_removes_illegal_chars() -> None:
    assert sanitize_filename('Artist: "Song"/Part*1?') == "Artist Song Part 1"
    assert sanitize_filename("   ...  ") == "track"
    assert build_track_filename("Daft Punk", "One More Time", "mp3", index=1) == "01 - Daft Punk - One More Time.mp3"
