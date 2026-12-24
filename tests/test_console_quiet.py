"""
The printer's text console stays off the screen, so no line it writes (the address a router handed out, a driver notice)
lands on Snapmaker's screen: onprinter/scripts/console-quiet.sh against a stand-in /sys and /dev/vcs, and the places that
run it (the start and stop scripts, the start-up file and the install check). The stand-in for Snapmaker's screen is tested
in tests/test_onprinter_screen.py (StandInCase) and the screen program's own part in tests/test_screen_private.py. Checked
with the real scripts against temporary folders.
The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).

    python3 -m unittest tests.test_console_quiet
"""

import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPTS = os.path.join(ROOT, "onprinter", "scripts")
QUIET = os.path.join(SCRIPTS, "console-quiet.sh")
INSTALL_SH = os.path.join(SCRIPTS, "install.sh")
HAS_SH = os.name != "nt" and bool(shutil.which("sh"))


def write(path, text):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    with open(path, "w") as fh:
        fh.write(text)


def read(path):
    with open(path) as fh:
        return fh.read()


class FakePrinter:
    """The parts of /sys and /dev the script reads: a dummy console and the frame buffer one that draws on the screen,
    the cursor's blink switch, and the text the console holds."""

    def __init__(self, root, drawing=True, text="Starting network"):
        self.vt = os.path.join(root, "vtconsole")
        self.fb = os.path.join(root, "fbcon")
        self.vcs = os.path.join(root, "vcs")
        write(os.path.join(self.vt, "vtcon0", "name"), "(S) dummy device\n")
        write(os.path.join(self.vt, "vtcon0", "bind"), "1\n")
        write(os.path.join(self.vt, "vtcon1", "name"), "(M) frame buffer device\n")
        write(os.path.join(self.vt, "vtcon1", "bind"), "1\n" if drawing else "0\n")
        write(os.path.join(self.fb, "cursor_blink"), "1\n")
        write(self.vcs, text)

    def env(self):
        return dict(
            os.environ, DEJAVU_VTCON_DIR=self.vt, DEJAVU_FBCON_DIR=self.fb, DEJAVU_VCS=self.vcs
        )

    def bound(self, n):
        return read(os.path.join(self.vt, "vtcon%d" % n, "bind")).strip()

    def blink(self):
        return read(os.path.join(self.fb, "cursor_blink")).strip()


def run(args, env, timeout=60):
    done = subprocess.run(args,
                          env=env,
                          timeout=timeout,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,
                          universal_newlines=True)
    return done.returncode, done.stdout


@unittest.skipUnless(HAS_SH, "the script is for the printer's shell")
class SwitchingTheConsoleOff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.printer = FakePrinter(self.tmp)

    def quiet(self, *args, **kw):
        return run(["sh", QUIET] + list(args), kw.get("env") or self.printer.env())

    def test_the_console_that_draws_on_the_screen_goes_off_and_the_cursor_stops_blinking(self):
        self.assertEqual(self.quiet(), (0, ""))
        self.assertEqual(self.printer.bound(1), "0")
        self.assertEqual(self.printer.blink(), "0")

    def test_the_other_console_is_left_alone(self):
        self.quiet()
        self.assertEqual(self.printer.bound(0), "1")

    def test_every_frame_buffer_console_goes_off(self):
        write(os.path.join(self.printer.vt, "vtcon2", "name"), "(M) frame buffer device\n")
        write(os.path.join(self.printer.vt, "vtcon2", "bind"), "1\n")
        self.quiet()
        self.assertEqual(read(os.path.join(self.printer.vt, "vtcon2", "bind")).strip(), "0")
        self.assertEqual(self.printer.bound(1), "0")

    def test_running_it_again_changes_nothing_more(self):
        self.quiet()
        self.assertEqual(self.quiet(), (0, ""))
        self.assertEqual((self.printer.bound(0), self.printer.bound(1), self.printer.blink()),
                         ("1", "0", "0"))

    def test_a_console_that_is_already_off_stays_off(self):
        printer = FakePrinter(os.path.join(self.tmp, "second"), drawing=False)
        self.assertEqual(run(["sh", QUIET], printer.env()), (0, ""))
        self.assertEqual(printer.bound(1), "0")

    def test_a_printer_without_a_console_is_left_alone_and_the_script_says_nothing(self):
        env = dict(os.environ,
                   DEJAVU_VTCON_DIR=os.path.join(self.tmp, "none", "vt"),
                   DEJAVU_FBCON_DIR=os.path.join(self.tmp, "none", "fb"),
                   DEJAVU_VCS=os.path.join(self.tmp, "none", "vcs"))
        for args in ((), ("check",)):
            self.assertEqual(self.quiet(*args, env=env), (0, ""))


@unittest.skipUnless(HAS_SH, "the script is for the printer's shell")
class WhatTheCheckLineSays(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def check(self, **kw):
        printer = FakePrinter(self.tmp, **kw)
        out = run(["sh", QUIET, "check"], printer.env())
        return printer, out

    def test_a_console_drawing_with_an_address_in_it_says_both(self):
        printer, (code,
                  out) = self.check(text="udhcpc: lease of 192.168.1.50 obtained from 192.168.1.1")
        self.assertEqual(code, 0)
        self.assertIn("is drawing on the screen and holds a line with a network address", out)
        self.assertIn("bottom left of Snapmaker's screen", out)
        self.assertEqual(printer.bound(1), "1", "a check changes nothing")

    def test_the_address_itself_is_never_printed(self):
        _printer, (_code, out) = self.check(text="lease of 192.168.1.50 obtained")
        self.assertNotIn("192.168", out)

    def test_a_console_that_is_off_and_holds_no_address_says_so(self):
        _printer, (_code, out) = self.check(drawing=False, text="Starting network")
        self.assertEqual(out.strip(),
                         "the printer's text console is switched off and holds no network address")

    def test_a_version_number_is_not_an_address(self):
        _printer, (_code, out) = self.check(text="Linux version 5.10.160 (builder) #1 SMP")
        self.assertIn("holds no network address", out)

    def test_text_that_cannot_be_read_is_not_guessed_at(self):
        printer = FakePrinter(self.tmp)
        os.remove(printer.vcs)
        code, out = run(["sh", QUIET, "check"], printer.env())
        self.assertEqual((code, out.strip()),
                         (0, "the printer's text console is drawing on the screen"))

    def test_an_address_is_reported_even_where_the_console_cannot_be_found(self):
        printer = FakePrinter(self.tmp, text="lease of 10.0.0.7 obtained")
        shutil.rmtree(printer.vt)
        _code, out = run(["sh", QUIET, "check"], printer.env())
        self.assertTrue(
            out.startswith("the printer's text console holds a line with a network address"), out)


@unittest.skipUnless(HAS_SH, "the installer is a printer shell script")
class WhereItRuns(unittest.TestCase):
    """The start-up file and the install check, with the real install.sh against a temporary folder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dir = os.path.join(self.tmp, "dejavu1")
        self.scripts = os.path.join(self.dir, "onprinter", "scripts")
        for name in ("stop.sh", "start.sh", "phone-page.sh"):
            write(os.path.join(self.scripts, name), "true\n")
        shutil.copy(QUIET, os.path.join(self.scripts, "console-quiet.sh"))
        self.printer = FakePrinter(self.tmp, text="lease of 192.168.1.50 obtained")
        self.boot = os.path.join(self.tmp, "S99dejavu1")
        self.env = dict(self.printer.env(),
                        DEJAVU_DIR=self.dir,
                        DEJAVU_BOOT_FILE=self.boot,
                        DEJAVU_OEM_DEBUG=os.path.join(self.tmp, "oem-debug"),
                        DEJAVU_FLAG=os.path.join(self.tmp, "flag"),
                        DEJAVU_HEARTBEAT=os.path.join(self.tmp, "heart"))

    def install(self, *args):
        return run(["sh", INSTALL_SH] + list(args), self.env)

    def test_the_start_up_file_switches_the_console_off_before_its_pause(self):
        self.install("stay")
        text = read(self.boot)
        quiet = "%s/onprinter/scripts/console-quiet.sh" % self.dir
        self.assertIn(quiet, text)
        self.assertLess(text.index(quiet), text.index("sleep 20"))
        self.assertEqual(
            subprocess.run(["sh", "-n", self.boot]).returncode, 0, "the file must be valid shell")

    def test_stay_switches_the_console_off_at_once_and_leaves_the_screen_alone(self):
        self.assertEqual(self.printer.bound(1), "1")
        code, out = self.install("stay")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.printer.bound(1), "0")

    def test_the_check_says_what_the_console_is_doing_and_changes_nothing(self):
        _code, out = self.install("check")
        self.assertIn(
            "note  the printer's text console is drawing on the screen and holds a line with a "
            "network address",
            out)
        self.assertNotIn("192.168.1.50", out)
        self.assertEqual(self.printer.bound(1), "1")

    def test_files_from_an_earlier_version_without_the_script_still_install_and_check(self):
        os.remove(os.path.join(self.scripts, "console-quiet.sh"))
        code, out = self.install("stay")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.printer.bound(1), "1")
        self.assertNotIn("text console", self.install("check")[1])


class EveryWayBackSwitchesItOff(unittest.TestCase):
    """stop.sh and start.sh act on the printer's real processes and mounts, so they are read as text. The stand-in for
    Snapmaker's screen runs here for real in tests/test_onprinter_screen.py."""

    def text(self, name):
        return read(os.path.join(SCRIPTS, name))

    def test_stop_switches_the_console_off_before_snapmakers_screen_can_come_back(self):
        text = self.text("stop.sh")
        self.assertIn("console-quiet.sh", text)
        self.assertLess(text.index("\nstop_screens\n"), text.index("console-quiet.sh"))
        self.assertLess(text.index("console-quiet.sh"), text.index('umount "$GUI"'))

    def test_start_switches_it_off_once_the_stand_in_is_in_place(self):
        text = self.text("start.sh")
        self.assertIn("console-quiet.sh", text)
        self.assertLess(text.index('mount --bind "$LAUNCHER" "$GUI"'),
                        text.index("console-quiet.sh"))
        self.assertLess(text.index("console-quiet.sh"),
                        text.index('detach "$SCRIPTS/screen-keeper.sh"'))

    def test_a_missing_script_never_stops_a_way_back(self):
        for name in ("stop.sh", "start.sh", "gui-launcher.sh"):
            ran = [
                line for line in self.text(name).splitlines()
                if ("console-quiet.sh" in line or '"$QUIET"' in line) and "sh " in line
                and "=" not in line.split("sh ")[0]
            ]
            self.assertTrue(ran, "%s never runs the script" % name)
            for line in ran:
                self.assertTrue(line.strip().startswith("[ -f "),
                                "%s runs it without checking it is there: %s" % (name, line))

    @unittest.skipUnless(HAS_SH, "the scripts are for the printer's shell")
    def test_every_printer_script_is_valid_shell(self):
        names = sorted(n for n in os.listdir(SCRIPTS) if n.endswith(".sh"))
        self.assertIn("console-quiet.sh", names)
        for name in names:
            self.assertEqual(
                subprocess.run(["sh", "-n", os.path.join(SCRIPTS, name)]).returncode, 0, name)

    @unittest.skipIf(os.name == "nt", "file modes are not kept on Windows")
    def test_the_script_is_runnable(self):
        self.assertTrue(os.stat(QUIET).st_mode & 0o100)


if __name__ == "__main__":
    unittest.main()
