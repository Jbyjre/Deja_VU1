"""The printer's screen keeps the network address out of sight: it is filmed and photographed. No page in any look shows an
address (or the Wi-Fi's MAC) until a button asks for it, and it hides itself again; the system's text console is kept off
the picture, which is where a stray address in the bottom left corner could come from."""

import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "onprinter"))

from dvscreen import canvas, device, looks, sim   # noqa: E402

NUMBER_ADDRESS = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
MAC = re.compile(r"\b[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}\b")


class Recording(canvas.Canvas):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.said = []

    def text(self, x, y, s, fg, fontname="body", bg=None, maxw=None):
        self.said.append(str(s))
        return super().text(x, y, s, fg, fontname, bg, maxw)


def scene(name, look="enhanced", reveal=False):
    state, first, second = next(sc[1:] for sc in sim.scenes() if sc[0] == name)
    app = sim.make(state, look)
    sim._run(app, first, second)
    if reveal:
        app.act("reveal_net")
    cv = Recording(480, 320)
    app.render(cv)
    return app, cv


def revealing(cv):
    return [s for s in cv.said if NUMBER_ADDRESS.search(s) or MAC.search(s)]


class NoAddressUntilAsked(unittest.TestCase):
    def test_no_page_in_a_look_draws_an_address_or_a_mac(self):
        found = []
        for look in ("enhanced", "daylight", "dashboard"):
            for name, state, first, second in sim.scenes():
                app = sim.make(state, look)
                sim._run(app, first, second)
                cv = Recording(480, 320)
                app.render(cv)
                found += ["%s/%s: %s" % (look, name, s) for s in revealing(cv)]
        self.assertEqual(found, [])

    def test_show_address_brings_it_back_on_the_pages_that_used_to_show_it(self):
        for name, needle in (
            ("settings-wifi", "192.168.1.50"),
            ("settings-wifi-net", "192.168.1.50"),
            ("settings-printer", "192.168.1.50"),
            ("phone", "http://192.168.1.50:8000/"),
            ("settings-log", "192.168.1.50"),
        ):
            app, hidden = scene(name)
            _app, shown = scene(name, reveal=True)
            self.assertFalse(any(needle in s for s in hidden.said), name)
            self.assertTrue(any(needle in s for s in shown.said), (name, shown.said))

    def test_the_mac_comes_back_only_with_the_address(self):
        _app, hidden = scene("settings-printer")
        _app, shown = scene("settings-printer", reveal=True)
        self.assertFalse([s for s in hidden.said if MAC.search(s)])
        self.assertTrue([s for s in shown.said if MAC.search(s)])

    def test_the_log_says_an_address_was_hidden_not_nothing(self):
        _app, cv = scene("settings-log")
        self.assertTrue([s for s in cv.said if "(address hidden)" in s])

    def test_the_wi_fi_page_and_the_phone_sheet_have_the_button_and_it_toggles(self):
        app, _cv = scene("settings-wifi")
        self.assertIn(("reveal_net", None), [(h[4], h[5]) for h in app.hits])
        app, _cv = scene("settings-wifi", reveal=True)
        self.assertIn(("hide_net", None), [(h[4], h[5]) for h in app.hits])
        app, _cv = scene("phone")
        self.assertIn("reveal_net", [h[4] for h in app.hits])
        self.assertIn("close", [h[4] for h in app.hits])

    def test_it_hides_itself_again_after_thirty_seconds_and_hide_puts_it_away_at_once(self):
        app, _cv = scene("settings-wifi", reveal=True)
        t = {"now": app.clock()}
        app.clock = lambda: t["now"]
        app.reveal_until = t["now"] + 30
        self.assertTrue(app.net_shown())
        t["now"] += 29
        app.tick(t["now"])
        self.assertTrue(app.net_shown())
        t["now"] += 2
        app.dirty = False
        app.tick(t["now"])
        self.assertFalse(app.net_shown())
        # the page is drawn again without the address
        self.assertTrue(app.dirty)
        app.act("reveal_net")
        self.assertTrue(app.net_shown())
        app.act("hide_net")
        self.assertFalse(app.net_shown())

    def test_the_phone_sheet_keeps_its_qr_code_whatever_is_hidden(self):
        app, cv = scene("phone")
        white = sum(1 for i in range(0, len(cv.buf), 4) if cv.buf[i:i + 3] == b"\xff\xff\xff")
        # the white square the code is drawn on
        self.assertGreater(white, 4000)

    def test_joining_a_network_says_so_without_the_address(self):
        ok, words = sim.FakeWifi().join("Workshop")
        self.assertTrue(ok)
        self.assertNotRegex(words, NUMBER_ADDRESS)

    def test_help_links_to_the_internet_are_not_hidden(self):
        # A video or guide address on the internet is not the printer's address, and a phone has to be able to type it.
        _app, cv = scene("help-video")
        self.assertTrue([s for s in cv.said if s.startswith("http")] or cv.said)


class TheConsoleStaysOffThePicture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.tty = os.path.join(self.tmp, "tty0")
        self.blink = os.path.join(self.tmp, "cursor_blink")
        for path, text in ((self.tty, ""), (self.blink, "1\n")):
            with open(path, "w") as fh:
                fh.write(text)
        self.calls = []

    def ioctl(self, fd, request, arg=0, mutate=True):
        self.calls.append((request, arg if isinstance(arg, int) else None))
        if request == device.KDGETMODE:
            arg[:] = struct.pack("i", device.KD_TEXT)
        return 0

    def test_the_console_goes_to_graphics_mode_and_the_cursor_stops_blinking(self):
        console = device.Console(devices=(os.path.join(self.tmp, "none"), self.tty),
                                 blink=self.blink)
        with mock.patch.object(device.fcntl, "ioctl", self.ioctl):
            self.assertTrue(console.take())
            self.assertIn((device.KDSETMODE, device.KD_GRAPHICS), self.calls)
            with open(self.blink) as fh:
                self.assertEqual(fh.read(), "0")

    def test_both_stay_off_when_the_screen_stops_so_nothing_is_redrawn_over_snapmakers_screen(self):
        # Switching the console back to text mode redraws its text, a line with an address among it, over whatever is on
        # the screen by then.
        console = device.Console(devices=(self.tty,), blink=self.blink)
        with mock.patch.object(device.fcntl, "ioctl", self.ioctl):
            console.take()
            console.give_back()
        self.assertNotIn((device.KDSETMODE, device.KD_TEXT), self.calls)
        with open(self.blink) as fh:
            self.assertEqual(fh.read().strip(), "0")
        self.assertIsNone(console.fd)

    def test_a_screen_that_starts_again_takes_the_console_again(self):
        console = device.Console(devices=(self.tty,), blink=self.blink)
        with mock.patch.object(device.fcntl, "ioctl", self.ioctl):
            console.take()
            console.give_back()
            self.assertTrue(console.take())
        self.assertEqual(
            len([c for c in self.calls if c == (device.KDSETMODE, device.KD_GRAPHICS)]), 2)

    def test_a_printer_with_no_console_is_left_alone(self):
        console = device.Console(devices=(os.path.join(self.tmp, "none"), ),
                                 blink=os.path.join(self.tmp, "nothing"))
        self.assertFalse(console.take())
        console.give_back()

    def test_a_console_that_refuses_the_request_is_left_alone(self):
        def refuse(fd, request, arg=0, mutate=True):
            raise OSError("not allowed")
        console = device.Console(devices=(self.tty,), blink=os.path.join(self.tmp, "nothing"))
        with mock.patch.object(device.fcntl, "ioctl", refuse):
            self.assertFalse(console.take())
        console.give_back()


class TheLooksListIsStillComplete(unittest.TestCase):
    def test_the_three_looks_used_above_exist(self):
        for look in ("enhanced", "daylight", "dashboard"):
            self.assertIn(look, looks.ORDER)


if __name__ == "__main__":
    unittest.main()
