from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

SourceType = Literal["spotify", "youtube_music", "youtube"]
CollectionType = Literal["track", "album", "playlist"]
AudioFormat = Literal["mp3", "m4a", "opus", "flac"]
BitrateOption = Literal["320", "192", "128"]
VideoQuality = Literal["1080", "720", "480", "360"]


class TrackMeta(BaseModel):
    id: str = Field(..., max_length=128)
    index: int = Field(..., ge=0, le=10000)
    title: str = Field(..., max_length=300)
    artist: str = Field(..., max_length=300)
    album: str | None = Field(default=None, max_length=300)
    duration_ms: int | None = Field(default=None, ge=0, le=86_400_000)
    cover_url: str | None = Field(default=None, max_length=2048)
    source: SourceType
    source_url: str | None = Field(default=None, max_length=2048)
    search_query: str | None = Field(default=None, max_length=400)
    needs_search_match: bool = False
    year: str | None = Field(default=None, max_length=16)


class CollectionMeta(BaseModel):
    id: str
    source: SourceType
    collection_type: CollectionType
    title: str
    creator: str | None = None
    cover_url: str | None = None
    source_url: str
    track_count: int
    total_duration_ms: int = 0
    truncated: bool = False
    tracks: list[TrackMeta] = Field(default_factory=list)


class InspectRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=200)


class StreamTrackRequest(BaseModel):
    track: TrackMeta
    format: AudioFormat = "mp3"
    bitrate: BitrateOption = "320"


class StreamVideoRequest(BaseModel):
    track: TrackMeta
    quality: VideoQuality = "1080"


class StreamZipRequest(BaseModel):
    title: str = Field(default="crate-playlist", max_length=200)
    tracks: list[TrackMeta] = Field(..., min_length=1, max_length=100)
    format: AudioFormat = "mp3"
    bitrate: BitrateOption = "320"


class HealthResponse(BaseModel):
    status: str = "ok"
    app: str = "Crate"
    zero_storage: bool = True
    ffmpeg: bool
    ytdlp: bool
    cookies_configured: bool
    spotify_server_keys: bool
    active_streams: int = 0
    max_concurrent_streams: int
    max_playlist_tracks: int
