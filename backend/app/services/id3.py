from __future__ import annotations

import ipaddress
import struct
from urllib.parse import urlparse

import httpx

from app.models import TrackMeta

_MAX_COVER_BYTES = 2 * 1024 * 1024  # 2 MiB safety cap
_ALLOWED_COVER_HOSTS = {
    "i.scdn.co",
    "image-cdn-ak.spotifycdn.com",
    "image-cdn-fa.spotifycdn.com",
    "mosaic.scdn.co",
    "seed-mix-image.spotifycdn.com",
    "lh3.googleusercontent.com",
    "yt3.ggpht.com",
    "i.ytimg.com",
}


def _synchsafe(n: int) -> bytes:
    """Encode an integer as a 4-byte ID3v2 synchsafe integer."""
    return bytes([
        (n >> 21) & 0x7F,
        (n >> 14) & 0x7F,
        (n >> 7) & 0x7F,
        n & 0x7F,
    ])


def _text_frame(frame_id: str, value: str) -> bytes:
    # Encoding 0x01 = UTF-16 with BOM (best compatibility in ID3v2.3 incl. Windows Explorer).
    payload = b"\x01" + value.encode("utf-16")
    return frame_id.encode("ascii") + struct.pack(">I", len(payload)) + b"\x00\x00" + payload


def _apic_frame(image_bytes: bytes, mime_type: str = "image/jpeg") -> bytes:
    # ID3v2.3 APIC: encoding(0x00 latin-1) + mime + NUL + picture_type(0x03 front cover) + description(empty) + NUL + data
    mime = mime_type.encode("ascii", "ignore") or b"image/jpeg"
    payload = b"\x00" + mime + b"\x00\x03\x00" + image_bytes
    return b"APIC" + struct.pack(">I", len(payload)) + b"\x00\x00" + payload


def build_id3v23_header(
    track: TrackMeta,
    cover_bytes: bytes | None = None,
    cover_mime: str = "image/jpeg",
) -> bytes:
    """Build a single spec-compliant ID3v2.3 tag header in memory (zero disk writes)."""
    frames: list[bytes] = []
    if track.title:
        frames.append(_text_frame("TIT2", track.title))
    if track.artist:
        frames.append(_text_frame("TPE1", track.artist))
    if track.album:
        frames.append(_text_frame("TALB", track.album))
    if track.year and len(track.year) >= 4:
        frames.append(_text_frame("TYER", track.year[:4]))
    if track.index and track.index > 0:
        frames.append(_text_frame("TRCK", str(track.index)))
    if cover_bytes:
        frames.append(_apic_frame(cover_bytes, cover_mime))

    body = b"".join(frames)
    if not body:
        return b""
    return b"ID3\x03\x00\x00" + _synchsafe(len(body)) + body


def _is_safe_cover_url(url: str) -> bool:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    if host in _ALLOWED_COVER_HOSTS:
        return True
    return host.endswith((".scdn.co", ".spotifycdn.com", ".ytimg.com", ".ggpht.com", ".googleusercontent.com"))


async def fetch_cover_art(url: str | None) -> tuple[bytes | None, str]:
    """Fetch cover image bytes safely in memory with strict host & size limits."""
    if not url or not _is_safe_cover_url(url):
        return None, "image/jpeg"
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=False) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return None, "image/jpeg"
            content_type = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
            if content_type not in {"image/jpeg", "image/jpg", "image/png", "image/webp"}:
                return None, "image/jpeg"
            if len(resp.content) > _MAX_COVER_BYTES:
                return None, "image/jpeg"
            # ID3v2.3 players handle JPEG/PNG best; skip WebP silently if returned.
            if content_type == "image/webp":
                return None, "image/jpeg"
            mime = "image/png" if content_type == "image/png" else "image/jpeg"
            return resp.content, mime
    except Exception:
        return None, "image/jpeg"
