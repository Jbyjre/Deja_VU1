"""
The Printer screen place's setup (backend/screen_setup.py): live checks without a password, one step on the printer with
the password typed on the page, and plain words for every way it can go wrong. A stand-in ssh program plays the printer,
so nothing here needs a printer.
The test uses a stand-in; the feature itself runs on a real U1 (docs/testing.md).

    python3 -m unittest tests.test_screen_setup
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))
sys.path.insert(0, HERE)

import on_printer                   # noqa: E402
import screen_setup                 # noqa: E402
from test_api import APITestCase    # noqa: E402
import app as dv_app                # noqa: E402

SECRET = "pa ss'w\"rd$1"

# The stand-in ssh: asks the askpass helper like ssh does, then answers like the printer's install.sh.
FAKE_SSH = r'''
import os, subprocess, sys
case = os.environ.get("FAKE_CASE", "ok")
want = os.environ.get("FAKE_PASSWORD", "snapmaker")
command = sys.argv[-1]
if case == "refused":
    sys.stderr.write("ssh: connect to host 192.168.1.60 port 22: Connection refused\n"); sys.exit(255)
if case == "unreachable":
    sys.stderr.write("ssh: connect to host 192.168.1.60 port 22: Connection timed out\n"); sys.exit(255)
if case == "key":
    sys.stderr.write("@@@ WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED! @@@\nHost key verification failed.\n")
    sys.exit(255)
ask = os.environ.get("SSH_ASKPASS")
if case == "noask" or not ask or os.environ.get("SSH_ASKPASS_REQUIRE") != "force":
    sys.stderr.write("root@192.168.1.60: Permission denied (password).\n"); sys.exit(255)
got = subprocess.run(ask + " 'root@192.168.1.60s password: '", shell=True, stdout=subprocess.PIPE,
                     universal_newlines=True).stdout.rstrip("\n")
if got != want:
    sys.stderr.write("root@192.168.1.60: Permission denied (password).\n"); sys.exit(255)
data = sys.stdin.buffer.read()
with open(os.environ["FAKE_RECEIVED"], "w") as fh:
    fh.write("%d %s\n" % (len(data), command))
if "sh -s check" in command:
    print("Checking this printer for Deja Vu1's screen:")
    print("  ok    running as root")
    if case == "notready":
        print("  NO    no python3 on this printer")
    print("Right now: Snapmaker's screen.")
    print("After a restart: Snapmaker's screen.")
    sys.exit(1 if case == "notready" else 0)
if "install.sh try" in command or "install.sh keep" in command:
    print("  step  checks"); print("  step  starting"); print("  step  waiting")
    if case == "nostart":
        print("Deja Vu1's screen didn't start, so Snapmaker's screen is back. Nothing else changed."); sys.exit(1)
    print("Checked: Deja Vu1's screen is drawing. Hold any corner of it for 8 seconds to get Snapmaker's screen back.")
    print("Right now: Deja Vu1's screen.")
    print("After a restart: %s" % ("Deja Vu1's screen." if "keep" in command else "Snapmaker's screen."))
    sys.exit(0)
print("Snapmaker's screen stays on after restarts too.")
print("Right now: Snapmaker's screen."); print("After a restart: Snapmaker's screen.")
'''


@unittest.skipIf(sys.platform.startswith("win"), "the stand-in ssh is a shell wrapper")
class SetupStepCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        script = os.path.join(self.tmp, "fake_ssh.py")
        with open(script, "w") as fh:
            fh.write(FAKE_SSH)
        program = os.path.join(self.tmp, "ssh")
        with open(program, "w") as fh:
            fh.write("#!/bin/sh\nexec '%s' '%s' \"$@\"\n" % (sys.executable, script))
        os.chmod(program, 0o755)
        self.received = os.path.join(self.tmp, "received")
        self.env = mock.patch.dict(
            os.environ, {
                "DEJAVU_SSH_PROGRAM": program, "FAKE_RECEIVED": self.received,
                "FAKE_PASSWORD": SECRET, "FAKE_CASE": "ok"
            })
        self.env.start()
        self.paths = [
            mock.patch.object(screen_setup, "STATE_PATH", os.path.join(self.tmp, "state.json")),
            mock.patch.object(screen_setup, "KEYS_PATH", os.path.join(self.tmp, "keys"))
        ]
        for p in self.paths:
            p.start()
        screen_setup._job = None

    def tearDown(self):
        for p in self.paths:
            p.stop()
        self.env.stop()
        screen_setup._job = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_step(self, mode, password=SECRET, case="ok"):
        os.environ["FAKE_CASE"] = case
        screen_setup.start("192.168.1.60", mode, password)
        for _ in range(600):
            job = screen_setup.job()
            if job["state"] == "done":
                return job
            time.sleep(0.05)
        self.fail("the step never finished")

    def assertNoSecret(self, job):
        self.assertNotIn(SECRET, json.dumps(job))
        if os.path.exists(screen_setup.STATE_PATH):
            with open(screen_setup.STATE_PATH) as fh:
                self.assertNotIn(SECRET, fh.read())

    def test_check_signs_in_with_the_typed_password_and_changes_nothing(self):
        job = self.run_step("check")
        self.assertEqual((job["result"], job["percent"]), ("ok", 100))
        self.assertIn("running as root", job["ok"])
        self.assertEqual(job["now"], "Snapmaker's screen.")
        with open(self.received) as fh:
            size, command = fh.read().split(" ", 1)
        self.assertIn("sh -s check", command)
        self.assertGreater(int(size), 1000)                 # install.sh itself went on stdin
        self.assertEqual(
            screen_setup.status("192.168.1.60", ports=(1, 1))["last"]["now"], "Snapmaker's screen.")
        self.assertNoSecret(job)

    def test_try_sends_the_files_with_a_real_percentage_and_says_what_is_on_now(self):
        job = self.run_step("try")
        self.assertEqual(job["result"], "ok")
        self.assertTrue(job["running"])
        self.assertEqual(job["sent"], job["total"])
        self.assertGreater(job["total"], 100000)
        with open(self.received) as fh:
            # every byte counted arrived
            self.assertEqual(int(fh.read().split(" ", 1)[0]), job["total"])
        last = screen_setup._load_state()["192.168.1.60"]
        self.assertEqual((last["now"], last["after"]),
                         ("Deja Vu1's screen.", "Snapmaker's screen."))
        self.assertIn("restart", job["message"])
        self.assertNoSecret(job)

    def test_keep_and_off_are_remembered(self):
        self.assertEqual(self.run_step("keep")["result"], "ok")
        self.assertEqual(screen_setup._load_state()["192.168.1.60"]["after"], "Deja Vu1's screen.")
        self.assertEqual(self.run_step("off")["result"], "ok")
        self.assertEqual(screen_setup._load_state()["192.168.1.60"]["after"], "Snapmaker's screen.")

    def test_every_way_it_can_go_wrong_has_its_own_words(self):
        cases = {"refused": "root_access_off", "unreachable": "unreachable", "key": "printer_key",
                 "notready": "not_ready", "nostart": "screen_failed"}
        for case, reason in cases.items():
            mode = "try" if case == "nostart" else "check"
            job = self.run_step(mode, case=case)
            self.assertEqual((job["result"], job["reason"]), ("failed", reason), case)
            self.assertTrue(job["message"])
            self.assertNoSecret(job)
        job = self.run_step("check", password="wrong")
        self.assertEqual(job["reason"], "wrong_password")
        # ssh that never asks the helper: the page offers the terminal window instead
        job = self.run_step("check", case="noask")
        self.assertEqual(job["reason"], "no_askpass")
        self.assertIn("terminal window", job["message"])
        # the window's password is named, so nobody has to find it
        self.assertIn("snapmaker", job["message"])
        # which ssh refused it ("" for the stand-in)
        self.assertIn("ssh_version", job)

    def test_the_bar_moves_only_for_what_the_printer_really_took(self):
        """A wrong password: the small check script fits in the pipe, so the bar must not jump ahead of the printer."""
        job = self.run_step("check", password="wrong")
        self.assertEqual((job["reason"], job["percent"]), ("wrong_password", 5))
        job = self.run_step("check")
        self.assertEqual(job["percent"], 100)

    def test_one_step_at_a_time_and_bad_input_is_refused_in_words(self):
        for address, mode, password in (("a;b", "try", "x"), ("192.168.1.60", "wipe", "x"),
                                        ("192.168.1.60", "try", ""), ("192.168.1.60", "try",
                                                                      "a\nb")):
            with self.assertRaises(ValueError):
                screen_setup.start(address, mode, password)
        with mock.patch.object(screen_setup, "_run"):
            screen_setup.start("192.168.1.60", "check", SECRET)
            with self.assertRaises(ValueError) as said:
                screen_setup.start("192.168.1.60", "try", SECRET)
            self.assertIn("already running", str(said.exception))

    def test_trusting_the_new_key_forgets_only_that_printer(self):
        with open(screen_setup.KEYS_PATH, "w") as fh:
            fh.write("192.168.1.60 ssh-ed25519 AAAA\n192.168.1.61 ssh-ed25519 BBBB\n")
        self.assertEqual(screen_setup.forget_key("192.168.1.60"), {"forgotten": 1})
        with open(screen_setup.KEYS_PATH) as fh:
            self.assertEqual(fh.read(), "192.168.1.61 ssh-ed25519 BBBB\n")


class LiveChecksCase(unittest.TestCase):
    def test_the_checks_open_a_connection_and_send_nothing(self):
        server = socket.socket()
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        closed = socket.socket()
        closed.bind(("127.0.0.1", 0))
        dead = closed.getsockname()[1]
        closed.close()
        try:
            answer = screen_setup.status("127.0.0.1", ports=(port, dead))
            self.assertEqual((answer["printer"], answer["root_access"]), (True, False))
            self.assertIn("files", answer)
            self.assertTrue(screen_setup.status("a;b")["bad_address"])
        finally:
            server.close()

    def test_the_page_asking_every_few_seconds_is_answered_from_memory_and_checked_again_behind_it(
            self):
        screen_setup.forget_probes()
        self.addCleanup(screen_setup.forget_probes)
        calls = []

        def slow(address, port, timeout=1.5):
            calls.append(port)
            time.sleep(0.3)
            return port == 7125
        with mock.patch.object(screen_setup, "probe", side_effect=slow):
            first = screen_setup.status("192.168.1.61")
            self.assertEqual((first["printer"], first["root_access"]), (True, False))
            began = time.monotonic()
            again = screen_setup.status("192.168.1.61")
            # no wait for a recent answer
            self.assertLess(time.monotonic() - began, 0.2)
            self.assertEqual(again["printer"], True)
            # the third port: Deja Vu1's own page on the printer
            self.assertIs(again["phone_page"], False)
            self.assertEqual(len(calls), 3)
            with mock.patch.object(screen_setup, "PROBE_FRESH_S", 0.0):
                began = time.monotonic()
                screen_setup.status("192.168.1.61")
                # older: shown at once, checked behind it
                self.assertLess(time.monotonic() - began, 0.2)
                time.sleep(0.5)
            self.assertEqual(len(calls), 6)
            screen_setup.forget_probes()
            began = time.monotonic()
            screen_setup.status("192.168.1.61")
            # after an install the ports are checked afresh
            self.assertGreater(time.monotonic() - began, 0.25)

    def test_without_the_screen_files_the_step_names_the_update(self):
        with mock.patch.object(on_printer, "files_present", return_value=False):
            self.assertFalse(screen_setup.status("")["files"])
            with self.assertRaises(ValueError) as said:
                screen_setup.start("192.168.1.60", "try", SECRET)
        self.assertIn("Check for updates", str(said.exception))

    def test_the_ssh_version_is_read_from_its_own_words(self):
        done = subprocess.CompletedProcess([], 0, "", "OpenSSH_for_Windows_9.5p1, LibreSSL 3.8.2\n")
        self.assertEqual(screen_setup.ssh_version("ssh", run=lambda *a, **k: done), (9, 5))


    def test_a_failed_step_names_this_computers_ssh_in_its_own_words(self):
        screen_setup._VERSIONS.clear()
        said = subprocess.CompletedProcess([], 0, b"",
                                           b"OpenSSH_for_Windows_8.1p1, LibreSSL 3.0.2\r\n")
        self.assertEqual(screen_setup.ssh_name("ssh-a", run=lambda *a, **k: said),
                         "OpenSSH_for_Windows_8.1p1, LibreSSL 3.0.2")
        other = subprocess.CompletedProcess([], 255, b"",
                                            b"root@192.168.1.60: Permission denied (password).\n")
        self.assertEqual(screen_setup.ssh_name("ssh-b", run=lambda *a, **k: other), "")

        def broken(*a, **k):
            raise OSError("not there")
        self.assertEqual(screen_setup.ssh_name("ssh-c", run=broken), "")
        self.assertEqual(screen_setup.ssh_name(""), "")

    def test_the_terminal_window_says_which_password_to_type(self):
        installer = on_printer.load_installer()
        self.assertIn("type snapmaker", installer.PASSWORD_HINT.lower())
        self.assertIn("Nothing shows while you type", installer.PASSWORD_HINT)
        self.assertIn("PreferredAuthentications=password,keyboard-interactive",
                      installer.ssh_args("192.168.1.60"))


class RouteCase(APITestCase):
    def test_another_device_gets_nothing_and_cannot_run_a_step(self):
        with mock.patch.object(dv_app.DejaVuHandler, "_this_computer", return_value=False), \
                mock.patch.object(screen_setup, "start") as started:
            status, body = self.post("/api/printer-screen/run",
                                     {"address": "192.168.1.60", "mode": "try", "password": SECRET})
            self.assertEqual(status, 403)
            started.assert_not_called()
            status, body = self.get("/api/printer-screen?address=192.168.1.60")
            self.assertEqual((status, body["this_computer"]), (200, False))
            self.assertNotIn("printer", body)

    def test_this_computer_runs_a_step_and_a_mistake_is_said_in_words(self):
        with mock.patch.object(screen_setup, "start", return_value={"id": 1}) as started:
            status, body = self.post(
                "/api/printer-screen/run",
                {"address": "192.168.1.60", "mode": "keep", "password": SECRET, "phone": False})
        self.assertEqual((status, body["job"]), (200, {"id": 1}))
        started.assert_called_once_with("192.168.1.60", "keep", SECRET, False)
        status, body = self.post("/api/printer-screen/run",
                                 {"address": "a;b", "mode": "try", "password": "x"})
        self.assertEqual(status, 400)
        self.assertIn("address", body["error"])
        with mock.patch.object(screen_setup, "probe", return_value=False):
            status, body = self.get("/api/printer-screen?address=192.168.1.60")
        self.assertEqual((status, body["printer"], body["root_access"]), (200, False, False))
        status, body = self.get("/api/printer-screen/job")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
