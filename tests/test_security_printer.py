"""
The printer's side, and keys.

  FirmwareSettingScan    a print file that rewrites the printer's own settings is listed before it prints
  ConsoleFromOtherDevice another device may not send a settings command through the Console
  CommandRateLimit       how often one address may send commands, and what is never held back
  ForgetAllKeys          one press removes every key, token and paired device, and the earlier copies too

Nothing here reaches a printer or the internet. Commands are named in Klipper's own G-Codes reference (docs/G-Codes.md).
"""
import os
import sys
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import access_log        # noqa: E402
import ai_providers      # noqa: E402
import fleet             # noqa: E402
import gcode_tools       # noqa: E402
import home_assistant_bridge  # noqa: E402
import modules           # noqa: E402
import notifications     # noqa: E402
import pairing           # noqa: E402
import rate_limit        # noqa: E402
import storage           # noqa: E402
from test_security import OTHER, Served  # noqa: E402

START = "PRINT_START\nG1 X10 Y10 Z0.2 E1\n"


class FirmwareSettingScan(unittest.TestCase):
    def found(self, extra):
        pre = gcode_tools.preflight(START + extra + "\n")
        return pre["verdict"], {f["code"]: f for f in pre["errors"] + pre["warnings"]}

    def test_every_listed_command_is_a_warning_that_names_it(self):
        for head in gcode_tools.FIRMWARE_SETTING:
            verdict, codes = self.found(f"{head} STEPPER=stepper_x CURRENT=1.0")
            self.assertEqual(verdict, "check", head)
            self.assertIn("firmware_" + head.lower(), codes, head)
            self.assertTrue(codes["firmware_" + head.lower()]["message"].startswith(head), head)

    def test_save_config_blocks_the_file(self):
        verdict, codes = self.found("SAVE_CONFIG")
        self.assertEqual(verdict, "blocked")
        self.assertIn("restarts", codes["forbidden"]["message"])

    def test_klippers_own_reading_is_used(self):
        for line in ("set_tmc_current stepper=stepper_x current=3",
                     "N12 SET_TMC_CURRENT STEPPER=x CURRENT=3",
                     "SET_TMC_CURRENT STEPPER=x CURRENT=3 ; the rest is a comment",
                     "  force_move stepper=stepper_z distance=5 velocity=5"):
            self.assertEqual(self.found(line)[0], "check", line)

    def test_a_command_in_a_comment_is_only_a_comment(self):
        self.assertEqual(
            self.found("; SET_TMC_CURRENT STEPPER=x CURRENT=3\n;SAVE_CONFIG")[0], "clear")

    def test_a_tuning_test_past_the_heat_limit_is_an_error(self):
        verdict, codes = self.found("PID_CALIBRATE HEATER=extruder TARGET=450")
        self.assertEqual(verdict, "blocked")
        self.assertIn("nozzle_too_hot", codes)
        self.assertIn("firmware_pid_calibrate", codes)
        _, codes = self.found("PID_CALIBRATE HEATER=heater_bed TARGET=150")
        self.assertIn("bed_too_hot", codes)
        _, codes = self.found("PID_CALIBRATE HEATER=extruder TARGET=210")
        self.assertNotIn("nozzle_too_hot", codes)

    def test_ordinary_slicer_output_stays_clear(self):
        usual = (
            "SET_GCODE_VARIABLE MACRO=PRINT_START VARIABLE=mode VALUE=1\nM104 S215 T0\n"
            "M140 S60\nSET_PRESSURE_ADVANCE ADVANCE=0.04\nM106 S255\n"
            "SET_VELOCITY_LIMIT ACCEL=5000\nM204 S5000\n"
            "SET_PRINT_STATS_INFO TOTAL_LAYER=10\nEXCLUDE_OBJECT_DEFINE NAME=a\n"
        )
        verdict, codes = self.found(usual)
        self.assertEqual((verdict, sorted(codes)), ("clear", []))

    def test_each_command_is_counted_apart_so_none_hides_behind_another(self):
        verdict, codes = self.found(
            "SET_TMC_CURRENT STEPPER=x CURRENT=1\n"
            "FORCE_MOVE STEPPER=x DISTANCE=1 VELOCITY=1\nSTEPPER_BUZZ STEPPER=x"
        )
        self.assertEqual(
            sorted(c for c in codes if c.startswith("firmware_")),
            ["firmware_force_move", "firmware_set_tmc_current", "firmware_stepper_buzz"])

    def test_the_editor_will_not_insert_one(self):
        for head in list(gcode_tools.FIRMWARE_SETTING) + ["SAVE_CONFIG"]:
            with self.assertRaises(ValueError, msg=head) as caught:
                gcode_tools.validate_command(f"{head} STEPPER=stepper_x")
            self.assertIn(head, str(caught.exception))
        self.assertEqual(gcode_tools.validate_command("M117 Hello"), "M117 Hello")
        self.assertEqual(gcode_tools.validate_command("M104 S200"), "M104 S200")

    def test_firmware_setting_reads_one_typed_command(self):
        self.assertIn("motor driver",
                      gcode_tools.firmware_setting("SET_TMC_CURRENT STEPPER=x CURRENT=1"))
        self.assertIn("configuration file", gcode_tools.firmware_setting("save_config"))
        for fine in ("M114", "G28", "M104 S200", "FIRMWARE_RESTART", "M112", "", None,
                     "SET_LED LED=x RED=1"):
            self.assertIsNone(gcode_tools.firmware_setting(fine), fine)

    def test_a_hostile_file_never_crashes_the_scan(self):
        junk = "SET_TMC_CURRENT" * 5000 + "\n" + "PID_CALIBRATE HEATER=" + "x" * 100000 + " TARGET=\n" + "\x00SAVE_CONFIG\n"
        self.assertIn(gcode_tools.preflight(START + junk)["verdict"], ("check", "blocked"))


class ConsoleFromOtherDevice(Served):
    def setUp(self):
        super().setUp()
        rate_limit.reset()

    def send(self, command, host="localhost"):
        return self.call("/api/printer/control/gcode?demo=1", {"command": command}, host=host)

    def test_another_device_cannot_rewrite_the_printers_settings(self):
        for command in ("SET_TMC_CURRENT STEPPER=stepper_x CURRENT=3", "SAVE_CONFIG",
                        "FORCE_MOVE STEPPER=stepper_z DISTANCE=10 VELOCITY=5"):
            status, body, _ = self.send(command, host=OTHER)
            self.assertEqual(status, 403, command)
            self.assertTrue(body.get("this_computer_only"), command)
            self.assertIn(command.split()[0], body["error"])
            self.assertIn("computer Deja Vu1 runs on", body["error"])

    def test_the_refusal_is_listed_with_its_reason(self):
        self.send("SAVE_CONFIG", host=OTHER)
        row = self.wait_for(lambda: next(
            (r for r in access_log.recent(10) if r.get("reason") == "settings_command"), None))
        self.assertIsNotNone(row)
        self.assertEqual((row["kind"], row["status"]), ("refused", 403))
        self.assertIn("only this computer", row["reason_words"])

    def test_this_computer_still_has_its_console(self):
        self.assertNotEqual(self.send("SET_TMC_CURRENT STEPPER=stepper_x CURRENT=1")[0], 403)

    def test_another_device_keeps_every_ordinary_command(self):
        for command in ("M114", "M105", "SET_LED LED=cavity_led RED=1 GREEN=1 BLUE=1"):
            self.assertNotEqual(self.send(command, host=OTHER)[0], 403, command)


class CommandRateLimit(Served):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"DEJAVU_RATE_LIMIT": "1"})
        patcher.start()
        self.addCleanup(patcher.stop)
        rate_limit.reset()
        self.addCleanup(rate_limit.reset)

    def test_it_is_off_under_the_test_runner_unless_a_test_turns_it_on(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("DEJAVU_RATE_LIMIT", None)
            self.assertFalse(rate_limit.enabled())
        with mock.patch.dict(os.environ, {"DEJAVU_RATE_LIMIT": "0"}):
            self.assertFalse(rate_limit.enabled())
        self.assertTrue(rate_limit.enabled())

    def test_a_printer_command_over_the_limit_waits_and_then_goes_through(self):
        for n in range(rate_limit.PRINTER_LIMIT):
            self.assertEqual(
                rate_limit.check("10.0.0.5", "/api/printer/control/jog", now=100.0 + n * 0.01),
                (True, 0), n)
        ok, wait = rate_limit.check("10.0.0.5", "/api/printer/control/jog", now=100.7)
        self.assertFalse(ok)
        self.assertTrue(1 <= wait <= rate_limit.WINDOW_SECONDS, wait)
        self.assertEqual(
            rate_limit.check(
                "10.0.0.5", "/api/printer/control/jog", now=100.0 + rate_limit.WINDOW_SECONDS + 0.2
            ),
            (True, 0),
        )

    def test_refused_commands_are_not_counted_again(self):
        for _ in range(rate_limit.PRINTER_LIMIT):
            rate_limit.check("10.0.0.5", "/api/queue/add", now=0.0)
        for _ in range(500):
            self.assertFalse(rate_limit.check("10.0.0.5", "/api/queue/add", now=5.0)[0])
        # waiting the answer out always works
        self.assertTrue(rate_limit.check("10.0.0.5", "/api/queue/add", now=10.5)[0])

    def test_printer_and_other_commands_and_addresses_are_counted_apart(self):
        for _ in range(rate_limit.PRINTER_LIMIT):
            rate_limit.check("10.0.0.5", "/api/printer/control/jog", now=1.0)
        self.assertFalse(rate_limit.check("10.0.0.5", "/api/printer/control/move", now=1.0)[0])
        self.assertTrue(rate_limit.check("10.0.0.5", "/api/files/upload", now=1.0)[0])
        self.assertTrue(rate_limit.check("10.0.0.6", "/api/printer/control/jog", now=1.0)[0])
        for _ in range(rate_limit.OTHER_LIMIT):
            rate_limit.check("10.0.0.7", "/api/settings", now=2.0)
        self.assertFalse(rate_limit.check("10.0.0.7", "/api/settings", now=2.0)[0])

    def test_a_stop_is_never_held_back_and_neither_are_the_routine_posts(self):
        for route in ("/api/printer/control/estop", "/api/printer/control/pause",
                      "/api/printer/control/cancel", "/api/tester/events",
                      "/api/colorcheck/readings", "/api/pairing/status"):
            self.assertIsNone(rate_limit.kind(route), route)
            for _ in range(rate_limit.OTHER_LIMIT * 2):
                self.assertTrue(rate_limit.check("10.0.0.5", route, now=1.0)[0], route)

    def test_memory_stays_bounded_when_many_addresses_call(self):
        for n in range(rate_limit.MAX_ADDRESSES * 3):
            rate_limit.check(f"10.1.{n // 250}.{n % 250}", "/api/settings", now=float(n) * 0.001)
        self.assertLessEqual(len(rate_limit._seen), rate_limit.MAX_ADDRESSES)

    def test_over_the_wire_it_is_a_429_with_the_seconds_to_wait_and_a_stop_still_goes_through(self):
        statuses = [
            self.call("/api/printer/control/jog?demo=1", {"axis": "X", "distance": 1})[0]
            for _ in range(rate_limit.PRINTER_LIMIT)
        ]
        self.assertNotIn(429, statuses)
        status, body, reply = self.call("/api/printer/control/jog?demo=1",
                                        {"axis": "X", "distance": 1})
        self.assertEqual(status, 429)
        self.assertTrue(body["rate_limited"])
        self.assertEqual(reply.getheader("Retry-After"), str(body["retry_after"]))
        self.assertIn("seconds", body["error"])
        self.assertNotEqual(self.call("/api/printer/control/estop?demo=1", {})[0], 429)
        self.assertNotEqual(self.call("/api/printer/control/pause?demo=1", {})[0], 429)
        # reading is never limited
        self.assertEqual(self.call("/api/printer?demo=1")[0], 200)

    def test_a_refusal_to_another_device_is_listed_and_this_computers_is_not(self):
        for _ in range(rate_limit.PRINTER_LIMIT):
            self.call("/api/queue/clear-done?demo=1", {}, host=OTHER)
        self.assertEqual(self.call("/api/queue/clear-done?demo=1", {}, host=OTHER)[0], 429)
        row = self.wait_for(lambda: next(
            (r for r in access_log.recent(20) if r.get("reason") == "too_fast"), None))
        self.assertIsNotNone(row)
        self.assertEqual(row["status"], 429)
        access_log.reset()
        # the same address from this computer (the test client connects from one address) is held too, but not listed
        self.assertEqual(self.call("/api/queue/clear-done?demo=1", {})[0], 429)
        time.sleep(0.3)
        self.assertEqual([r for r in access_log.recent(20) if r.get("reason") == "too_fast"], [])

    def test_the_card_reads_the_limit_and_how_many_commands_were_held(self):
        for _ in range(rate_limit.PRINTER_LIMIT + 3):
            self.call("/api/printer/control/jog?demo=1", {"axis": "X", "distance": 1})
        status, body, _ = self.call("/api/security")
        self.assertEqual(status, 200)
        self.assertEqual(body["limits"]["commands"],
                         {"window_seconds": 10, "printer": 60, "other": 300, "enabled": True})
        self.assertEqual(body["limits"]["commands_held"], 3)


class PlantedKeys:
    """One key of every kind the app keeps, planted for real (shared with test_security_keys)."""
    SECRET = "DVSECRET"
    HA = SECRET + "ha" + "a1b2c3d4e5f6a7b8c9d0" * 2
    TELEGRAM = "123456789:" + SECRET + "telegram_abcdefghijklmnopqrstuv"
    DISCORD = (
        "https://discord.com/api/webhooks/123456789012345678/"
        + SECRET
        + "discord_abcdefghijklmnopqrstuvwxyz0123456789"
    )
    PRINTER_KEY = SECRET + "printerkey12345678"
    AI_KEY = "sk-" + SECRET + "aikey1234567890"

    def plant(self):
        modules.set_enabled("home_assistant_bridge", True)
        modules.set_enabled("notifications", True)
        self.addCleanup(modules.reset_state)
        home_assistant_bridge.save_settings({
            "base_url": "http://homeassistant.local:8123", "token": self.HA
        })
        # leaves the old token in the earlier copy
        home_assistant_bridge.save_settings({"base_url": "http://homeassistant.local:8124"})
        notifications.save_settings({
            "telegram_bot_token": self.TELEGRAM, "discord_webhook_url": self.DISCORD
        })
        fleet._save([{
            "id": "printer-aaaaaa", "name": "Kitchen U1", "moonraker_url": "http://127.0.0.1:9",
            "api_key": self.PRINTER_KEY,
            "camera_url": f"rtsp://user:{self.SECRET}pass@127.0.0.1:9/stream"
        }])
        self.addCleanup(lambda: (fleet._save([]), fleet.sync_real_printers()))
        ai_providers.save_key("openai", self.AI_KEY)
        self.addCleanup(lambda: ai_providers.forget("openai"))
        device, cookie = self.pair("Kitchen tablet")
        return device, cookie

    def everywhere(self):
        """Every file under the data folder (hidden copies too) that mentions the planted words."""
        hits = []
        for folder, _dirs, names in os.walk(storage.DATA_DIR):
            for name in names:
                path = os.path.join(folder, name)
                try:
                    with open(path, "rb") as handle:
                        if self.SECRET.encode() in handle.read():
                            hits.append(os.path.relpath(path, storage.DATA_DIR))
                except OSError:
                    continue
        return hits


class ForgetAllKeys(PlantedKeys, Served):
    def test_the_planted_secrets_are_really_on_disk_first(self):
        self.plant()
        self.assertTrue(self.everywhere())
        self.assertTrue([h for h in self.everywhere() if h.endswith(".prev")],
                        "the earlier copy holds the old token")

    def test_one_press_removes_every_key_everywhere_even_the_earlier_copies(self):
        device, cookie = self.plant()
        status, body, _ = self.call("/api/security/forget-keys", {"confirm": True})
        self.assertEqual(status, 200, body)
        self.assertEqual(self.everywhere(), [])
        self.assertEqual(body["devices"], 1)
        self.assertEqual(body["printers"], 1)
        self.assertIn("OpenAI", " ".join(body["ai"]))
        # the HA token, Telegram, Discord and the printer key (+ address credentials)
        self.assertGreaterEqual(body["fields"], 4)
        self.assertEqual(body["total"], len(body["ai"]) + body["devices"] + body["fields"])
        self.assertIn("fleet.json", body["files"])

    def test_what_is_not_a_secret_stays(self):
        self.plant()
        self.call("/api/security/forget-keys", {"confirm": True})
        self.assertEqual(home_assistant_bridge._load_settings()["base_url"],
                         "http://homeassistant.local:8124")
        printers = fleet.registered()
        self.assertEqual([p["name"] for p in printers], ["Kitchen U1"])
        self.assertEqual(printers[0]["moonraker_url"], "http://127.0.0.1:9")
        self.assertFalse(printers[0].get("api_key"))
        # the user name and password left the address
        self.assertEqual(printers[0]["camera_url"], "rtsp://127.0.0.1:9/stream")
        self.assertFalse(
            ai_providers.describe("openai").get("has_key")
            or ai_providers.describe("openai").get("ready"))

    def test_a_paired_device_is_unpaired(self):
        device, cookie = self.plant()
        self.assertTrue(pairing.device_for(device["token"]))
        self.call("/api/security/forget-keys", {"confirm": True})
        self.assertIsNone(pairing.device_for(device["token"]))
        self.assertEqual(pairing.list_devices(), [])

    def test_it_asks_for_a_second_press_and_only_the_computer_may_do_it(self):
        self.plant()
        self.assertEqual(self.call("/api/security/forget-keys", {})[0], 400)
        self.assertEqual(self.call("/api/security/forget-keys", {"confirm": "yes"})[0], 400)
        # nothing was removed yet
        self.assertTrue(self.everywhere())
        status, body, _ = self.call("/api/security/forget-keys", {"confirm": True}, host=OTHER)
        self.assertEqual(status, 403)
        self.assertTrue(self.everywhere())
        _, cookie = self.pair("Second tablet")
        self.assertEqual(
            self.call("/api/security/forget-keys", {"confirm": True}, host=OTHER, cookie=cookie)[0],
            403)
        self.assertTrue(self.everywhere())

    def test_a_second_press_has_nothing_left_to_do(self):
        self.plant()
        self.call("/api/security/forget-keys", {"confirm": True})
        status, body, _ = self.call("/api/security/forget-keys", {"confirm": True})
        self.assertEqual((status, body["total"]), (200, 0))

    def test_a_backup_made_after_has_no_secret_and_the_data_paths_were_not_rewritten(self):
        self.plant()
        storage.save_json(
            os.path.join(storage.DATA_DIR, "paths-test.json"),
            {"folder": os.path.join(storage.DATA_DIR, "library"), "token": self.SECRET})
        self.addCleanup(lambda: os.remove(os.path.join(storage.DATA_DIR, "paths-test.json")))
        self.call("/api/security/forget-keys", {"confirm": True})
        kept = storage.load_json(os.path.join(storage.DATA_DIR, "paths-test.json"), {})
        # not turned into @DATA@
        self.assertEqual(kept["folder"], os.path.join(storage.DATA_DIR, "library"))
        self.assertEqual(kept["token"], "")

    def test_a_damaged_or_huge_file_in_the_data_folder_does_not_stop_it(self):
        self.plant()
        bad = os.path.join(storage.DATA_DIR, "damaged-test.json")
        with open(bad, "w") as handle:
            handle.write('{"token": "DVSECRET-in-a-file-that-is-cut-off')
        self.addCleanup(lambda: os.remove(bad))
        status, body, _ = self.call("/api/security/forget-keys", {"confirm": True})
        self.assertEqual(status, 200)
        self.assertEqual(body["devices"], 1)


if __name__ == "__main__":
    unittest.main()
