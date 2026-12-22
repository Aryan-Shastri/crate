from __future__ import annotations

import asyncio
import json
import re
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException

from app.models import CollectionMeta, CollectionType, TrackMeta
from app.providers.base import MediaProvider
from app.security import parse_spotify_url

_NEXT_DATA_RE = re.compile(
    r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def parse_embed_json(html: str, item_type: str, item_id: str, source_url: str, max_tracks: int) -> CollectionMeta | None:
    """Parse Spotify embed __NEXT_DATA__ HTML into a normalized CollectionMeta."""
    match = _NEXT_DATA_RE.search(html)
    if not match:
        return None
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None

    entity = (
        payload.get("props", {})
        .get("pageProps", {})
        .get("state", {})
        .get("data", {})
        .get("entity")
    )
    if not isinstance(entity, dict):
        return None

    title = entity.get("title") or entity.get("name") or "Spotify Release"
    cover_url = _extract_cover(entity)
    creator = _extract_creator(entity)
    year = _extract_year(entity.get("releaseDate"))

    tracks: list[TrackMeta] = []
    truncated = False

    if item_type == "track":
        duration_ms = entity.get("duration") or entity.get("duration_ms")
        artist = creator or "Unknown Artist"
        tracks.append(
            TrackMeta(
                id=f"sp:{item_id}",
                index=1,
                title=title,
                artist=artist,
                album=entity.get("album", {}).get("name") if isinstance(entity.get("album"), dict) else None,
                duration_ms=int(duration_ms) if duration_ms else None,
                cover_url=cover_url,
                source="spotify",
                source_url=source_url,
                search_query=f"{artist} - {title}",
                needs_search_match=True,
                year=year,
            )
        )
    else:
        raw_list = entity.get("trackList") or []
        if not isinstance(raw_list, list):
            raw_list = []
        if len(raw_list) > max_tracks:
            truncated = True
            raw_list = raw_list[:max_tracks]
        for idx, item in enumerate(raw_list, start=1):
            if not isinstance(item, dict):
                continue
            t_title = item.get("title") or item.get("name")
            if not t_title:
                continue
            t_artist = item.get("subtitle") or creator or "Unknown Artist"
            t_artist = t_artist.replace("\xa0", " ").strip()
            t_uri = str(item.get("uri") or f"{item_id}-{idx}")
            t_id = t_uri.split(":")[-1]
            t_dur = item.get("duration") or item.get("duration_ms")
            tracks.append(
                TrackMeta(
                    id=f"sp:{t_id}",
                    index=idx,
                    title=str(t_title).strip(),
                    artist=t_artist,
                    album=title if item_type == "album" else None,
                    duration_ms=int(t_dur) if t_dur else None,
                    cover_url=cover_url,
                    source="spotify",
                    source_url=f"https://open.spotify.com/track/{t_id}" if ":" in t_uri else source_url,
                    search_query=f"{t_artist} - {t_title}",
                    needs_search_match=True,
                    year=year,
                )
            )

    if not tracks:
        return None

    total_ms = sum(t.duration_ms or 0 for t in tracks)
    col_type: CollectionType = item_type if item_type in {"track", "album", "playlist"} else "playlist"
    return CollectionMeta(
        id=f"sp:{item_type}:{item_id}",
        source="spotify",
        collection_type=col_type,
        title=str(title),
        creator=creator,
        cover_url=cover_url,
        source_url=source_url,
        track_count=len(tracks),
        total_duration_ms=total_ms,
        truncated=truncated,
        tracks=tracks,
    )


def _extract_cover(entity: dict[str, Any]) -> str | None:
    visual = entity.get("visualIdentity", {})
    if isinstance(visual, dict):
        images = visual.get("image")
        if isinstance(images, list) and images:
            best = sorted(images, key=lambda i: int(i.get("maxWidth") or 0), reverse=True)[0]
            if isinstance(best, dict) and best.get("url"):
                return str(best["url"])
    cover_art = entity.get("coverArt", {})
    if isinstance(cover_art, dict):
        sources = cover_art.get("sources")
        if isinstance(sources, list) and sources:
            best = sorted(sources, key=lambda i: int(i.get("width") or 0), reverse=True)[0]
            if isinstance(best, dict) and best.get("url"):
                return str(best["url"])
    return None


def _extract_creator(entity: dict[str, Any]) -> str | None:
    artists = entity.get("artists")
    if isinstance(artists, list) and artists:
        names = [str(a.get("name")).strip() for a in artists if isinstance(a, dict) and a.get("name")]
        if names:
            return ", ".join(names)
    subtitle = entity.get("subtitle")
    if isinstance(subtitle, str) and subtitle.strip():
        return subtitle.replace("\xa0", " ").strip()
    return None


def _extract_year(release_date: Any) -> str | None:
    if isinstance(release_date, dict):
        iso = str(release_date.get("isoString") or "")
        return iso[:4] if len(iso) >= 4 else None
    if isinstance(release_date, str) and len(release_date) >= 4:
        return release_date[:4]
    return None


class SpotifyProvider(MediaProvider):
    def can_handle(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        return host in {"open.spotify.com", "spotify.link"}

    async def inspect(
        self,
        url: str,
        *,
        max_tracks: int,
        spotify_client_id: str | None = None,
        spotify_client_secret: str | None = None,
    ) -> CollectionMeta:
        resolved_url = await self._expand_short_link(url)
        parsed = parse_spotify_url(resolved_url)
        if not parsed:
            raise HTTPException(
                status_code=400,
                detail="Could not parse Spotify track, album, or playlist ID from URL.",
            )
        item_type, item_id = parsed

        # Tier 1: Official Spotify Web API when credentials are supplied.
        if spotify_client_id and spotify_client_secret:
            try:
                api_result = await self._inspect_via_api(
                    item_type,
                    item_id,
                    resolved_url,
                    spotify_client_id,
                    spotify_client_secret,
                    max_tracks,
                )
                if api_result:
                    return api_result
            except HTTPException:
                raise
            except Exception:
                # Fall through gracefully to zero-config embed resolver.
                pass

        # Tier 2: Zero-config embed HTML JSON (+ oEmbed fallback for single tracks).
        return await self._inspect_via_embed(item_type, item_id, resolved_url, max_tracks)

    async def _expand_short_link(self, url: str) -> str:
        if (urlparse(url).hostname or "").lower() != "spotify.link":
            return url
        async with httpx.AsyncClient(follow_redirects=True, timeout=10.0, headers={"User-Agent": _USER_AGENT}) as client:
            resp = await client.get(url)
            final_url = str(resp.url)
            if (urlparse(final_url).hostname or "").lower() != "open.spotify.com":
                raise HTTPException(status_code=400, detail="Short link did not resolve to open.spotify.com.")
            return final_url

    async def _inspect_via_embed(
        self,
        item_type: str,
        item_id: str,
        source_url: str,
        max_tracks: int,
    ) -> CollectionMeta:
        embed_url = f"https://open.spotify.com/embed/{item_type}/{item_id}"
        headers = {"User-Agent": _USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0, headers=headers) as client:
            resp = await client.get(embed_url)
            if resp.status_code == 404:
                raise HTTPException(status_code=404, detail="Spotify item not found or is private.")
            if resp.status_code == 200:
                meta = parse_embed_json(resp.text, item_type, item_id, source_url, max_tracks)
                if meta:
                    return meta

            # Fallback: oEmbed for single-track/cover info if embed markup changes.
            oembed_resp = await client.get(
                "https://open.spotify.com/oembed",
                params={"url": source_url},
            )
            if oembed_resp.status_code == 200:
                data = oembed_resp.json()
                title = str(data.get("title") or "Spotify Track")
                cover = data.get("thumbnail_url")
                return CollectionMeta(
                    id=f"sp:{item_type}:{item_id}",
                    source="spotify",
                    collection_type=item_type if item_type in {"track", "album", "playlist"} else "track",
                    title=title,
                    creator=None,
                    cover_url=cover,
                    source_url=source_url,
                    track_count=1,
                    total_duration_ms=0,
                    tracks=[
                        TrackMeta(
                            id=f"sp:{item_id}",
                            index=1,
                            title=title,
                            artist="Unknown Artist",
                            cover_url=cover,
                            source="spotify",
                            source_url=source_url,
                            search_query=title,
                            needs_search_match=True,
                        )
                    ],
                )

        raise HTTPException(
            status_code=502,
            detail="Could not read metadata from Spotify. Ensure the link is public or add Spotify API keys in Settings.",
        )

    async def _inspect_via_api(
        self,
        item_type: str,
        item_id: str,
        source_url: str,
        client_id: str,
        client_secret: str,
        max_tracks: int,
    ) -> CollectionMeta | None:
        async with httpx.AsyncClient(timeout=15.0) as client:
            token_resp = await client.post(
                "https://accounts.spotify.com/api/token",
                data={"grant_type": "client_credentials"},
                auth=(client_id, client_secret),
            )
            if token_resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Spotify API credentials were rejected.")
            token = token_resp.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            if item_type == "track":
                r = await client.get(f"https://api.spotify.com/v1/tracks/{item_id}", headers=headers)
                if r.status_code != 200:
                    raise HTTPException(status_code=r.status_code, detail="Could not fetch Spotify track.")
                data = r.json()
                artist = ", ".join(a["name"] for a in data.get("artists", [])) or "Unknown Artist"
                images = data.get("album", {}).get("images", [])
                cover = images[0]["url"] if images else None
                year = _extract_year(data.get("album", {}).get("release_date"))
                track = TrackMeta(
                    id=f"sp:{data['id']}",
                    index=1,
                    title=data["name"],
                    artist=artist,
                    album=data.get("album", {}).get("name"),
                    duration_ms=data.get("duration_ms"),
                    cover_url=cover,
                    source="spotify",
                    source_url=source_url,
                    search_query=f"{artist} - {data['name']}",
                    needs_search_match=True,
                    year=year,
                )
                return CollectionMeta(
                    id=f"sp:track:{item_id}",
                    source="spotify",
                    collection_type="track",
                    title=track.title,
                    creator=artist,
                    cover_url=cover,
                    source_url=source_url,
                    track_count=1,
                    total_duration_ms=track.duration_ms or 0,
                    tracks=[track],
                )

            endpoint = f"https://api.spotify.com/v1/{item_type}s/{item_id}"
            r = await client.get(endpoint, headers=headers)
            if r.status_code != 200:
                raise HTTPException(status_code=r.status_code, detail=f"Could not fetch Spotify {item_type}.")
            data = r.json()
            title = data.get("name") or f"Spotify {item_type.title()}"
            images = data.get("images") or []
            cover = images[0]["url"] if images else None
            creator = (
                data.get("owner", {}).get("display_name")
                if item_type == "playlist"
                else ", ".join(a["name"] for a in data.get("artists", []))
            )
            year = _extract_year(data.get("release_date")) if item_type == "album" else None

            raw_items: list[dict[str, Any]] = []
            tracks_obj = data.get("tracks") or {}
            raw_items.extend(tracks_obj.get("items") or [])
            next_url = tracks_obj.get("next")
            truncated = False

            while next_url and len(raw_items) < max_tracks:
                await asyncio.sleep(0.05)
                nr = await client.get(next_url, headers=headers)
                if nr.status_code != 200:
                    break
                page = nr.json()
                raw_items.extend(page.get("items") or [])
                next_url = page.get("next")

            if len(raw_items) > max_tracks or next_url:
                truncated = True
                raw_items = raw_items[:max_tracks]

            tracks: list[TrackMeta] = []
            for idx, entry in enumerate(raw_items, start=1):
                t = entry.get("track") if item_type == "playlist" else entry
                if not isinstance(t, dict) or not t.get("name"):
                    continue
                t_artist = ", ".join(a["name"] for a in t.get("artists", [])) or creator or "Unknown Artist"
                t_album = t.get("album", {}).get("name") if item_type == "playlist" else title
                t_images = (t.get("album") or {}).get("images") or []
                t_cover = t_images[0]["url"] if t_images else cover
                t_id = str(t.get("id") or f"{item_id}-{idx}")
                tracks.append(
                    TrackMeta(
                        id=f"sp:{t_id}",
                        index=idx,
                        title=t["name"],
                        artist=t_artist,
                        album=t_album,
                        duration_ms=t.get("duration_ms"),
                        cover_url=t_cover,
                        source="spotify",
                        source_url=f"https://open.spotify.com/track/{t_id}",
                        search_query=f"{t_artist} - {t['name']}",
                        needs_search_match=True,
                        year=year or _extract_year((t.get("album") or {}).get("release_date")),
                    )
                )

            return CollectionMeta(
                id=f"sp:{item_type}:{item_id}",
                source="spotify",
                collection_type=item_type,  # type: ignore[arg-type]
                title=title,
                creator=creator,
                cover_url=cover,
                source_url=source_url,
                track_count=len(tracks),
                total_duration_ms=sum(t.duration_ms or 0 for t in tracks),
                truncated=truncated,
                tracks=tracks,
            )
