"""
The material types a head can hold (tool_setup.MATERIALS) and the Slicer's Set on the printer.

The list is the U1 firmware's filament table (klippy/extras/filament_parameters.py in Snapmaker's u1-klipper, read 14 December
2026) plus three types the engine's U1 filament profiles add. The firmware takes any name in SET_PRINT_FILAMENT_CONFIG and looks
its own values up by type, so the names must match its table word for word.
"""

import os
import re
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, HERE)

import mock_moonraker as mock          # noqa: E402
import moonraker_client as mc          # noqa: E402
import tool_setup                      # noqa: E402
from fake_moonraker import FakeMoonraker   # noqa: E402

# The main types in the firmware's filament table (its generic_<TYPE>_generic rows), as read on 14 December 2026.
FIRMWARE_TYPES = ("ABS", "ASA", "PA", "PA-CF", "PA-GF", "PA6-CF", "PA6-GF", "PAHT-CF", "PC",
                  "PC-ABS", "PEBA", "PETG", "PETG-CF", "PLA", "PLA-CF", "PVA", "TPU")
# The filament types in the engine's U1 profiles (tests/fixtures/snapmaker_u1_profiles.json).
ENGINE_TYPES = ("ABS", "ASA", "BVOH", "PA", "PA-CF", "PC", "PCTG", "PEBA", "PETG", "PETG-CF",
                "PETG-GF", "PLA", "PLA-CF", "PVA", "TPU")


def js_list(path, name):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        text = fh.read()
    found = re.search(r"const " + name + r" = \[([^\]]*)\]", text)
    return tuple(re.findall(r"'([^']+)'", found.group(1)))


def heads(material="PLA", nozzle=.4):
    return [{
        "toolhead": "T" + str(i), "color_hex": "#123456", "material": material, "nozzle": nozzle,
        "height": .1
    } for i in range(4)]


class TheList(unittest.TestCase):
    def test_every_firmware_and_engine_type_is_offered(self):
        self.assertEqual(set(FIRMWARE_TYPES) | set(ENGINE_TYPES), set(tool_setup.MATERIALS))
        self.assertEqual(len(tool_setup.MATERIALS), len(set(tool_setup.MATERIALS)))
        self.assertEqual(tool_setup.MATERIALS[:8],
                         ("PLA", "PETG", "ABS", "ASA", "TPU", "PVA", "PA", "PC"))

    def test_the_pages_offer_the_same_list(self):
        self.assertEqual(js_list("frontend/slicer-filament.js", "MATERIALS"), tool_setup.MATERIALS)
        self.assertEqual(js_list("frontend/printroom.js", "materials"), tool_setup.MATERIALS)

    def test_the_engine_fixture_holds_no_type_the_list_lacks(self):
        import json
        with open(os.path.join(HERE, "fixtures", "snapmaker_u1_profiles.json"),
                  encoding="utf-8") as fh:
            data = json.load(fh)
        seen = set()
        rows = data.get("filaments", {})
        for row in (rows.values() if isinstance(rows, dict) else rows):
            kind = row.get("filament_type") if isinstance(row, dict) else None
            for k in (kind if isinstance(kind, list) else [kind]):
                if isinstance(k, str) and k:
                    seen.add(k.upper())
        self.assertTrue(seen, "the fixture lists filament types")
        self.assertLessEqual(seen, set(tool_setup.MATERIALS))

    def test_a_carbon_or_flexible_type_is_accepted_and_junk_is_refused_with_the_list(self):
        for material in ("PEBA", "pla-cf", "PAHT-CF", "PC-ABS"):
            self.assertEqual(
                tool_setup.filament_fields(
                    {"toolhead": "T1", "color_hex": "#ABCDEF", "material": material}
                )[2],
                material.upper(),
            )
        with self.assertRaisesRegex(ValueError, "PEBA"):
            tool_setup.filament_fields({
                "toolhead": "T1", "color_hex": "#abcdef", "material": "WOOD; M112"
            })


class FineNozzle(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        p = patch.object(tool_setup, "_PATH", os.path.join(folder.name, "tools.json"))
        p.start()
        self.addCleanup(p.stop)

    def test_the_firmware_rule_for_a_fine_nozzle(self):
        # any type that starts with PC is refused, so PCTG is too
        for material in ("PLA-CF", "PETG-CF", "PETG-GF", "TPU", "PVA", "PA", "PA6-GF", "PC",
                         "PC-ABS", "PCTG", "PEBA"):
            self.assertIn("0.2 mm nozzle", tool_setup.fine_nozzle_refusal(material, 0.2), material)
        for material in ("PLA", "PETG", "ABS", "ASA", "BVOH"):
            self.assertIsNone(tool_setup.fine_nozzle_refusal(material, 0.2), material)
        self.assertIsNone(tool_setup.fine_nozzle_refusal("PA-CF", 0.4))
        self.assertIsNone(tool_setup.fine_nozzle_refusal("PA-CF", "not a size"))

    def test_saving_a_head_record_follows_it(self):
        with mock.use_printer("u1-workshop"):
            with self.assertRaisesRegex(ValueError, "T0: The U1's firmware does not print PA-CF"):
                tool_setup.save({"heads": heads("PA-CF", .2)})
            tool_setup.save({"heads": heads("PLA", .2)})
            tool_setup.save({"heads": heads("PEBA", .4)})
            self.assertEqual({h["material"] for h in tool_setup.get()["heads"]}, {"PEBA"})


class SetOnThePrinter(unittest.TestCase):
    def test_a_practice_printer_takes_a_new_type(self):
        mock.reset_all()
        self.addCleanup(mock.reset_all)
        with mock.use_printer("u1-garage"):
            state = mock.get_printer_state()
            loaded = next(t for t, h in state["toolheads"].items()
                          if h.get("filament_loaded") is True)
            result = mock.set_filament({
                "toolhead": loaded, "color_hex": "#224466", "material": "PEBA"
            })
            self.assertTrue(result["verified"])
            self.assertEqual(mock.get_printer_state()["toolheads"][loaded]["filament_material"],
                             "PEBA")

    def test_a_real_client_sends_the_firmware_name_and_reads_it_back(self):
        fake = FakeMoonraker()
        self.addCleanup(fake.close)
        printer = mc.MoonrakerPrinter("materials-test", "Bench", fake.url)
        printer.start()
        self.addCleanup(printer.stop)
        deadline = time.monotonic() + 5
        while not printer.is_connected() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(printer.is_connected())
        self.assertTrue(printer.set_filament("T0", "#123456", "PLA-CF")["verified"])
        self.assertEqual(fake.status["print_task_config"]["filament_type"][0], "PLA-CF")
        self.assertIn("FILAMENT_TYPE=PLA-CF", fake.scripts[-1])
        self.assertNotIn("FORCE", fake.scripts[-1])


class TheSlicerButton(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "frontend", "slicer-filament.js"), encoding="utf-8") as fh:
            self.src = fh.read()

    def test_it_uses_the_printer_screens_route_through_runcommand(self):
        self.assertIn("runCommand(button, '/api/printer/control/filament'", self.src)
        self.assertIn("toolhead: 'T' + i", self.src)

    def test_it_is_offered_only_when_it_would_change_something(self):
        row = self.src[
            self.src.index("function sendRow") : self.src.index("async function sendToPrinter")
        ]
        self.assertIn("hex === liveHex && mat === liveMat", row)
        self.assertIn("filament_loaded === false", row)
        self.assertIn("'#9aa3ae'", row)

    def test_the_online_demo_simulates_it(self):
        with open(os.path.join(ROOT, "frontend", "app-demo.js"), encoding="utf-8") as fh:
            demo = fh.read()
        self.assertIn("|feed|filament)$", demo)
        self.assertIn("action === 'filament'", demo)


if __name__ == "__main__":
    unittest.main()
