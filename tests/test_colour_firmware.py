"""The colour checker's Pico firmware, run on an ordinary computer against a stand-in sensor.

These tests show that the firmware's lines, commands and failure messages behave as written. The sensor is a model
(tools/colour_pico_sim.py), so nothing here measures a real colour: the real parts were checked by hand on
25 November 2026 with the arrival-test program, and these tests run the firmware against stand-ins.
"""

import contextlib
import io
import json
import os
import re
import socket
import sys
import threading
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "backend"))

import colour_pico_sim as sim  # noqa: E402
import companion_sensor  # noqa: E402


def lines_of(text):
    """The firmware's DV1 lines as dicts, and its plain lines as strings."""
    protocol, plain = [], []
    for line in text.splitlines():
        if line.startswith("DV1 "):
            protocol.append(json.loads(line[4:]))
        elif line.strip():
            plain.append(line)
    return protocol, plain


class RigCase(unittest.TestCase):
    def make(self, **options):
        rig = sim.Rig(**options)
        self.addCleanup(rig.close)
        return rig

    def run_steps(self, rig, count=1):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            for _ in range(count):
                rig.checker.step()
        return lines_of(out.getvalue())

    def reading(self, rig):
        protocol, _ = self.run_steps(rig)
        return [m for m in protocol if m["t"] == "reading"][-1]


class Identity(RigCase):
    def test_the_device_id_comes_from_the_board_and_passes_the_apps_rules(self):
        rig = self.make()
        protocol, _ = self.run_steps(rig)
        hello = protocol[0]
        self.assertEqual(hello["t"], "hello")
        self.assertEqual(hello["device_id"], "pico-deadbeef00000001")
        self.assertEqual((hello["protocol"], hello["firmware"]), (1, rig.firmware.FIRMWARE))
        for key in ("device_id", "channel_id", "sensor_id", "sensor_model"):
            self.assertRegex(hello[key], companion_sensor._ID, key)
        self.assertEqual((hello["channel_id"], hello["sensor_id"], hello["sensor_model"]),
                         ("inlet-0", "as7341-1", "AS7341"))

    def test_a_new_sensor_changes_only_the_sensor_id_and_keeps_it_after_a_restart(self):
        rig = self.make()
        self.run_steps(rig)
        rig.command(cmd="new_sensor")
        protocol, _ = self.run_steps(rig)
        ack = next(m for m in protocol if m["t"] == "ack")
        self.assertTrue(ack["ok"])
        self.assertEqual((ack["sensor_id"], ack["device_id"]),
                         ("as7341-2", "pico-deadbeef00000001"))
        again = self.make(nvm=rig.nvm)
        self.assertEqual(self.reading(again)["sensor_id"], "as7341-2")

    def test_damaged_saved_settings_fall_back_to_the_defaults(self):
        rig = self.make()
        rig.command(cmd="set", gain=64)
        self.run_steps(rig)
        rig.nvm[5] ^= 0x55  # flip bits inside the checked bytes
        again = self.make(nvm=rig.nvm)
        self.assertEqual(self.reading(again)["settings"]["gain"], rig.firmware.DEFAULT_GAIN)

    def test_no_memory_for_settings_is_not_an_error(self):
        rig = self.make(nvm=False)
        rig.command(cmd="set", gain=4)
        protocol, _ = self.run_steps(rig)
        self.assertTrue(next(m for m in protocol if m["t"] == "ack")["ok"])


class Readings(RigCase):
    def test_a_reading_carries_everything_the_page_needs_to_post_it(self):
        rig = self.make()
        message = self.reading(rig)
        self.assertEqual(sorted(message["raw"]),
                         sorted(["f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "clear", "nir"]))
        self.assertTrue(all(
            isinstance(v, int) and 0 <= v <= 65535 for v in message["raw"].values()))
        self.assertEqual(message["quality_flags"], [])
        self.assertEqual(
            message["settings"], {
                "gain": 16, "led_ma": 10, "led": True, "atime": 100, "astep": 999, "average": 3,
                "full_scale": 65535
            })
        self.assertEqual(message["seq"], 1)
        self.assertEqual(message["device_id"], "pico-deadbeef00000001")

    def test_the_bands_follow_the_spool_in_front_of_the_sensor(self):
        rig = self.make(spool="white")
        white = self.reading(rig)["raw"]
        rig.spool = "red"
        red = self.reading(rig)["raw"]
        self.assertGreater(red["f7"] / white["f7"], 0.6)
        self.assertLess(red["f3"] / white["f3"], 0.1)
        rig.spool = "none"
        self.assertLess(self.reading(rig)["raw"]["f7"], white["f7"] * 0.1)

    def test_the_chips_saturation_bit_and_the_full_scale_raise_the_saturated_flag(self):
        rig = self.make(spool="white")
        rig.command(cmd="set", gain=64)
        self.run_steps(rig)
        self.assertIn("saturated", self.reading(rig)["quality_flags"])

    def test_a_dark_scene_raises_low_light(self):
        rig = self.make(spool="none")
        rig.command(cmd="set", gain=1)
        self.run_steps(rig)
        self.assertIn("low_light", self.reading(rig)["quality_flags"])

    def test_normal_noise_is_not_instability_but_a_drifting_light_is(self):
        rig = self.make(spool="white")
        self.assertNotIn("unstable", self.reading(rig)["quality_flags"])
        rig.drift = 0.3
        flagged = [self.reading(rig) for _ in range(3)]
        self.assertTrue(any("unstable" in m["quality_flags"] for m in flagged))

    def test_ordinary_noise_on_a_dim_band_is_not_instability(self):
        # A blue spool leaves its red bands at a few hundred counts, where 10 % is about as wide as the noise. A held
        # spool must still read as steady: the colour checker said "Couldn't read this sample" for blue before.
        rig = self.make(spool="blue")
        readings = [self.reading(rig) for _ in range(12)]
        self.assertFalse([m["quality_flags"] for m in readings if "unstable" in m["quality_flags"]])
        # the dim bands this is about
        self.assertLess(min(readings[-1]["raw"][k] for k in ("f6", "f7", "f8")), 1000)

    def test_a_library_without_the_private_helpers_still_works(self):
        rig = self.make(spool="white", private_names=False)
        message = self.reading(rig)
        self.assertEqual(message["quality_flags"], [])
        self.assertGreater(message["raw"]["f6"], 1000)
        rig.command(cmd="set", gain=64)
        self.run_steps(rig)
        # by count, as the chip's own bit is out of reach
        self.assertIn("saturated", self.reading(rig)["quality_flags"])

    def test_a_plain_line_is_printed_for_the_serial_console(self):
        rig = self.make()
        _, plain = self.run_steps(rig)
        self.assertTrue(
            any(re.match(r"#1 nm 415:\d+ .* clear:\d+  nir:\d+", line) for line in plain), plain)

    def test_the_first_reading_after_a_change_is_thrown_away(self):
        rig = self.make(spool="white")
        before = self.reading(rig)["raw"]["f5"]
        rig.command(cmd="set", gain=8)
        message = self.reading(rig)
        self.assertLess(abs(message["raw"]["f5"] / (before / 2.0) - 1), 0.1)
        self.assertEqual(message["settings"]["gain"], 8)


class Commands(RigCase):
    def acks(self, rig, **body):
        rig.command(**body)
        protocol, _ = self.run_steps(rig)
        return [m for m in protocol if m["t"] in ("ack", "autogain")]

    def test_set_changes_gain_and_light_and_refuses_what_the_chip_or_the_board_cannot_take(self):
        rig = self.make()
        self.run_steps(rig)
        ack = self.acks(rig, cmd="set", gain=32, led_ma=13)[0]
        self.assertEqual((ack["ok"], ack["settings"]["gain"], ack["settings"]["led_ma"]),
                         (True, 32, 12))
        self.assertFalse(self.acks(rig, cmd="set", gain=3)[0]["ok"])
        self.assertFalse(self.acks(rig, cmd="set", led_ma=21)[0]["ok"])
        self.assertFalse(self.acks(rig, cmd="set", led_ma=True)[0]["ok"])
        self.assertEqual(rig.sensor.led_current, 12)
        ack = self.acks(rig, cmd="set", led=False)[0]
        self.assertFalse(ack["settings"]["led"])
        self.assertFalse(rig.sensor.led)

    def test_settings_survive_a_restart(self):
        rig = self.make()
        self.acks(rig, cmd="set", gain=4, led_ma=8)
        again = self.make(nvm=rig.nvm)
        self.assertEqual(self.reading(again)["settings"]["gain"], 4)
        self.assertEqual(self.reading(again)["settings"]["led_ma"], 8)

    def test_a_command_that_is_not_ours_changes_nothing_and_never_stops_the_readings(self):
        rig = self.make()
        self.run_steps(rig)
        for junk in ("hello", "DV1 not json", 'DV1 {"nocmd": 1}', 'DV1 {"cmd": "explode"}',
                     "x" * 500):
            rig.type(junk)
        protocol, _ = self.run_steps(rig)
        self.assertIn("reading", [m["t"] for m in protocol])
        self.assertTrue(all(m["ok"] is False for m in protocol if m["t"] == "ack"))

    def test_hello_answers_with_the_settings_in_force(self):
        rig = self.make()
        self.run_steps(rig)
        rig.command(cmd="hello")
        protocol, _ = self.run_steps(rig)
        hello = [m for m in protocol if m["t"] == "hello"][0]
        self.assertTrue(hello["sensor_ready"])
        self.assertEqual(hello["settings"]["gain"], 16)

    def test_auto_gain_picks_a_gain_that_keeps_the_brightest_channel_under_the_target(self):
        rig = self.make(spool="white")
        self.run_steps(rig)
        result = self.acks(rig, cmd="autogain")[0]
        self.assertTrue(result["ok"], result)
        self.assertIn(result["gain"], rig.firmware.GAINS)
        scale = result["full_scale"]
        self.assertLessEqual(result["peak"], 0.5 * scale * 1.1)
        self.assertGreater(result["peak"], 0.15 * scale)
        self.assertEqual(self.reading(rig)["settings"]["gain"], result["gain"])
        again = self.make(nvm=rig.nvm)
        self.assertEqual(self.reading(again)["settings"]["gain"], result["gain"])

    def test_auto_gain_with_a_dark_scene_says_so_and_puts_the_gain_back(self):
        rig = self.make(spool="none")
        self.run_steps(rig)
        original = sim.STRAY
        sim.STRAY = 0.0
        try:
            result = self.acks(rig, cmd="autogain")[0]
        finally:
            sim.STRAY = original
        self.assertEqual((result["ok"], result["code"]), (False, "too_dark"))
        self.assertEqual(self.reading(rig)["settings"]["gain"], 16)

    def test_auto_gain_with_too_much_light_says_so_and_puts_the_gain_back(self):
        rig = self.make(spool="white")
        self.run_steps(rig)
        original = sim.HOUSING
        sim.HOUSING = 5000.0
        try:
            result = self.acks(rig, cmd="autogain")[0]
        finally:
            sim.HOUSING = original
        self.assertEqual((result["ok"], result["code"]), (False, "too_bright"))
        self.assertEqual(rig.checker.settings["gain"], 16)

    def test_auto_gain_needs_the_light_on(self):
        rig = self.make(spool="white")
        self.acks(rig, cmd="set", led=False)
        result = self.acks(rig, cmd="autogain")[0]
        self.assertEqual((result["ok"], result["code"]), (False, "led_off"))


class Trouble(RigCase):
    def test_loose_wires_are_named_and_a_plain_line_says_what_to_check(self):
        rig = self.make(wiring_ok=False)
        protocol, plain = self.run_steps(rig)
        error = next(m for m in protocol if m["t"] == "error")
        self.assertEqual(error["code"], "wiring")
        self.assertIn("pin 6", error["message"])
        self.assertTrue(plain)

    def test_a_missing_sensor_is_reported_once_and_readings_start_when_it_appears(self):
        rig = self.make(sensor_present=False)
        protocol, _ = self.run_steps(rig, 3)
        self.assertEqual([m["code"] for m in protocol if m["t"] == "error"], ["no_sensor"])
        rig.sensor_present = True
        protocol, _ = self.run_steps(rig)
        self.assertEqual([m["t"] for m in protocol][:2], ["hello", "reading"])

    def test_a_wire_that_comes_loose_mid_run_is_reported_and_recovers(self):
        rig = self.make()
        self.run_steps(rig)
        rig.unplugged = True
        protocol, _ = self.run_steps(rig)
        self.assertEqual(protocol[0]["code"], "sensor_lost")
        rig.unplugged = False
        protocol, _ = self.run_steps(rig, 2)
        self.assertIn("reading", [m["t"] for m in protocol])

    def test_the_hello_still_names_the_board_when_there_is_no_sensor(self):
        rig = self.make(sensor_present=False)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rig.checker.hello()
        hello = lines_of(out.getvalue())[0][0]
        self.assertFalse(hello["sensor_ready"])
        self.assertEqual(hello["device_id"], "pico-deadbeef00000001")


class WithTheApp(RigCase):
    def test_a_reading_is_accepted_by_the_companion_api_as_it_stands(self):
        from unittest import mock

        import mock_moonraker
        import tempfile

        rig = self.make(spool="white")
        message = self.reading(rig)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patches = (mock.patch.object(companion_sensor, "_PATH",
                                     os.path.join(folder.name, "sensors.json")),
                   mock.patch.object(companion_sensor, "_readings", {}),
                   mock.patch.object(mock_moonraker, "selected_printer_id", return_value="real-a"),
                   mock.patch.object(mock_moonraker, "is_real", return_value=True),
                   mock.patch("fleet.registered", return_value=[{"id": "real-a"}]))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        binding = {
            key: message[key] for key in ("device_id", "channel_id", "sensor_id", "sensor_model")
        }
        binding["toolhead"] = "T0"
        companion_sensor.configure({"version": 1, "simulated": False, "bindings": [binding]})
        import time
        reply = companion_sensor.ingest({
            "version": 1, "simulated": False, "captured_at": time.time(),
            **{key: message[key] for key in binding if key != "toolhead"}, "raw": message["raw"],
            "quality_flags": message["quality_flags"]
        })
        self.assertTrue(reply["accepted"])
        self.assertEqual(reply["sensor"]["status"], "uncalibrated")


if __name__ == "__main__":
    unittest.main()


class Survival(RigCase):
    """A board on a wall charger has nobody to press a button: nothing unexpected may leave it stopped."""

    def safe(self, rig, count=1):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            for _ in range(count):
                rig.checker.safe_step()
        return lines_of(out.getvalue())

    def test_an_unexpected_failure_is_reported_once_and_the_readings_carry_on(self):
        rig = self.make()
        real = rig.checker.step
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            if calls["n"] <= 2:
                raise ValueError("boom")
            return real()

        rig.checker.step = flaky
        protocol, plain = self.safe(rig, 4)
        errors = [m for m in protocol if m["t"] == "error"]
        self.assertEqual(len(errors), 1)  # said once, not at every failure
        self.assertEqual(errors[0]["code"], "crash")
        self.assertIn("ValueError: boom", errors[0]["message"])
        self.assertIn("Carrying on", errors[0]["message"])
        self.assertTrue([m for m in protocol if m["t"] == "reading"])
        self.assertEqual(rig.checker.failures, 0)

    def test_five_failures_in_a_row_start_the_program_again(self):
        rig = self.make()
        reloads = []
        rig.firmware.supervisor = types.SimpleNamespace(runtime=rig.firmware.supervisor.runtime,
                                                        reload=lambda: reloads.append(True))
        rig.checker.step = mock.Mock(side_effect=MemoryError("out of memory"))
        self.safe(rig, rig.firmware.CRASH_LIMIT - 1)
        self.assertEqual(reloads, [])
        self.safe(rig)
        self.assertEqual(reloads, [True])
        self.assertEqual(rig.checker.failures, 0)

    def test_the_restart_message_is_said_when_the_limit_is_reached(self):
        rig = self.make()
        rig.firmware.supervisor = types.SimpleNamespace(
            runtime=rig.firmware.supervisor.runtime, reload=lambda: None
        )
        rig.checker.step = mock.Mock(side_effect=RuntimeError("bad"))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            for _ in range(rig.firmware.CRASH_LIMIT):
                rig.clock.now += 11  # each failure is far enough apart to be said again
                rig.checker.safe_step()
        protocol, _ = lines_of(out.getvalue())
        said = [m["message"] for m in protocol if m["t"] == "error"]
        self.assertIn("Starting again", said[-1])

    def test_ctrl_c_still_stops_the_program(self):
        rig = self.make()
        rig.checker.step = mock.Mock(side_effect=KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            self.safe(rig)

    def test_the_timers_are_whole_milliseconds_so_they_keep_their_precision_after_weeks(self):
        rig = self.make()
        rig.clock.now = 60 * 86400.0  # two months of uptime
        self.assertIsInstance(rig.firmware.mono_ms(), int)
        first = rig.firmware.mono_ms()
        rig.clock.now += 0.25
        self.assertEqual(rig.firmware.mono_ms() - first, 250)


class WhatAnswersOnThatPort(RigCase):
    """Whatever replies at the configured address, the firmware names it in words and never crashes."""

    def serve(self, reply):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(5)
        self.addCleanup(listener.close)

        def loop():
            while True:
                try:
                    conn, _ = listener.accept()
                except OSError:
                    return
                with conn:
                    conn.settimeout(2)
                    try:
                        conn.recv(4096)
                        conn.sendall(reply)
                    except OSError:
                        pass

        threading.Thread(target=loop, daemon=True).start()
        return "127.0.0.1:%d" % listener.getsockname()[1]

    def pico(self, address):
        env = {"CIRCUITPY_WIFI_SSID": "HomeNet", "CIRCUITPY_WIFI_PASSWORD": "correct-horse",
               "DV1_SERVER": address, "DV1_PRINTER": "p1"}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        return self.make()

    def steps(self, rig, count=2):
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(count):
                rig.checker.safe_step()
        return rig.checker.link

    def test_another_program_answering_with_json_that_is_not_ours_is_named(self):
        body = b"[1, 2, 3]"
        reply = (
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n"
            % len(body)
            + body
        )
        link = self.steps(self.pico(self.serve(reply)))
        self.assertEqual(link.state, "refused")
        self.assertIn("not Deja Vu1", link.message)

    def test_an_answer_that_is_not_http_at_all_is_unreachable_not_a_crash(self):
        link = self.steps(self.pico(self.serve(b"SSH-2.0-OpenSSH_9.6\r\n\r\n")))
        self.assertEqual(link.state, "unreachable")

    def test_a_broken_status_line_and_a_broken_length_do_not_crash(self):
        link = self.steps(self.pico(self.serve(b"HTTP/1.1 abc\r\nContent-Length: x\r\n\r\n{}")))
        self.assertEqual(link.state, "unreachable")
        body = b"{}"
        reply = b"HTTP/1.1 200 OK\r\nContent-Length: nope\r\n\r\n" + body
        link = self.steps(self.pico(self.serve(reply)))
        self.assertEqual(link.state, "refused")

    def test_the_commands_in_a_reply_must_be_a_list_of_objects(self):
        rig = self.make()
        link = rig.checker.link
        self.assertEqual(
            link.answer(200, {"server_time": 1900000000, "commands": "set gain 512"}), []
        )
        self.assertEqual(
            link.answer(200, {"server_time": 1900000000, "commands": ["x", 3, {"cmd": "set"}]}),
            [{"cmd": "set"}])
