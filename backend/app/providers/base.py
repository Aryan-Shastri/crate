from __future__ import annotations

from abc import ABC, abstractmethod
from app.models import CollectionMeta


class MediaProvider(ABC):
    @abstractmethod
    def can_handle(self, url: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def inspect(
        self,
        url: str,
        *,
        max_tracks: int,
        spotify_client_id: str | None = None,
        spotify_client_secret: str | None = None,
    ) -> CollectionMeta:
        raise NotImplementedError
