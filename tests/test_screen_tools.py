"""
The printer screen's tools (onprinter/dvscreen): the live top bar (nozzle, bed and Wi-Fi), the Filament sheet with
drawn spools, Temperatures, Calibrate with steps ticked from what the printer reports, the rotating home lines, and a
press of every button on every screen to show that each one does something. Everything runs in memory against a
stand-in printer that records what would have been sent.
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, device, looks, phrases, sim, spool, ui_tools   # noqa: E402

IDLE = dict(sim.DEMO, state="standby", progress=0.0, left=None, layer=None, homed="")

# A press may change nothing when it picks the choice that is already picked (the page you are on, the tab that is
# open, a setting already set). Any other press that changes nothing on screen and sends nothing is a dead button.
CHOICES = {
    "nav", "settings_tab", "look", "sleep", "bright", "glance", "phrases", "sound_set",
    "night_sound",
    # phone_pick: the help sheet's Video, Guide, Search
    "animations", "tweak", "live_after", "phone_pick",
    # the layer slider: a finger moves it (tests/test_screen_layers.py); a tap on it must
    # only not leave
    "live_layer"
}


def render(app):
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return cv


def gcodes(app):
    return [p["script"] for what, p in app.client.sent if what == "gcode"]


class RefusingClient(sim.FakeClient):
    def command(self, what, wait=None, **params):
        self.sent.append((what, params))
        return False, "Must home axis first"


class TopBarCase(unittest.TestCase):
    def test_wifi_level_reads_the_kernel_link_quality(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "wireless")
            with open(path, "w") as f:
                f.write("Inter-| sta-|   Quality        |   Discarded packets\n"
                        " face | tus | link level noise |  nwid  crypt   frag\n"
                        " wlan0: 0000   49.  -61.  -256        0      0      0\n")
            self.assertAlmostEqual(device.wifi_level(path), 0.7)
            self.assertIsNone(device.wifi_level(os.path.join(d, "missing")))

    def test_wifi_is_cached_and_a_failing_reader_shows_none(self):
        app = sim.make(IDLE, "enhanced")
        calls = []
        app.read_wifi = lambda: calls.append(1) or 0.5
        app._wifi = (-99.0, None)
        self.assertEqual(app.wifi(), 0.5)
        self.assertEqual(app.wifi(), 0.5)
        self.assertEqual(len(calls), 1)                 # read again at most every ten seconds

        def broken():
            raise OSError("no such file")
        app.read_wifi = broken
        app._wifi = (-99.0, None)
        self.assertIsNone(app.wifi())

    def test_top_bar_draws_with_and_without_wifi_in_every_look(self):
        for key in looks.ORDER:
            for level in (None, 0.0, 0.9):
                app = sim.make(dict(IDLE, bed={"temp": 41.0, "target": 60.0}), key)
                app.read_wifi = lambda level=level: level
                render(app)


class FilamentAndTemperaturesCase(unittest.TestCase):
    def test_feed_and_pick_a_head(self):
        app = sim.make(IDLE, "enhanced")
        app.act("filament_open", 2)
        # the stock layout gives Filament a page of its own
        self.assertEqual(app.page, "filament")
        render(app)
        app.act("feed", 2)
        app.act("head_pick", 1)
        self.assertEqual(gcodes(app), ["AUTO_FEEDING EXTRUDER=2", "T1"])
        other = sim.make(IDLE, "dashboard")         # the other layouts keep it as a sheet
        other.act("filament_open", 2)
        self.assertEqual(other.overlay, "filament")

    def test_nothing_is_fed_or_swapped_during_a_print(self):
        app = sim.make(sim.DEMO, "enhanced")
        app.act("feed", 0)
        app.act("head_pick", 3)
        self.assertEqual(gcodes(app), [])

    def test_heater_targets_and_presets(self):
        app = sim.make(IDLE, "enhanced")
        app.act("temps_open", None)
        render(app)
        app.act("temp_set", ("heater_bed", 65))
        app.act("temp_preset", (80, 240))
        self.assertEqual(gcodes(app), ["SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=65",
                                       "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=80",
                                       "SET_HEATER_TEMPERATURE HEATER=extruder TARGET=240"])

    def test_spools_are_drawn_and_cached(self):
        cv = canvas.Canvas(80, 80)
        spool.draw(cv, 40, 40, 60, (220, 40, 40), 0.25)
        reds = sum(1 for i in range(0, len(cv.buf), 3) if cv.buf[i] > 150 and cv.buf[i + 1] < 90)
        self.assertGreater(reds, 50)
        spool.draw(cv, 40, 40, 60, (220, 40, 40), 0.25)
        spool.draw(cv, 40, 40, 60, (220, 40, 40), 0.0, empty=True)


class CalibrateCase(unittest.TestCase):
    def test_scripts_match_the_printer(self):
        app = sim.make(IDLE, "enhanced")
        self.assertEqual(app.script_for("mesh"), "G28\nBED_MESH_CALIBRATE")
        app.state = dict(app.state, homed="xyz")
        self.assertEqual(app.script_for("mesh"), "BED_MESH_CALIBRATE")
        self.assertEqual(app.script_for("shaper"), "SHAPER_CALIBRATE")
        self.assertEqual(app.script_for("pid_bed"), "PID_CALIBRATE HEATER=heater_bed TARGET=60")
        self.assertEqual(app.script_for("pid_head"), "PID_CALIBRATE HEATER=extruder TARGET=210")

    def test_a_run_ticks_its_steps_and_finishes(self):
        app = sim.make(IDLE, "enhanced")
        app.act("calibrate_open", None)
        render(app)
        app.act("calib_ask", "mesh")
        render(app)
        app.act("calib_go", "mesh")
        self.assertEqual(gcodes(app), ["G28\nBED_MESH_CALIBRATE"])
        self.assertIs(app.job["done"], True)
        self.assertTrue(all(done for _words, done in app.job_steps()))
        render(app)
        app.act("job_close", None)
        self.assertIsNone(app.job)

    def test_a_refused_run_says_so_in_words(self):
        app = sim.make(IDLE, "enhanced")
        app.client = RefusingClient()
        app.act("calib_go", "shaper")
        self.assertIs(app.job["done"], False)
        self.assertEqual(app.job["said"], "Must home axis first")
        self.assertFalse(app.job_steps()[1][1])
        render(app)

    def test_no_calibration_during_a_print(self):
        app = sim.make(sim.DEMO, "enhanced")
        app.act("calib_go", "mesh")
        self.assertEqual(gcodes(app), [])
        self.assertIsNone(app.job)

    def test_every_calibration_has_words(self):
        for key, info in ui_tools.CALIBRATIONS.items():
            for field in ("title", "about", "seconds"):
                self.assertTrue(info.get(field), (key, field))


class HomeLinesCase(unittest.TestCase):
    def test_lines_rotate_fit_and_read_cleanly(self):
        everything = phrases.IDLE + phrases.PRINTING + phrases.DONE
        self.assertEqual(len(set(everything)), len(everything))
        self.assertNotEqual(phrases.pick("idle", 0), phrases.pick("idle", phrases.PERIOD))
        width = canvas.font("small").width
        for line in everything:
            self.assertNotIn("—", line)
            self.assertLessEqual(width(line), 284, line)   # one line on the home card

    def test_lines_take_turns_with_the_layer_and_can_be_switched_off(self):
        app = sim.make(sim.DEMO, "enhanced")
        app.anim_clock = lambda: 1.0
        self.assertEqual(app.fun_line("printing", "Layer 3 of 9"), "Layer 3 of 9")
        app.anim_clock = lambda: 9.5
        self.assertIn(app.fun_line("printing", "Layer 3 of 9"), phrases.PRINTING)
        app.act("phrases", False)
        self.assertEqual(app.fun_line("printing", "Layer 3 of 9"), "Layer 3 of 9")
        self.assertIsNone(app.fun_line("idle"))


class EveryButtonCase(unittest.TestCase):
    def fresh(self, scene, key):
        _name, state, a, b = scene
        app = sim.make(state, key)
        sim._run(app, a, b)
        return app

    def frame(self, app):
        return bytes(render(app).buf)

    def test_every_button_does_something(self):
        for key in ("enhanced", "big", "dashboard"):
            seen = set()
            for scene in sim.scenes():
                app = self.fresh(scene, key)
                self.frame(app)
                for hit in list(app.hits):
                    action, arg = hit[4], hit[5]
                    if (scene[0], action, repr(arg)) in seen:
                        continue
                    seen.add((scene[0], action, repr(arg)))
                    app2 = self.fresh(scene, key)
                    before = self.frame(app2)
                    sent = len(app2.client.sent)
                    kept = repr(sorted(app2.settings.data.items()))
                    app2.act(action, arg)
                    changed = (self.frame(app2) != before or len(app2.client.sent) != sent
                               or repr(sorted(app2.settings.data.items())) != kept)
                    if not changed:
                        self.assertIn(action, CHOICES, (key, scene[0], action, arg))


if __name__ == "__main__":
    unittest.main()
