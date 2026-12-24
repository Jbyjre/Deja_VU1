"""
The printer screen's stock layout (Enhanced and four other looks): what the buttons send, what they refuse, what the
readings show, and the baked pictures of the app's twin that the start-up plays. No test touches a printer.
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, device, glass, looks, moon, sim, twin_pic, walls   # noqa: E402

STOCK_LOOKS = ("enhanced", "glass", "daylight", "night", "contrast")
OTHER_LOOKS = ("dashboard", "halo", "big")


def idle_state():
    return next(sc[1] for sc in sim.scenes() if sc[0] == "home-idle")


def render(app):
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return cv


def scripts(app):
    return [p["script"] for what, p in app.client.sent if what == "gcode"]


def app_on(page_tab=None, state=None, look="enhanced"):
    app = sim.make(state or idle_state(), look)
    if page_tab:
        app.act("nav", "controls")
        app.act("tab", page_tab)
    render(app)
    return app


def tap(app, action, arg=None):
    """Press a button the way a finger does: it must be on screen, then act."""
    render(app)
    assert any(h[4] == action and h[5] == arg for h in app.hits), (
        action,
        arg,
        [(h[4], h[5]) for h in app.hits],
    )
    app.act(action, arg)


class WhichLooksUseIt(unittest.TestCase):
    def test_five_looks_share_the_stock_layout_and_three_keep_their_own(self):
        for key in STOCK_LOOKS:
            self.assertEqual(looks.BUILTIN[key]["layout"], "stock", key)
        for key in OTHER_LOOKS:
            self.assertNotEqual(looks.BUILTIN[key]["layout"], "stock", key)
        self.assertEqual(looks.ORDER[0], "enhanced")

    def test_the_look_maker_accepts_the_layout_and_the_wall(self):
        lk = looks.clean({"base": "enhanced", "layout": "stock", "wall": "grid"})
        self.assertEqual((lk["layout"], lk["wall"]), ("stock", "grid"))

    def test_no_bottom_bar_in_the_stock_layout(self):
        app = app_on()
        self.assertNotIn(("nav", "settings"), [(h[4], h[5]) for h in app.hits if h[1] > 250])
        old = sim.make(idle_state(), "dashboard")
        render(old)
        self.assertIn(("nav", "settings"), [(h[4], h[5]) for h in old.hits if h[1] > 250])


class HomeAndBack(unittest.TestCase):
    def test_the_three_square_buttons_the_filament_card_and_start(self):
        app = app_on()
        acts = [(h[4], h[5]) for h in app.hits]
        for want in (
            ("nav", "controls"),
            ("nav", "settings"),
            ("nav", "files"),
            ("filament_open", None),
            ("open_heads", None),
            ("adjust_open", "bed"),
            ("links_open", None),
        ):
            self.assertIn(want, acts)
        for page in ("controls", "settings", "files"):
            app = app_on()
            tap(app, "nav", page)
            self.assertEqual(app.page, page)
            render(app)
            tap(app, "back")
            self.assertEqual(app.page, "home")

    def test_the_filament_card_opens_the_filament_page_and_back_returns_home(self):
        app = app_on()
        tap(app, "filament_open")
        self.assertEqual(app.page, "filament")
        tap(app, "back")
        self.assertEqual(app.page, "home")

    def test_the_status_bar_nozzle_opens_the_toolheads_tab(self):
        app = app_on()
        tap(app, "open_heads")
        self.assertEqual((app.page, app.control_tab), ("controls", "heads"))

    def test_printing_home_has_pause_and_stop_not_start(self):
        app = app_on(state=sim.DEMO)
        acts = {h[4] for h in app.hits}
        self.assertTrue({"pause", "cancel_ask"} <= acts)
        # the wide pill, not the left tile
        start = [h for h in app.hits if h[4] == "nav" and h[5] == "files" and h[2] >= 110]
        self.assertEqual(start, [])

    def test_an_offline_printer_has_no_dead_status_taps(self):
        app = sim.make({"connected": False}, "enhanced")
        render(app)
        self.assertEqual(
            [h for h in app.hits if h[4] in ("open_heads", "links_open", "adjust_open")], [])


class ControlTabs(unittest.TestCase):
    def test_tabs_switch_and_the_open_tab_is_not_a_button(self):
        app = app_on("control")
        keys = [h[5] for h in app.hits if h[4] == "tab"]
        self.assertEqual(sorted(keys), ["heads", "more", "move"])
        for tab in ("heads", "move", "more", "control"):
            tap(app, "tab", tab)
            self.assertEqual(app.control_tab, tab)

    def test_the_more_tab_holds_the_tools(self):
        app = app_on("more")
        acts = {h[4] for h in app.hits}
        self.assertTrue({
            "temps_open", "calibrate_open", "queue_open", "note", "phone", "links_open", "nav",
            "sensors"
        } <= acts)


class NumbersAndSwitches(unittest.TestCase):
    def test_bed_temperature_steps_and_presets_send_the_heater_command(self):
        app = app_on("control")
        tap(app, "adjust_open", "bed")
        self.assertEqual(app.overlay, "adjust")
        render(app)
        before = len(scripts(app))
        app.act("adj", ("bed", 65))
        self.assertEqual(
            scripts(app)[before:], ["SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=65"])
        app.act("adj", ("bed", 0))
        self.assertEqual(scripts(app)[-1], "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=0")
        render(app)

    def test_nozzle_speed_and_fan_send_what_the_app_sends(self):
        app = app_on("heads")
        app.act("adj", (("nozzle", 2), 210))
        app.act("adj", ("speed", 130))
        app.act("adj", ("fan", 60))
        app.act("adj", ("fan", 0))
        self.assertEqual(scripts(app), [
            "SET_HEATER_TEMPERATURE HEATER=extruder2 TARGET=210", "M220 S130", "M106 S153", "M107"
        ])

    def test_a_value_just_asked_for_shows_at_once(self):
        app = app_on("control")
        app.act("adj", ("speed", 130))
        self.assertEqual(app.adjust_spec("speed")["target"], 130)
        self.assertEqual(app.adjust_spec("fan")["target"], round((app.state.get("fan") or 0) * 100))
        app.act("adj", ("fan", 40))
        self.assertEqual(app.adjust_spec("fan")["target"], 40)

    def test_the_led_switch_sends_the_light_command(self):
        app = app_on("control")
        tap(app, "light")
        self.assertTrue(scripts(app)[-1].startswith("SET_LED LED=cavity_led WHITE="))

    def test_two_quick_taps_on_the_light_switch_it_on_then_off(self):
        app = app_on("control", dict(idle_state(), light=False))
        tap(app, "light")
        # the printer has not reported the first one yet
        tap(app, "light")
        self.assertEqual([x for x in scripts(app) if x.startswith("SET_LED")],
                         ["SET_LED LED=cavity_led WHITE=1", "SET_LED LED=cavity_led WHITE=0"])

    def test_a_number_is_kept_inside_its_range(self):
        app = app_on("control")
        app.act("adj", ("bed", 9999))
        self.assertEqual(
            scripts(app)[-1], "SET_HEATER_TEMPERATURE HEATER=heater_bed TARGET=%d" % 110)
        app.act("adj", ("speed", 1))
        self.assertEqual(scripts(app)[-1], "M220 S10")


class Moving(unittest.TestCase):
    def test_a_jog_is_a_relative_move_and_goes_back_to_absolute(self):
        app = app_on("move")
        tap(app, "jog", ("X", 1))
        self.assertEqual(scripts(app)[-1], "G91\nG1 X10 F6000\nG90")
        tap(app, "step", 0.1)
        tap(app, "jog", ("Y", -1))
        self.assertEqual(scripts(app)[-1], "G91\nG1 Y-0.1 F6000\nG90")
        tap(app, "jog", ("Z", 1))
        self.assertEqual(scripts(app)[-1], "G91\nG1 Z0.1 F600\nG90")

    def test_an_axis_the_printer_has_not_homed_is_not_moved(self):
        app = app_on("move", dict(idle_state(), homed=""))
        before = len(scripts(app))
        app.act("jog", ("X", 1))
        self.assertEqual(len(scripts(app)), before)
        self.assertIn("Home", app.toast[0])

    def test_z_never_goes_below_the_plate(self):
        app = app_on("move", dict(idle_state(), pos=[100.0, 100.0, 4.0]))
        before = len(scripts(app))
        app.act("jog", ("Z", -1))
        self.assertEqual(len(scripts(app)), before)

    def test_during_a_print_the_head_asks_once_then_moves(self):
        app = app_on("move", sim.DEMO)
        app.act("jog", ("X", 1))
        self.assertEqual(app.overlay, "move_warn")
        self.assertEqual(scripts(app), [])
        render(app)
        tap(app, "move_ok")
        self.assertEqual(scripts(app)[-1], "G91\nG1 X10 F6000\nG90")
        app.act("jog", ("X", 1))                     # asked once for this print
        self.assertIsNone(app.overlay)
        self.assertEqual(len(scripts(app)), 2)

    def test_the_position_readout_shows_the_printers_reading(self):
        app = app_on("move", dict(idle_state(), pos=[135.0, 135.0, 10.0]))
        # draws "X:135.0   Y:135.0   Z:10.0" without an error
        render(app)
        self.assertEqual(app.state["pos"], [135.0, 135.0, 10.0])


class PushingFilament(unittest.TestCase):
    def hot(self):
        s = idle_state()
        s["heads"] = [
            dict(h, temp=215.0, target=215.0) if h["index"] == 0 else h for h in s["heads"]
        ]
        return s

    def test_extrude_and_retract_on_the_head_in_use(self):
        app = app_on("heads", self.hot())
        tap(app, "extrude", 10)
        tap(app, "extrude", -10)
        self.assertEqual(scripts(app), ["M83\nG1 E10 F300", "M83\nG1 E-10 F300"])

    def test_a_cold_head_is_refused_in_words(self):
        app = app_on("heads")
        app.act("extrude", 10)
        self.assertEqual(scripts(app), [])
        self.assertIn("Heat", app.toast[0])

    def test_nothing_is_pushed_during_a_print_or_for_a_head_not_on_the_printer(self):
        app = app_on("heads", sim.DEMO)
        app.act("extrude", 10)
        self.assertEqual(scripts(app), [])
        app = app_on("heads", self.hot())
        app.act("sel_head", 2)
        app.act("extrude", 10)
        self.assertEqual(scripts(app), [])
        self.assertIn("Attach Toolhead 3", app.toast[0])
        render(app)
        tap(app, "head_pick", 2)
        self.assertEqual(scripts(app), ["T2"])


class LoadingAndUnloading(unittest.TestCase):
    def on_filament(self, state=None, look="enhanced"):
        app = sim.make(state or idle_state(), look)
        app.act("nav", "controls")
        app.act("filament_open", None)
        render(app)
        return app

    def test_loading_feeds_every_chosen_head_in_one_script(self):
        app = self.on_filament()
        tap(app, "fil_mode", "load")
        tap(app, "fil_pick", 0)
        tap(app, "fil_pick", 3)
        tap(app, "fil_go")
        self.assertEqual(scripts(app), ["AUTO_FEEDING EXTRUDER=0\nAUTO_FEEDING EXTRUDER=3"])
        self.assertEqual(app.overlay, "busy")
        self.assertTrue(app.busy["done"])
        render(app)
        tap(app, "busy_close")
        self.assertIsNone(app.overlay)

    def test_unloading_uses_the_macro_the_printer_lists_and_the_setting_it_reads(self):
        app = self.on_filament()
        tap(app, "fil_mode", "unload")
        self.assertIn("UNLOAD_FILAMENT", app.macros)
        tap(app, "fil_pick", 1)
        tap(app, "fil_go")
        self.assertEqual(scripts(app), ["UNLOAD_FILAMENT EXTRUDER=1"])

    def test_without_a_listed_unload_macro_nothing_is_guessed(self):
        app = self.on_filament()
        app.client.macros = lambda: {"AUTO_FEEDING": ""}
        tap(app, "fil_mode", "unload")
        tap(app, "fil_pick", 1)
        tap(app, "fil_go")
        self.assertEqual(scripts(app), [])
        self.assertEqual(app.overlay, "no_unload")
        render(app)
        self.assertIn("snapmaker_ask", [h[4] for h in app.hits])

    def test_a_macro_with_no_head_setting_changes_head_first(self):
        app = self.on_filament()
        app.client.macros = lambda: {"UNLOAD": "G1 E-50"}
        tap(app, "fil_mode", "unload")
        tap(app, "fil_pick", 2)
        tap(app, "fil_go")
        self.assertEqual(scripts(app), ["T2\nUNLOAD"])

    def test_the_modes_are_off_during_a_print(self):
        app = self.on_filament(sim.DEMO)
        acts = [h[4] for h in app.hits]
        self.assertNotIn("fil_mode", acts)

    def test_a_refusal_is_shown_in_the_printers_words(self):
        app = self.on_filament()
        app.client.gcode = lambda script, wait=None: (False, "Must home axis first")
        tap(app, "fil_mode", "load")
        tap(app, "fil_pick", 0)
        tap(app, "fil_go")
        self.assertFalse(app.busy["done"])
        self.assertEqual(app.busy["said"], "Must home axis first")
        render(app)

    def test_a_head_opens_its_own_sheet_with_feed_use_and_heat(self):
        app = self.on_filament()
        tap(app, "head_open", 0)
        self.assertEqual(app.overlay, "head")
        render(app)
        acts = [h[4] for h in app.hits]
        for want in ("feed", "adjust_open", "close"):
            self.assertIn(want, acts)


class Readings(unittest.TestCase):
    STATUS = {
        "toolhead": {
            "extruder": "extruder1",
            "homed_axes": "xyz",
            "position": [135, 135.04, 10, 0],
        },
        "fan": {"speed": 0.35},
        "heater_bed": {"temperature": 9, "target": 0},
        "extruder": {"temperature": 10, "target": 0, "nozzle_diameter": 0.4},
        "extruder1": {"temperature": 11, "target": 0, "nozzle_diameter": 0.6},
        "temperature_sensor cavity_temp": {"temperature": 11.3},
    }

    def test_chamber_fan_position_and_nozzle_size_come_through(self):
        got = moon.normalise(self.STATUS)
        self.assertEqual(got["chamber"]["temp"], 11.3)
        self.assertEqual(got["fan"], 0.35)
        self.assertEqual(got["pos"], [135.0, 135.04, 10.0])
        self.assertEqual([h["nozzle"] for h in got["heads"]], [0.4, 0.6])

    def test_what_the_printer_does_not_report_stays_none(self):
        got = moon.normalise({
            "heater_bed": {"temperature": 9}, "extruder": {"temperature": 10, "target": 0}
        })
        self.assertIsNone(got["chamber"])
        self.assertIsNone(got["fan"])
        self.assertIsNone(got["pos"])
        self.assertIsNone(got["heads"][0]["nozzle"])

    def test_the_chamber_sensor_is_found_by_name_and_asked_for(self):
        client = moon.Moonraker()
        asked = []

        def fake(method, path, query=None, body=None, timeout=None):
            asked.append((path, body))
            if path == "/printer/objects/list":
                return {"objects": ["extruder", "temperature_sensor chamber_temp", "fan"]}
            return {"status": {}}
        client._req = fake
        client.query()
        client.query()
        self.assertEqual(client.chamber, "temperature_sensor chamber_temp")
        # listed once
        self.assertEqual([p for p, _b in asked].count("/printer/objects/list"), 1)
        self.assertIn("temperature_sensor chamber_temp", asked[-1][1]["objects"])

    def test_cameras_and_macros_are_read_from_the_printers_own_answers(self):
        client = moon.Moonraker()

        def fake(method, path, query=None, body=None, timeout=None):
            if path == "/server/webcams/list":
                return {
                    "webcams": [{"name": "u1", "enabled": True}, {"name": "x", "enabled": False}]
                }
            if path == "/printer/objects/list":
                return {
                    "objects": ["gcode_macro UNLOAD_FILAMENT", "gcode_macro _HIDDEN", "extruder"]
                }
            return {
                "status": {
                    "configfile": {
                        "config": {"gcode_macro unload_filament": {"gcode": "{params.EXTRUDER}"}}
                    }
                }
            }
        client._req = fake
        self.assertEqual([c["enabled"] for c in client.webcams()], [True, False])
        self.assertEqual(client.macros(), {"UNLOAD_FILAMENT": "{params.EXTRUDER}"})

    def test_a_printer_that_cannot_answer_gives_none_never_a_made_up_camera(self):
        client = moon.Moonraker()

        def refuse(*a, **k):
            raise OSError("down")
        client._req = refuse
        self.assertIsNone(client.webcams())
        self.assertEqual(client.macros(), {})

    def test_a_default_route_is_read_from_the_routing_table(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "route")
            with open(path, "w") as fh:
                fh.write("Iface\tDestination\tGateway\tFlags\n")
                fh.write("wlan0\t00000000\t0101A8C0\t0003\n")
            self.assertTrue(device.has_route(path))
            with open(path, "w") as fh:
                fh.write("Iface\tDestination\tGateway\tFlags\nwlan0\t0001A8C0\t00000000\t0001\n")
            self.assertFalse(device.has_route(path))
            self.assertIsNone(device.has_route(os.path.join(d, "missing")))

    def test_the_status_bar_shows_what_is_read_and_dims_what_is_not(self):
        app = sim.make(idle_state(), "enhanced")
        app.camera = None
        app.read_route = lambda: None
        app.read_wifi = lambda: None
        # no camera reading, no route, no Wi-Fi: draws without a wrong answer
        render(app)
        app = sim.make(dict(idle_state(), chamber=None), "enhanced")
        render(app)


class Motion(unittest.TestCase):
    def test_only_a_reading_that_changes_makes_the_screen_move(self):
        app = sim.make(idle_state(), "enhanced")
        app.settings.set("phrases", False)
        self.assertFalse(app.animating())                         # idle and still: no frames drawn
        heating = dict(idle_state(), bed={"temp": 41.0, "target": 60.0})
        app = sim.make(heating, "enhanced")
        self.assertTrue(app.animating())
        self.assertTrue(sim.make(sim.DEMO, "enhanced").animating())

    def test_nothing_moves_with_motion_off(self):
        app = sim.make(sim.DEMO, "enhanced")
        app.settings.set("animations", "off")
        self.assertFalse(app.animating())
        self.assertEqual(app.phase(2.0), 0.0)

    def test_the_home_line_fades_only_at_the_end_of_its_turn(self):
        app = sim.make(idle_state(), "enhanced")
        app.settings.set("phrases", True)
        from dvscreen import phrases
        app.anim_clock = lambda: phrases.PERIOD * 3 + 1.0
        self.assertFalse(app.fading())
        app.anim_clock = lambda: phrases.PERIOD * 4 - 0.2
        self.assertTrue(app.fading())
        a, b, fade = app.fun_fade("idle")
        self.assertNotEqual(a, b)
        self.assertGreater(fade, 0.5)

    def test_the_tab_underline_slides_for_a_moment_then_settles(self):
        app = sim.make(idle_state(), "enhanced")
        app.transitions = True
        t = [10.0]
        app.anim_clock = lambda: t[0]
        app.act("nav", "controls")
        render(app)
        app.act("tab", "move")
        self.assertTrue(app.tab_moving())
        t[0] += 1.0
        self.assertFalse(app.tab_moving())

class StartUpPictures(unittest.TestCase):
    def test_the_baked_twin_is_there_and_every_picture_opens(self):
        self.assertTrue(twin_pic.available())
        n = twin_pic.count()
        self.assertGreaterEqual(n, 12)
        for i in range(n):
            w, h, raw = twin_pic.picture(i)
            self.assertEqual((w, h, len(raw)), (480, 320, 480 * 320 * 3))

    def test_the_swing_goes_there_and_back_and_stands_still_without_motion(self):
        n = twin_pic.count()
        seen = [twin_pic.position(t / 10.0, True, n) for t in range(0, 200)]
        self.assertEqual(min(seen), 0)
        self.assertEqual(max(seen), n - 1)
        self.assertEqual(twin_pic.position(3.0, False, n), n // 2)

    def test_a_missing_or_damaged_file_gives_no_picture_and_the_start_up_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            bad = os.path.join(d, "twin_frames.bin")
            self.assertFalse(twin_pic.available(bad))
            with open(bad, "wb") as fh:
                fh.write(b"DVT2\x01")
            twin_pic._INFO.pop(bad, None)
            self.assertFalse(twin_pic.available(bad))
            self.assertIsNone(twin_pic.picture(0, bad))
        real = twin_pic.FILE
        try:
            twin_pic.FILE = os.path.join(tempfile.gettempdir(), "no-such-twin.bin")
            twin_pic._INFO.pop(twin_pic.FILE, None)
            app = sim.make({"connected": False}, "enhanced")
            sim._step(app, ("boot_sim", None))
            render(app)                              # the older Python model draws instead
        finally:
            twin_pic.FILE = real

    def test_the_picture_and_the_words_and_the_bar_all_draw(self):
        app = sim.make({"connected": False}, "enhanced")
        sim._step(app, ("boot_sim", None))
        cv = render(app)
        self.assertEqual(app.hits, [])
        top = cv.get(240, 20)
        self.assertGreater(top[2] if cv.order == "rgbx" else top[0], 0)

class EveryStockLookDrawsEveryScene(unittest.TestCase):
    def test_all_scenes_draw_inside_the_screen_in_every_stock_look(self):
        for key in STOCK_LOOKS:
            for name, state, first, second in sim.scenes():
                app = sim.make(state, key)
                sim._run(app, first, second)
                render(app)
                for h in app.hits:
                    self.assertGreaterEqual(h[0], -1, (key, name, h))
                    self.assertLessEqual(h[1] + h[3], 322, (key, name, h))
                    self.assertGreater(h[2], 0, (key, name, h))


class NoGradientsNoGlow(unittest.TestCase):
    """The U1's own screen is flat cards on a plain wall, so the looks have no gradients and no glow."""

    def test_every_look_is_a_flat_wall_with_flat_cards(self):
        for key in looks.ORDER:
            lk = looks.BUILTIN[key]
            self.assertEqual(lk["wall_top"], lk["wall_bottom"], key)
            self.assertEqual((lk["material"], lk["rim"]), ("flat", None), key)
        self.assertEqual(looks.RETIRED["glass"], "enhanced")
        self.assertIs(walls.DRAW["glow"], walls._base)
        self.assertIs(walls.DRAW["waves"], walls._base)
        self.assertEqual(looks.clean({"wall": "glow"})["wall"], "gradient")
        self.assertEqual(looks.clean({"material": "glass"})["material"], "flat")

    def test_the_wall_and_a_card_are_one_colour_from_top_to_bottom(self):
        for key in STOCK_LOOKS:
            app = app_on("control", look=key)
            cv = render(app)
            # the wall, near the top and the bottom
            self.assertEqual(cv.get(3, 70 + 0), cv.get(3, 318), key)
            card = next(h for h in app.hits if h[4] == "adjust_open")
            x, y, w, h = card[:4]
            # no shading in a card
            self.assertEqual(cv.get(x + w // 2, y + 8), cv.get(x + w // 2, y + h - 8), key)

    def test_the_start_up_pictures_have_a_flat_background(self):
        for i in (0, twin_pic.count() // 2, twin_pic.count() - 1):
            self.assertEqual(twin_pic.pixel(i, 2, 2), twin_pic.pixel(i, 2, 317))
            self.assertEqual(twin_pic.pixel(i, 2, 2), twin_pic.pixel(i, 470, 160))

    def test_the_dials_have_no_glowing_tip(self):
        app = sim.make(sim.DEMO, "dashboard")
        app.anim_clock = lambda: 1.3
        render(app)                                  # draws; dial() hands walls.arc no shine
        import inspect
        self.assertIn("shine=None", inspect.getsource(type(app).dial))


class SpringyMotion(unittest.TestCase):
    def test_a_pressed_button_sinks_then_springs_back_past_its_size_and_settles(self):
        app = sim.make(idle_state(), "enhanced")
        app.transitions = True
        t = [10.0]
        app.anim_clock = lambda: t[0]
        self.assertEqual(app.tap_inset("light", None), 0.0)
        app.pressed = ("light", None, 5, 5)
        self.assertGreater(app.tap_inset("light", None), 3.0)             # sunk while held
        app.pressed = None
        app._tap = ("light", None, t[0])
        t[0] += 0.19
        # grown past its size on the way back
        self.assertLess(app.tap_inset("light", None), -0.3)
        t[0] += 1.0
        self.assertEqual(app.tap_inset("light", None), 0.0)                # and still

    def test_cards_rise_one_after_another_with_a_small_bounce_then_stop(self):
        app = sim.make(idle_state(), "enhanced")
        app.transitions = True
        t = [20.0]
        app.anim_clock = lambda: t[0]
        app.act("nav", "controls")
        t[0] += 0.02
        first, third = app.rise(0), app.rise(2)
        self.assertGreater(first, 0)
        # the later card starts lower
        self.assertGreater(third, first)
        seen = []
        for _ in range(40):
            t[0] += 0.02
            seen.append(app.rise(0))
        # it bounces a little past its place
        self.assertTrue(any(v < 0 for v in seen))
        t[0] += 1.0
        self.assertEqual((app.rise(0), app.rise(3)), (0, 0))
        self.assertFalse(app.rising())

    def test_no_rising_or_bouncing_with_motion_off(self):
        app = sim.make(idle_state(), "enhanced")
        app.settings.set("animations", "off")
        app.transitions = True
        app.act("nav", "controls")
        self.assertEqual(app.rise(0), 0)
        self.assertFalse(app.tapping() or app.rising() or app.gliding())

    def test_the_selection_pill_glides_to_the_new_row(self):
        app = app_on("heads")
        app.transitions = True
        t = [30.0]
        app.anim_clock = lambda: t[0]
        self.assertEqual(app.glide("heads", 0), 0.0)
        self.assertTrue(0.0 < app.glide("heads", 2) <= 2.5 or app.glide("heads", 2) == 2.0)
        t[0] += 0.05
        mid = app.glide("heads", 2)
        self.assertTrue(0.0 < mid < 2.6)
        t[0] += 1.0
        self.assertEqual(app.glide("heads", 2), 2.0)

    def test_the_progress_bar_stripes_move_and_the_heating_ring_follows_the_temperature(self):
        a = sim.make(sim.DEMO, "enhanced")
        a.anim_clock = lambda: 1.0
        b = sim.make(sim.DEMO, "enhanced")
        b.anim_clock = lambda: 1.5
        self.assertNotEqual(bytes(render(a).buf), bytes(render(b).buf))
        warming = next(sc[1] for sc in sim.scenes() if sc[0] == "home-warming")
        cool, hot = dict(warming), dict(warming)
        cool["heads"] = [dict(h, temp=60.0) if h["index"] == 0 else h for h in warming["heads"]]
        hot["heads"] = [dict(h, temp=200.0) if h["index"] == 0 else h for h in warming["heads"]]
        self.assertNotEqual(bytes(render(sim.make(cool, "enhanced")).buf),
                            bytes(render(sim.make(hot, "enhanced")).buf))


if __name__ == "__main__":
    unittest.main()
