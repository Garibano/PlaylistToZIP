"""Spotify linklerinden şarkı listesini (sanatçı - başlık) okur.

Spotify'ın kendisinden ses indirilmez (DRM korumalı). Bunun yerine herkese açık
"embed" sayfasından şarkı adları okunur, sonra her şarkı YouTube'da aranıp indirilir.
API anahtarı gerekmez.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import List, Optional, Tuple

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

_URL_RE = re.compile(
    r"open\.spotify\.com/(?:intl-[a-zA-Z-]+/)?(playlist|album|track)/([A-Za-z0-9]+)"
)
_URI_RE = re.compile(r"^spotify:(playlist|album|track):([A-Za-z0-9]+)$")

Track = Tuple[str, str]  # (sanatci, baslik)


def parse_spotify_url(url: str) -> Optional[Tuple[str, str]]:
    """('playlist' | 'album' | 'track', id) dondurur; Spotify linki degilse None."""
    url = url.strip()
    m = _URL_RE.search(url) or _URI_RE.match(url)
    return (m.group(1), m.group(2)) if m else None


def is_spotify_url(url: str) -> bool:
    return parse_spotify_url(url) is not None


def _clean(text: object) -> str:
    return re.sub(r"\s+", " ", str(text or "").replace("\u00a0", " ")).strip()


def _find_first(obj: object, key: str) -> object:
    """Ic ice JSON'da verilen anahtarin ilk dolu degerini bulur."""
    if isinstance(obj, dict):
        value = obj.get(key)
        if value not in (None, "", [], {}):
            return value
        for v in obj.values():
            found = _find_first(v, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find_first(v, key)
            if found is not None:
                return found
    return None


def parse_embed_html(html: str, kind: str) -> Tuple[str, List[Track]]:
    """Embed sayfasinin HTML'inden (liste_adi, [(sanatci, baslik), ...]) cikarir."""
    m = re.search(
        r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S
    )
    if not m:
        raise RuntimeError("Spotify sayfası beklenen biçimde değil.")

    data = json.loads(m.group(1))
    entity = _find_first(data, "entity")
    if not isinstance(entity, dict):
        raise RuntimeError("Spotify liste bilgisi bulunamadı.")

    name = _clean(entity.get("name") or entity.get("title")) or "Spotify"
    tracks: List[Track] = []

    track_list = entity.get("trackList")
    if isinstance(track_list, list):
        for item in track_list:
            if not isinstance(item, dict):
                continue
            title = _clean(item.get("title"))
            artist = _clean(item.get("subtitle"))
            if title:
                tracks.append((artist, title))

    if not tracks and kind == "track":
        title = _clean(entity.get("name") or entity.get("title"))
        artists = entity.get("artists")
        artist = ""
        if isinstance(artists, list):
            artist = ", ".join(
                _clean(a.get("name")) for a in artists if isinstance(a, dict) and a.get("name")
            )
        artist = artist or _clean(entity.get("subtitle"))
        if title:
            tracks.append((artist, title))

    return name, tracks


def fetch_tracks(url: str) -> Tuple[str, List[Track]]:
    """Spotify linkinden (liste_adi, sarkilar) dondurur."""
    parsed = parse_spotify_url(url)
    if not parsed:
        raise RuntimeError(
            "Spotify linki anlaşılamadı. open.spotify.com/playlist/… biçiminde bir link ver."
        )
    kind, sid = parsed
    embed_url = f"https://open.spotify.com/embed/{kind}/{sid}"
    req = urllib.request.Request(
        embed_url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            html = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"Spotify listesine ulaşılamadı (HTTP {exc.code}). Liste özel olabilir; "
            "herkese açık yapıp tekrar dene."
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Spotify'a bağlanılamadı: {exc.reason}") from exc

    name, tracks = parse_embed_html(html, kind)
    if not tracks:
        raise RuntimeError(
            "Spotify listesinden şarkı okunamadı. Liste özel olabilir ya da Spotify'ın "
            "kendi hazırladığı (Daylist, Discover Weekly vb.) bir liste olabilir. "
            "Kendi oluşturduğun, herkese açık bir liste dene."
        )
    return name, tracks
