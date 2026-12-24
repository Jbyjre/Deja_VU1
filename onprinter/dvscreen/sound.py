"""
Sounds for the printer screen, made here in plain Python: no sound files to download and nothing copied.

Each event has a short tune (a list of notes). A look can carry its own "sounds" block, so a look made with
your own AI can bring its own tunes. Nobody has confirmed a speaker on the U1's own board, so sound plays only
when ALSA lists a sound card (a USB speaker, say) and `aplay`, `ffplay` or `paplay` exists. Without one, Sound and
motion says "No speaker found" and everything else works the same.

Volume and quiet hours come from settings. A tune is written once as a WAV file and reused.
"""

import math
import os
import shutil
import struct
import subprocess
import tempfile
import wave

RATE = 22050
EVENTS = ("start", "done", "needs", "problem", "file", "soon", "warm", "tap", "test")
STYLES = ("soft", "bright", "retro", "chime", "wood", "toy")
WARM_WITHIN_C = 2.0   # a heater counts as there once it is this close to its target

# A note is (frequency in Hz, length in ms); 0 Hz is a rest. Tunes are short so they never cover a person talking.
TUNES = {
    "start": [(523, 90), (659, 90), (784, 160)],             # rising: off it goes
    # a little fanfare: up the chord, a wink back down, and home (about one second)
    "done": [(523, 95), (659, 95), (784, 95), (1047, 170), (0, 50), (988, 90), (1047, 330)],
    "needs": [(880, 140), (0, 80), (880, 140)],               # two calm knocks: come and look
    "problem": [(440, 200), (0, 60), (349, 320)],             # falling: something stopped
    "file": [(988, 70), (1319, 120)],                          # a new file arrived
    "soon": [(659, 120), (0, 60), (659, 120), (0, 60), (659, 120)],  # a stop is coming up
    # ding-ding: warmed up, ready when you are
    "warm": [(784, 90), (1175, 90), (1568, 240)],
    "tap": [(1568, 18)],
    "test": [(523, 120), (659, 120), (784, 120), (1047, 220)],
}


def tune_for(event, look=None):
    """The notes for an event, taking a look's own tune first when it gives a valid one."""
    own = (look or {}).get("sounds") if isinstance(look, dict) else None
    if isinstance(own, dict):
        notes = clean_tune(own.get(event))
        if notes:
            return notes
    return TUNES.get(event, [])


def clean_tune(notes):
    """A look's tune, kept only if every note is a sensible (Hz, ms) pair. Long tunes are cut to 3 s."""
    if not isinstance(notes, list) or not notes:
        return None
    out, total = [], 0
    for n in notes[:24]:
        if not (isinstance(n, (list, tuple)) and len(n) == 2):
            return None
        try:
            hz, ms = float(n[0]), int(n[1])
        except (TypeError, ValueError):
            return None
        if not (hz == 0 or 80 <= hz <= 4000) or not 10 <= ms <= 1500:
            return None
        total += ms
        if total > 3000:
            break
        out.append((hz, ms))
    return out or None


def samples(notes, style="soft", volume=0.6):
    """16-bit mono samples for a tune. Each style is its own wave shape, with a short fade so nothing clicks."""
    volume = max(0.0, min(1.0, float(volume)))
    out = bytearray()
    for hz, ms in notes:
        n = int(RATE * ms / 1000)
        fade = min(n // 3, int(RATE * 0.012))
        for i in range(n):
            if hz <= 0:
                v = 0.0
            else:
                t = i / RATE
                ph = (t * hz) % 1.0
                if style == "retro":
                    v = 0.55 if ph < 0.5 else -0.55
                elif style == "chime":
                    # a small bell: the note, an off-key partial a bell has, and a long fade
                    v = (
                        math.sin(2 * math.pi * ph) * 0.6
                        + math.sin(2 * math.pi * ((t * hz * 2.76) % 1.0)) * 0.25
                        + math.sin(2 * math.pi * ((t * hz * 5.4) % 1.0)) * 0.08
                    ) * math.exp(-2.2 * i / max(n, 1))
                elif style == "wood":
                    # a struck wooden bar: the note and its fourth harmonic, both gone quickly
                    v = (math.sin(2 * math.pi * ph) * 0.8 + math.sin(8 * math.pi * ph) * 0.2 *
                         math.exp(-30.0 * t)) * math.exp(-9.0 * t)
                elif style == "toy":
                    # a music box: a plucked comb tooth, its octave above, a quick fade and a little shimmer
                    v = (math.sin(2 * math.pi * ph) * 0.65
                         + math.sin(4 * math.pi * ph) * 0.22 * math.exp(-12.0 * t)) * math.exp(
                             -5.0 * t) * (1.0 + 0.06 * math.sin(2 * math.pi * 7.0 * t))
                elif style == "bright":
                    v = math.sin(2 * math.pi * ph) * 0.7 + math.sin(4 * math.pi * ph) * 0.2
                else:
                    v = math.sin(2 * math.pi * ph) * math.exp(-3.0 * i / max(n, 1)) * 0.95
                if i < fade:
                    v *= i / fade
                elif i > n - fade:
                    v *= max(0, n - i) / fade
            out += struct.pack("<h", int(max(-1.0, min(1.0, v * volume)) * 32000))
    return bytes(out)


def write_wav(path, data):
    tmp = path + ".part"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)
    os.replace(tmp, path)


PLAYERS = (["aplay", "-q"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["paplay"])


def player():
    """The first program on this printer that can play a WAV file, or None. Which ones a firmware ships can differ."""
    for cmd in PLAYERS:
        if shutil.which(cmd[0]):
            return cmd
    return None


def find_speaker(cards="/proc/asound/cards"):
    """True when ALSA lists a sound card and a player exists. The U1 has no speaker of its own."""
    if not player():
        return False
    try:
        with open(cards) as f:
            text = f.read()
    except OSError:
        return False
    return bool(text.strip()) and "no soundcards" not in text


class Sounds:
    def __init__(self, settings, folder=None, speaker=None, runner=None):
        self.settings = settings
        self.folder = folder or os.path.join(tempfile.gettempdir(), "dvscreen-sounds")
        self.speaker = find_speaker() if speaker is None else speaker
        self.runner = (runner or (lambda path: subprocess.Popen(
            (player() or ["aplay", "-q"]) + [path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL)))
        self.last = None

    def allowed(self, event, night=False):
        if not self.speaker or self.settings.get("sound") == "off":
            return False
        if event == "tap" and not self.settings.get("tap_sound"):
            return False
        if night and self.settings.get("quiet_at_night") and event not in ("problem", "test"):
            return False   # at night only a stopped print still makes a sound
        return True

    def file_for(self, event, look=None):
        chosen = self.settings.get("sound")
        style = (chosen if chosen in STYLES else
                 ((look or {}).get("sound_style") if isinstance(look, dict) else None))
        style = style if style in STYLES else "soft"
        vol = self.settings.get("volume")
        vol = 0.6 if vol is None else vol
        notes = tune_for(event, look)
        if not notes:
            return None
        key = "%s-%s-%d-%d" % (event, style, int(float(vol) * 10), abs(hash(tuple(notes))) % 100000)
        path = os.path.join(self.folder, key + ".wav")
        if not os.path.exists(path):
            os.makedirs(self.folder, exist_ok=True)
            write_wav(path, samples(notes, style, vol))
        return path

    def play(self, event, look=None, night=False):
        """Play an event's tune if a speaker and the settings allow it. Returns the WAV path played, or None."""
        if event not in EVENTS or not self.allowed(event, night):
            return None
        try:
            path = self.file_for(event, look)
            if path:
                self.runner(path)
                self.last = event
            return path
        except (OSError, wave.Error):
            return None


def changes(old, new):
    """Which sound events a state change calls for, in order."""
    out = []
    was, now = old.get("state"), new.get("state")
    if now != was:
        if now == "printing" and was not in ("printing", "paused"):
            out.append("start")
        elif now == "complete":
            out.append("done")
        elif now == "paused":
            out.append("needs")
        elif now == "error":
            out.append("problem")
    if now not in ("printing", "paused") and warmed(new) and not warmed(old) and not out:
        out.append("warm")
    before = set(p.get("code") for p in old.get("problems", []))
    if any(p.get("code") not in before for p in new.get("problems", [])) and "problem" not in out:
        out.append("problem")
    return out


def warmed(state):
    """True when something is heating and every heater with a target has reached it (a warm-up, not a print)."""
    heaters = [h for h in (state.get("heads") or []) if isinstance(h, dict)]
    for part in ("bed", "chamber"):
        if isinstance(state.get(part), dict):
            heaters.append(state[part])
    aimed = []
    for h in heaters:
        try:
            target, temp = float(h.get("target") or 0), float(h.get("temp"))
        except (TypeError, ValueError):
            continue
        if target > 0:
            aimed.append(temp >= target - WARM_WITHIN_C)
    return bool(aimed) and all(aimed)
