import json

from app.providers.spotify import parse_embed_json


def test_parse_embed_playlist_json() -> None:
    payload = {
        "props": {
            "pageProps": {
                "state": {
                    "data": {
                        "entity": {
                            "title": "Late Night Tape",
                            "subtitle": "Crate Radio",
                            "visualIdentity": {
                                "image": [
                                    {"url": "https://i.scdn.co/image/small", "maxWidth": 300},
                                    {"url": "https://i.scdn.co/image/large", "maxWidth": 640},
                                ]
                            },
                            "trackList": [
                                {
                                    "uri": "spotify:track:aaa111",
                                    "title": "Midnight Drive",
                                    "subtitle": "Boards of Canada",
                                    "duration": 215000,
                                },
                                {
                                    "uri": "spotify:track:bbb222",
                                    "title": "Dawn Chorus",
                                    "subtitle": "Four Tet",
                                    "duration": 185000,
                                },
                            ],
                        }
                    }
                }
            }
        }
    }
    html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(payload)}</script></html>'

    meta = parse_embed_json(html, "playlist", "pl123", "https://open.spotify.com/playlist/pl123", max_tracks=10)
    assert meta is not None
    assert meta.title == "Late Night Tape"
    assert meta.creator == "Crate Radio"
    assert meta.cover_url == "https://i.scdn.co/image/large"
    assert meta.track_count == 2
    assert meta.total_duration_ms == 400000
    assert meta.truncated is False
    assert meta.tracks[0].needs_search_match is True
    assert meta.tracks[0].search_query == "Boards of Canada - Midnight Drive"


def test_parse_embed_truncates_over_max() -> None:
    payload = {
        "props": {
            "pageProps": {
                "state": {
                    "data": {
                        "entity": {
                            "title": "Big List",
                            "trackList": [
                                {"uri": f"spotify:track:t{i}", "title": f"Song {i}", "subtitle": "Art", "duration": 1000}
                                for i in range(5)
                            ],
                        }
                    }
                }
            }
        }
    }
    html = f'<script id="__NEXT_DATA__">{json.dumps(payload)}</script>'
    meta = parse_embed_json(html, "playlist", "big", "https://open.spotify.com/playlist/big", max_tracks=3)
    assert meta is not None
    assert meta.track_count == 3
    assert meta.truncated is True
