#!/usr/bin/env python3
"""Takes the small pictures beside the film on the product page: python3 tools/film_stills.py

Each button in frontend/welcome.html with data-film-at="65" data-film-still="74" jumps the film to 65 s and shows the picture at 74 s.
The pictures come out of the web film itself (frontend/media/film/), so they always show the cut that is on the page. Needs ffmpeg.
The film's own web.sh runs this; run it by hand after changing a button. tools/film_check.py says when they are from an older cut.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILM = ROOT / "frontend" / "media" / "film"
OUT = ROOT / "frontend" / "img" / "film"
BUTTON = re.compile(r'data-film-at="(\d+)" data-film-still="(\d+)"')


def wanted():
    """[(jump, still)] in seconds, as the product page lists them."""
    page = (ROOT / "frontend/welcome.html").read_text(encoding="utf-8")
    return [(int(a), int(b)) for a, b in BUTTON.findall(page)]


def main():
    info = json.loads((FILM / "film.json").read_text(encoding="utf-8"))
    pairs = wanted()
    if not pairs:
        sys.exit("frontend/welcome.html has no data-film-at button with a data-film-still")
    late = [b for _, b in pairs if b >= info["seconds"]]
    if late:
        sys.exit(f"The film is {info['seconds']} s long; no picture at {late}")
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.jpg"):
        old.unlink()
    with tempfile.TemporaryDirectory() as folder:
        for at, still in pairs:
            begins, piece = 0.0, 0                     # the piece that holds this second, and how far into it
            while begins + info["pieces"][piece] <= still:
                begins += info["pieces"][piece]
                piece += 1
            one = Path(folder) / f"{at}.mp4"
            one.write_bytes((FILM / "start.mp4").read_bytes() + (FILM / f"{piece:03d}.m4s").read_bytes())
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{still - begins:.2f}", "-i", str(one), "-frames:v", "1",
                            "-vf", "scale=960:-2", "-q:v", "4", str(OUT / f"{at}.jpg")], check=True)
            if not (OUT / f"{at}.jpg").exists():
                sys.exit(f"No picture came out at {still} s")
    (OUT / "from.json").write_text(json.dumps({"sha256": info["sha256"], "stills": pairs}) + "\n", encoding="utf-8")
    print(f"Took {len(pairs)} pictures")


if __name__ == "__main__":
    main()
