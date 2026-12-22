from __future__ import annotations

import shutil
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Crate"
    max_concurrent_streams: int = 2
    max_playlist_tracks: int = 100
    rate_limit_per_minute: int = 20
    trust_proxy_headers: bool = False
    in_memory_tag_max_mb: int = 25

    spotify_client_id: str | None = None
    spotify_client_secret: str | None = None
    ytdlp_cookies_file: str | None = None

    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    static_dir: str = str(Path(__file__).resolve().parent.parent.parent / "frontend" / "dist")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def cookies_path(self) -> Path | None:
        if not self.ytdlp_cookies_file:
            return None
        path = Path(self.ytdlp_cookies_file)
        return path if path.is_file() else None

    @property
    def ffmpeg_available(self) -> bool:
        return shutil.which("ffmpeg") is not None

    @property
    def ytdlp_available(self) -> bool:
        return shutil.which("yt-dlp") is not None or self._has_ytdlp_module()

    @staticmethod
    def _has_ytdlp_module() -> bool:
        try:
            import yt_dlp  # noqa: F401
            return True
        except ImportError:
            return False


settings = Settings()
