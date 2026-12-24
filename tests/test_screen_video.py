"""
Videos on the printer screen ("Play here"): backend/screen_video.py and onprinter/dvscreen/tube.py.
  Captions         YouTube's WebVTT read into cues, the rolling repeats of its own captions left out
  WhichVideos      only the videos Snapmaker's wiki links from the error table; the stream to pick; words for YouTube's refusals
  Offer            what each printer is told, written only when it changed, taken back when the extra goes off
  Pictures         the packing on the computer read back exactly by the screen's reader
  ThePlayer        the screen's clock: waiting, pause, a lower picture rate after repeated waits, skips, captions
  OverHttp         the real server with FFmpeg and a stand-in yt-dlp: the key, the module switch, the access choice, a whole stream
No test asks YouTube: the stand-in yt-dlp hands over a video FFmpeg made in a temporary folder.
"""
import base64
import io
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

import app as dv_app           # noqa: E402
import idle_stop               # noqa: E402
import mock_moonraker          # noqa: E402
import modules                 # noqa: E402
import pairing                 # noqa: E402
import screen_video as sv      # noqa: E402
from dvscreen import tube      # noqa: E402

# Snapmaker's "How to Remove the Side Panels", linked from the error table
VID = "GgDL4Bqjk_Y"

AUTO_VTT = """WEBVTT
Kind: captions
Language: en

00:00:00.400 --> 00:00:02.000 align:start position:0%
first<00:00:00.800><c> remove</c><00:00:01.000><c> the</c>

00:00:02.000 --> 00:00:02.010 align:start position:0%
first remove the

00:00:02.010 --> 00:00:04.500 align:start position:0%
first remove the
four screws &amp; lift

00:00:04.500 --> 00:00:07.000
four screws &amp; lift
the side panel
"""


class Captions(unittest.TestCase):
    def test_rolling_captions_keep_only_what_is_new_and_lose_their_timing_tags(self):
        cues = sv.parse_vtt(AUTO_VTT)
        self.assertEqual([c[2] for c in cues],
                         ["first remove the", "four screws & lift", "the side panel"])
        self.assertEqual(cues[0][:2], [0.4, 2.0])
        self.assertEqual(cues[-1][:2], [4.5, 7.0])

    def test_written_captions_and_rubbish(self):
        self.assertEqual(
            sv.parse_vtt("WEBVTT\n\n1\n00:01:02.500 --> 00:01:04,000\nHello <b>there</b>\n"),
            [[62.5, 64.0, "Hello there"]])
        self.assertEqual(sv.parse_vtt("not captions at all"), [])
        self.assertEqual(sv.parse_vtt(""), [])

    def test_people_written_english_comes_before_youtubes_own(self):
        info = {
            "automatic_captions": {
                "en": [{"ext": "vtt", "url": "https://www.youtube.com/api/timedtext?a"}]
            },
            "subtitles": {
                "en-GB": [
                    {"ext": "srv3", "url": "https://x"},
                    {"ext": "vtt", "url": "https://www.youtube.com/b"},
                ]
            },
        }
        self.assertEqual(sv.caption_url(info), "https://www.youtube.com/b")
        self.assertIsNone(
            sv.caption_url(
                {"subtitles": {"de": [{"ext": "vtt", "url": "https://www.youtube.com/c"}]}}
            )
        )

    def test_captions_come_only_from_youtube(self):
        with mock.patch.object(sv, "urlopen") as opened:
            self.assertEqual(
                sv.captions(
                    {"subtitles": {"en": [{"ext": "vtt", "url": "https://evil.example/x.vtt"}]}}
                ),
                [],
            )
            opened.assert_not_called()


class WhichVideos(unittest.TestCase):
    def test_the_list_is_the_error_tables_videos(self):
        ids = sv.allowed_ids()
        self.assertIn(VID, ids)
        self.assertGreaterEqual(len(ids), 9)
        self.assertTrue(all(len(i) == 11 for i in ids))

    def test_any_other_video_is_refused_before_anything_runs(self):
        with mock.patch.object(sv, "video_info") as info:
            with self.assertRaises(sv.VideoProblem) as caught:
                sv.plan("dQw4w9WgXcQ", 0, 12)
            info.assert_not_called()
        self.assertIn("Deja Vu1 plays Snapmaker's videos", str(caught.exception))

    def links_as_people_copy_them(self):
        for link in ("dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=x",
                     "youtu.be/dQw4w9WgXcQ?t=4",
                     "https://m.youtube.com/watch?app=desktop&v=dQw4w9WgXcQ",
                     " https://youtube.com/shorts/dQw4w9WgXcQ?feature=share ",
                     "https://www.youtube.com/live/dQw4w9WgXcQ",
                     "https://www.youtube.com/embed/dQw4w9WgXcQ"):
            self.assertEqual(sv.id_from_link(link), "dQw4w9WgXcQ", link)
        for link in ("", None, "https://www.youtube.com/@someone",
                     "https://youtube.com.example.com/watch?v=dQw4w9WgXcQ",
                     "https://example.com/dQw4w9WgXcQ", "--exec=x", "https://youtu.be/"):
            with self.assertRaises(sv.VideoProblem):
                sv.id_from_link(link)
        only_pieces = {
            "formats": [{
                "url": "https://x/a.m3u8", "vcodec": "avc1", "height": 360,
                "protocol": "m3u8_native"
            }]
        }
        self.assertEqual(sv.pick_format(only_pieces)[0], "https://x/a.m3u8")
        only_pieces["formats"].append({
            "url": "https://x/b.mp4", "vcodec": "vp9", "height": 1080, "protocol": "https"
        })
        self.assertEqual(sv.pick_format(only_pieces)[0], "https://x/b.mp4")

    def test_the_stream_it_picks(self):
        self.links_as_people_copy_them()
        formats = [{"url": "https://a", "vcodec": "avc1", "height": 1080, "protocol": "https"},
                   {"url": "https://b", "vcodec": "vp9", "height": 360, "protocol": "https"},
                   {"url": "https://c", "vcodec": "avc1.4d401e", "height": 360, "protocol": "https",
                    "http_headers": {"User-Agent": "UA", "Bad": "x\r\ny"}},
                   {"url": "https://d", "vcodec": "avc1", "height": 480, "protocol": "m3u8_native"},
                   {"url": "https://e", "vcodec": "none", "acodec": "opus", "protocol": "https"}]
        url, headers = sv.pick_format({"formats": formats})
        self.assertEqual((url, headers), ("https://c", {"User-Agent": "UA"}))
        self.assertEqual(sv.pick_format({"formats": formats[:1]})[0], "https://a")
        with self.assertRaises(sv.VideoProblem):
            sv.pick_format({"formats": formats[4:]})

    def test_youtubes_refusals_in_words(self):
        self.assertIn("sign in",
                      sv._words_from("ERROR: [youtube] x: Sign in to confirm you're not a bot."))
        self.assertIn("not available", sv._words_from("ERROR: Video unavailable"))
        self.assertIn("boom", sv._words_from("WARNING: a\nERROR: boom"))

    def test_ffmpeg_reads_from_the_start_asked_with_the_streams_headers(self):
        args = sv.ffmpeg_args("ffmpeg", "https://v",
                              {"User-Agent": "UA", "Referer": "https://www.youtube.com/"}, 42.0, 9)
        self.assertEqual(args[args.index("-ss") + 1], "42.00")
        self.assertEqual(args[args.index("-user_agent") + 1], "UA")
        self.assertIn("Referer: https://www.youtube.com/\r\n", args[args.index("-headers") + 1])
        self.assertIn("fps=9,scale=480:270", args[args.index("-vf") + 1])
        self.assertEqual(args[-1], "pipe:1")
        self.assertNotIn("-ss", sv.ffmpeg_args("ffmpeg", "x", {}, 0, 9))
        self.assertEqual((sv.clamp_fps("99"), sv.clamp_fps("1"), sv.clamp_fps("nonsense")),
                         (15, 4, 12))


    def test_yt_dlp_uses_deno_by_itself_and_node_only_when_asked(self):
        def which(found):
            return lambda name: ("/bin/" + name) if name in found else None
        with mock.patch.object(sv.shutil, "which", which({"deno", "node"})):
            self.assertEqual(sv.js_runtime_args(), [])
        with mock.patch.object(sv.shutil, "which", which({"node"})):
            self.assertEqual(sv.js_runtime_args(), ["--js-runtimes", "node"])
        with mock.patch.object(sv.shutil, "which", which(set())):
            with mock.patch.object(sv, "_more_folders", lambda: []):
                self.assertEqual(sv.js_runtime_args(), [])
                self.assertFalse(sv.status()["javascript"])
        self.found_with_no_restart()
        self.winget_folders()

    def found_with_no_restart(self):
        """A program installed after Deja Vu1 started, whose PATH is then an old one."""
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(sv.shutil, "which", lambda name: None), mock.patch.object(
                sv, "_more_folders", lambda: [os.path.join(folder, "gone"), folder]
            ):
                self.assertIsNone(sv.find_program("ffmpeg"))
                path = os.path.join(folder, "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
                with open(path, "w") as fh:
                    fh.write("#!/bin/sh\n")
                os.chmod(path, 0o755)
                self.assertEqual(sv.ffmpeg_command(), path)
                self.assertIn(folder, sv._env()["PATH"].split(os.pathsep))

    def winget_folders(self):
        with tempfile.TemporaryDirectory() as base:
            packages = os.path.join(base, "Microsoft", "WinGet", "Packages")
            yt = os.path.join(packages, "yt-dlp.yt-dlp_Microsoft.Winget.Source_8wekyb3d8bbwe")
            ff = os.path.join(packages, "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe",
                              "ffmpeg-8.0-full_build", "bin")
            for made in (yt, ff):
                os.makedirs(made)
            with mock.patch.object(sv, "_registry_path", lambda: ["C:\\new"]):
                found = sv._more_folders(windows=True, env={"LOCALAPPDATA": base})
            self.assertEqual(found[:2],
                             ["C:\\new",
                              os.path.join(base, "Microsoft", "WinGet", "Links")])
            self.assertIn(yt, found)
            self.assertIn(ff, found)

class StandInPrinter:
    def __init__(self, url="http://192.168.1.50:7125"):
        self.url, self.connected, self.kept = url, True, []

    def is_connected(self):
        return self.connected

    def _db_put(self, key, value, what):
        self.kept.append((key, value))


class Offer(unittest.TestCase):
    def setUp(self):
        sv._offered.clear()
        self.addCleanup(sv._offered.clear)
        self.printer = StandInPrinter()
        for patcher in (mock.patch.object(mock_moonraker, "real_printer_ids", lambda: ["u1"]),
                        mock.patch.object(mock_moonraker, "real_printer", lambda pid: self.printer),
                        mock.patch.object(sv,
                                          "address_towards",
                                          lambda host, port=7125: "192.168.1.20"),
                        mock.patch.object(sv, "ytdlp_command", lambda: ["yt-dlp"]),
                        mock.patch.object(sv, "ffmpeg_command", lambda: "ffmpeg")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.on = True
        patcher = mock.patch.object(sv, "enabled", lambda: self.on)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_ready_offer_names_this_computer_and_the_key_and_is_written_once(self):
        sv.offer_round(8000, now=100.0)
        self.assertEqual(len(self.printer.kept), 1)
        key, offer = self.printer.kept[0]
        self.assertEqual(key, "player")
        self.assertEqual(offer["url"], "http://192.168.1.20:8000/api/screen-video/stream")
        self.assertTrue(sv.key_ok(offer["key"]))
        self.assertEqual(tube.offer_from(offer), {"url": offer["url"], "key": offer["key"]})
        sv.offer_round(8000, now=160.0)
        self.assertEqual(len(self.printer.kept), 1)                  # unchanged: not written again
        sv.offer_round(8000, now=100.0 + sv.OFFER_AGAIN_S + 1)
        # a printer that restarted gets it again
        self.assertEqual(len(self.printer.kept), 2)

    def test_switching_the_extra_off_takes_the_offer_back_and_a_printer_never_offered_hears_nothing(
            self):
        self.on = False
        sv.offer_round(8000, now=100.0)
        self.assertEqual(self.printer.kept, [])
        self.on = True
        sv.offer_round(8000, now=101.0)
        self.on = False
        sv.offer_round(8000, now=102.0)
        self.assertFalse(self.printer.kept[-1][1]["ready"])
        self.assertIsNone(tube.offer_from(self.printer.kept[-1][1]))
        sv.offer_round(8000, now=103.0)
        self.assertEqual(len(self.printer.kept), 2)

    def test_no_route_to_the_printer_and_a_disconnected_printer(self):
        with mock.patch.object(sv, "address_towards", lambda host, port=7125: None):
            self.assertFalse(sv.offer_for("http://192.168.1.50:7125", 8000)["ready"])
        self.printer.connected = False
        sv.offer_round(8000, now=100.0)
        self.assertEqual(self.printer.kept, [])

    def test_a_printer_that_refuses_does_not_stop_the_round(self):
        def refuse(*_a):
            raise OSError("refused")
        self.printer._db_put = refuse
        with mock.patch.object(sv.console, "write") as said:
            sv.offer_round(8000, now=100.0)
        self.assertIn("not written", said.call_args[0][0])

    def test_the_screen_checks_what_it_reads(self):
        good = {
            "v": 1, "ready": True, "url": "http://192.168.1.20:8000/api/screen-video/stream",
            "key": "k" * 32
        }
        self.assertIsNotNone(tube.offer_from(good))
        for bad in ({**good, "url": "http://192.168.1.20:8000/api/other"},
                    {**good, "url": "https://x/api/screen-video/stream"}, {**good, "key": "short"},
                    {**good, "v": 2}, {**good, "ready": "yes"}, "text", None):
            self.assertIsNone(tube.offer_from(bad), bad)
        self.assertEqual(tube.video_id("https://www.youtube.com/watch?v=" + VID), VID)
        self.assertIsNone(tube.video_id("https://example.com/watch?v=" + VID))

    def test_the_server_stays_up_while_a_video_plays(self):
        with mock.patch.dict(sv._live, {"playing": VID}):
            self.assertIn("a video playing on the printer screen", idle_stop.busy())
        self.assertNotIn("a video playing on the printer screen", idle_stop.busy())


def pictures(n, w=sv.W, h=sv.H):
    out = []
    for i in range(n):
        row = bytes((x * 7 + i * 13) % 256 for x in range(w * 3))
        out.append(row * h)
    return out


class Reply(io.BytesIO):
    pass


class Pictures(unittest.TestCase):
    def test_the_screen_reads_back_exactly_what_the_computer_packed(self):
        frames = pictures(sv.KEY + 5)
        packer = sv.Packer()
        body = sv.head_bytes({
            "w": sv.W, "h": sv.H, "fps": 12, "duration": 2.0, "captions": [[0, 1, "Hi"], "junk"]
        })
        body += b"".join(packer.add(f) for f in frames) + sv.record(2, b'{"done": true}')
        kinds = []
        at = len(
            sv.head_bytes({
                "w": sv.W, "h": sv.H, "fps": 12, "duration": 2.0, "captions": [[0, 1, "Hi"], "junk"]
            }))
        while at < len(body):
            kind, n = struct.unpack("<BI", body[at:at + 5])
            kinds.append(kind)
            at += 5 + n
        self.assertEqual(kinds[:2], [0, 1])
        self.assertEqual(kinds[sv.KEY], 0)                     # a whole picture again every KEY
        s = tube.Stream({"url": "http://x/api/screen-video/stream", "key": "k" * 20},
                        VID,
                        run=False)
        s.reply = Reply(body)
        got = []
        reader = threading.Thread(target=s._read)
        reader.start()
        while reader.is_alive() or not s.waiting():
            with s.cond:
                while s.frames:
                    got.append(s.frames.popleft())
                s.cond.notify_all()
            reader.join(0.01)
        self.assertEqual(s.state, "ended")
        self.assertEqual([i for i, _ in got], list(range(len(frames))))
        self.assertEqual([pic[2] for _, pic in got], [sv.quantise(f) for f in frames])
        self.assertEqual(s.head["captions"], [[0, 1, "Hi"]])

    def test_a_note_with_a_reason_ends_the_stream_in_those_words(self):
        body = sv.head_bytes({"w": 4, "h": 2, "fps": 10}) + sv.record(
            2, json.dumps({"why": "FFmpeg could not read"}).encode()
        )
        s = tube.Stream({"url": "u", "key": "k"}, VID, run=False)
        s.reply = Reply(body)
        s._read()
        self.assertEqual((s.state, s.why), ("failed", "FFmpeg could not read"))

    def test_rubbish_is_refused(self):
        for body in (b"HTTP", b"DVS1" + struct.pack("<I", 9) + b'{"w":9999',
                     sv.head_bytes({"w": 999, "h": 2, "fps": 10}),
                     sv.head_bytes({"w": 4, "h": 2, "fps": 10}) + sv.record(1, b"x")):
            s = tube.Stream({"url": "u", "key": "k"}, VID, run=False)
            s.reply = Reply(body)
            with self.assertRaises((ValueError, struct.error, Exception)):
                s._read()

    def test_a_computer_that_does_not_answer_and_one_that_refuses(self):
        def gone(*_a, **_k):
            raise urllib.error.URLError("refused")
        s = tube.Stream(
            {"url": "http://192.168.1.20:8000/api/screen-video/stream", "key": "k" * 20},
            VID,
            opener=gone,
            run=False)
        s.run()
        self.assertEqual(s.state, "failed")
        self.assertIn("isn't answering", s.why)
        self.assertIn("scan the code", s.why)
        self.assertIn("The rest of this screen works without it", s.why)

        def refuse(*_a, **_k):
            raise urllib.error.HTTPError(
                "u", 409, "Conflict", {},
                io.BytesIO(b'{"error": "YouTube asked this computer to sign in"}'))
        s = tube.Stream({"url": "u", "key": "k"}, VID, opener=refuse, run=False)
        s.run()
        self.assertEqual(s.why, "YouTube asked this computer to sign in")
        self.assertIn(
            "t=12.5",
            tube.Stream({"url": "http://h/api/screen-video/stream", "key": "k"},
                        VID,
                        12.5,
                        run=False).address())


class FakeStream:
    made = []

    def __init__(self, offer, vid, start=0.0, fps=12, **_k):
        self.offer, self.vid, self.start, self.fps = offer, vid, start, fps
        self.head = {
            "w": 4, "h": 2, "fps": fps, "duration": 60.0,
            "captions": [[1.0, 2.0, "Lift the panel"]], "starts": [1.0]
        }
        self.state, self.done, self.queue, self.stopped = "playing", 0, [], False
        FakeStream.made.append(self)

    def push(self, n):
        for _ in range(n):
            self.queue.append((self.done, (4, 2, b"x" * 24)))
            self.done += 1

    def waiting(self):
        return not self.queue

    def take(self, index):
        pick = None
        while self.queue and self.queue[0][0] <= index:
            pick = self.queue.pop(0)
        return pick

    def stop(self):
        self.stopped = True


class ThePlayer(unittest.TestCase):
    def setUp(self):
        FakeStream.made = []
        self.p = tube.Player(
            {"url": "u", "key": "k"}, VID, "Side panels", clock=lambda: 0.0, make=FakeStream
        )
        self.s = FakeStream.made[-1]

    def test_it_waits_for_the_first_picture_then_follows_the_clock(self):
        self.assertFalse(self.p.tick(0.0))
        self.assertEqual(self.p.state, "waiting")
        self.s.push(30)
        # the clock starts at the first picture
        self.assertTrue(self.p.tick(10.0))
        self.assertEqual(self.p.shown, 0)
        self.p.tick(10.5)
        self.assertEqual(self.p.shown, 6)                        # half a second at 12 a second
        self.assertAlmostEqual(self.p.position, 0.5)

    def test_late_pictures_hold_the_clock_instead_of_skipping(self):
        self.s.push(3)
        self.p.tick(0.0)
        # wants picture 12, only 0 to 2 came
        self.p.tick(1.0)
        self.p.tick(1.1)
        self.assertEqual(self.p.state, "waiting")
        self.s.push(20)
        # two seconds late: carries on from where it stood
        self.p.tick(3.0)
        self.assertLessEqual(self.p.shown, 13)

    def test_the_last_pictures_still_play_after_the_computer_finished_sending(self):
        self.s.push(24)
        # all came; two seconds are still queued
        self.s.state = "ended"
        self.p.tick(0.0)
        self.assertNotEqual(self.p.state, "ended")
        self.p.tick(1.0)
        self.assertNotEqual(self.p.state, "ended")
        self.p.tick(2.0)
        self.assertEqual((self.p.shown, self.p.state), (23, "ended"))

    def test_pause_keeps_the_place(self):
        self.s.push(40)
        self.p.tick(0.0)
        self.p.tick(1.0)
        self.p.toggle(1.0)
        self.assertEqual(self.p.state, "paused")
        self.assertFalse(self.p.tick(5.0))
        self.p.toggle(5.0)
        self.p.tick(5.5)
        self.assertEqual(self.p.shown, 18)                       # 1.5 s of video, not 5.5

    def test_repeated_waits_lower_the_picture_rate_from_where_it_stood(self):
        self.s.push(1)
        self.p.tick(0.0)
        for t in (1.0, 2.0, 3.0):
            self.p.waited_from = None
            self.p.tick(t)
        newest = FakeStream.made[-1]
        self.assertIsNot(newest, self.s)
        self.assertTrue(self.s.stopped)
        self.assertEqual(newest.fps, tube.RATES[1])
        self.assertIn("Fewer pictures", self.p.note)

    def test_skips_stay_inside_the_video_and_captions_follow_the_place(self):
        self.p.skip(-10)
        self.assertEqual(FakeStream.made[-1].start, 0.0)
        self.p.position = 55.0
        self.p.skip(10)
        self.assertEqual(FakeStream.made[-1].start, 59.0)
        self.p.position = 1.5
        self.assertEqual(self.p.caption(), "Lift the panel")
        self.p.position = 5.0
        self.assertEqual(self.p.caption(), "")
        self.assertEqual(tube.clock_words(125), "2:05")


def _have_ffmpeg():
    return shutil.which("ffmpeg") is not None and os.name != "nt"


@unittest.skipUnless(_have_ffmpeg(), "FFmpeg is needed (and a stand-in yt-dlp script, which this "
                                     "test writes)")
class OverHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        cls.video = os.path.join(cls.folder, "clip.mp4")
        subprocess.run([
            "ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
            "testsrc2=size=320x180:rate=24", "-t", "2", "-pix_fmt", "yuv420p", cls.video
        ],
                       check=True,
                       timeout=60)
        cls.ytdlp = os.path.join(cls.folder, "yt-dlp")
        with open(cls.ytdlp, "w", encoding="utf-8") as fh:
            fh.write("#!%s\nimport json\nprint(json.dumps(%r))\n" % (sys.executable, {
                "title": "Stand-in video", "duration": 2.0, "formats": [{
                    "url": cls.video, "vcodec": "avc1.4d401e", "height": 180, "protocol": "file"
                }]
            }))
        os.chmod(cls.ytdlp, os.stat(cls.ytdlp).st_mode | stat.S_IEXEC)
        cls.server = dv_app.DejaVuServer(("127.0.0.1", 0), dv_app.DejaVuHandler)
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.folder, ignore_errors=True)

    def setUp(self):
        sv._info.clear()
        pairing.reset()
        self.addCleanup(pairing.reset)
        modules.set_enabled("screen_video", True)
        self.addCleanup(modules.set_enabled, "screen_video", False)
        patcher = mock.patch.dict(os.environ, {"DEJAVU_YTDLP": self.ytdlp})
        patcher.start()
        self.addCleanup(patcher.stop)

    def url(self, key=None, vid=VID, extra=""):
        return "http://127.0.0.1:%d%s?v=%s&fps=8&key=%s%s" % (
            self.port,
            sv.ROUTE,
            vid,
            sv._token if key is None else key,
            extra,
        )

    def refused(self, url, headers=None):
        try:
            urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=30)
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")
        self.fail("not refused")

    def test_the_screens_reader_plays_a_whole_video_from_the_real_server(self):
        offer = {"url": "http://127.0.0.1:%d%s" % (self.port, sv.ROUTE), "key": sv._token}
        s = tube.Stream(offer, VID, 0.0, 8, run=False)
        s.run_thread = threading.Thread(target=s.run)
        s.run_thread.start()
        got = []
        while s.run_thread.is_alive() or not s.waiting():
            with s.cond:
                while s.frames:
                    got.append(s.frames.popleft())
                s.cond.notify_all()
            s.run_thread.join(0.02)
        self.assertEqual(s.state, "ended", s.why)
        self.assertEqual(s.head["title"], "Stand-in video")
        self.assertEqual(s.head["fps"], 8)
        self.assertTrue(15 <= len(got) <= 17, len(got))          # two seconds at 8 a second
        w, h, rgb = got[0][1]
        self.assertEqual((w, h, len(rgb)), (480, 270, 480 * 270 * 3))
        # a 16:9 picture fills the 480 x 270 area
        self.assertNotEqual(set(rgb), {0})
        # the server notices the end just after the reader does
        end = time.monotonic() + 10
        while sv._live["playing"] and time.monotonic() < end:
            time.sleep(0.02)
        self.assertIsNone(sv._live["playing"])

    def test_a_start_part_way_in(self):
        offer = {"url": "http://127.0.0.1:%d%s" % (self.port, sv.ROUTE), "key": sv._token}
        s = tube.Stream(offer, VID, 1.0, 8, run=False)
        t = threading.Thread(target=s.run)
        t.start()
        count = 0
        while t.is_alive() or not s.waiting():
            with s.cond:
                count += len(s.frames)
                s.frames.clear()
                s.cond.notify_all()
            t.join(0.02)
        self.assertEqual(s.head["start"], 1.0)
        self.assertTrue(7 <= count <= 9, count)

    def test_without_the_key_or_with_the_extra_off_nothing_plays(self):
        self.assertEqual(self.refused(self.url(key="x" * 32))[0], 403)
        self.assertEqual(self.refused(self.url(key=""))[0], 403)
        modules.set_enabled("screen_video", False)
        code, body = self.refused(self.url())
        self.assertEqual((code, body.get("module_disabled")), (403, True))

    def test_another_video_and_a_missing_program_are_refused_in_words(self):
        code, body = self.refused(self.url(vid="dQw4w9WgXcQ"))
        self.assertEqual(code, 409)
        self.assertIn("Deja Vu1 plays Snapmaker's videos", body["error"])
        with mock.patch.dict(os.environ, {"DEJAVU_YTDLP": os.path.join(self.folder, "missing")}):
            sv._info.clear()
            self.assertIn("yt-dlp is not installed", self.refused(self.url())[1]["error"])

    def test_paired_devices_only_still_lets_the_printer_in_with_its_key_and_nothing_else(self):
        pairing.set_mode("paired")
        other = {"Host": "192.168.1.20:%d" % self.port}
        with mock.patch.object(dv_app.DejaVuHandler, "_this_computer", lambda self: False):
            code, body = self.refused(self.url(key="x" * 32), other)
            self.assertEqual((code, body.get("pairing_required")), (401, True))
            reply = urllib.request.urlopen(urllib.request.Request(self.url(), headers=other),
                                           timeout=30)
            self.assertEqual(reply.read(4), b"DVS1")
            reply.close()

    def post(self, verb, link):
        request = urllib.request.Request(
            "http://127.0.0.1:%d/api/screen-video/%s" % (self.port, verb),
            json.dumps({"link": link}).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return reply.status, json.loads(reply.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")

    def a_link_is_tried_here(self):
        """Try it on this computer: a real picture from the video comes back."""
        status, got = self.post("try", "https://youtu.be/dQw4w9WgXcQ?si=abc")
        self.assertEqual(status, 200, got)
        self.assertEqual((got["id"], got["title"]), ("dQw4w9WgXcQ", "Stand-in video"))
        self.assertGreater(got["pictures"], 10)
        picture = base64.b64decode(got["picture"].split(",", 1)[1])
        self.assertEqual(struct.unpack(">II", picture[16:24]), (480, 270))
        self.assertEqual(self.post("try", "https://example.com/watch?v=dQw4w9WgXcQ")[0], 409)
        self.assertEqual(self.post("play", "dQw4w9WgXcQ")[0], 409)            # no printer connected
        modules.set_enabled("screen_video", False)
        self.assertEqual(self.post("try", "dQw4w9WgXcQ")[0], 403)

    def a_link_sent_from_the_computer_plays(self):
        """The whole road: the ask in the printer's database, the screen reading it, and the pictures from this server."""
        from dvscreen import remote, sim
        kept = {}

        class Printer(StandInPrinter):
            def _db_put(self, key, value, what):
                kept[key] = value

        class Client:
            def db_get(self, namespace, key):
                return (True, kept[key]) if key in kept else (False, None)
        vid = "dQw4w9WgXcQ"
        self.addCleanup(sv._picked.clear)
        # not sent yet: the key alone is not enough
        self.assertEqual(self.refused(self.url(vid=vid))[0], 409)
        asks = remote.Remote(tempfile.mkdtemp(dir=self.folder), self.folder)
        asks.attach(Client(), start=False)
        asks.db_step(0.0)
        with mock.patch.object(sv, "address_towards", lambda host, port=7125: "localhost"), \
                mock.patch.object(sv, "_listening_here_only", lambda: False), \
                mock.patch.dict(sv._thread, {"port": self.port}):
            with self.assertRaisesRegex(sv.VideoProblem, "busy with a print"):
                sv.send_to(Printer(), vid, state="printing")
            self.assertEqual(kept, {})
            sent = sv.send_to(Printer(),
                              "https://www.youtube.com/watch?v=%s&t=9s" % vid,
                              state="standby")
        self.assertEqual((sent["id"], sent["title"]), (vid, "Stand-in video"))
        self.assertIsNone(sv.status()["asked"])
        # the next look, two seconds later
        asks.db_step(2.0)
        app = sim.make([sc for sc in sim.scenes() if sc[0] == "help-play"][0][1], "twin")
        app.state["state"], app.overlay = "standby", None
        app.video_offer = asks.player
        self.assertTrue(app.tube_sent(asks.take_video()))
        self.assertIsNone(asks.take_video())
        self.addCleanup(app.tube.close)
        deadline = time.monotonic() + 20
        while (app.tube.picture is None and app.tube.state != "failed"
               and time.monotonic() < deadline):
            app.tube.tick()
            time.sleep(0.02)
        self.assertIsNotNone(app.tube.picture, app.tube.stream.why)
        self.assertEqual(app.tube.picture[:2], (480, 270))
        # a real picture, not one flat colour
        self.assertGreater(len(set(app.tube.picture[2])), 20)
        self.assertEqual((sv.status()["asked"], sv.status()["problem"]), (vid, ""))
        app.act("tube_close")
        # back to Home, not to a phone sheet
        self.assertEqual((app.overlay, app.tube), (None, None))

    def test_the_status_route(self):
        self.a_link_sent_from_the_computer_plays()
        self.a_link_is_tried_here()
        modules.set_enabled("screen_video", True)
        with urllib.request.urlopen("http://127.0.0.1:%d/api/screen-video" % self.port,
                                    timeout=10) as reply:
            body = json.loads(reply.read())
        self.assertTrue(body["enabled"])
        self.assertTrue(body["ytdlp"])
        self.assertEqual(body["videos"], len(sv.allowed_ids()))


class ScreenSide(unittest.TestCase):
    """The printer's screen: Play here only with an offer, never during a print, Close back to the phone sheet."""

    def app(self, scene_name, look="enhanced"):
        from dvscreen import sim
        scene = [sc for sc in sim.scenes() if sc[0] == scene_name][0]
        app = sim.make(scene[1], look)
        sim._run(app, scene[2], scene[3])
        return app

    def render(self, app):
        from dvscreen import canvas
        app.render(canvas.Canvas(480, 320))
        return [h[4] for h in app.hits]

    def test_play_here_shows_only_when_the_computer_offers_videos(self):
        self.assertIn("tube_play", self.render(self.app("help-play")))
        # no offer: the phone's code only
        self.assertNotIn("tube_play", self.render(self.app("help-video")))

    def test_play_opens_the_player_and_close_goes_back_to_the_phone_sheet(self):
        from dvscreen import sim
        app = self.app("help-play")
        self.render(app)
        links = [h for h in app.hits if h[4] == "tube_play"][0][5]
        with mock.patch.object(tube, "Stream", lambda *a, **k: sim.SimStream()):
            app.act("tube_play", links)
            self.assertEqual(app.overlay, "tube")
            self.assertEqual(app.tube.vid, tube.video_id(links[0][2]))
            hits = self.render(app)
        self.assertEqual(sorted(set(hits)), ["tube_close", "tube_skip", "tube_toggle"])
        self.assertTrue(app.animating())
        self.assertAlmostEqual(app.frame_gap(), 1 / 12.0)
        app.act("tube_close")
        self.assertEqual((app.overlay, app.tube), ("phone", None))

    def test_no_video_starts_while_the_printer_prints(self):
        app = self.app("help-play")
        app.state["state"] = "printing"
        self.render(app)
        links = [h for h in app.hits if h[4] == "tube_play"][0][5]
        app.act("tube_play", links)
        self.assertNotEqual(app.overlay, "tube")
        self.assertIn("not printing", app.toast[0])

    def test_a_failed_video_offers_the_phones_code(self):
        app = self.app("video-failed")
        self.assertEqual(sorted(set(self.render(app))), ["tube_close", "tube_phone"])
        app.act("tube_phone")
        self.assertEqual(app.overlay, "phone")

    def test_the_screen_reads_the_offer_from_its_database_and_stays_awake_while_playing(self):
        from dvscreen import remote

        class Client:
            def db_get(self, namespace, key):
                return (True, {"v": 1, "ready": True}) if key == "player" else (False, None)
        r = remote.Remote(tempfile.mkdtemp(), tempfile.mkdtemp())
        r.attach(Client(), start=False)
        r.db_step(100.0)
        self.assertEqual(r.player, {"v": 1, "ready": True})
        main = ""
        # the main loop lives in loop.py, started by __main__.py
        for name in ("__main__.py", "loop.py"):
            with open(os.path.join(ROOT, "onprinter", "dvscreen", name), encoding="utf-8") as fh:
                main += fh.read()
        self.assertIn('app.overlay not in ("error", "clip", "tube")', main)
        self.assertIn('app.video_offer = getattr(self.asks, "player", None)', main)


if __name__ == "__main__":
    unittest.main()
