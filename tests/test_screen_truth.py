"""The screen shows what the printer is doing: a hot head is never drawn cold, a refused command does not stay on screen,
old numbers are marked old, and what the printer does not report is shown as unknown."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "onprinter"))

from dvscreen import canvas, moon, sim, ui_stock_pages   # noqa: E402


class Recording(canvas.Canvas):
    """A canvas that remembers every word drawn on it and in which colour."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.said = []

    def text(self, x, y, s, fg, fontname="body", bg=None, maxw=None):
        self.said.append((str(s), fg))
        return super().text(x, y, s, fg, fontname, bg, maxw)


def idle():
    return next(sc[1] for sc in sim.scenes() if sc[0] == "home-idle")


def draw(app):
    cv = Recording(480, 320)
    app.render(cv)
    return cv


def words(cv):
    return [s for s, _c in cv.said]


def with_heads(state, **kw):
    out = dict(state)
    out["heads"] = [dict(h, **kw) if h["index"] == 0 else h for h in state["heads"]]
    return out


class FakeClient:
    def __init__(self, answers):
        self.answers = list(answers)
        self.needs_key = False

    def query(self):
        return self.answers.pop(0) if self.answers else {}


STATUS = {
    "print_stats": {"state": "standby"}, "heater_bed": {"temperature": 30.0, "target": 0},
    "extruder": {"temperature": 30.0, "target": 0},
    "toolhead": {"extruder": "extruder", "homed_axes": "xyz"}, "webhooks": {"state": "ready"}
}


class ThePollerNeverShowsOldNumbersAsNew(unittest.TestCase):
    def poller(self, answers):
        t = [100.0]
        p = moon.Poller(FakeClient(answers), clock=lambda: t[0])
        return p, t

    def test_a_missed_answer_keeps_the_last_reading_marked_old_then_gives_up(self):
        p, t = self.poller([STATUS, {}, {}, STATUS])
        self.assertTrue(p.step()["connected"])
        self.assertNotIn("stale", p.state)
        t[0] += 3.0
        got = p.step()
        self.assertTrue(got["connected"])
        self.assertEqual(got["stale"], 3.0)
        self.assertEqual(got["bed"], p.good[0]["bed"])
        t[0] += 6.0                                            # 9 s with no answer: not answering
        gave_up = p.step()
        self.assertEqual((gave_up["connected"], gave_up["why"]), (False, "unreachable"))
        self.assertNotIn("stale", gave_up)
        t[0] += 1.0
        again = p.step()
        self.assertTrue(again["connected"])
        self.assertNotIn("stale", again)

    def test_a_printer_that_asks_for_a_key_is_not_given_a_grace(self):
        p, t = self.poller([STATUS, {}])
        p.step()
        p.client.needs_key = True
        t[0] += 2.0
        got = p.step()
        self.assertEqual((got["connected"], got["why"]), (False, "key"))
        self.assertNotIn("stale", got)

    def test_it_asks_every_second_while_a_heater_climbs_or_a_hot_head_cools(self):
        p, _t = self.poller([])
        cold = moon.normalise(STATUS)
        self.assertEqual(p.interval(), 2.5)
        p.state = cold
        self.assertEqual(p.interval(), 2.5)
        heating = moon.normalise(dict(STATUS, heater_bed={"temperature": 30.0, "target": 60}))
        p.state = heating
        self.assertEqual(p.interval(), 1.0)
        cooling = moon.normalise(dict(STATUS, extruder={"temperature": 180.0, "target": 0}))
        p.state = cooling
        self.assertEqual(p.interval(), 1.0)
        at_target = moon.normalise(dict(STATUS, heater_bed={"temperature": 60.2, "target": 60}))
        p.state = at_target
        self.assertEqual(p.interval(), 2.5)
        p.asleep = True
        self.assertEqual(p.interval(), 10.0)

    def test_the_screen_marks_old_numbers(self):
        fresh = sim.make(idle(), "enhanced")
        old = sim.make(dict(idle(), stale=6.0), "enhanced")
        self.assertIn("may be old", old.hint()[0])
        self.assertIsNone(fresh.hint())
        self.assertNotEqual(bytes(draw(fresh).buf), bytes(draw(old).buf))
        old.act("nav", "controls")
        # the Control page draws too, in dim colours
        draw(old)


class AHotHeadIsNeverDrawnCold(unittest.TestCase):
    def test_the_status_bar_draws_a_hot_or_heating_head_in_the_warning_colour(self):
        for temp, target, hot in [(24.0, 0, False), (200.0, 0, True), (120.0, 210, True),
                                  (210.0, 210, False)]:
            app = sim.make(with_heads(idle(), temp=temp, target=target), "enhanced")
            cv = draw(app)
            colour = next(c for s, c in cv.said if s.endswith("°C") and "|" in s)
            self.assertEqual(colour == app.c("warn"), hot, (temp, target))

    def test_the_cards_say_heating_or_cooling(self):
        app = sim.make(with_heads(idle(), temp=200.0, target=0), "enhanced")
        self.assertEqual(app.heat_tag({"temp": 200.0, "target": 0}), "Cooling")
        self.assertEqual(app.heat_tag({"temp": 100.0, "target": 210}), "Heating")
        self.assertIsNone(app.heat_tag({"temp": 210.0, "target": 210}))
        self.assertIsNone(app.heat_tag({"temp": 25.0, "target": 0}))
        app.act("nav", "controls")
        app.act("tab", "heads")
        self.assertTrue(any("Cooling" in w for w in words(draw(app))))

    def test_every_number_on_screen_is_the_printers_reading(self):
        for temp in (0.0, 24.4, 24.6, 59.5, 99.9, 219.5, 300.0):
            for target in (0.0, 60.0, 220.0):
                state = with_heads(dict(idle(), bed={"temp": temp, "target": target}),
                                   temp=temp,
                                   target=target)
                app = sim.make(state, "enhanced")
                shown = words(draw(app))
                self.assertIn(ui_stock_pages.deg(temp), " ".join(shown), (temp, target))
                app.act("nav", "controls")
                shown = words(draw(app))
                self.assertIn("%s/%s" % (ui_stock_pages.deg(temp), ui_stock_pages.deg(target)),
                              shown, (temp, target))


class ARefusedCommandDoesNotStayOnScreen(unittest.TestCase):
    def refusing(self):
        app = sim.make(idle(), "enhanced")
        app.client.gcode = lambda script, wait=None: (False, "Heater is not allowed")
        app.act("nav", "controls")
        return app

    def test_a_refused_heat_goes_back_to_the_printers_own_target(self):
        app = self.refusing()
        app.act("adj", ("bed", 70))
        self.assertEqual(app.target_of("heater_bed", app.state["bed"]), app.state["bed"]["target"])
        self.assertIn("Refused", app.toast[0])
        self.assertTrue(app.toast[2])

    def test_a_refused_speed_fan_and_light_do_not_stay_either(self):
        app = self.refusing()
        app.act("adj", ("speed", 160))
        app.act("adj", ("fan", 80))
        app.act("light")
        self.assertEqual(app._pend, {})
        self.assertEqual(
            app.adjust_spec("speed")["target"], round((app.state.get("speed") or 1.0) * 100))

    def test_an_accepted_command_shows_at_once_until_the_printer_reports_it(self):
        app = sim.make(idle(), "enhanced")
        app.act("adj", ("bed", 70))
        self.assertEqual(app.target_of("heater_bed", app.state["bed"]), 70)
        app.update(dict(app.state, bed={"temp": 25.0, "target": 70.0}))
        self.assertEqual(app.target_of("heater_bed", app.state["bed"]), 70.0)


class WhatThePrinterDoesNotSayIsShownAsUnknown(unittest.TestCase):
    def test_an_unreported_light_shows_a_dash_not_off(self):
        app = sim.make(dict(idle(), light=None), "enhanced")
        self.assertFalse(app.light_known())
        app.act("nav", "controls")
        shown = words(draw(app))
        self.assertIn("-", shown)
        self.assertEqual(shown.count("OFF"), 1)                      # the fan's, not the light's
        reported = sim.make(dict(idle(), light=False), "enhanced")
        reported.act("nav", "controls")
        self.assertEqual(words(draw(reported)).count("OFF"), 2)

    def test_an_axis_that_is_not_homed_has_no_position(self):
        app = sim.make(dict(idle(), homed="x", pos=[100.0, 120.0, 30.0]), "enhanced")
        app.act("nav", "controls")
        app.act("tab", "move")
        shown = words(draw(app))
        self.assertIn("X:100.0   Y:?   Z:?", shown)
        self.assertTrue(any("Not homed" in w for w in shown))
        homed = sim.make(dict(idle(), homed="xyz", pos=[100.0, 120.0, 30.0]), "enhanced")
        homed.act("nav", "controls")
        homed.act("tab", "move")
        self.assertIn("X:100.0   Y:120.0   Z:30.0", words(draw(homed)))

    def test_the_time_left_is_called_an_estimate(self):
        app = sim.make(sim.DEMO, "enhanced")
        self.assertTrue(any(
            w.startswith("about ") and w.endswith("left") for w in words(draw(app))))


if __name__ == "__main__":
    unittest.main()
