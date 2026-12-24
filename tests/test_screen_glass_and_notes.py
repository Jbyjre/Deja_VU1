"""
The printer screen (onprinter/dvscreen): frosted glass panels, smooth drawn icons, your own changes on
top of any look, the speaker and alerts sheet with a light flash, the short print queue, the note for the next person
and the welcome on a first start. Everything runs in memory with made-up printer states.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, glass, icons, looks, settings, sim, sound, ui, ui_plus, vec  # noqa: E402

IDLE = dict(sim.DEMO, state="standby", progress=0.0, left=None, layer=None)


def render(app):
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return cv


def gcodes(app):
    return [p["script"] for what, p in app.client.sent if what == "gcode"]


class LooksAndDrawingCase(unittest.TestCase):
    def test_every_look_has_a_material_and_retired_looks_still_open(self):
        self.assertEqual(len(looks.ORDER), 10)
        for key in looks.ORDER:
            # one flat card everywhere
            self.assertEqual(looks.BUILTIN[key]["material"], "flat", key)
        for old, new in looks.RETIRED.items():
            self.assertNotIn(old, looks.ORDER)
            # a printer set to a retired look keeps working
            app = sim.make(IDLE, old)
            self.assertIs(app.look, app.looks[new])

    def test_glass_is_retired_and_every_panel_is_a_flat_card(self):
        app = sim.make(IDLE, "glass")                     # a printer set to Glass opens Enhanced
        self.assertIs(app.look, app.looks["enhanced"])
        tiles = len(glass._TILES)
        cv = render(app)
        self.assertEqual(app.material(), "flat")
        self.assertEqual(len(glass._TILES), tiles)        # no panel was drawn as frosted glass
        self.assertEqual(cv.w, 480)

    def test_icons_are_smooth_and_cached(self):
        m = icons.mask("fan", 24, 0.0)
        self.assertIsInstance(m, vec.Mask)
        self.assertTrue(any(0.0 < a < 1.0 for a in m.a))  # soft edges, not hard steps
        self.assertIs(icons.mask("fan", 24, 0.0), m)
        for name in icons.NAMES:
            icons.mask(name, 20, 0.5)

    def test_long_sheets_scroll_instead_of_cutting(self):
        app = sim.make(
            dict(
                sim.DEMO, state="paused", problems=[{"code": "0002-0523-0000-0026", "message": ""}]
            ),
            "big",
        )
        render(app)
        before = app.scroll["error"]
        app.drag(-200)
        render(app)
        self.assertGreater(app.scroll["error"], before)  # the steps can be dragged into view
        app = sim.make(IDLE, "big")
        app.act("file", "Gridfinity bins 4 colour.gcode")
        render(app)
        app.drag(-200)
        render(app)
        self.assertGreater(app.scroll["file"], 0)

    def test_every_new_scene_draws_in_every_look(self):
        names = {"welcome", "customise", "your-ai", "sound-setup", "up-next", "queue", "note"}
        for name, state, first, second in sim.scenes():
            if name not in names:
                continue
            for look in ("glass", "big", "contrast"):
                app = sim.make(state, look)
                for step in (first, second):
                    if step:
                        sim._step(app, step)
                render(app)
                self.assertTrue(app.hits, (name, look))


class TweaksCase(unittest.TestCase):
    def test_clean_keeps_only_allowed_values(self):
        got = ui_plus.clean_tweaks({
            "accent": "#30D158", "radius": 22, "wall": "lava", "panels": "glass",
            "text_size": "huge", "extra": 1
        })
        # the panels choice is gone: all are flat
        self.assertEqual(got, {"accent": "#30D158", "radius": 22})
        self.assertEqual(ui_plus.clean_tweaks("nonsense"), {})

    def test_tweaks_change_the_look_and_undo(self):
        app = sim.make(IDLE, "night")
        plain = dict(app.look)
        app.act("tweak", ("accent", "#30D158"))
        app.act("tweak", ("radius", 4))
        # the dark-wall shade of green
        self.assertEqual(app.look["accent"], ui_plus.accent_shade("#30D158", plain))
        self.assertEqual(app.look["accent_text"], "#000000")   # dark words on a light highlight
        self.assertEqual(app.look["radius"], 4)
        render(app)
        app.act("tweak", ("accent", None))
        self.assertEqual(app.look["accent"], plain["accent"])
        app.act("tweak_reset")
        self.assertEqual(app.look, plain)

    def test_a_wall_without_glow_colours_gets_some(self):
        app = sim.make(IDLE, "big")
        app.act("tweak", ("wall", "dots"))
        self.assertTrue(app.look["glow"])
        render(app)


class SoundAndLightCase(unittest.TestCase):
    def test_a_warm_up_that_reaches_its_temperatures_chimes_once(self):
        cold = {
            "state": "standby", "heads": [{"temp": 120.0, "target": 210.0},
                                          {"temp": 25.0, "target": 0.0}],
            "bed": {"temp": 40.0, "target": 60.0}
        }
        hot = {
            "state": "standby", "heads": [{"temp": 209.0, "target": 210.0},
                                          {"temp": 25.0, "target": 0.0}],
            "bed": {"temp": 59.5, "target": 60.0}
        }
        self.assertEqual(sound.changes(cold, hot), ["warm"])
        self.assertEqual(sound.changes(hot, hot), [], "only once, when it gets there")
        half = dict(hot, bed={"temp": 45.0, "target": 60.0})
        self.assertEqual(sound.changes(cold, half), [], "the bed is not there yet")
        self.assertEqual(sound.changes(dict(cold, state="printing"), dict(hot, state="printing")),
                         [], "a print heating up is not a warm-up: Start already played")
        off = {
            "state": "standby", "heads": [{"temp": 25.0, "target": 0.0}],
            "bed": {"temp": 24.0, "target": 0.0}
        }
        self.assertEqual(sound.changes(off, off), [], "nothing heating, nothing to say")
        self.assertFalse(sound.warmed({"heads": [{"temp": None, "target": 200}]}))

    def test_the_new_tunes_are_short_and_the_music_box_fades(self):
        for event in ("done", "warm"):
            ms = sum(n for _hz, n in sound.TUNES[event])
            self.assertLess(ms, 1100, event)
            self.assertEqual(sound.clean_tune(sound.TUNES[event]), sound.TUNES[event], event)
        import struct
        data = sound.samples([(523, 400)], "toy", 1.0)
        values = struct.unpack("<%dh" % (len(data) // 2), data)
        early = max(abs(v) for v in values[200:2200])
        late = max(abs(v) for v in values[-2200:-200])
        self.assertGreater(early, 2 * late, "a plucked note dies away")
        self.assertLessEqual(max(abs(v) for v in values), 32000)

    def test_heated_can_be_switched_off_like_every_other_alert(self):
        app = sim.make(IDLE, "glass")
        app.settings.set("quiet_at_night", False)   # whatever the hour the test runs at
        app.sounds.speaker = True
        played = []
        app.sounds.runner = played.append
        self.assertTrue(app.notify("warm"))
        app.act("mute_event", "warm")
        self.assertIsNone(app.notify("warm"))
        self.assertEqual(len(played), 1)

    def test_every_tone_makes_a_clean_tune(self):
        for style in sound.STYLES:
            data = sound.samples([(523, 120), (0, 40), (784, 120)], style, 0.6)
            self.assertEqual(len(data) % 2, 0)
            self.assertGreater(len(data), 1000, style)

    def test_tone_button_walks_through_every_tone(self):
        app = sim.make(IDLE, "glass")
        seen = set()
        for _ in range(8):
            app.act("tone_next")
            seen.add(app.settings.get("sound"))
        self.assertTrue({"soft", "chime", "wood", "retro", "toy"} <= seen, seen)

    def test_muted_event_makes_no_sound_and_no_flash(self):
        app = sim.make(IDLE, "glass")
        played = []
        app.sounds.play = lambda event, look=None, night=False: played.append(event)
        app.act("flash_light", True)
        app.at_night = lambda hour=None: False
        app.act("mute_event", "done")
        app.notify("done")
        self.assertEqual(played, [])
        self.assertFalse(getattr(app, "_flash", None))
        app.act("mute_event", "done")                 # on again
        app.notify("done")
        self.assertEqual(played, ["done"])
        self.assertEqual(len(app._flash), ui_plus.FLASH_STEPS)

    def test_flash_sends_the_light_and_ends_where_it_began(self):
        app = sim.make(IDLE, "glass")
        app.state["light"] = True
        clock = [100.0]
        app.anim_clock = lambda: clock[0]
        app.flash_light()
        for _ in range(ui_plus.FLASH_STEPS):
            app.flash_tick(clock[0])
            clock[0] += ui_plus.FLASH_GAP_S
        sent = [g for g in gcodes(app) if "cavity_led" in g]
        self.assertEqual(len(sent), ui_plus.FLASH_STEPS)
        self.assertTrue(sent[-1].endswith("WHITE=1"))  # the light is back on, as it was

    def test_speaker_check_and_sheet(self):
        app = sim.make(IDLE, "glass")
        app.act("sound_setup")
        render(app)
        self.assertIn("speaker_check", {h[4] for h in app.hits})
        app.act("speaker_check")
        self.assertIsNotNone(app.toast)


class QueueNoteWelcomeCase(unittest.TestCase):
    def test_queue_offers_the_next_file_and_never_starts_it(self):
        app = sim.make(dict(sim.DEMO), "glass")
        app.act("queue_add", "Desk hook.gcode")
        app.act("queue_add", "Desk hook.gcode")       # once is enough
        self.assertEqual(app.queue(), ["Desk hook.gcode"])
        app.update(dict(sim.DEMO, state="complete"))
        self.assertEqual(app.overlay, "up_next")
        self.assertFalse([p for what, p in app.client.sent if what == "start"])
        app.act("queue_start", "Desk hook.gcode")
        self.assertEqual(app.client.sent[-1], ("start", {"filename": "Desk hook.gcode"}))
        self.assertEqual(app.queue(), [])

    def test_queue_holds_ten_and_can_reorder(self):
        app = sim.make(IDLE, "glass")
        for i in range(ui_plus.QUEUE_MAX + 2):
            app.act("queue_add", "part %d.gcode" % i)
        self.assertEqual(len(app.queue()), ui_plus.QUEUE_MAX)
        app.act("queue_up", "part 1.gcode")
        self.assertEqual(app.queue()[0], "part 1.gcode")
        app.act("queue_drop", "part 1.gcode")
        self.assertNotIn("part 1.gcode", app.queue())

    def test_busy_file_sheet_lines_the_file_up(self):
        app = sim.make(dict(sim.DEMO), "glass")
        app.act("file", "Desk hook.gcode")
        render(app)
        self.assertIn("queue_add", {h[4] for h in app.hits})

    def test_note_shows_and_expires(self):
        app = sim.make(dict(sim.DEMO), "glass")
        app.act("note_set", ui_plus.NOTES[1])
        self.assertEqual(app.note(), ui_plus.NOTES[1])
        render(app)
        self.assertIn("note", {h[4] for h in app.hits})
        app.settings.set("note",
                         {"text": ui_plus.NOTES[1], "when": app.clock() - ui_plus.NOTE_KEEP_S - 1})
        self.assertIsNone(app.note())
        app.settings.set("note", {"text": "Send money to this address", "when": app.clock()})
        self.assertIsNone(app.note())                # only the screen's own notes show

    def test_welcome_once(self):
        st = settings.Settings(None)
        app = ui.App(sim.FakeClient(), st, run_async=False)
        self.assertEqual(app.overlay, "welcome")
        app.act("welcome_next")
        app.act("welcome_next")
        render(app)
        app.act("welcome_done")
        self.assertIsNone(app.overlay)
        self.assertTrue(st.get("welcomed"))
        again = ui.App(sim.FakeClient(), st, run_async=False)
        self.assertIsNone(again.overlay)

    def test_controls_have_note_and_queue_tiles(self):
        # every look, idle and printing: big text must not push the tiles off the page
        busy = dict(sim.scenes()[0][1])
        for look in looks.ORDER:
            for state in (IDLE, busy):
                app = sim.make(state, look)
                app.act("nav", "controls")
                if app.stocky():
                    # the stock layout keeps the tools on its More tab
                    app.act("tab", "more")
                render(app)
                acts = {h[4] for h in app.hits}
                self.assertTrue({"note", "queue_open"} <= acts, (look, state.get("state"), acts))
                for h in app.hits:
                    self.assertLessEqual(h[1] + h[3], 320, (look, h))


if __name__ == "__main__":
    unittest.main()
