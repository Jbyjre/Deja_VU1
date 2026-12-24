"""
The look maker for Deja Vu1's screen on the printer (backend/screen_looks.py): a look is checked the way the screen
checks it, drawn by the screen's own code, kept, and sent to the printer's looks folder through Moonraker's upload.
Checked against tests/fake_moonraker.py.

    python3 -m unittest tests.test_screen_looks
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import mock_moonraker              # noqa: E402
import screen_looks                # noqa: E402
import watch_only                  # noqa: E402
from dvscreen import looks as dv_looks   # noqa: E402
from dvscreen import ui as dv_ui         # noqa: E402
from dvscreen import sim as dv_sim       # noqa: E402
from test_real_printer import RealPrinterAPI   # noqa: E402
from test_api import APITestCase               # noqa: E402
import app as dv_app                           # noqa: E402
import on_printer                              # noqa: E402

PNG_START = b"\x89PNG\r\n\x1a\n"


class TempFolder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dv-looks-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        patcher = mock.patch.object(screen_looks, "folder", lambda: self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)


class CheckingCase(unittest.TestCase):
    def test_a_bad_value_falls_back_to_the_base_look(self):
        lk = dv_looks.clean({
            "base": "workshop", "accent": "red", "text": "#00ff00", "layout": "huge",
            "panel_alpha": "lots", "radius": 99, "label": "  My   shop  ", "evil": "<script>"
        })
        self.assertEqual(lk["accent"], dv_looks.BUILTIN["workshop"]["accent"])
        self.assertEqual(lk["text"], "#00FF00")
        self.assertEqual(lk["layout"], "dense")
        self.assertEqual(lk["panel_alpha"], 1.0)
        self.assertEqual(lk["radius"], 24)
        self.assertEqual(lk["label"], "My shop")
        self.assertNotIn("evil", lk)

    def test_a_file_with_a_string_radius_no_longer_breaks_the_screen(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        with open(os.path.join(folder, "odd.json"), "w") as fh:
            json.dump({"radius": "round", "label": "Odd"}, fh)
        app = dv_sim.make()
        app.custom_looks = folder
        app.act("nav", "settings")                      # the screen re-reads its looks folder here
        self.assertIn("custom-odd", app.looks)
        self.assertEqual(app.looks["custom-odd"]["radius"], dv_looks.BUILTIN["glass"]["radius"])
        app.settings.set("look", "custom-odd")
        from dvscreen import canvas
        app.render(canvas.Canvas(480, 320))             # draws without an exception

    def test_the_preview_is_the_screen_drawn_with_the_look(self):
        for scene, _label in screen_looks.SCENES:
            png = screen_looks.preview({"base": "daylight", "accent": "#AA00FF"}, scene)
            self.assertTrue(png.startswith(PNG_START), scene)
        self.assertTrue(screen_looks.preview("not a look", "nowhere").startswith(PNG_START))

    def test_contrast_is_advice_and_says_why(self):
        notes = screen_looks.advice({"base": "daylight", "muted": "#E0E0E0"})
        self.assertEqual([n["key"] for n in notes], ["muted"])
        self.assertIn("hard to read", notes[0]["text"])
        for key in dv_looks.ORDER:
            self.assertEqual(screen_looks.advice(dv_looks.BUILTIN[key]), [], key)


class KeepingCase(TempFolder):
    def test_a_look_is_kept_under_a_name_from_its_label_and_can_be_replaced(self):
        first = screen_looks.save({
            "base": "big", "label": "Night shift", "accent": "#FF00AA", "muted": "#222222"
        })
        self.assertEqual(first["id"], "night-shift")
        self.assertTrue(first["advice"])                # hard-to-read text still saves
        second = screen_looks.save({"base": "big", "label": "Night shift"})
        self.assertEqual(second["id"], "night-shift-2")
        screen_looks.save({"base": "glass", "label": "Changed"}, "night-shift")
        mine = {e["id"]: e["look"] for e in screen_looks.mine()}
        self.assertEqual(mine["night-shift"]["label"], "Changed")
        self.assertEqual(sorted(mine), ["night-shift", "night-shift-2"])

    def test_the_screen_reads_what_was_kept(self):
        screen_looks.save({"base": "workshop", "label": "Garage", "accent": "#00C2FF"})
        found = dv_looks.load_custom(self.dir)
        self.assertEqual(found["custom-garage"]["accent"], "#00C2FF")

    def test_the_screen_holds_twelve_of_your_own(self):
        for i in range(screen_looks.MAX):
            screen_looks.save({"label": "Look %d" % i})
        with self.assertRaises(ValueError):
            screen_looks.save({"label": "One more"})

    def test_names_outside_the_folder_are_refused(self):
        for bad in ("../secret", "a/b", "", None, "X" * 40):
            with self.assertRaises(ValueError):
                screen_looks.delete(bad)
        with self.assertRaises(ValueError):
            screen_looks.check_printer_name("../printer.cfg")
        self.assertEqual(screen_looks.check_printer_name("garage.json"), "garage.json")


class OnThePrinterCase(unittest.TestCase):
    def test_on_the_printer_a_look_goes_straight_to_the_screens_folder(self):
        with mock.patch.dict(os.environ, {"DEJAVU_ON_PRINTER": "1"}):
            self.assertEqual(screen_looks.folder(), screen_looks.PRINTER_FOLDER)
            self.assertEqual(screen_looks.where(), "printer")
        with mock.patch.dict(os.environ, {"DEJAVU_ON_PRINTER": ""}):
            self.assertEqual(screen_looks.where(), "computer")


class SendingCase(RealPrinterAPI):
    def setUp(self):
        super().setUp()
        self.dir = tempfile.mkdtemp(prefix="dv-looks-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        patcher = mock.patch.object(screen_looks, "folder", lambda: self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        watch_only.reset()
        self.addCleanup(watch_only.reset)

    def test_send_keeps_the_look_in_the_printers_database_and_lists_it(self):
        status, kept = self.request("/api/screen-looks/save",
                                    {"look": {"base": "big", "label": "Garage"}})
        self.assertEqual(status, 200, kept)
        status, sent = self.request("/api/screen-looks/send?printer=" + self.pid,
                                    {"id": kept["id"]})
        self.assertEqual((status, sent), (200, {"sent": "garage.json"}))
        # a stock U1 refuses uploads to its settings folder
        self.assertEqual(self.fake.config_files, {})
        data = json.loads(self.fake.database["dejavu1"]["looks"]["garage.json"])
        self.assertEqual(data["label"], "Garage")
        self.assertEqual(dv_looks.clean(data)["layout"], "big")
        status, listed = self.request("/api/screen-looks/printer?printer=" + self.pid)
        self.assertEqual(listed["files"], ["garage.json"])
        status, gone = self.request("/api/screen-looks/printer-delete?printer=" + self.pid,
                                    {"name": "garage.json"})
        self.assertEqual(gone, {"removed": "garage.json"})
        self.assertEqual(
            self.request("/api/screen-looks/printer?printer=" + self.pid)[1]["files"], [])

    def test_a_look_on_an_unlocked_printer_from_an_older_copy_is_listed_and_removed(self):
        # Extended firmware or Fluidd's flag unlocks the settings folder; an older Deja Vu1 put looks there as files.
        self.fake.config_writable = True
        self.fake.config_files["dejavu1/looks/old.json"] = b"{}"
        status, listed = self.request("/api/screen-looks/printer?printer=" + self.pid)
        self.assertIn("old.json", listed.get("files", []), listed)

    def test_a_refused_keep_is_said_in_words(self):
        self.fake.database["moonraker"] = {}
        screen_looks.save({"label": "Garage"})
        with mock.patch("moonraker_files.DB_NAMESPACE", "moonraker"):
            with mock_moonraker.selection_only(self.pid):
                with self.assertRaises(Exception) as caught:
                    mock_moonraker.send_screen_look(*screen_looks.file_for_printer("garage"))
        self.assertIn("didn't keep the look", str(caught.exception))

    def test_watch_only_sends_nothing(self):
        watch_only.set_on(True)
        screen_looks.save({"label": "Garage"})
        status, _body = self.request("/api/screen-looks/send?printer=" + self.pid, {"id": "garage"})
        self.assertNotEqual(status, 200)
        self.assertEqual(self.fake.database, {})


class NoPrinterCase(TempFolder):
    def test_without_a_printer_send_invents_nothing_and_a_demo_printer_keeps_nothing(self):
        mock_moonraker.reset_all()
        self.addCleanup(mock_moonraker.reset_all)
        screen_looks.save({"label": "Garage"})
        self.assertEqual(mock_moonraker.send_screen_look(*screen_looks.file_for_printer("garage")),
                         {"sent": "garage.json", "demo": True})
        self.assertEqual(mock_moonraker.screen_looks_on_printer(), {"files": [], "demo": True})

    def test_the_screen_settings_page_shows_a_new_look_without_a_restart(self):
        app = dv_ui.App(dv_sim.FakeClient(),
                        dv_sim.settings.Settings(None),
                        custom_looks=self.dir,
                        run_async=False)
        self.assertNotIn("custom-garage", app.looks)
        screen_looks.save({"label": "Garage"})
        app.act("nav", "settings")
        self.assertIn("custom-garage", app.looks)


class InstallCase(unittest.TestCase):
    """The Install button opens a window that runs onprinter/install-from-computer.py; ssh asks the password there."""

    def setUp(self):
        self.calls = []
        self.popen = lambda argv, **kw: self.calls.append((argv, kw))

    def run_for(self, platform, terminals=("ssh", "xterm"), mode="try", phone=True):
        which = lambda name: "/usr/bin/" + name if name in terminals else None
        return on_printer.open_installer(
            "192.168.1.60", mode, phone, platform=platform, popen=self.popen, which=which
        )

    def test_windows_opens_a_console_window_with_the_address_and_waits_at_the_end(self):
        got = self.run_for("win32")
        self.assertTrue(got["opened"])
        argv, kw = self.calls[0]
        self.assertEqual(argv[1:], [on_printer.INSTALLER, "192.168.1.60", "try", "pause"])
        self.assertIn("creationflags", kw)

    def test_linux_uses_a_terminal_and_keeps_no_phone_when_asked(self):
        got = self.run_for("linux", mode="keep", phone=False)
        self.assertTrue(got["opened"])
        self.assertEqual(self.calls[0][0][:2], ["xterm", "-e"])
        self.assertEqual(self.calls[0][0][-3:], ["keep", "nophone", "pause"])
        self.assertIn("nophone", got["command"])

    def test_macos_opens_terminal_with_a_file_that_removes_itself(self):
        got = self.run_for("darwin")
        self.assertTrue(got["opened"])
        argv = self.calls[0][0]
        self.assertEqual(argv[:3], ["open", "-a", "Terminal"])
        with open(argv[3], encoding="utf-8") as fh:
            text = fh.read()
        os.remove(argv[3])
        self.assertIn("rm -f", text)
        self.assertIn("192.168.1.60 try pause", text)

    def test_no_window_or_no_ssh_gives_the_command_to_copy(self):
        got = self.run_for("linux", terminals=("ssh",))
        self.assertEqual((got["opened"], got["reason"]), (False, "no_window"))
        got = self.run_for("linux", terminals=())
        self.assertEqual((got["opened"], got["reason"]), (False, "no_ssh"))
        self.assertEqual(got["command"],
                         "python3 onprinter/install-from-computer.py 192.168.1.60 try")
        self.assertEqual(self.calls, [])

    def test_a_bad_address_or_mode_opens_nothing(self):
        for address, mode in (("-oProxyCommand=x", "try"), ("1.2.3.4;rm -rf /", "try"), ("", "try"),
                              ("192.168.1.60", "format"), ("192.168.1.60", "check; reboot")):
            with self.assertRaises(ValueError):
                on_printer.open_installer(address, mode, popen=self.popen, which=lambda n: "/x")
        self.assertEqual(self.calls, [])

    def test_on_the_printer_itself_there_is_nothing_to_install(self):
        with mock.patch.object(on_printer, "active", return_value=True):
            with self.assertRaises(ValueError):
                on_printer.open_installer(
                    "192.168.1.60", "try", popen=self.popen, which=lambda n: "/x"
                )


class InstallRouteCase(APITestCase):
    def test_another_device_cannot_open_the_window(self):
        with mock.patch.object(dv_app.DejaVuHandler, "_this_computer", return_value=False), \
                mock.patch.object(on_printer, "open_installer") as opened:
            status, body = self.post("/api/on-printer/install",
                                     {"address": "192.168.1.60", "mode": "try"})
            self.assertEqual(status, 403)
            self.assertTrue(body["this_computer_only"])
            opened.assert_not_called()
            status, body = self.get("/api/on-printer/install")
            self.assertEqual(status, 200)
            self.assertFalse(body["here"])

    def test_this_computer_gets_the_answer_and_a_bad_address_is_refused_in_words(self):
        with mock.patch.object(on_printer,
                               "open_installer",
                               return_value={"opened": True, "command": "x"}) as opened:
            status, body = self.post("/api/on-printer/install",
                                     {"address": "192.168.1.60", "mode": "keep", "phone": False})
            self.assertEqual((status, body["opened"]), (200, True))
            opened.assert_called_once_with("192.168.1.60", "keep", False)
        status, body = self.post("/api/on-printer/install", {"address": "a;b", "mode": "try"})
        self.assertEqual(status, 400)
        self.assertIn("address", body["error"])


if __name__ == "__main__":
    unittest.main()
