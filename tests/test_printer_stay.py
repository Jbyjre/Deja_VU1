"""
Deja Vu1 staying on the printer: after a restart of the U1 the screen comes back by itself, and the printer's own copy of the
app can say what a restart will do and change it without a computer (backend/on_printer.py, onprinter/scripts/install.sh
`stay` and `leave`, POST /api/on-printer/stay). Checked with the real script against temporary folders and with stand-in
programs. The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).

    python3 -m unittest tests.test_printer_stay
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, HERE)

import on_printer                              # noqa: E402
from test_api import APITestCase               # noqa: E402

INSTALL_SH = os.path.join(ROOT, "onprinter", "scripts", "install.sh")
HAS_SH = os.name != "nt" and bool(shutil.which("sh"))


@unittest.skipUnless(HAS_SH, "the installer is a printer shell script")
class InstallStayCase(unittest.TestCase):
    """`install.sh stay` and `leave` change only the start-up file; the screen on show is not touched."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dir = os.path.join(self.tmp, "dejavu1")
        scripts = os.path.join(self.dir, "onprinter", "scripts")
        os.makedirs(scripts)
        self.ran = os.path.join(self.tmp, "ran")
        for name in ("stop.sh", "start.sh", "phone-page.sh"):
            with open(os.path.join(scripts, name), "w") as fh:
                fh.write("echo %s >> '%s'\n" % (name, self.ran))
        self.boot = os.path.join(self.tmp, "S99dejavu1")
        self.oem = os.path.join(self.tmp, "oem-debug")
        self.env = dict(os.environ,
                        DEJAVU_DIR=self.dir,
                        DEJAVU_BOOT_FILE=self.boot,
                        DEJAVU_OEM_DEBUG=self.oem,
                        DEJAVU_FLAG=os.path.join(self.tmp, "flag"),
                        DEJAVU_HEARTBEAT=os.path.join(self.tmp, "heart"))

    def run_install(self, *args):
        done = subprocess.run(["sh", INSTALL_SH] + list(args),
                              env=self.env,
                              timeout=60,
                              stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,
                              universal_newlines=True)
        return done.returncode, done.stdout

    def ran_scripts(self):
        if not os.path.exists(self.ran):
            return []
        with open(self.ran) as fh:
            return fh.read().split()

    def test_stay_puts_the_start_up_file_in_place_and_leaves_the_screen_alone(self):
        code, out = self.run_install("stay")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(self.boot))
        self.assertTrue(
            os.stat(self.boot).st_mode & stat.S_IXUSR, "the start-up file must be executable")
        self.assertTrue(os.path.exists(self.oem),
                        "the printer keeps its own changes only with this file")
        self.assertIn("starts after every restart", out)
        self.assertIn("After a restart: Deja Vu1's screen.", out)
        self.assertEqual(self.ran_scripts(), [], "no script may start or stop the screen")
        self.assertTrue(os.path.exists(os.path.join(self.dir, "phone-page.on")))

    def test_the_start_up_file_starts_the_screen_after_a_pause_and_stops_it_with_the_printer(self):
        self.run_install("stay")
        with open(self.boot) as fh:
            text = fh.read()
        self.assertIn("%s/onprinter/scripts/start.sh" % self.dir, text)
        self.assertIn("%s/onprinter/scripts/stop.sh" % self.dir, text)
        self.assertIn("sleep 20", text)
        self.assertEqual(
            subprocess.run(["sh", "-n", self.boot]).returncode, 0, "the file must be valid shell")

    def test_leave_takes_the_start_up_file_away_and_changes_nothing_else(self):
        self.run_install("stay")
        code, out = self.run_install("leave")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.boot))
        self.assertTrue(os.path.exists(self.oem),
                        "the printer's own persistence file is not ours to remove")
        self.assertTrue(os.path.isdir(self.dir), "the files stay for next time")
        self.assertIn("After a restart: Snapmaker's screen.", out)
        self.assertEqual(self.ran_scripts(), [])

    def test_a_printer_that_may_not_keep_the_file_is_told_so_not_promised(self):
        self.env["DEJAVU_OEM_DEBUG"] = os.path.join(self.tmp, "no", "such", "folder", ".debug")
        code, out = self.run_install("stay")
        self.assertEqual(code, 0)
        self.assertIn("couldn't create", out)
        self.assertIn("Not sure", out)
        self.assertIn("After a restart: Snapmaker's screen.", out)
        self.assertNotIn("starts after every restart", out)

    def test_without_the_screen_files_nothing_is_written(self):
        os.remove(os.path.join(self.dir, "onprinter", "scripts", "start.sh"))
        code, out = self.run_install("stay")
        self.assertEqual(code, 1)
        self.assertIn("nothing to start", out)
        self.assertFalse(os.path.exists(self.boot))

    def test_check_reads_the_same_two_facts(self):
        open(self.boot, "w").close()
        os.chmod(self.boot, 0o755)
        code, out = self.run_install("check")
        self.assertIn("After a restart: Snapmaker's screen.", out,
                      "a start-up file the printer would not keep promises nothing")
        open(self.oem, "w").close()
        code, out = self.run_install("check")
        self.assertIn("After a restart: Deja Vu1's screen.", out)

    def test_an_unknown_word_lists_every_mode(self):
        code, out = self.run_install("format")
        self.assertEqual(code, 2)
        self.assertIn("stay", out)
        self.assertIn("leave", out)


class PrinterSideCase(unittest.TestCase):
    """What the app on the printer reports and does."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.mounts = os.path.join(self.tmp, "mounts")
        self.set_mount(True)
        for name, value in (
            ("FLAG", os.path.join(self.tmp, "flag")),
            ("BOOT_FILE", os.path.join(self.tmp, "S99")),
            ("OEM_FILE", os.path.join(self.tmp, "oem")),
            ("TROUBLE_LOG", os.path.join(self.tmp, "trouble.log")),
        ):
            patcher = mock.patch.object(on_printer, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = mock.patch.dict(os.environ, {"DEJAVU_ON_PRINTER": "1"})
        env.start()
        self.addCleanup(env.stop)

    def set_mount(self, on):
        with open(self.mounts, "w") as fh:
            fh.write("/dev/x /usr/bin/gui ext4 ro 0 0\n" if on else "")

    def make_boot(self, with_oem=True):
        with open(on_printer.BOOT_FILE, "w") as fh:
            fh.write("#!/bin/sh\n")
        os.chmod(on_printer.BOOT_FILE, 0o755)
        if with_oem:
            open(on_printer.OEM_FILE, "w").close()

    def test_a_restart_starts_deja_vu1_only_when_both_facts_hold(self):
        self.assertEqual(on_printer.persistence(),
                         {"stays": False, "boot_file": False, "printer_keeps": False})
        self.make_boot(with_oem=False)
        got = on_printer.persistence()
        self.assertEqual((got["stays"], got["boot_file"], got["printer_keeps"]),
                         (False, True, False))
        open(on_printer.OEM_FILE, "w").close()
        self.assertTrue(on_printer.persistence()["stays"])

    @unittest.skipIf(os.name == "nt", "file modes")
    def test_a_start_up_file_that_cannot_run_does_not_count(self):
        self.make_boot()
        os.chmod(on_printer.BOOT_FILE, 0o644)
        if os.geteuid() == 0:
            self.skipTest("root can run any file")
        self.assertFalse(on_printer.persistence()["stays"])

    def test_the_status_says_what_is_on_why_and_what_a_restart_does(self):
        got = on_printer.status(self.mounts)
        self.assertEqual((got["screen"], got["why"], got["stays"], got["last_problem"]),
                         ("deja_vu1", "", False, ""))
        self.assertTrue(got["files"])
        with open(on_printer.FLAG, "w") as fh:
            fh.write("Deja Vu1's screen stopped 3 times in 10 minutes\nsecond line\n")
        with open(on_printer.TROUBLE_LOG, "w") as fh:
            fh.write(
                "2026-12-21 10:00:00  draw: ValueError: old\n\n"
                "2026-12-21 10:05:00  poller: OSError: newer\n\n"
            )
        self.make_boot()
        got = on_printer.status(self.mounts)
        self.assertEqual(got["screen"], "snapmaker")
        self.assertEqual(got["why"], "Deja Vu1's screen stopped 3 times in 10 minutes")
        self.assertEqual(got["last_problem"], "2026-12-21 10:05:00 poller: OSError: newer")
        self.assertTrue(got["stays"])

    def test_off_the_printer_every_answer_is_the_short_one(self):
        with mock.patch.dict(os.environ, {"DEJAVU_ON_PRINTER": ""}):
            self.assertEqual(on_printer.status(self.mounts), {"on_printer": False})
            with self.assertRaises(ValueError):
                on_printer.set_stays(True)

    def test_set_stays_runs_the_install_script_for_this_folder_and_reports_the_new_state(self):
        calls = []

        def run(argv, **kwargs):
            calls.append((argv, kwargs.get("env", {}).get("DEJAVU_DIR")))
            self.make_boot()
            return mock.Mock(
                returncode=0,
                stdout="Checked: Deja Vu1 starts after every restart (start-up file in place, "
                "and the printer keeps it).\nRight now: Snapmaker's screen.\n"
                "After a restart: Deja Vu1's screen.\n  note  something small\n")
        got = on_printer.set_stays(True, run=run)
        self.assertEqual(calls, [(["sh", on_printer.INSTALL_SCRIPT, "stay"], on_printer.ROOT)])
        self.assertTrue(got["stays"])
        self.assertIn("starts after every restart", got["said"])
        self.assertNotIn("Right now", got["said"])
        self.assertEqual(got["notes"], ["something small"])
        on_printer.set_stays(False,
                             run=lambda argv, **k: calls.append(
                                 (argv, None)) or mock.Mock(returncode=0, stdout=""))
        self.assertEqual(calls[-1][0][-1], "leave")

    def test_a_script_that_refuses_is_worded_and_nothing_is_claimed(self):
        with self.assertRaises(ValueError) as why:
            on_printer.set_stays(
                True,
                run=lambda *a, **k: mock.Mock(
                    returncode=1,
                    stdout=
                    "Deja Vu1's screen files are not on this printer, so there is nothing to "
                    "start.\n",
                ),
            )
        self.assertIn("nothing to start", str(why.exception))
        with self.assertRaises(ValueError):
            on_printer.set_stays(True,
                                 run=mock.Mock(side_effect=subprocess.TimeoutExpired("sh", 30)))

    def test_showing_deja_vu1s_screen_on_a_printer_that_has_not_switched_it_on_runs_the_checked_start(
            self):
        self.set_mount(False)
        calls = []

        def run(argv, **kwargs):
            calls.append(argv)
            return mock.Mock(returncode=0, stdout="  ok    running as root\n")
        got = on_printer.switch_screen("deja_vu1", run=run, mounts_path=self.mounts)
        self.assertEqual(calls, [["sh", on_printer.INSTALL_SCRIPT, "try"]])
        self.assertIn("screen", got)

    def test_a_first_start_that_fails_gives_the_printers_reasons(self):
        self.set_mount(False)
        failing = mock.Mock(
            returncode=1,
            stdout="  step  checks\n  NO    no /dev/fb0 screen device\n  NO    only 3 MB free, "
            "50 MB needed\nNothing changed.\n")
        with self.assertRaises(ValueError) as why:
            on_printer.switch_screen("deja_vu1",
                                     run=lambda *a, **k: failing,
                                     mounts_path=self.mounts)
        self.assertIn("didn't start", str(why.exception))
        self.assertIn("no /dev/fb0", str(why.exception))
        self.assertIn("50 MB needed", str(why.exception))

    def test_a_copy_without_the_screen_files_says_so_instead_of_pointing_at_an_installer(self):
        with mock.patch.object(on_printer, "START_SCRIPT", os.path.join(self.tmp, "missing.sh")):
            with self.assertRaises(ValueError) as why:
                on_printer.switch_screen("deja_vu1", mounts_path=self.mounts)
        self.assertNotIn("installer's try step", str(why.exception))
        self.assertIn("newest update", str(why.exception))


class StayRouteCase(APITestCase):
    def test_on_a_computer_the_route_says_where_it_works(self):
        status, body = self.get("/api/on-printer")
        self.assertEqual((status, body), (200, {"on_printer": False}))
        status, body = self.post("/api/on-printer/stay", {"stay": True})
        self.assertEqual(status, 400)
        self.assertIn("runs on the printer itself", body["error"])

    def test_on_the_printer_the_answer_is_the_new_state(self):
        sent = []
        with mock.patch.object(on_printer, "active", return_value=True), mock.patch.object(
            on_printer, "set_stays", side_effect=lambda stay: sent.append(stay) or {"stays": stay}
        ):
            status, body = self.post("/api/on-printer/stay", {"stay": True})
            self.assertEqual((status, body), (200, {"stays": True}))
            status, body = self.post("/api/on-printer/stay", {"stay": False})
            self.assertEqual((status, body), (200, {"stays": False}))
        self.assertEqual(sent, [True, False])


if __name__ == "__main__":
    unittest.main()
