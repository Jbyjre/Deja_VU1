"""
Deja Vu1's own screen for the U1's touchscreen (onprinter/), the printer mode of the server (on_printer.py) and the
next-stop heads-up (attention.py). Everything here runs without a printer: the screen draws into memory, the
launcher runs against a stand-in screen program, and the printer state is made up.
"""

import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

import attention        # noqa: E402
import on_printer       # noqa: E402
import print_eta        # noqa: E402
from dvscreen import canvas, device, errors, looks, moon, qr, settings, sim, ui, watch  # noqa: E402

LAUNCHER = os.path.join(ROOT, "onprinter", "scripts", "gui-launcher.sh")
INSTALL_SH = os.path.join(ROOT, "onprinter", "scripts", "install.sh")


def _png_size(path):
    with open(path, "rb") as fh:
        head = fh.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", head[16:24])


class ErrorWordsCase(unittest.TestCase):
    def test_known_code_has_plain_words_and_steps(self):
        got = errors.explain("0002-0523-0000-0026")
        self.assertTrue(got["known"])
        self.assertEqual(got["head"], 1)
        self.assertTrue(got["headline"])
        self.assertTrue(got["happened"])

    def test_unknown_code_still_says_something(self):
        got = errors.explain("0001-0999-0007-0999")
        self.assertFalse(got["known"])
        self.assertTrue(got["effect_words"])
        self.assertIsNone(errors.explain("no code here"))

    def test_code_found_inside_a_message(self):
        self.assertEqual(errors.find("Error 0002-0523-0000-0026: nozzle"), "0002-0523-0000-0026")

    def test_a_message_without_a_code_still_gets_plain_words(self):
        s = moon.normalise({
            "webhooks": {
                "state": "shutdown", "state_message": "MCU 'mcu' shutdown: Timer too close"
            }
        })
        self.assertEqual([p["code"] for p in s["problems"]], ["msg:timer-too-close"])
        got = errors.explain("msg:timer-too-close", "MCU 'mcu' shutdown: Timer too close")
        self.assertEqual(got["level"], 3)
        self.assertTrue(got["steps"] and got["source"] and got["guide"])
        self.assertEqual(errors.label("msg:timer-too-close"), "")
        self.assertEqual(errors.label("0002-0523-0000-0026"), "0002-0523-0000-0026")
        paused = moon.normalise({
            "print_stats": {"state": "paused", "message": "Move out of range: 300 1 0.2 [0]"}
        })
        self.assertEqual(paused["problems"][0]["code"], "msg:move-out-of-range")
        coded = moon.normalise({
            "webhooks": {
                "state": "shutdown", "state_message": "0003-0522-0000-0016 Timer too close"
            }
        })
        # a code wins
        self.assertEqual([p["code"] for p in coded["problems"]], ["0003-0522-0000-0016"])
        self.assertEqual(
            moon.normalise({"print_stats": {"state": "printing", "message": "layer 3"}})[
                "problems"
            ],
            [],
        )

    def test_a_slicer_page_code_and_a_known_cause_on_the_screen(self):
        got = errors.explain("0003-0529-0000-0014")
        self.assertTrue(got["known"])
        self.assertGreaterEqual(len(got["steps"]), 3)
        self.assertIn("snapmaker_orca", got["guide"])
        self.assertIn("2.1.2", errors.explain("0003-0529-0000-0001")["known_cause"])


class MoonrakerWordsCase(unittest.TestCase):
    def test_status_becomes_the_screen_state(self):
        status = {
            "print_stats": {"state": "printing", "filename": "a.gcode", "print_duration": 600.0,
                            "info": {"current_layer": 3, "total_layer": 10}},
            "virtual_sdcard": {"progress": 0.25, "file_position": 100, "file_size": 400},
            "webhooks": {"state": "ready"},
            "toolhead": {"extruder": "extruder", "homed_axes": "xyz"},
            "extruder": {"temperature": 219.0, "target": 220.0},
            "extruder1": {"temperature": 30.0, "target": 0.0},
            "print_task_config": {"filament_exist": [True, False], "filament_type": ["PLA", ""],
                                  "filament_color_rgba": ["FF0000FF", "00000000"]},
        }
        s = moon.normalise(status)
        self.assertEqual(s["state"], "printing")
        self.assertEqual(len(s["heads"]), 2)
        self.assertTrue(s["heads"][0]["active"])
        self.assertEqual(s["heads"][0]["material"], "PLA")
        self.assertAlmostEqual(s["left"], 1800.0)
        self.assertEqual(moon.normalise(None), {"connected": False})

    def test_firmware_shutdown_is_an_error_with_its_code(self):
        s = moon.normalise({
            "webhooks": {"state": "shutdown", "state_message": "0002-0523-0000-0026 heater"}
        })
        self.assertEqual(s["state"], "error")
        self.assertEqual([p["code"] for p in s["problems"]], ["0002-0523-0000-0026"])


class PauseScanCase(unittest.TestCase):
    def test_next_pause_and_minutes_from_the_slicer_lines(self):
        lines = ["M73 P0 R60", "G1 X1", "M73 P50 R30", "G1 X2", "; filament change to red", "M600",
                 "M73 P80 R10", "G1 X3", "PAUSE"]
        with tempfile.NamedTemporaryFile("w", suffix=".gcode", delete=False) as fh:
            fh.write("\n".join(lines) + "\n")
        self.addCleanup(os.remove, fh.name)
        scan = moon.scan_pauses(fh.name)
        self.assertEqual(len(scan["pauses"]), 2)
        mins, note = moon.next_pause(scan, 0, now_minutes_left=60)
        self.assertEqual(mins, 30)
        self.assertIn("filament change", note)
        self.assertIsNone(moon.next_pause(scan, 10 ** 6))


class QrCase(unittest.TestCase):
    def test_square_with_finder_corners(self):
        m = qr.encode("http://192.168.1.50:8000/")
        self.assertEqual(len(m), len(m[0]))
        self.assertTrue(all(m[0][:7]))
        self.assertIsNone(qr.encode("x" * 5000))


class ScreenCase(unittest.TestCase):
    def test_every_look_draws_every_page_at_the_printer_size(self):
        out = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, out)
        paths = sim.render_all(out)
        self.assertEqual(len(paths), len(looks.ORDER) * len(sim.scenes()))
        for p in paths:
            self.assertEqual(_png_size(p), (480, 320))

    def test_notes_on_a_file_never_take_the_print_button_away(self):
        # idle; the file's colours differ from the loaded heads
        app = sim.make(sim.scenes()[1][1])
        app.act("nav", "files")
        app.act("file", "Gridfinity bins 4 colour.gcode")
        app.render(canvas.Canvas(480, 320))
        prints = [h for h in app.hits if h[4] == "print"]
        self.assertEqual(len(prints), 1)
        app.act("print", prints[0][5])
        self.assertEqual(app.client.sent[-1][0], "start")

    def test_after_a_shutdown_the_error_card_offers_a_firmware_restart(self):
        shutdown = next(sc[1] for sc in sim.scenes() if sc[0] == "error-message")
        app = sim.make(shutdown)
        app.render(canvas.Canvas(480, 320))
        self.assertEqual(app.overlay, "error")
        self.assertTrue([h for h in app.hits if h[4] == "fw_restart"])
        app.act("fw_restart", None)
        self.assertEqual(app.client.sent[-1][0], "firmware_restart")
        paused = sim.make(next(sc[1] for sc in sim.scenes() if sc[0] == "error"))
        paused.render(canvas.Canvas(480, 320))
        # only after a shutdown
        self.assertFalse([h for h in paused.hits if h[4] == "fw_restart"])

    def test_the_file_sheet_says_when_a_print_started_now_would_end(self):
        app = sim.make(sim.scenes()[1][1])              # idle
        start = time.mktime((2026, 12, 16, 21, 0, 0, 0, 0, -1))
        app.clock = lambda: start
        late = app.finish_if_now({"estimated_time": 4 * 3600})
        self.assertEqual(late, ("01:00", True))
        app.act("nav", "files")
        app.file_meta["late.gcode"] = {"estimated_time": 4 * 3600}
        app.act("file", "late.gcode")
        app.render(canvas.Canvas(480, 320))
        # a note, never a block
        self.assertEqual(len([h for h in app.hits if h[4] == "print"]), 1)
        self.assertEqual(app.finish_if_now({"estimated_time": 3600}), ("22:00", False))
        self.assertIsNone(app.finish_if_now({"estimated_time": "x"}))
        app.update(dict(sim.DEMO))                       # printing: no start-now time
        self.assertIsNone(app.finish_if_now({"estimated_time": 3600}))

    def test_a_temperature_wobble_does_not_redraw(self):
        app = sim.make(sim.DEMO)
        app.render(canvas.Canvas(480, 320))
        app.dirty = False
        heads = [dict(h, temp=h["temp"] - 0.03) for h in sim.DEMO["heads"]]
        app.update(dict(sim.DEMO, heads=heads))
        self.assertFalse(app.dirty)
        app.update(dict(sim.DEMO, progress=0.5))
        self.assertTrue(app.dirty)
        self.assertNotEqual(ui.view_key(sim.DEMO), ui.view_key(dict(sim.DEMO, state="paused")))

    def test_past_problems_are_kept_after_a_restart_with_when_they_were_seen(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder)
        path = os.path.join(folder, "screen.json")
        now = [1797350000.0]
        app = ui.App(
            sim.FakeClient(), settings.Settings(path), clock=lambda: now[0], run_async=False
        )
        problem = {"code": "0002-0523-0000-0026", "message": "dirty bed"}
        app.update(dict(sim.DEMO, problems=[problem]))
        app.update(dict(sim.DEMO, problems=[problem]))          # still showing: one event
        app.update(dict(sim.DEMO, problems=[]))
        again = ui.App(
            sim.FakeClient(), settings.Settings(path), clock=lambda: now[0] + 60, run_async=False
        )
        # this screen restarted with the problem showing
        again.update(dict(sim.DEMO, problems=[problem]))
        self.assertEqual([h["code"] for h in again.history], [problem["code"]])
        self.assertEqual(again.history[0]["seen"], now[0])
        again.update(dict(sim.DEMO, problems=[]))
        again.clock = lambda: now[0] + 3600
        again.update(dict(sim.DEMO, problems=[problem]))         # the next night: a new event
        self.assertEqual(len(again.history), 2)
        again.update(dict(sim.DEMO, problems=[]))
        again.act("nav", "help")
        again.render(canvas.Canvas(480, 320))
        # one row: the same problem, twice
        self.assertEqual(len([h for h in again.hits if h[4] == "error"]), 1)
        rows = ui.grouped_history(again.history
                                  + [{"code": "B", "message": "", "seen": now[0] - 99}])
        self.assertEqual([(r["code"], r["times"], r["first"]) for r in rows],
                         [(problem["code"], 2, now[0]), ("B", 1, now[0] - 99)])
        with open(path, "w") as fh:
            fh.write('{"history": [{"code": 5}, "x", {"code": "A", "seen": 1}]}')
        self.assertEqual(
            [h["code"] for h in ui._clean_history(settings.Settings(path).get("history"))], ["A"])

    def test_a_new_error_opens_its_card(self):
        app = sim.make(sim.DEMO)
        app.update(dict(sim.DEMO, problems=[{"code": "0002-0523-0000-0026", "message": ""}]))
        self.assertEqual((app.overlay, app.overlay_arg), ("error", "0002-0523-0000-0026"))


KEEPER = os.path.join(ROOT, "onprinter", "scripts", "screen-keeper.sh")
SCRIPTS = os.path.join(ROOT, "onprinter", "scripts")

# A stand-in for Deja Vu1's screen program. Each run takes the next line of its plan: "hang N", "beat N" (answers
# for N seconds, then stops cleanly) or "exit N". It notes who started it.
FAKE_SCREEN = """import os, sys, time
plan = os.environ['FAKE_PLAN']
with open(plan) as fh:
    lines = fh.read().split('\\n')
step, rest = (lines[0] or 'exit 0').split(), lines[1:]
with open(plan, 'w') as fh:
    fh.write('\\n'.join(rest))
with open(os.environ['FAKE_RUNS'], 'a') as fh:
    fh.write('%s %s\\n' % (os.getpid(), os.environ.get('DEJAVU_PARENT', '')))
if step[0] in ('hang', 'beat'):
    end = time.time() + float(step[1])
    while time.time() < end:
        if step[0] == 'beat':
            with open(os.environ['DEJAVU_HEARTBEAT'], 'w') as fh:
                fh.write('%d' % time.time())
        time.sleep(0.2)
    sys.exit(0)
sys.exit(int(step[1]))
"""


def _stop(proc):
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=10)
    for pipe in (proc.stdout, proc.stderr):
        if pipe:
            pipe.close()


def _fake_screen_package(base):
    pkg = os.path.join(base, "onprinter", "dvscreen")
    os.makedirs(pkg)
    open(os.path.join(pkg, "__init__.py"), "w").close()
    with open(os.path.join(pkg, "__main__.py"), "w") as fh:
        fh.write(FAKE_SCREEN)


@unittest.skipIf(os.name == "nt" or not shutil.which("sh"), "the keeper is a printer shell script")
class KeeperCase(unittest.TestCase):
    """screen-keeper.sh: runs one copy of Deja Vu1's screen at a time and gives the screen back when it should."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        _fake_screen_package(os.path.join(self.tmp, "dir"))
        p = lambda name: os.path.join(self.tmp, name)   # noqa: E731
        self.flag, self.crashes, self.runs, self.plan, self.pid = p("flag"), p("crashes"), p(
            "runs"), p("plan"), p("pid")
        self.env = dict(os.environ,
                        DEJAVU_DIR=p("dir"),
                        DEJAVU_FLAG=self.flag,
                        DEJAVU_CRASHES=self.crashes,
                        DEJAVU_SCREEN_LOG=p("log"),
                        DEJAVU_SCREEN_CONFIG=p("cfg"),
                        DEJAVU_HEARTBEAT=p("heart"),
                        DEJAVU_KEEPER_PID=self.pid,
                        DEJAVU_FIRST_WAIT_S="0",
                        FAKE_PLAN=self.plan,
                        FAKE_RUNS=self.runs,
                        DEJAVU_CGROUP_ROOT=p("no-cgroups"),
                        DEJAVU_TROUBLE_LOG=p("trouble"),
                        DEJAVU_KEEPER_LOG=p("no-logs-folder/keeper.log"))

    def keep(self, *plan, **extra):
        with open(self.plan, "w") as fh:
            fh.write("\n".join(plan))
        started = time.time()
        done = subprocess.run(["sh", KEEPER],
                              env=dict(self.env, **extra),
                              timeout=60,
                              stdout=subprocess.PIPE,
                              universal_newlines=True)
        return done.returncode, time.time() - started, done.stdout

    def read(self, path):
        if not os.path.exists(path):
            return ""
        with open(path) as fh:
            return fh.read()

    def test_a_screen_that_stops_answering_is_stopped_counted_and_started_again(self):
        code, took, _ = self.keep("hang 30", "exit 3", DEJAVU_STALL_S="2", DEJAVU_CHECK_S="1")
        self.assertEqual(code, 0)
        self.assertLess(took, 20)
        self.assertEqual(len(self.read(self.crashes).split()), 1)
        self.assertIn("stopped answering", self.read(os.path.join(self.tmp, "log")))
        self.assertEqual(len(self.read(self.runs).splitlines()), 2)

    def test_the_screen_gets_a_memory_group_of_its_own_apart_from_moonraker(self):
        cg = os.path.join(self.tmp, "cgroups")
        os.makedirs(os.path.join(cg, "dejavu1"))
        for name in ("cgroup.procs", os.path.join("dejavu1", "cgroup.procs"),
                     os.path.join("dejavu1", "memory.max")):
            open(os.path.join(cg, name), "w").close()
        code, _, _ = self.keep("exit 3", DEJAVU_CGROUP_ROOT=cg)
        self.assertEqual(code, 0)
        self.assertRegex(self.read(os.path.join(cg, "dejavu1", "cgroup.procs")), r"^\d+\s*$")
        self.assertEqual(self.read(os.path.join(cg, "dejavu1", "memory.max")).strip(), "192M")
        self.assertIn("its own memory group (ceiling 192M)",
                      self.read(os.path.join(self.tmp, "log")))

    def test_a_screen_with_a_heartbeat_is_left_alone(self):
        code, _, _ = self.keep("beat 4", DEJAVU_STALL_S="2", DEJAVU_CHECK_S="1")
        self.assertEqual(code, 0)
        self.assertEqual(self.read(self.crashes), "")
        self.assertEqual(len(self.read(self.runs).splitlines()), 1)

    def test_asking_for_snapmakers_screen_writes_the_flag(self):
        self.keep("exit 3")
        self.assertIn("asked for", self.read(self.flag))
        self.assertFalse(os.path.exists(self.pid))
        self.keep("exit 0")                                # the flag holds: no new copy starts
        self.assertEqual(len(self.read(self.runs).splitlines()), 1)

    def test_a_visit_to_snapmakers_screen_starts_the_watcher_that_brings_deja_vu1_back(self):
        watcher = os.path.join(self.tmp, "dir", "onprinter", "dvscreen", "visit.py")
        said = os.path.join(self.tmp, "watcher-args")
        with open(watcher, "w") as fh:
            fh.write("import sys\nopen(%r, 'w').write(' '.join(sys.argv[1:]))\n" % said)
        self.keep("exit 3")
        self.assertIn("Visiting Snapmaker's screen", self.read(self.flag))
        end = time.time() + 10
        while not os.path.exists(said) and time.time() < end:
            time.sleep(0.1)
        args = self.read(said)
        self.assertIn(
            "--start " + os.path.join(self.tmp, "dir", "onprinter", "scripts", "start.sh"), args)
        self.assertIn("--config " + os.path.join(self.tmp, "cfg"), args)

    def test_a_crash_gives_the_screen_back_without_a_watcher(self):
        watcher = os.path.join(self.tmp, "dir", "onprinter", "dvscreen", "visit.py")
        said = os.path.join(self.tmp, "watcher-args")
        with open(watcher, "w") as fh:
            fh.write("import sys\nopen(%r, 'w').write('ran')\n" % said)
        self.keep("exit 0")
        time.sleep(1)
        self.assertFalse(os.path.exists(said))

    def test_a_screen_that_stops_by_itself_gives_the_screen_back(self):
        self.keep("exit 0")
        self.assertIn("was stopped", self.read(self.flag))

    def test_three_crashes_give_the_printer_its_own_screen_back(self):
        code, _, _ = self.keep("exit 1", "exit 4", "exit 1", "exit 0")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.read(self.crashes).split()), 3)
        self.assertEqual(len(self.read(self.runs).splitlines()), 3)
        self.assertIn("3 times", self.read(self.flag))

    def test_the_reason_says_what_the_screen_wrote_down_before_it_gave_up(self):
        with open(os.path.join(self.tmp, "trouble"), "w") as fh:
            fh.write(
                "2026-12-21 09:00:00  older: not this one\n"
                "2026-12-21 10:05:30  drawing: out of memory\n"
            )
        self.keep("exit 1", "exit 4", "exit 1", "exit 0")
        reason = self.read(self.flag).splitlines()[0]
        self.assertIn("stopped 3 times in 10 minutes", reason)
        self.assertIn("It wrote down: 2026-12-21 10:05:30  drawing: out of memory", reason)
        self.assertNotIn("not this one", reason)

    def test_a_reason_without_trouble_on_file_is_just_the_reason(self):
        self.keep("exit 1", "exit 4", "exit 1", "exit 0")
        self.assertEqual(
            self.read(self.flag).strip(), "Deja Vu1's screen stopped 3 times in 10 minutes")

    def test_a_plain_stop_is_not_blamed_on_the_screen(self):
        with open(os.path.join(self.tmp, "trouble"), "w") as fh:
            fh.write("2026-12-21 10:05:30  drawing: out of memory\n")
        self.keep("exit 0")
        self.assertEqual(self.read(self.flag).strip(), "Deja Vu1's screen was stopped")

    def test_what_happened_is_kept_in_the_logs_folder_for_after_a_restart(self):
        logs = os.path.join(self.tmp, "logs")
        os.makedirs(logs)
        kept = os.path.join(logs, "dejavu1-screen-keeper.log")
        self.keep("exit 1", "exit 4", "exit 1", "exit 0", DEJAVU_KEEPER_LOG=kept)
        text = self.read(kept)
        self.assertEqual(text.count("ended with code"), 3)
        self.assertIn("stopped 3 times in 10 minutes", text)
        self.assertRegex(text.splitlines()[0],
                         r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d Deja Vu1's screen ended with code 1$")

    def test_that_log_stays_short(self):
        logs = os.path.join(self.tmp, "logs")
        os.makedirs(logs)
        kept = os.path.join(logs, "dejavu1-screen-keeper.log")
        with open(kept, "w") as fh:
            fh.write(
                "2026-12-01 00:00:00 an old line that is long enough to count toward the "
                "limit........\n"
                * 1200)
        self.keep("exit 0", DEJAVU_KEEPER_LOG=kept)
        size = os.path.getsize(kept)
        self.assertLess(size, 40000)
        self.assertIn("was stopped", self.read(kept).splitlines()[-1])

    def test_no_logs_folder_means_nothing_is_made_or_written(self):
        self.keep("exit 1", "exit 4", "exit 1", "exit 0")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "no-logs-folder")))
        self.assertIn("3 times", self.read(os.path.join(self.tmp, "log")))

    def test_the_screen_knows_its_keeper(self):
        with open(self.plan, "w") as fh:
            fh.write("exit 3")
        keeper = subprocess.Popen(["sh", KEEPER], env=self.env)
        keeper.wait(timeout=30)
        self.assertEqual(self.read(self.runs).split()[1], str(keeper.pid))

    def test_only_one_keeper_runs(self):
        with open(self.plan, "w") as fh:
            fh.write("beat 30")
        first = subprocess.Popen(["sh", KEEPER], env=self.env)
        self.addCleanup(_stop, first)
        end = time.time() + 10
        while not self.read(self.runs) and time.time() < end:
            time.sleep(0.1)
        self.assertEqual(self.read(self.pid).strip(), str(first.pid))
        code, took, out = self.keep("exit 0")
        self.assertEqual(code, 0)
        self.assertIn("already running", out)
        self.assertEqual(len(self.read(self.runs).splitlines()), 1)
        # Stopping the keeper stops its screen and leaves the flag alone: whoever stopped it decides what comes next.
        first.terminate()
        first.wait(timeout=10)
        self.assertEqual(self.read(self.flag), "")
        self.assertFalse(os.path.exists(self.pid))
        screen = int(self.read(self.runs).split()[0])
        end = time.time() + 5
        while time.time() < end:
            try:
                os.kill(screen, 0)
            except OSError:
                break
            time.sleep(0.1)
        else:
            self.fail("the screen kept running after its keeper stopped")

    def test_a_flag_left_from_before_starts_nothing(self):
        with open(self.flag, "w") as fh:
            fh.write("asked for")
        self.assertEqual(self.keep("beat 30")[0], 0)
        self.assertEqual(self.read(self.runs), "")


@unittest.skipIf(os.name == "nt" or not shutil.which("sh"), "the stand-in is a printer shell script")
class StandInCase(unittest.TestCase):
    """gui-launcher.sh: holds Snapmaker's screen's place, draws nothing, and starts Snapmaker's screen when it should."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        p = lambda name: os.path.join(self.tmp, name)   # noqa: E731
        self.ran, self.flag, self.pid = p("stock-ran"), p("flag"), p("keeper.pid")
        self.stock = p("stock")
        with open(self.stock, "w") as fh:
            fh.write("#!/bin/sh\necho stock > '%s'\n" % self.ran)
        os.chmod(self.stock, 0o755)
        self.env = dict(os.environ,
                        DEJAVU_STOCK=self.stock,
                        DEJAVU_FLAG=self.flag,
                        DEJAVU_KEEPER_PID=self.pid,
                        DEJAVU_GUI=p("gui"),
                        DEJAVU_POLL_S="1",
                        DEJAVU_KEEPER_GRACE_S="2")

    def stand_in(self, timeout=30):
        started = time.time()
        code = subprocess.run(["sh", LAUNCHER], env=self.env, timeout=timeout).returncode
        return code, time.time() - started

    def test_the_flag_starts_snapmakers_screen(self):
        with open(self.flag, "w") as fh:
            fh.write("asked for")
        code, took = self.stand_in()
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(self.ran))
        self.assertLess(took, 5)

    def test_no_running_screen_brings_snapmakers_screen_back(self):
        code, took = self.stand_in()
        self.assertTrue(os.path.exists(self.ran))
        with open(self.flag) as fh:
            self.assertIn("wasn't running", fh.read())
        self.assertLess(took, 10)

    def test_it_waits_while_deja_vu1s_screen_runs(self):
        # Something named like the keeper, sleeping: the stand-in only waits beside it.
        fake_keeper = os.path.join(self.tmp, "screen-keeper.sh")
        with open(fake_keeper, "w") as fh:
            fh.write("sleep 30\n")
        keeper = subprocess.Popen(["sh", fake_keeper])
        self.addCleanup(_stop, keeper)
        with open(self.pid, "w") as fh:
            fh.write(str(keeper.pid))
        stand_in = subprocess.Popen(["sh", LAUNCHER], env=self.env)
        self.addCleanup(_stop, stand_in)
        time.sleep(4)
        self.assertIsNone(stand_in.poll())
        self.assertFalse(os.path.exists(self.ran))
        # Snapmaker's screen asked for: the stand-in hands over
        with open(self.flag, "w") as fh:
            fh.write("asked for")
        self.assertEqual(stand_in.wait(timeout=10), 0)
        self.assertTrue(os.path.exists(self.ran))

    def test_a_number_reused_by_another_program_isnt_taken_for_the_keeper(self):
        with open(self.pid, "w") as fh:
            fh.write(str(os.getpid()))                   # this test runner, which isn't the keeper
        self.stand_in()
        self.assertTrue(os.path.exists(self.ran))

    def test_a_missing_copy_of_snapmakers_program_is_said_plainly(self):
        os.remove(self.stock)
        with open(self.flag, "w") as fh:
            fh.write("asked for")
        done = subprocess.run(["sh", LAUNCHER], env=self.env, timeout=30, stderr=subprocess.PIPE,
                              universal_newlines=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("restart brings it back", done.stderr)

    def test_the_console_goes_off_before_snapmakers_screen_starts(self):
        # A line of text from the printer (the address a router handed out) must not land on Snapmaker's screen.
        order = os.path.join(self.tmp, "order")
        quiet = os.path.join(self.tmp, "quiet.sh")
        with open(quiet, "w") as fh:
            fh.write("echo quiet >> '%s'\n" % order)
        with open(self.stock, "w") as fh:
            fh.write("#!/bin/sh\necho stock >> '%s'\n" % order)
        self.env["DEJAVU_CONSOLE_QUIET"] = quiet
        with open(self.flag, "w") as fh:
            fh.write("asked for")
        self.assertEqual(self.stand_in()[0], 0)
        with open(order) as fh:
            self.assertEqual(fh.read().split(), ["quiet", "stock"])

    def test_snapmakers_screen_still_starts_where_the_console_script_is_missing(self):
        self.env["DEJAVU_CONSOLE_QUIET"] = os.path.join(self.tmp, "no-such-script.sh")
        with open(self.flag, "w") as fh:
            fh.write("asked for")
        self.assertEqual(self.stand_in()[0], 0)
        self.assertTrue(os.path.exists(self.ran))


def _can_fake_a_printer():
    if (os.name == "nt" or not hasattr(os, "geteuid") or os.geteuid() != 0 or not shutil.which("unshare") \
            or not os.path.isdir("/mnt")):
        return False
    try:
        return subprocess.run(["unshare", "-m", "-p", "-f", "--mount-proc", "true"],
                              timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


# The whole switch on a made-up printer: a private copy of the system where /usr/bin/gui is a stand-in for Snapmaker's
# screen program and a loop plays the printer's supervisor, restarting it whenever it ends. Nothing outside changes.
PRINTER = r"""
set -u
# The made-up printer's /tmp is its own, so the test's folder is reached through /mnt/w.
mount -t tmpfs t /mnt
mkdir /mnt/w
mount --bind "$1" /mnt/w
out=/mnt/w/out; src=/mnt/w/src
say() { echo "$*" >> "$out"; }
screens() { pgrep -f "python3 -m dvscreen" | wc -l | tr -d ' '; }
mount -t tmpfs t /tmp
mkdir -p /tmp/ov/u /tmp/ov/w /tmp/dir/onprinter
mount -t overlay overlay -o lowerdir=/usr/bin,upperdir=/tmp/ov/u,workdir=/tmp/ov/w /usr/bin
cat > /usr/bin/gui <<'EOF'
#!/usr/bin/env python3
import ctypes, time
ctypes.CDLL(None).prctl(15, b'gui', 0, 0, 0)    # named gui, as Snapmaker's own program is (15 is PR_SET_NAME)
open('/tmp/stock-starts', 'a').write('x\n')
time.sleep(600)
EOF
chmod 755 /usr/bin/gui
cp -r "$src/scripts" /tmp/dir/onprinter/
cp -r "$src/fake/onprinter/dvscreen" /tmp/dir/onprinter/
export DEJAVU_DIR=/tmp/dir DEJAVU_FIRST_WAIT_S=0 DEJAVU_POLL_S=1 DEJAVU_KEEPER_GRACE_S=4
export FAKE_PLAN=/tmp/plan FAKE_RUNS=/tmp/runs DEJAVU_SCREEN_CONFIG=/tmp/cfg DEJAVU_HEARTBEAT=/tmp/heart
export DEJAVU_LOGS=/tmp/logs DEJAVU_CGROUP_ROOT=/tmp/no-cgroups DEJAVU_GUI_CONFIG=/tmp/no-gui-config DEJAVU_NET_SYS=/tmp/no-net
for i in 1 2 3 4 5 6 7 8 9 10; do echo 'beat 600'; done > /tmp/plan
( while :; do /usr/bin/gui; sleep 1; done ) &
sleep 2
"""

SWITCH = r"""
say "stock-before $(wc -l < /tmp/stock-starts | tr -d ' ')"
say "start: $(sh /tmp/dir/onprinter/scripts/start.sh | tail -n 1)"
sleep 5
say "screens-after-start $(screens)"
# The supervisor stops its screen program hard, again and again: never a second copy of Deja Vu1's screen.
for i in 1 2 3 4; do pkill -9 -x gui; sleep 1.5; done
sleep 2
say "screens-after-kills $(screens)"
say "again: $(sh /tmp/dir/onprinter/scripts/start.sh | tail -n 1)"
sleep 4
say "screens-after-second-start $(screens)"
n=$(wc -l < /tmp/stock-starts | tr -d ' ')
say "stop: $(sh /tmp/dir/onprinter/scripts/stop.sh | tail -n 1)"
sleep 3
say "screens-after-stop $(screens)"
say "stock-started-again $(( $(wc -l < /tmp/stock-starts | tr -d ' ') > n ))"
grep -q ' /usr/bin/gui ' /proc/mounts && say "gui-mounted yes" || say "gui-mounted no"
pkill -9 -x gui; sleep 3
say "screens-after-restart $(screens)"
say "flag $(cat /tmp/dejavu1-use-stock 2>/dev/null)"
"""

# A copy switched on by an older version (up to 0.20.98): its stand-in ran the screen itself, so each hard restart
# by the supervisor left one more copy drawing. Then the new files arrive and Back to Snapmaker's screen is pressed.
OLDER = r"""
printf '#!/bin/sh\n[ -f /tmp/dejavu1-use-stock ] && exec /tmp/dejavu1-stock/gui\n' > /tmp/old-launcher.sh
printf 'cd "$DEJAVU_DIR/onprinter" && python3 -m dvscreen --config /tmp/cfg &\nwait\n' >> /tmp/old-launcher.sh
chmod 755 /tmp/old-launcher.sh
mkdir -p /tmp/dejavu1-stock && touch /tmp/dejavu1-stock/gui
mount --bind /usr/bin/gui /tmp/dejavu1-stock/gui
mount --bind /tmp/old-launcher.sh /usr/bin/gui
pkill -x gui
sleep 3
for i in 1 2 3; do pkill -9 -x gui; sleep 2; done
say "older-screens $(screens)"
say "then: $(sh /tmp/dir/onprinter/scripts/$NEXT | tail -n 1)"
sleep 4
say "screens-after $(screens)"
grep -q ' /usr/bin/gui ' /proc/mounts && say "gui-mounted yes" || say "gui-mounted no"
pgrep -x gui >/dev/null && say "screen-program running" || say "screen-program none"
"""


def _fake_printer(case, phase, **env):
    tmp = tempfile.mkdtemp()
    case.addCleanup(shutil.rmtree, tmp)
    src = os.path.join(tmp, "src")
    shutil.copytree(SCRIPTS, os.path.join(src, "scripts"))
    _fake_screen_package(os.path.join(src, "fake"))
    script = os.path.join(tmp, "printer.sh")
    with open(script, "w") as fh:
        fh.write("".join("export %s='%s'\n" % kv for kv in env.items()) + PRINTER + phase)
    done = subprocess.run(["unshare", "-m", "-p", "-f", "--mount-proc", "sh", script, tmp],
                          timeout=180,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,
                          universal_newlines=True)
    path = os.path.join(tmp, "out")
    text = ""
    if os.path.exists(path):
        with open(path) as fh:
            text = fh.read()
    got = dict(line.split(" ", 1) for line in text.splitlines() if " " in line)
    return got, text + done.stdout


@unittest.skipUnless(_can_fake_a_printer(), "needs root and a private copy of the system (unshare)")
class WholeSwitchCase(unittest.TestCase):
    def test_on_hard_restarts_and_back_to_snapmakers_screen(self):
        got, log = _fake_printer(self, SWITCH)
        want = {
            "stock-before": "1", "screens-after-start": "1", "screens-after-kills": "1",
            "screens-after-second-start": "1", "stop:": "Snapmaker's screen is back.",
            "screens-after-stop": "0", "stock-started-again": "1", "gui-mounted": "no",
            "screens-after-restart": "0"
        }
        self.assertEqual({k: got.get(k) for k in want}, want, log)
        self.assertIn("is on until the printer restarts", got["start:"], log)
        self.assertIn("asked for", got["flag"], log)

    def test_back_to_snapmakers_screen_from_an_older_versions_copies(self):
        got, log = _fake_printer(self, OLDER, NEXT="stop.sh")
        # the fault from before, made again on purpose
        self.assertGreater(int(got["older-screens"]), 1, log)
        want = {"then:": "Snapmaker's screen is back.", "screens-after": "0", "gui-mounted": "no",
                "screen-program": "running"}
        self.assertEqual({k: got.get(k) for k in want}, want, log)

    def test_switching_on_again_over_an_older_versions_copies_leaves_one(self):
        got, log = _fake_printer(self, OLDER, NEXT="start.sh")
        self.assertGreater(int(got["older-screens"]), 1, log)
        want = {
            "then:": "Deja Vu1's screen is on until the printer restarts.", "screens-after": "1",
            "gui-mounted": "yes", "screen-program": "running"
        }
        self.assertEqual({k: got.get(k) for k in want}, want, log)


class OneCopyCase(unittest.TestCase):
    """The screen program itself: only one copy draws, and a copy whose keeper is gone stops."""

    def test_a_second_copy_takes_over_from_the_first(self):
        try:
            import fcntl   # noqa: F401
        except ImportError:
            self.skipTest("no file locks here")
        from dvscreen import __main__ as main
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        lock = os.path.join(tmp, "lock")
        holder = subprocess.Popen([
            sys.executable, "-c",
            ("import fcntl, os, time\nfh = open(%r, 'a+')\nfcntl.flock(fh, fcntl.LOCK_EX)\n"
             "fh.write('%%d\\n' %% os.getpid()); fh.flush()\n"
             "print('ok', flush=True)\ntime.sleep(60)\n"
             ) % lock
        ],
                                  stdout=subprocess.PIPE,
                                  universal_newlines=True)
        self.addCleanup(_stop, holder)
        self.assertEqual(holder.stdout.readline().strip(), "ok")
        got = main.claim_screen(lock, wait=4.0)
        self.assertIsNotNone(got)
        self.addCleanup(got.close)
        self.assertEqual(holder.wait(timeout=10), -15)            # asked to stop first, not made to
        with open(lock) as fh:
            self.assertEqual(fh.read().strip(), str(os.getpid()))

    def test_a_copy_that_wont_stop_is_made_to_and_one_that_cant_be_is_refused(self):
        try:
            import fcntl
        except ImportError:
            self.skipTest("no file locks here")
        from dvscreen import __main__ as main
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        lock = os.path.join(tmp, "lock")
        other = open(lock, "a+")
        self.addCleanup(other.close)
        # another open file holds it in this process
        fcntl.flock(other, fcntl.LOCK_EX)
        other.write("424242\n")
        other.flush()
        sent, now = [], [0.0]

        def kill(pid, sig):
            sent.append((pid, sig))

        def nap(s):
            now[0] += s
        got = main.claim_screen(lock, wait=1.0, kill=kill, clock=lambda: now[0], nap=nap)
        self.assertIsNone(got)
        import signal
        self.assertEqual(sent, [(424242, signal.SIGTERM), (424242, signal.SIGKILL)])
        fcntl.flock(other, fcntl.LOCK_UN)
        got = main.claim_screen(lock, wait=1.0, kill=kill, clock=lambda: now[0], nap=nap)
        self.assertIsNotNone(got)
        got.close()

    def test_a_copy_left_behind_by_its_keeper_stops(self):
        from dvscreen import __main__ as main
        # started by hand: no keeper to watch
        self.assertFalse(main.parent_gone(0, getppid=lambda: 1))
        self.assertFalse(main.parent_gone(500, getppid=lambda: 500))
        self.assertTrue(main.parent_gone(500, getppid=lambda: 1))
        if sys.platform.startswith("linux"):
            self.assertIn(main.stop_with_parent(), (True, False))

    def test_a_printer_that_doesnt_answer_is_asked_less_often(self):
        poller = moon.Poller(object())
        busy = poller.interval()
        got = []
        for misses in (1, 2, 3, 4, 9):
            poller.misses = misses
            got.append(poller.interval())
        self.assertEqual(got, [2.5, 5.0, 10.0, 10.0, 10.0])
        poller.misses = 0
        self.assertEqual(poller.interval(), busy)


class SixteenBitPanelCase(unittest.TestCase):
    def test_rgb565_matches_the_pixel_by_pixel_formula(self):
        w, h, stride = 7, 3, 20                          # a padded line, as some panels have
        buf = bytearray(os.urandom(w * h * 4))
        want = bytearray(stride * h)
        for y in range(h):
            for x in range(w):
                b, g, r = buf[(y * w + x) * 4:(y * w + x) * 4 + 3]
                v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
                want[y * stride + x * 2:y * stride + x * 2 + 2] = struct.pack("<H", v)
        self.assertEqual(device.to_rgb565(buf, w, h, stride, h), want)
        self.assertEqual(len(device.to_rgb565(buf, w, h, w * 2, h)), w * h * 2)


class WatchCase(unittest.TestCase):
    def test_the_heartbeat_writes_the_time_every_few_seconds(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        heart = watch.Heartbeat(os.path.join(tmp, "beat"), every=5)
        self.assertTrue(heart.beat(1000.0))
        self.assertFalse(heart.beat(1003.0))
        self.assertTrue(heart.beat(1006.0))
        with open(os.path.join(tmp, "beat")) as fh:
            self.assertEqual(fh.read().strip(), "1006")
        self.assertFalse(watch.Heartbeat(os.path.join(tmp, "no", "such", "beat")).beat(1.0))

    def test_holding_any_corner_asks_for_snapmakers_screen(self):
        for x, y in ((5, 5), (475, 5), (5, 315), (475, 315)):
            hold = watch.CornerHold(480, 320)
            hold.feed("down", x, y, 100.0)
            self.assertIsNone(hold.state(101.0))
            self.assertEqual(hold.state(104.0), "hint")
            self.assertEqual(hold.state(108.5), "go")

    def test_a_tap_a_slide_or_the_middle_does_nothing(self):
        hold = watch.CornerHold(480, 320)
        hold.feed("down", 240, 160, 0.0)
        self.assertIsNone(hold.state(20.0))
        hold.feed("down", 5, 5, 0.0)
        hold.feed("up", 5, 5, 1.0)
        self.assertIsNone(hold.state(20.0))
        hold.feed("down", 5, 5, 0.0)
        hold.feed("move", 100, 5, 2.0)
        self.assertIsNone(hold.state(20.0))


@unittest.skipIf(os.name == "nt" or not shutil.which("sh"), "the installer is a printer shell "
                                                            "script")
class InstallScriptCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.dir = os.path.join(self.tmp, "dejavu1")
        scripts = os.path.join(self.dir, "onprinter", "scripts")
        os.makedirs(scripts)
        self.ran = os.path.join(self.tmp, "ran")
        for name in ("stop.sh", "start.sh", "phone-page.sh"):
            with open(os.path.join(scripts, name), "w") as fh:
                fh.write("echo %s >> '%s'\n" % (name, self.ran))
        self.boot = os.path.join(self.tmp, "S99dejavu1")
        self.env = dict(os.environ,
                        DEJAVU_DIR=self.dir,
                        DEJAVU_BOOT_FILE=self.boot,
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

    def test_check_reports_and_changes_nothing(self):
        code, out = self.run_install("check")
        self.assertIn(code, (0, 1))
        self.assertIn("Right now:", out)
        self.assertIn("Nothing was changed", out)
        self.assertEqual(self.ran_scripts(), [])
        self.assertFalse(os.path.exists(self.boot))
        # Before the first install the folder isn't there yet; the free space is read from the nearest parent.
        self.env["DEJAVU_DIR"] = os.path.join(self.tmp, "not", "made", "yet")
        code, out = self.run_install("check")
        self.assertIn("MB free", out)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "not")))

    @unittest.skipIf(os.path.exists("/usr/bin/gui") and os.path.exists("/dev/fb0"), "this looks "
                                                                                    "like a real U1")
    def test_try_on_a_machine_that_fails_a_check_changes_nothing(self):
        code, out = self.run_install("keep")
        self.assertEqual(code, 1)
        self.assertIn("Nothing changed", out)
        self.assertEqual(self.ran_scripts(), [])
        self.assertFalse(os.path.exists(self.boot))

    def test_off_gives_snapmakers_screen_back_for_good_and_keeps_the_files(self):
        open(self.boot, "w").close()
        code, out = self.run_install("off")
        self.assertEqual(code, 0)
        self.assertIn("stop.sh", self.ran_scripts())
        self.assertFalse(os.path.exists(self.boot))
        self.assertTrue(os.path.isdir(self.dir))

    def test_remove_skips_the_checks_and_takes_the_files(self):
        open(self.boot, "w").close()
        code, out = self.run_install("remove")
        self.assertEqual(code, 0)
        # no checks: a printer that lost python3 can still go back
        self.assertNotIn("python3", out)
        self.assertFalse(os.path.exists(self.boot))
        self.assertFalse(os.path.exists(self.dir))
        self.assertEqual(self.run_install("format")[0], 2)


class PrinterModeCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.mounts = os.path.join(self.tmp, "mounts")
        with open(self.mounts, "w") as fh:
            fh.write("/dev/x /usr/bin/gui ext4 ro 0 0\n")
        old_flag, old_env = on_printer.FLAG, os.environ.get("DEJAVU_ON_PRINTER")
        on_printer.FLAG = os.path.join(self.tmp, "flag")

        def restore():
            on_printer.FLAG = old_flag
            if old_env is None:
                os.environ.pop("DEJAVU_ON_PRINTER", None)
            else:
                os.environ["DEJAVU_ON_PRINTER"] = old_env
        self.addCleanup(restore)

    def test_off_the_printer_it_says_so_and_changes_nothing(self):
        os.environ.pop("DEJAVU_ON_PRINTER", None)
        self.assertEqual(on_printer.status(self.mounts), {"on_printer": False})
        with self.assertRaises(ValueError):
            on_printer.switch_screen("snapmaker", mounts_path=self.mounts)

    def test_switching_between_the_two_screens(self):
        os.environ["DEJAVU_ON_PRINTER"] = "1"
        calls = []
        self.assertEqual(on_printer.status(self.mounts)["screen"], "deja_vu1")
        self.assertEqual(
            on_printer.switch_screen("snapmaker", mounts_path=self.mounts)["screen"], "snapmaker")
        got = on_printer.switch_screen("deja_vu1",
                                       run=lambda *a, **k: calls.append(a[0]),
                                       mounts_path=self.mounts)
        self.assertEqual(got["screen"], "deja_vu1")
        self.assertEqual(calls, [["sh", on_printer.START_SCRIPT]])
        self.assertTrue(os.path.isfile(on_printer.START_SCRIPT))
        with self.assertRaises(ValueError):
            on_printer.switch_screen("other", mounts_path=self.mounts)


class NextStopCase(unittest.TestCase):
    def setUp(self):
        attention._sent.clear()
        # A 1000-byte file that takes 100 s per 100 bytes: the stop at byte 800 is 60 % of the time after byte 200.
        flat = []
        for _ in range(10):
            flat += [100, 100000, 0, 0, 0]
        print_eta.remember("p1", "a.gcode",
                           {"timeline": {"track": flat, "bytes": 1000, "seconds": 1000}})
        self.addCleanup(print_eta.forget, "p1")
        self.state = {
            "state": "printing", "current_file": "a.gcode",
            "sync": {"file_position": 200, "file_size": 1000}, "eta": {"remaining_hours": 0.2}
        }
        self.colour = {
            "pauses": [{"command": "M600", "after_layer": 40, "byte": 800, "swap": None}]
        }

    def test_minutes_to_the_next_stop(self):
        stop = attention.next_stop(self.state, "p1", self.colour)
        # 12 minutes left x (0.8 - 0.2) / (1 - 0.2)
        self.assertEqual(stop["minutes"], 9)
        self.assertIn("after layer 40", stop["words"])
        self.assertIsNone(attention.next_stop(dict(self.state, state="standby"), "p1", self.colour))

    def test_one_heads_up_per_stop_and_none_for_demo_printers(self):
        sent = []
        args = (lambda pid: self.state, lambda pid: self.colour)
        attention.check_once(["p1"], *args, is_real=lambda pid: True, send=sent.append)
        attention.check_once(["p1"], *args, is_real=lambda pid: True, send=sent.append)
        self.assertEqual(len(sent), 1)
        attention._sent.clear()
        attention.check_once(["p1"], *args, is_real=lambda pid: False, send=sent.append)
        self.assertEqual(len(sent), 1)


class PhoneOnlyInstallerCase(unittest.TestCase):
    def setUp(self):
        import importlib.util
        import zipfile
        spec = importlib.util.spec_from_file_location(
            "install_on_printer", os.path.join(ROOT, "onprinter", "install-on-printer.py"))
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.target = os.path.join(self.tmp, "dejavu1")
        self.mod.TARGET = self.target
        self.zip = os.path.join(self.tmp, "dv.zip")
        with zipfile.ZipFile(self.zip, "w") as z:
            with open(INSTALL_SH) as fh:
                z.writestr("onprinter/scripts/install.sh", fh.read())
            z.writestr("onprinter/dvscreen/__init__.py", "")
            z.writestr("backend/app.py", "")
            z.writestr("frontend/index.html", "")
            z.writestr("frontend/media/film.mp4", "x" * 100)
            z.writestr("frontend/demo/data.json", "{}")
            z.writestr("backend/data/settings.json", "{}")
            z.writestr("../outside.txt", "no")
            z.writestr("README.md", "")

    def test_only_what_the_printer_needs_is_unpacked_and_the_phone_choice_is_kept(self):
        os.makedirs(self.target)
        open(os.path.join(self.target, "phone-page.on"), "w").close()
        open(os.path.join(self.target, "stale.txt"), "w").close()
        self.assertEqual(self.mod.unpack(self.zip, self.target), 4)
        self.assertTrue(
            os.path.isfile(os.path.join(self.target, "onprinter", "scripts", "install.sh")))
        self.assertTrue(
            os.access(os.path.join(self.target, "onprinter", "scripts", "install.sh"), os.X_OK))
        self.assertTrue(os.path.exists(os.path.join(self.target, "phone-page.on")))
        for gone in ("stale.txt", os.path.join("frontend",
                                               "media"), os.path.join("frontend", "demo"),
                     os.path.join("backend", "data"), "README.md"):
            self.assertFalse(os.path.exists(os.path.join(self.target, gone)), gone)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "outside.txt")))
        self.assertFalse(self.mod.wanted("onprinter/../../etc/passwd"))

    def test_a_download_that_is_not_a_release_changes_nothing(self):
        import zipfile
        other = os.path.join(self.tmp, "other.zip")
        with zipfile.ZipFile(other, "w") as z:
            z.writestr("backend/app.py", "")
        os.makedirs(self.target)
        with self.assertRaises(ValueError):
            self.mod.unpack(other, self.target)
        self.assertEqual(os.listdir(self.target), [])
        # the failed download is removed
        self.assertEqual(self.mod.main(["--from", other, "try"]), 1)
        self.assertFalse(os.path.exists(other))
        self.assertFalse(os.path.exists(self.target + ".new"))
        self.assertEqual(self.mod.main(["try"]), 2)                        # no download given
        self.assertEqual(self.mod.main(["--from", self.zip, "format"]), 2)

    @unittest.skipIf(os.name == "nt" or not shutil.which("sh"), "install.sh is a printer shell "
                                                                "script")
    def test_check_runs_from_the_download_and_unpacks_nothing(self):
        code = self.mod.main(["--from", self.zip, "check"])
        self.assertIn(code, (0, 1))
        self.assertFalse(os.path.exists(self.target))
        # the download is removed afterwards
        self.assertFalse(os.path.exists(self.zip))


class ComputerInstallerCase(unittest.TestCase):
    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "install_from_computer", os.path.join(ROOT, "onprinter", "install-from-computer.py"))
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)

    def test_the_archive_holds_what_the_printer_needs_and_nothing_heavy(self):
        import io
        import tarfile
        data, count = self.mod.build_archive()
        tar = tarfile.open(fileobj=io.BytesIO(data))
        names = tar.getnames()
        self.assertEqual(len(names), count)
        for needed in ("onprinter/dvscreen/__main__.py", "onprinter/scripts/gui-launcher.sh",
                       "onprinter/scripts/screen-keeper.sh", "onprinter/scripts/console-quiet.sh",
                       "backend/app.py", "frontend/index.html"):
            self.assertIn(needed, names)
        self.assertFalse([
            n for n in names
            if n.startswith(("frontend/demo/", "frontend/media/")) or "__pycache__" in n
        ])
        if os.name != "nt":
            self.assertTrue(tar.getmember("onprinter/scripts/gui-launcher.sh").mode & 0o100)
            self.assertTrue(tar.getmember("onprinter/scripts/screen-keeper.sh").mode & 0o100)
        self.assertLess(len(data), 40 * 1000 * 1000)

    def test_files_are_swapped_whole_and_nothing_lands_outside_the_folder(self):
        import io
        import tarfile
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = os.path.join(tmp, "dejavu1")
        os.makedirs(os.path.join(root, "onprinter", "scripts"))
        old = os.path.join(root, "onprinter", "scripts", "gui-launcher.sh")
        with open(old, "w") as fh:
            fh.write("old\n")
        # a script the printer is running right now keeps its own copy
        running = open(old)
        self.addCleanup(running.close)
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            def add(name, data, mode=0o644, kind=tarfile.REGTYPE):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.type = len(data), mode, kind
                if kind == tarfile.SYMTYPE:
                    info.size, info.linkname = 0, "/etc/passwd"
                tar.addfile(info, io.BytesIO(data) if kind == tarfile.REGTYPE else None)
            add("onprinter/scripts/gui-launcher.sh", b"new\n", 0o755)
            add("onprinter/new/deep.txt", b"deep\n")
            add("../evil.txt", b"evil\n")
            add("/tmp/abs-evil-%d.txt" % os.getpid(), b"evil\n")
            add("onprinter/link", b"", kind=tarfile.SYMTYPE)
        done = subprocess.run([sys.executable, "-c", self.mod.UNPACK, root],
                              input=buf.getvalue(),
                              timeout=60)
        self.assertEqual(done.returncode, 0)
        with open(old) as fh:
            self.assertEqual(fh.read(), "new\n")
        self.assertEqual(running.read(), "old\n")
        if os.name != "nt":
            self.assertTrue(os.stat(old).st_mode & 0o100)
        with open(os.path.join(root, "onprinter", "new", "deep.txt")) as fh:
            self.assertEqual(fh.read(), "deep\n")
        self.assertFalse(os.path.exists(os.path.join(tmp, "evil.txt")))
        self.assertFalse(os.path.exists("/tmp/abs-evil-%d.txt" % os.getpid()))
        self.assertFalse(os.path.lexists(os.path.join(root, "onprinter", "link")))
        left = [n for _, _, files in os.walk(root) for n in files if n.endswith(".dvnew")]
        self.assertEqual(left, [])
        # it travels inside double quotes on the printer's shell
        self.assertNotIn('"', self.mod.UNPACK)

    def test_what_runs_on_the_printer(self):
        self.assertEqual(self.mod.MODES, ("check", "try", "keep", "off", "remove"))
        # install.sh comes on stdin, nothing written
        self.assertIn("sh -s check", self.mod.remote_command("check"))
        self.assertNotIn("extractall", self.mod.remote_command("check"))
        self.assertNotIn("extractall", self.mod.remote_command("off"))
        self.assertTrue(
            self.mod.remote_command("off").endswith("|| echo 'Deja Vu1 is not on this printer.'"))
        self.assertTrue(self.mod.remote_command("try").endswith("install.sh try"))
        self.assertTrue(
            self.mod.remote_command("keep", phone=False).endswith("install.sh keep nophone"))
        self.assertNotIn("extractall", self.mod.remote_command("remove"))
        self.assertEqual(self.mod.main(["192.168.1.60", "wipe"]), 2)


if __name__ == "__main__":
    unittest.main()
