"""
The printer screen's Settings pages: the stock-style menu, Wi-Fi (scan, join, a wrong password, forget) through a
stand-in wpa_cli, the printer's own settings read and switched with the commands its firmware takes, Root Access and
the connection log. Nothing here talks to a printer.
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "onprinter"))

from dvscreen import canvas, sim, stock_settings, wifi   # noqa: E402

IDLE = dict(sim.DEMO, state="standby", progress=0.0, left=None, layer=None)


class FakeCli:
    """wpa_cli as a dict of answers; join succeeds when the password is right, and reconfigure forgets unsaved work."""

    def __init__(self, password="right-password", address="192.168.1.77", gives_address=True):
        self.calls = []
        self.password, self.address, self.gives_address = password, address, gives_address
        self.networks = [{"id": "0", "ssid": "Home", "psk": '"home-pass"', "current": True}]
        self.saved = [dict(n) for n in self.networks]
        self.joined = "Home"

    def __call__(self, args):
        self.calls.append(list(args))
        cmd = args[0]
        if cmd == "status":
            if self.joined is None:
                return "wpa_state=SCANNING\naddress=a0:b1:c2:d3:e4:f5\n"
            ip = self.address if (self.gives_address or self.joined == "Home") else ""
            return "wpa_state=COMPLETED\nssid=%s\nip_address=%s\naddress=a0:b1:c2:d3:e4:f5\n" % (
                self.joined.replace("\\", "\\\\"), ip)
        if cmd == "signal_poll":
            return "RSSI=-61\nLINKSPEED=72\n"
        if cmd == "list_networks":
            rows = ["network id / ssid / bssid / flags"]
            for n in self.networks:
                rows.append("%s\t%s\tany\t%s" %
                            (n["id"], n["ssid"], "[CURRENT]" if n["ssid"] == self.joined else ""))
            return "\n".join(rows) + "\n"
        if cmd == "scan":
            return "OK\n"
        if cmd == "scan_results":
            return ("bssid / frequency / signal level / flags / ssid\n"
                    "aa:aa\t2412\t-61\t[WPA2-PSK-CCMP][ESS]\tHome\n"
                    "bb:bb\t2437\t-70\t[WPA2-PSK-CCMP][ESS]\tShed\n"
                    "bb:bc\t5180\t-52\t[WPA2-PSK-CCMP][ESS]\tShed\n"
                    "cc:cc\t2462\t-80\t[RSN-SAE-CCMP][ESS]\tNew SAE\n"
                    "dd:dd\t2462\t-85\t[ESS]\tCaf\\xc3\\xa9\n"
                    "ee:ee\t2462\t-60\t[WPA2-PSK-CCMP][ESS]\t\n")
        if cmd == "add_network":
            nid = str(max(int(n["id"]) for n in self.networks) + 1)
            self.networks.append({"id": nid, "ssid": "", "current": False})
            return nid + "\n"
        if cmd == "set_network":
            net = next(n for n in self.networks if n["id"] == args[1])
            net[args[2]] = args[3]
            if args[2] == "ssid":
                net["ssid"] = args[3].strip('"')
            return "OK\n"
        if cmd == "select_network":
            net = next(n for n in self.networks if n["id"] == args[1])
            right = net.get("psk") in ('"%s"' % self.password, None) or net["ssid"] == "Home"
            self.joined = net["ssid"] if right else None
            return "OK\n"
        if cmd in ("enable_network", "save_config", "reconnect"):
            if cmd == "save_config":
                self.saved = [dict(n) for n in self.networks]
            return "OK\n"
        if cmd == "reconfigure":
            self.networks = [dict(n) for n in self.saved]
            self.joined = "Home"
            return "OK\n"
        if cmd == "remove_network":
            self.networks = [n for n in self.networks if n["id"] != args[1]]
            return "OK\n"
        return "FAIL\n"


def make_wifi(cli):
    clock = [0.0]

    def sleep(s):
        clock[0] += s
    return wifi.Wifi(run=cli, clock=lambda: clock[0], sleep=sleep)


class WifiCase(unittest.TestCase):
    def test_status_reads_name_address_and_signal(self):
        st = make_wifi(FakeCli()).status()
        self.assertTrue(st["connected"])
        self.assertEqual((st["ssid"], st["ip"], st["signal"]), ("Home", "192.168.1.77", -61))

    def test_no_wpa_cli_says_so(self):
        self.assertEqual(wifi.Wifi(run=lambda a: None).status(), {"available": False})

    def test_scan_keeps_the_strongest_of_each_name_and_decodes_names(self):
        nets = make_wifi(FakeCli()).scan(wait_s=0)
        names = [n["ssid"] for n in nets]
        self.assertEqual(names[0], "Home")                       # the network in use comes first
        self.assertEqual(names.count("Shed"), 1)
        self.assertEqual(next(n for n in nets if n["ssid"] == "Shed")["signal"], -52)
        self.assertIn("Café", names)
        self.assertFalse(next(n for n in nets if n["ssid"] == "Café")["secure"])
        self.assertTrue(next(n for n in nets if n["ssid"] == "New SAE")["sae_only"])
        self.assertNotIn("", names)                              # a hidden network has no row

    def test_join_saves_only_after_an_address(self):
        cli = FakeCli()
        ok, said = make_wifi(cli).join("Shed", "right-password")
        self.assertTrue(ok, said)
        self.assertEqual(said, "Joined Shed.")
        # the address is never put in a message on the screen
        self.assertNotIn("192.168.1.77", said)
        # the other saved networks stay switched on
        self.assertIn(["enable_network", "all"], cli.calls)
        self.assertEqual(cli.calls[-1], ["save_config"])
        self.assertIn("Shed", [n["ssid"] for n in cli.saved])

    def test_a_wrong_password_puts_the_old_network_back_and_saves_nothing(self):
        cli = FakeCli()
        ok, said = make_wifi(cli).join("Shed", "wrong-password")
        self.assertFalse(ok)
        self.assertIn("went back", said)
        self.assertNotIn(["save_config"], cli.calls)
        self.assertIn(["reconfigure"], cli.calls)
        self.assertEqual(cli.joined, "Home")
        self.assertEqual([n["ssid"] for n in cli.networks], ["Home"])

    def test_joined_without_an_address_goes_back_too(self):
        cli = FakeCli(gives_address=False)
        ok, said = make_wifi(cli).join("Shed", "right-password")
        self.assertFalse(ok)
        self.assertIn("no address", said)
        self.assertNotIn(["save_config"], cli.calls)

    def test_password_length_and_quoting(self):
        self.assertFalse(make_wifi(FakeCli()).join("Shed", "short")[0])
        self.assertEqual(wifi.quote("plain"), '"plain"')
        # a quote inside goes as hex, never raw
        self.assertEqual(wifi.quote('a"b'), 'a"b'.encode().hex())
        self.assertEqual(wifi.quote("café"), "café".encode().hex())

    def test_sae_only_network_gets_sae(self):
        cli = FakeCli()
        make_wifi(cli).join("New SAE", "right-password", sae_only=True)
        sets = {(c[2], c[3]) for c in cli.calls if c[0] == "set_network"}
        self.assertIn(("key_mgmt", "SAE"), sets)
        self.assertIn(("ieee80211w", "2"), sets)

    def test_forget(self):
        cli = FakeCli()
        w = make_wifi(cli)
        self.assertFalse(w.forget("Nowhere")[0])
        ok, _said = w.forget("Home")
        self.assertTrue(ok)
        self.assertEqual(cli.calls[-1], ["save_config"])

    def test_bars(self):
        self.assertEqual([wifi.bars(v) for v in (None, -50, -60, -70, -80, -90)],
                         [0, 4, 3, 2, 1, 0])


class StockSettingsCase(unittest.TestCase):
    def test_commands_are_the_firmware_words(self):
        self.assertEqual(stock_settings.preference_gcode("auto_bed_leveling", True),
                         "SET_PRINT_PREFERENCES BED_LEVEL=1")
        self.assertEqual(stock_settings.preference_gcode("end_led_turn_off", False),
                         "SET_PRINT_PREFERENCES END_LED_TURN_OFF=0")
        self.assertEqual(stock_settings.tangle_gcode("high"),
                         "SET_PRINT_PREFERENCES FILAMENT_ENTANGLE_SEN=high")
        self.assertEqual(stock_settings.detection_gcode("noodle", True),
                         "DEFECT_DETECTION_CONFIG NOODLE_ENABLE=1")
        self.assertEqual(stock_settings.detection_sensitivity_gcode("low"),
                         "DEFECT_DETECTION_CONFIG SENSITIVITY=low")
        for bad in (lambda: stock_settings.preference_gcode("nope", True),
                    lambda: stock_settings.tangle_gcode("max"),
                    lambda: stock_settings.detection_gcode("nope", 1)):
            self.assertRaises(ValueError, bad)

    def test_unreported_is_none_never_off(self):
        self.assertTrue(all(v is None for v in stock_settings.preferences({}).values()))
        det = stock_settings.detection({"defect_detection": {"main_enable": False}})
        self.assertIs(det["main_enable"], False)
        self.assertIsNone(det["noodle"])
        self.assertEqual(stock_settings.heads({}), [])

    def test_reads_the_simulated_printer(self):
        st = sim.SETTINGS_STATUS
        self.assertIs(stock_settings.preferences(st)["auto_bed_leveling"], True)
        self.assertEqual(stock_settings.tangle_sensitivity(st), "medium")
        self.assertEqual(stock_settings.detection(st)["sensitivity"], "medium")
        heads = stock_settings.heads(st)
        self.assertEqual([h["label"] for h in heads], ["Head 1", "Head 2", "Head 3", "Head 4"])
        self.assertEqual(heads[2]["flow"], "High flow")
        self.assertEqual(heads[3]["errors"], 1)

    def test_root_access_and_ssh(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, True))
        cfg = os.path.join(folder, "gui_config.json")
        with open(cfg, "w") as fh:
            fh.write('{"system": {"open_root": true}}')
        self.assertIs(stock_settings.root_switch(cfg), True)
        self.assertIsNone(stock_settings.root_switch(os.path.join(folder, "missing.json")))
        tcp = os.path.join(folder, "tcp")
        with open(tcp, "w") as fh:
            fh.write("  sl  local_address rem_address   st\n"
                     "   0: 00000000:0016 00000000:0000 0A 00000000:00000000\n")
        self.assertIs(stock_settings.ssh_listening((tcp,)), True)
        with open(tcp, "w") as fh:
            fh.write("  sl  local_address rem_address   st\n"
                     "   0: 0100007F:1B65 00000000:0000 0A 00000000:00000000\n")
        self.assertIs(stock_settings.ssh_listening((tcp,)), False)
        self.assertIsNone(stock_settings.ssh_listening((os.path.join(folder, "none"),)))
        for switch in (True, False, None):
            for listening in (True, False, None):
                self.assertTrue(stock_settings.root_words(switch, listening))

    def test_log_tail(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(folder, True))
        path = os.path.join(folder, "log")
        with open(path, "w") as fh:
            fh.write("".join("2026-12-19 10:00:%02d line %d\n" % (i % 60, i) for i in range(500)))
        rows = stock_settings.log_tail(path, lines=40, max_bytes=2048)
        self.assertEqual(rows[-1], "2026-12-19 10:00:19 line 499")
        # a line cut by the byte limit is left out
        self.assertTrue(all(r.startswith("2026-") for r in rows))
        self.assertEqual(stock_settings.log_tail(os.path.join(folder, "missing")), [])


def frame(app):
    cv = canvas.Canvas(480, 320)
    app.render(cv)
    return cv


class PagesCase(unittest.TestCase):
    def app(self, look="enhanced", state=IDLE):
        app = sim.make(state, look)
        app.act("nav", "settings")
        return app

    def test_settings_opens_on_the_menu_in_stock_order(self):
        for look in ("enhanced", "dots", "big"):
            app = self.app(look)
            frame(app)
            tabs = [h[5] for h in app.hits if h[4] == "settings_tab"]
            self.assertEqual(tabs[:6], ["wifi", "calibrate", "maint", "prefs", "detect", "printer"],
                             look)
            self.assertIn("snapmaker_ask", [h[4] for h in app.hits])

    def test_every_page_draws_in_every_look(self):
        from dvscreen import looks
        for look in looks.ORDER:
            for tab in ("menu", "wifi", "calibrate", "maint", "prefs", "detect", "printer", "log",
                        "look", "screen", "sound"):
                app = self.app(look)
                app.act("settings_tab", tab)
                frame(app)
                self.assertTrue(app.hits, (look, tab))

    def test_back_goes_to_the_menu_first_then_home(self):
        app = self.app()
        app.act("settings_tab", "log")
        app.act("back")
        self.assertEqual((app.page, app.settings_tab), ("settings", "wifi"))
        app.act("back")
        self.assertEqual(app.settings_tab, "menu")
        app.act("back")
        self.assertEqual(app.page, "home")

    def test_a_switch_sends_the_firmware_command_and_a_refusal_puts_it_back(self):
        app = self.app()
        app.act("settings_tab", "prefs")
        frame(app)
        app.act("pref_set", ("auto_replenish_filament", False))
        self.assertIn(("gcode", {"script": "SET_PRINT_PREFERENCES AUTO_REPLENISH_FILAMENT=0"}),
                      app.client.sent)
        self.assertIs(app.printer_settings["print_task_config"]["auto_replenish_filament"], False)

        class Refusing(sim.FakeClient):
            def command(self, what, wait=None, **params):
                self.sent.append((what, params))
                return False, "Unknown command"
        app2 = sim.make(IDLE, "enhanced")
        app2.client = Refusing()
        app2.act("nav", "settings")
        app2.act("settings_tab", "detect")
        app2.act("detect_set", ("wraphead", True))
        self.assertIs(app2.printer_settings["defect_detection"]["wraphead"]["enable"], False)
        self.assertIn("Unknown command", app2.toast[0])

    def test_keyboard_types_and_joins(self):
        app = self.app()
        app.act("settings_tab", "wifi")
        app.act("wifi_scan")
        app.act("wifi_connect", "Neighbours")
        self.assertEqual(app.overlay, "keyboard")
        for ch in sim.FakeWifi.PASSWORD:
            app.act("kb_key", ch)
        frame(app)
        app.act("kb_ok")
        self.assertIsNone(app.overlay)
        self.assertEqual(app.wifi_link.current, "Neighbours")
        self.assertIn("Joined", app.toast[0])

    def test_keyboard_refuses_a_short_password_and_cancel_clears_it(self):
        app = self.app()
        app.act("settings_tab", "wifi")
        app.act("wifi_scan")
        app.act("wifi_connect", "Neighbours")
        app.act("kb_key", "a")
        app.act("kb_ok")
        self.assertEqual(app.overlay, "keyboard")
        self.assertIn("8 to 63", app.toast[0])
        app.act("kb_cancel")
        self.assertIsNone(app.kb)

    def test_forget_asks_twice(self):
        app = self.app()
        app.act("settings_tab", "wifi")
        app.act("wifi_scan")
        app.act("wifi_pick", "Garage 5G")
        app.act("wifi_forget", "Garage 5G")
        self.assertIn("Garage 5G", app.wifi_link.known)
        app.act("wifi_forget", "Garage 5G")
        self.assertNotIn("Garage 5G", app.wifi_link.known)

    def test_calibration_waits_for_a_print(self):
        app = self.app(state=dict(sim.DEMO))
        app.act("settings_tab", "calibrate")
        frame(app)
        self.assertNotIn("calib_ask", [h[4] for h in app.hits])
        self.assertIn("pref_set", [h[4] for h in app.hits])

    def test_firmware_restart_asks_first(self):
        app = self.app()
        app.act("settings_tab", "maint")
        app.act("fw_ask")
        self.assertEqual(app.overlay, "fw_confirm")
        self.assertEqual(app.client.sent, [])
        app.act("fw_restart")
        self.assertEqual(app.client.sent[-1][0], "firmware_restart")


if __name__ == "__main__":
    unittest.main()
