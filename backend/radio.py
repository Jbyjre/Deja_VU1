"""
Internet radio for the workshop: finding stations and keeping your own list.

The search asks Radio Browser, a public directory of stations run by volunteers (radio-browser.info), and only when you
press Search. The browser that plays a station connects to that station itself; Deja Vu1 passes no sound along. Your
list is kept on this computer, so every device that opens Deja Vu1 shows the same stations.
"""

import os
import re
import threading
from urllib.parse import quote, urlencode, urlsplit

import outbound
import storage

MODULE = "sounds"
_PATH = os.path.join(storage.DATA_DIR, "radio.json")
SERVERS = ("https://all.api.radio-browser.info", "https://de1.api.radio-browser.info",
           "https://fi1.api.radio-browser.info")
LIMIT = 40
MAX_KEPT = 60
_lock = threading.Lock()


def _text(value, limit=80):
    return re.sub(r"[\x00-\x1f\x7f\s]+", " ", str(value or "")).strip()[:limit]


def clean_url(url):
    url = str(url or "").strip()
    parts = urlsplit(url)
    if (parts.scheme not in ("http", "https") or not parts.hostname
            or re.search(r"[\s\x00-\x1f\"'<>\\]", url) or len(url) > 500):
        raise ValueError("A station address starts with http:// or https://")
    if parts.username or parts.password:
        raise ValueError("Leave the name and password out of a station address")
    return url


def _get(path):
    failed = None
    for server in SERVERS:
        got = outbound.send(
            server + path, "The radio directory", headers={"User-Agent": "DejaVu1"}, timeout=8
        )
        if got["ok"]:
            return got["body"]
        failed = got["error"]
    raise ValueError(failed)


def _row(raw):
    """One station of the directory, or None when a browser could not play it."""
    if not isinstance(raw, dict) or raw.get("hls") or raw.get("lastcheckok") == 0:
        return None
    try:
        url = clean_url(raw.get("url_resolved") or raw.get("url"))
    except ValueError:
        return None
    name = _text(raw.get("name"))
    if not name:
        return None
    tags = [t for t in (_text(t, 24) for t in str(raw.get("tags") or "").split(",")) if t][:3]
    rate = (raw.get("bitrate")
            if isinstance(raw.get("bitrate"), int) and 0 < raw["bitrate"] < 2000 else None)
    return {
        "name": name, "url": url, "country": _text(raw.get("country"), 40),
        "codec": _text(raw.get("codec"), 12), "kbps": rate, "tags": tags
    }


def search(words, country=""):
    """Stations by name or kind of music, the most listened to first."""
    words, country = _text(words, 60), _text(country, 40)
    if not words and not country:
        raise ValueError("Type a station's name, a kind of music or a country")
    common = {"limit": LIMIT, "hidebroken": "true", "order": "clickcount", "reverse": "true"}
    if country:
        common["country"] = country
    asks = [{"name": words}, {"tag": words.lower()}] if words else [{}]
    out, seen, reached, failed = [], set(), False, None
    for ask in asks:
        try:
            rows = _get("/json/stations/search?" + urlencode({**common, **ask}, quote_via=quote))
        except ValueError as exc:
            failed = exc
            continue
        reached = True
        for row in (_row(r) for r in rows if isinstance(rows, list)):
            key = row and (row["name"].lower(), row["url"])
            if row and key not in seen and row["url"] not in {o["url"] for o in out}:
                seen.add(key)
                out.append(row)
    if not reached:
        raise ValueError(str(failed))
    return {"stations": out[:LIMIT]}


def _load():
    data = storage.load_json(_PATH, {})
    rows = data.get("stations") if isinstance(data, dict) else None
    return ([r for r in rows if isinstance(r, dict) and r.get("url") and r.get("name")]
            if isinstance(rows, list) else [])


def kept():
    return {"stations": _load()}


def keep(name, url):
    """Add a station to the list (or give the one at that address a new name)."""
    url = clean_url(url)
    name = _text(name) or urlsplit(url).hostname
    with _lock:
        rows = _load()
        found = next((r for r in rows if r["url"] == url), None)
        if found:
            found["name"] = name
        elif len(rows) >= MAX_KEPT:
            raise ValueError(f"The list holds {MAX_KEPT} stations. Remove one first")
        else:
            rows.append({"name": name, "url": url})
        storage.save_json(_PATH, {"stations": rows})
    return kept()


def remove(url):
    with _lock:
        storage.save_json(_PATH, {"stations": [r for r in _load() if r["url"] != url]})
    return kept()
