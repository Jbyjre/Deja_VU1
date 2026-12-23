#!/usr/bin/env python3
"""Checks that every place the film appears shows the same cut: python3 tools/film_check.py

The film is on the product page and the demo's first card, both from YouTube, and in the README. GitHub allows no YouTube player in a
README, so there it plays as a moving picture (docs/img/film.avif) with the YouTube link below. The film's own tool writes media/film/, the
poster and the README pictures; this finds what a session forgot: a README that links another video, a piece from an older cut, a length that
no longer fits, a jump button past the end.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIECES = ROOT / "frontend" / "media" / "film"
LIMIT = 25 * 1024 * 1024    # Cloudflare refuses a bigger file


def moving_picture_seconds(path):
    """How long a moving AVIF picture runs, from its movie header (version 0: a time scale, then a length in it)."""
    data = path.read_bytes()[:65536]
    at = data.find(b"mvhd")
    if at < 0:
        return 0
    long = data[at + 4] == 1
    where = at + (24 if long else 16)
    scale = int.from_bytes(data[where:where + 4], "big")
    length = int.from_bytes(data[where + 4:where + (12 if long else 8)], "big")
    return length / scale if scale else 0


def problems():
    found = []
    needed = [PIECES / n for n in ("film.json", "film.m3u8", "start.mp4", "captions.vtt")]
    needed += [ROOT / "frontend/img/film-poster.jpg", ROOT / "docs/img/film.jpg", ROOT / "docs/img/film.avif",
               ROOT / "frontend/film.js"]
    missing = [str(p.relative_to(ROOT)) for p in needed if not p.exists()]
    if missing:
        return ["missing " + ", ".join(missing)]
    info = json.loads((PIECES / "film.json").read_text(encoding="utf-8"))
    names = sorted(p.name for p in PIECES.glob("*.m4s"))
    if len(names) != len(info["pieces"]):
        found.append(f"film.json counts {len(info['pieces'])} pieces, the folder holds {len(names)}")
    mark = hashlib.sha256()
    for name in ["start.mp4"] + names:
        data = (PIECES / name).read_bytes()
        mark.update(data)
        if len(data) > LIMIT:
            found.append(f"{name} is over 25 MiB")
    if mark.hexdigest() != info["sha256"]:
        found.append("the pieces are not the ones film.json was made from: run the film's web.sh again")
    if abs(sum(info["pieces"]) - info["seconds"]) > 1:
        found.append("the pieces do not add up to the film's length")
    minutes = f"{round(info['seconds'] / 60)} minutes"
    page = (ROOT / "frontend/welcome.html").read_text(encoding="utf-8")
    demo = (ROOT / "frontend/app-demo.js").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name, text in (("welcome.html", page), ("app-demo.js", demo), ("README.md", readme)):
        if f"film, {minutes}" not in text:
            found.append(f"{name} does not say the film is {minutes} long")
    if f"data-film-clock>{info['clock']}</i>" not in page:
        found.append(f"welcome.html's play button does not say {info['clock']}")
    for at in re.findall(r'data-film-at="(\d+)"', page):
        if int(at) >= info["seconds"]:
            found.append(f"welcome.html jumps to {at} s, past the end")
    stills = ROOT / "frontend/img/film"
    pairs = [[int(a), int(b)] for a, b in re.findall(r'data-film-at="(\d+)" data-film-still="(\d+)"', page)]
    taken = json.loads((stills / "from.json").read_text(encoding="utf-8")) if (stills / "from.json").exists() else {}
    if taken.get("sha256") != info["sha256"] or taken.get("stills") != pairs:
        found.append("the small pictures beside the film are from an older cut: python3 tools/film_stills.py")
    elif [p for p in pairs if not (stills / f"{p[0]}.jpg").exists()]:
        found.append("a small picture beside the film is missing: python3 tools/film_stills.py")
    player = (ROOT / "frontend/film.js").read_text(encoding="utf-8")
    video = re.search(r"const FILM = '([\w-]{11})';", player)
    if not video:
        found.append("frontend/film.js does not name the film's YouTube video")
    elif f"https://youtu.be/{video[1]}" not in readme:
        found.append("README.md does not link the video film.js plays")
    if 'srcset="docs/img/film.avif"' not in readme:
        found.append("README.md does not play the film (docs/img/film.avif)")
    if abs(moving_picture_seconds(ROOT / "docs/img/film.avif") - info["seconds"]) > 1:
        found.append("docs/img/film.avif, the film in the README, is not as long as the film")
    if 'id="film"' not in page or "data-film-play" not in demo:
        found.append("the product page or the demo's first card lost the film")
    return found


if __name__ == "__main__":
    bad = problems()
    print("\n".join(bad) if bad else "The film is the same cut in every place.")
    sys.exit(1 if bad else 0)
