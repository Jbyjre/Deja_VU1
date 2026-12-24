"""
screen_video.py: play YouTube videos on the printer's own screen: Snapmaker's one for an error ("Play here"), or a link sent
from Deja Vu1 on the computer or phone.

The printer's screen has no browser and no video decoder, so this computer does the work and the screen only shows
pictures (onprinter/dvscreen/tube.py is the other end):

  1. While the extra is on, Deja Vu1 leaves an offer in each connected U1's Moonraker database (namespace "dejavu1", key
     "player"): this computer's home-network address, the stream route and a key made fresh at each start.
  2. A tap on Play here makes the screen ask that address for one video by its YouTube id. Only the videos Snapmaker's
     wiki links from the error table (`allowed_ids`) and the ones a person sent from Deja Vu1 since it started (`send_to`)
     can be asked for, so the printer's key fetches nothing else.
  3. yt-dlp (a separate program the owner installs) finds the video's picture stream; FFmpeg (also separate) turns it
     into small pictures the size of the screen's video area, a few a second; this file packs them and sends them over
     the open connection. The screen reads them as they come, so nothing is saved on either side.

The stream: b"DVS1", a u32 length and a JSON head (size, pictures a second, title, length, start, captions), then
records of one kind byte, a u32 length and the bytes. Kind 0 is a whole picture, kind 1 the change from the picture
before (a byte-wise XOR), both zlib of RGB bytes cut to what the screen shows (5, 6 and 5 bits). Kind 2 ends the stream
with a JSON note ({"done": true} or {"why": words}). A whole picture comes every KEY pictures.

There is no sound: the screen has no speaker of its own. Captions come with the video when YouTube has them.
YouTube's terms ask that videos be watched through its own players; this extra is off until the owner switches it on.
"""
import base64
import glob
import html
import json
import os
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import zlib
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

import console

MODULE = "screen_video"
ROUTE = "/api/screen-video/stream"
WATCH = "https://www.youtube.com/watch?v="
# the screen's video area: 16:9 across its width, leaving room for the controls
W, H = 480, 270
FPS_DEFAULT = 12
FPS_MIN, FPS_MAX = 4, 15
# a whole picture this often, so a stream that lost its place starts clean again soon
KEY = 12
OFFER_EVERY_S = 60             # how often the offers are looked at
# an unchanged offer is written again this often (a printer that was restarted)
OFFER_AGAIN_S = 600
# what yt-dlp found is used again this long (YouTube's links last hours)
INFO_KEEP_S = 1800
INFO_TIMEOUT_S = 60
CAPTION_MAX_BYTES = 1024 * 1024
MAX_CUES = 3000
PICKED_MAX = 40                # videos sent from Deja Vu1 that may be asked for again
TRY_SECONDS = 3                # how much of a video Try it here turns into pictures
TRY_LIMIT_S = 40
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_KEY = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
_LOW = (bytes(v & 0xF8 for v in range(256)), bytes(v & 0xFC for v in range(256)))

_lock = threading.Lock()
_token = secrets.token_urlsafe(24)
_info = {}                     # video id -> (monotonic time, info dict)
_offered = {}                  # printer id -> (offer, monotonic time written)
_live = {"gen": 0, "playing": None, "since": 0.0, "asked": None, "problem": ""}
_picked = {}                   # video id -> title: sent from Deja Vu1, oldest first
_thread = {"started": False, "port": None}


# ---- the programs it needs ----------------------------------------------------------------------------------------

def _registry_path():
    """The PATH Windows gives to programs started now: a program that is already running keeps the one it started with."""
    try:
        import winreg
    except ImportError:
        return []
    folders = []
    for root, key in ((winreg.HKEY_CURRENT_USER, "Environment"),
                      (winreg.HKEY_LOCAL_MACHINE,
                       r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(root, key) as opened:
                value = str(winreg.QueryValueEx(opened, "Path")[0])
        except OSError:
            continue
        folders += [
            os.path.expandvars(part.strip().strip('"')) for part in value.split(";") if part.strip()
        ]
    return folders


def _more_folders(windows=None, env=None):
    """Where installers put these programs, looked at after the PATH, so one installed a minute ago is found with no restart."""
    windows = os.name == "nt" if windows is None else windows
    env = os.environ if env is None else env
    home = os.path.expanduser("~")
    if not windows:
        return [
            "/opt/homebrew/bin", "/usr/local/bin",
            os.path.join(home, ".deno", "bin"),
            os.path.join(home, ".local", "bin")
        ]
    folders = _registry_path()
    for base, below in ((env.get("LOCALAPPDATA"), ("Microsoft", "WinGet")),
                        (env.get("ProgramFiles"), ("WinGet", ))):
        if not base:
            continue
        winget = os.path.join(base, *below)
        folders.append(os.path.join(winget, "Links"))
        for name in ("yt-dlp*", "*FFmpeg*", "DenoLand*"):
            package = os.path.join(glob.escape(os.path.join(winget, "Packages")), name)
            folders += sorted(glob.glob(package)) + sorted(
                glob.glob(os.path.join(package, "*", "bin")))
    return folders


def find_program(name):
    """The full path of a program: on the PATH Deja Vu1 started with, or in a folder an installer has added since."""
    found = shutil.which(name)
    if found:
        return found
    for folder in _more_folders():
        for ending in ((".exe", ".cmd", ".bat") if os.name == "nt" else ("",)):
            path = os.path.join(folder, name + ending)
            if os.path.isfile(path) and os.access(path, os.X_OK):
                return path
    return None


def _env():
    """The environment for yt-dlp, which looks for Deno, Node and FFmpeg on the PATH by itself."""
    known = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    more = [p for p in _more_folders() if p not in known and os.path.isdir(p)]
    return dict(os.environ, PATH=os.pathsep.join(known + more))


def ytdlp_command():
    """The command that runs yt-dlp, or None: DEJAVU_YTDLP, then yt-dlp on the PATH, then the Python package."""
    named = os.environ.get("DEJAVU_YTDLP", "").strip()
    if named:
        return [named] if os.path.isfile(named) or shutil.which(named) else None
    found = find_program("yt-dlp")
    if found:
        return [found]
    try:
        import importlib.util
        if importlib.util.find_spec("yt_dlp") is not None:
            return [sys.executable, "-m", "yt_dlp"]
    except (ImportError, ValueError):
        pass
    return None


def js_runtime_args():
    """yt-dlp needs a JavaScript program to read YouTube's pages. It uses Deno by itself; Node only when asked to."""
    if find_program("deno"):
        return []
    if find_program("node"):
        return ["--js-runtimes", "node"]
    return []


def ffmpeg_command():
    named = os.environ.get("DEJAVU_FFMPEG", "").strip()
    if named:
        return named if os.path.isfile(named) or shutil.which(named) else None
    return find_program("ffmpeg")


def _quiet():
    """Keep a console window from flashing up on Windows for each program run."""
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}


def enabled():
    import modules
    return modules.is_enabled(MODULE)


def status():
    """What the Printer screen place and Settings say about the extra."""
    yt, ff = ytdlp_command(), ffmpeg_command()
    missing = [name for name, have in (("yt-dlp", yt), ("FFmpeg", ff)) if not have]
    on = enabled()
    if not on:
        why = "Switched off. Turn on Videos on the printer screen in Settings, Advanced, Optional extras."
    elif missing:
        why = ("This computer needs %s before videos can play on the printer screen."
               % " and ".join(missing))
    elif _listening_here_only():
        why = "Deja Vu1 answers only this computer (Settings, Security), so the printer cannot reach it."
    else:
        why = ""
    with _lock:
        playing, asked, problem = _live["playing"], _live["asked"], _live["problem"]
        offered = sorted(_offered)
    js = bool(find_program("deno") or find_program("node"))
    return {
        "enabled": on, "ytdlp": bool(yt), "ffmpeg": bool(ff), "javascript": js, "ready": on
        and not why, "why": why, "offered_to": offered, "playing": playing, "asked": asked,
        "problem": problem, "videos": len(allowed_ids())
    }


def _listening_here_only():
    try:
        import pairing
        return pairing.mode() == "this_computer"
    except Exception:            # noqa: BLE001 - an unreadable choice must not stop the status
        return False


def busy():
    """Words for idle_stop while a video plays on a printer, so the server does not stop under it."""
    with _lock:
        return "a video playing on the printer screen" if _live["playing"] else ""


# ---- which videos may be asked for --------------------------------------------------------------------------------

def allowed_ids():
    """The YouTube ids Snapmaker's wiki links from the error table: a code's own video or a guide's."""
    import error_codes
    table = error_codes._table()
    ids = {v for v in (table.get("videos") or {}) if _ID.match(str(v))}
    for entry in (table.get("codes") or {}).values():
        if isinstance(entry, dict) and _ID.match(str(entry.get("video") or "")):
            ids.add(entry["video"])
    for article in (table.get("articles") or {}).values():
        for clip in (article or {}).get("videos", []) if isinstance(article, dict) else []:
            if isinstance(clip, dict) and _ID.match(str(clip.get("id") or "")):
                ids.add(clip["id"])
    return ids


_YOUTUBE = ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
            "www.youtube-nocookie.com")


def id_from_link(text):
    """The YouTube id in a link as people copy it (watch, youtu.be, Shorts, live, embed) or a bare id. Raises VideoProblem."""
    text = str(text or "").strip()[:500]
    if _ID.match(text):
        return text
    try:
        parts = urlparse(text if "://" in text else "https://" + text)
        host, path = (parts.hostname or "").lower(), [p for p in parts.path.split("/") if p]
    except ValueError:
        host, path = "", []
    found = ""
    if host in ("youtu.be", "www.youtu.be") and path:
        found = path[0]
    elif host in _YOUTUBE:
        if path[:1] == ["watch"]:
            found = (parse_qs(parts.query).get("v") or [""])[0]
        elif len(path) > 1 and path[0] in ("shorts", "live", "embed", "v"):
            found = path[1]
    if not _ID.match(found):
        raise VideoProblem(
            "That is not a link to one YouTube video. Open the video, press Share and copy its link."
        )
    return found


def may_play(video_id):
    with _lock:
        if video_id in _picked:
            return True
    return video_id in allowed_ids()


def title_of(video_id):
    import error_codes
    with _lock:
        if _picked.get(video_id):
            return _picked[video_id]
    entry = (error_codes._table().get("videos") or {}).get(video_id) or {}
    return str(entry.get("title") or "Snapmaker's video")[:120]


def key_ok(given):
    return (bool(given) and bool(_KEY.match(str(given)))
            and secrets.compare_digest(str(given), _token))


# ---- the offer each printer reads ---------------------------------------------------------------------------------

def address_towards(host, port=7125):
    """This computer's address on the network that reaches `host` (no packet is sent: a UDP socket only picks a route)."""
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect((host, int(port or 7125)))
            return probe.getsockname()[0]
        finally:
            probe.close()
    except (OSError, ValueError, TypeError):
        return None


def offer_for(printer_url, port):
    """The offer for one printer: where to ask and with which key, or not ready with the reason."""
    st = status()
    if not st["ready"]:
        return {"v": 1, "ready": False, "why": st["why"]}
    parts = urlparse(printer_url or "")
    here = address_towards(parts.hostname, parts.port or 7125) if parts.hostname else None
    if not here or here.startswith("127."):
        return {
            "v": 1, "ready": False,
            "why": "This computer has no home-network address towards the printer."
        }
    return {
        "v": 1, "ready": True, "url": "http://%s:%d%s" % (here, int(port), ROUTE), "key": _token
    }


def send_to(printer, link, name=None, state=None):
    """
    Play a YouTube link on one printer's screen: check that this computer can get the video, then leave the ask and a fresh
    offer in that printer's database. The screen reads it within a few seconds and asks for the pictures itself.
    """
    st = status()
    if not st["ready"]:
        raise VideoProblem(st["why"])
    video_id = id_from_link(link)
    if state in ("printing", "paused"):
        raise VideoProblem(
            "The printer is busy with a print. Videos play on its screen when no print is running.")
    offer = offer_for(printer.url, _thread["port"] or 8000)
    if not offer["ready"]:
        raise VideoProblem(offer["why"])
    info = video_info(video_id)
    pick_format(info)
    title = str(info.get("title") or "YouTube video")[:120]
    with _lock:
        _picked.pop(video_id, None)
        _picked[video_id] = title
        while len(_picked) > PICKED_MAX:
            _picked.pop(next(iter(_picked)))
        _live["asked"], _live["problem"] = None, ""
    printer._db_put("player", offer, "video offer")
    if name is not None:
        with _lock:
            _offered[name] = (offer, time.monotonic())
    printer._db_put("video", {"id": secrets.token_hex(8), "v": video_id, "title": title}, "video")
    return {
        "sent": True, "id": video_id, "title": title, "duration": float(info.get("duration") or 0)
    }


def offer_round(port, now=None):
    """Write each connected real printer's offer when it changed, or every OFFER_AGAIN_S. Never raises."""
    import mock_moonraker
    now = time.monotonic() if now is None else now
    for pid in mock_moonraker.real_printer_ids():
        try:
            printer = mock_moonraker.real_printer(pid)
            if printer is None or not printer.is_connected():
                continue
            offer = offer_for(printer.url, port)
            with _lock:
                last = _offered.get(pid)
            if last and last[0] == offer and now - last[1] < OFFER_AGAIN_S:
                continue
            if not offer["ready"] and not last:
                continue                 # never offered: nothing to take back
            printer._db_put("player", offer, "video offer")
            with _lock:
                if offer["ready"]:
                    _offered[pid] = (offer, now)
                else:
                    _offered.pop(pid, None)
        except Exception as exc:        # noqa: BLE001 - one printer that refuses must not stop the others
            console.write("Video offer for %s not written: %s" % (pid, exc))


def start_offers(port):
    """The thread that keeps the offers up to date (app.main starts it once)."""
    with _lock:
        if _thread["started"]:
            return
        _thread["started"], _thread["port"] = True, port

    def loop():
        while True:
            offer_round(port)
            time.sleep(OFFER_EVERY_S)
    threading.Thread(target=loop, name="screen-video-offers", daemon=True).start()


# ---- what yt-dlp finds ---------------------------------------------------------------------------------------------

class VideoProblem(Exception):
    """A video that cannot be played, in words the printer's screen shows."""


def _words_from(stderr):
    text = " ".join((stderr or "").split())
    if "Sign in to confirm" in text or "confirm you" in text:
        return "YouTube asked this computer to sign in before it hands over the video. Scan the code to watch it " \
               "on your phone."
    if "Private video" in text or "unavailable" in text.lower():
        return "YouTube says this video is not available."
    last = [line for line in (stderr or "").splitlines() if line.strip()]
    return "YouTube did not hand over the video: %s" % (
        last[-1].strip()[:160] if last else "no reason given"
    )


def video_info(video_id, now=None):
    """yt-dlp's description of the video (formats, captions, length), kept INFO_KEEP_S."""
    now = time.monotonic() if now is None else now
    with _lock:
        kept = _info.get(video_id)
    if kept and now - kept[0] < INFO_KEEP_S:
        return kept[1]
    cmd = ytdlp_command()
    if not cmd:
        raise VideoProblem("yt-dlp is not installed on this computer.")
    try:
        done = subprocess.run(cmd + js_runtime_args()
                              + ["-J", "--no-warnings", "--no-playlist", "--", WATCH + video_id],
                              capture_output=True,
                              timeout=INFO_TIMEOUT_S,
                              env=_env(),
                              **_quiet())
    except subprocess.TimeoutExpired:
        raise VideoProblem("YouTube took too long to answer this computer.") from None
    except OSError as exc:
        raise VideoProblem("yt-dlp would not start: %s" % exc) from None
    if done.returncode != 0:
        raise VideoProblem(_words_from(done.stderr.decode("utf-8", "replace")))
    try:
        info = json.loads(done.stdout.decode("utf-8", "replace"))
    except ValueError:
        raise VideoProblem("yt-dlp gave an answer this copy of Deja Vu1 cannot read.") from None
    if not isinstance(info, dict):
        raise VideoProblem("yt-dlp gave an answer this copy of Deja Vu1 cannot read.")
    with _lock:
        _info[video_id] = (now, info)
    return info


def pick_format(info):
    """The picture stream to read: one FFmpeg can open directly, the smallest at or above 360 lines, H.264 first. A playlist
    of pieces (HLS) comes after a plain address: some videos have nothing else."""
    best = None
    for f in info.get("formats") or []:
        if not isinstance(f, dict) or not f.get("url") or f.get("vcodec") == "none":
            continue
        protocol = str(f.get("protocol") or "https")
        if protocol not in ("https", "http", "file", "m3u8", "m3u8_native"):
            continue
        height = int(f.get("height") or 0)
        codec = str(f.get("vcodec") or "")
        # yt-dlp says "none" for no picture and nothing when it can't tell
        rank = (0 if codec else 1,
                1 if protocol.startswith("m3u8") else 0,
                0 if 360 <= height <= 480 else 1 if height > 480 else 2,
                0 if codec.startswith("avc1") else 1,
                height if height >= 360 else -height)
        if best is None or rank < best[0]:
            best = (rank, f)
    if best is None:
        raise VideoProblem("YouTube offered no picture stream this computer can read.")
    f = best[1]
    headers = {
        str(k): str(v)
        for k, v in (f.get("http_headers") or info.get("http_headers") or {}).items()
        if isinstance(k, str) and "\n" not in str(v) and "\r" not in str(v)
    }
    return f["url"], headers


# ---- captions ------------------------------------------------------------------------------------------------------

def caption_url(info):
    """A WebVTT captions address: English written by people first, then YouTube's own English captions."""
    for field in ("subtitles", "automatic_captions"):
        tracks = info.get(field) or {}
        names = [n for n in tracks if n == "en" or n.startswith("en-")]
        names.sort(key=lambda n: (n != "en", n != "en-orig", n))
        for name in names:
            for t in tracks.get(name) or []:
                if (isinstance(t, dict) and t.get("ext") == "vtt"
                        and str(t.get("url", "")).startswith("https://")):
                    return t["url"]
    return None


def _seconds(stamp):
    parts = stamp.replace(",", ".").split(":")
    try:
        total = 0.0
        for p in parts:
            total = total * 60 + float(p)
        return total
    except ValueError:
        return None


_CUE = re.compile(r"^\s*(\d[\d:.,]*)\s*-->\s*(\d[\d:.,]*)")
_TAG = re.compile(r"<[^>]*>")


def parse_vtt(text):
    """[[start, end, words], ...] from WebVTT text. YouTube's own captions repeat the line before as each new line rolls
    in; a line already shown is left out, so each cue holds only what is new."""
    cues, shown = [], ""
    block = []
    for raw in (text or "").splitlines() + [""]:
        if raw.strip():
            block.append(raw)
            continue
        if block:
            times = None
            words = []
            for line in block:
                m = _CUE.match(line)
                if m and times is None:
                    times = (_seconds(m.group(1)), _seconds(m.group(2)))
                elif times is not None:
                    clean = " ".join(html.unescape(_TAG.sub("", line)).split())
                    if clean:
                        words.append(clean)
            block = []
            if not times or times[0] is None or times[1] is None or times[1] - times[0] < 0.05:
                continue
            fresh = [w for w in words if w != shown]
            if not fresh:
                continue
            line = " ".join(fresh)[:200]
            shown = fresh[-1]
            if cues and cues[-1][2] == line:
                cues[-1][1] = round(times[1], 2)
                continue
            cues.append([round(times[0], 2), round(times[1], 2), line])
            if len(cues) >= MAX_CUES:
                break
    return cues


def captions(info):
    """The video's captions as cues, or [] when YouTube has none (or they would not come)."""
    url = caption_url(info)
    host = (urlparse(url).hostname or "") if url else ""
    if not url or not (host == "youtube.com" or host.endswith(".youtube.com")):
        return []
    try:
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                     timeout=10) as reply:  # nosec B310 - https to YouTube only
            text = reply.read(CAPTION_MAX_BYTES + 1)
    except (OSError, ValueError):
        return []
    if len(text) > CAPTION_MAX_BYTES:
        return []
    return parse_vtt(text.decode("utf-8", "replace"))


# ---- packing pictures ----------------------------------------------------------------------------------------------

def quantise(rgb):
    out = bytearray(len(rgb))
    out[0::3] = rgb[0::3].translate(_LOW[0])
    out[1::3] = rgb[1::3].translate(_LOW[1])
    out[2::3] = rgb[2::3].translate(_LOW[0])
    return bytes(out)


def _xor(a, b):
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(len(a), "little")


def head_bytes(head):
    data = json.dumps(head, separators=(",", ":")).encode("utf-8")
    return b"DVS1" + struct.pack("<I", len(data)) + data


def record(kind, data):
    return struct.pack("<BI", kind, len(data)) + data


class Packer:
    """Turns RGB pictures into stream records: a whole picture every KEY, the change from the last one otherwise."""

    def __init__(self):
        self.count, self.prev = 0, None

    def add(self, rgb):
        cur = quantise(rgb)
        whole = self.prev is None or self.count % KEY == 0
        out = record(0 if whole else 1, zlib.compress(cur if whole else _xor(cur, self.prev), 1))
        self.prev, self.count = cur, self.count + 1
        return out


def ffmpeg_args(ffmpeg, url, headers, start, fps):
    args = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error"]
    if start > 0:
        args += ["-ss", "%.2f" % start]
    agent = headers.pop("User-Agent", None)
    if agent:
        args += ["-user_agent", agent]
    if headers and not url.startswith("file:") and "://" in url:
        args += ["-headers", "".join("%s: %s\r\n" % (k, v) for k, v in headers.items())]
    if url.startswith(("https://", "http://")):
        # a dropped line picks up again
        args += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
    args += [
        "-i", url, "-an", "-sn", "-vf",
        "fps=%d,scale=%d:%d:force_original_aspect_ratio=decrease:flags=bilinear,pad=%d:%d:(ow-iw)/2:(oh-ih)/2"
        % (fps, W, H, W, H), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"
    ]
    return args


def plan(video_id, start, fps):
    """Everything a stream needs before the first picture: the head and the FFmpeg command. Raises VideoProblem."""
    if not may_play(video_id):
        raise VideoProblem(
            "Deja Vu1 plays Snapmaker's videos for the U1's error codes here, and links sent from its Printer "
            "screen page. Send this one again from there.")
    ffmpeg = ffmpeg_command()
    if not ffmpeg:
        raise VideoProblem("FFmpeg is not installed on this computer.")
    info = video_info(video_id)
    url, headers = pick_format(info)
    duration = float(info.get("duration") or 0)
    start = (max(0.0, min(float(start or 0), max(0.0, duration - 1))) if duration else max(
        0.0, float(start or 0)))
    head = {"w": W, "h": H, "fps": fps, "title": str(info.get("title") or title_of(video_id))[:120],
            "duration": round(duration, 2), "start": round(start, 2), "id": video_id,
            "captions": captions(info)}
    return head, ffmpeg_args(ffmpeg, url, dict(headers), start, fps)


def asked_for(video_id, problem=""):
    """The printer's screen asked for this video (and why it could not have it): what the computer's page waits to see."""
    with _lock:
        _live["asked"], _live["problem"] = video_id, problem


def forget_info(video_id):
    with _lock:
        _info.pop(video_id, None)


def png(rgb, w, h):
    """A PNG of one picture (standard library only)."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(
            ">I",
            zlib.crc32(kind + data) & 0xFFFFFFFF)
    rows = b"".join(b"\0" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def try_here(link, popen=subprocess.Popen):
    """
    The whole road short of the printer: yt-dlp, FFmpeg and the packing, on the first seconds of the video. Returns one of
    its pictures and how fast they were made, so a person sees on this computer that videos work, or reads why not.
    """
    st = status()
    ffmpeg = ffmpeg_command()
    if not (st["enabled"] and st["ytdlp"] and ffmpeg):
        raise VideoProblem(st["why"])
    video_id = id_from_link(link)
    why = "no reason given"
    # YouTube's addresses run out: a kept one that fails is asked for again
    for _again in range(2):
        began = time.monotonic()
        info = video_info(video_id)
        found_s = time.monotonic() - began
        url, headers = pick_format(info)
        duration = float(info.get("duration") or 0)
        start = min(5.0, duration / 3) if duration else 0.0
        proc = popen(ffmpeg_args(ffmpeg, url, dict(headers), start, FPS_DEFAULT),
                     stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE,
                     **_quiet())
        stopper = threading.Timer(TRY_LIMIT_S, proc.kill)
        stopper.start()
        packer, last, size, first = Packer(), None, 0, None
        try:
            while packer.count < TRY_SECONDS * FPS_DEFAULT:
                data = _read_exact(proc.stdout, W * H * 3)
                if len(data) < W * H * 3:
                    break
                first = first or time.monotonic()
                last = data
                size += len(packer.add(data))
        finally:
            stopper.cancel()
            proc.kill()
            why = " ".join(proc.stderr.read(4000).decode("utf-8", "replace").split())[-200:] or why
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()
        if last is not None:
            took = max(0.001, time.monotonic() - first)
            return {
                "id": video_id,
                "title": str(info.get("title") or "YouTube video")[:120],
                "duration": duration,
                "pictures": packer.count,
                "rate": round(packer.count / took, 1),
                "needs": FPS_DEFAULT,
                "kb_s": int(size / 1024.0 / (packer.count / float(FPS_DEFAULT))),
                "found_s": round(found_s, 1),
                "picture": "data:image/png;base64,"
                + base64.b64encode(png(last, W, H)).decode("ascii"),
            }
        forget_info(video_id)
    raise VideoProblem("FFmpeg could not read the video: %s" % why)


def clamp_fps(value):
    try:
        return max(FPS_MIN, min(FPS_MAX, int(value)))
    except (TypeError, ValueError):
        return FPS_DEFAULT


def stream(write, head, args, popen=subprocess.Popen):
    """
    Send one planned video (`plan`) to `write`, a function taking bytes; an OSError from it means the screen hung up.
    Only one video plays at a time: a newer one stops this one. Returns how it ended.
    """
    video_id = head.get("id")
    with _lock:
        _live["gen"] += 1
        gen = _live["gen"]
        _live["playing"], _live["since"] = video_id, time.monotonic()
    write(head_bytes(head))
    frame = W * H * 3
    proc = popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_quiet())
    errors = []

    def drain():
        for line in iter(proc.stderr.readline, b""):
            if len(errors) < 20:
                errors.append(line.decode("utf-8", "replace").strip())
    drainer = threading.Thread(target=drain, daemon=True)
    drainer.start()
    packer, ended = Packer(), "done"
    limit = time.monotonic() + (head["duration"] or 3600) + 120
    try:
        while True:
            with _lock:
                if _live["gen"] != gen:
                    ended = "replaced"
                    break
            if time.monotonic() > limit:
                ended = "too long"
                break
            data = _read_exact(proc.stdout, frame)
            if len(data) < frame:
                break
            write(packer.add(data))
        if ended == "done" and packer.count == 0:
            ended = "no pictures"
        note = ({"done": True} if ended in ("done", "replaced") else \
            {"why": "The video stopped on this computer: %s" % ((errors[-1] if errors else "") or ended)[:200]})
        if ended == "no pictures":
            # its address may have run out: the next try asks YouTube for a new one
            forget_info(video_id)
            note = {
                "why": "FFmpeg could not read the video: %s" %
                ((errors[-1] if errors else "") or "no reason")[:200]
            }
        write(record(2, json.dumps(note).encode("utf-8")))
        return ended
    except OSError:
        return "hung up"
    finally:
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        drainer.join(timeout=2)
        for pipe in (proc.stdout, proc.stderr):
            try:
                pipe.close()
            except (OSError, AttributeError):
                pass
        with _lock:
            if _live["gen"] == gen:
                _live["playing"] = None


def _read_exact(pipe, n):
    chunks, got = [], 0
    while got < n:
        part = pipe.read(n - got)
        if not part:
            break
        chunks.append(part)
        got += len(part)
    return b"".join(chunks)
