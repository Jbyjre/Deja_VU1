"""Tests for backend/fleet.py - the registry of real printers and the overview."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "backend"))

import fleet           # noqa: E402
import mock_moonraker  # noqa: E402


class TestFleet(unittest.TestCase):
    def setUp(self):
        fleet.reset()
        mock_moonraker.reset_all()

    def tearDown(self):
        fleet.reset()

    def test_a_row_is_made_from_whatever_the_printer_reports(self):
        # A head the list doesn't hold, or no heads at all, gives a row with
        # unknowns, never an error that empties "Your printers".
        pid = mock_moonraker.default_printer_id()
        with mock_moonraker.use_printer(pid):
            state = mock_moonraker.get_printer_state()
        for change in (
            {"active_toolhead": "T7"},
            {"toolheads": {}, "active_toolhead": None},
            {"toolheads": None},
        ):
            row = fleet.summary_for(pid, {**state, **change})
            self.assertEqual(row["id"], pid)
            self.assertIsNone(row["active_color"])
            self.assertIsNone(row["nozzle_temperature"])

    def test_a_printer_that_cannot_be_summarised_keeps_its_name(self):
        pid = mock_moonraker.default_printer_id()
        real = fleet.summary_for

        def broken(printer_id, state=None):
            if printer_id == pid:
                raise KeyError("odd data")
            return real(printer_id, state)
        fleet.summary_for = broken
        try:
            row = next(r for r in fleet.overview()["printers"] if r["id"] == pid)
        finally:
            fleet.summary_for = real
        self.assertEqual(row["name"], mock_moonraker.printer_name(pid))
        self.assertIn("Couldn't read it", row["state_message"])

    def test_register_validates_and_never_claims_a_connection(self):
        entry = fleet.add("Bench U1", "http://192.168.1.50:7125")
        self.assertFalse(entry["connected"])
        self.assertEqual(fleet.registry()["printers"][0]["name"], "Bench U1")
        for name, url in (("", "http://x.local"), ("A", "ftp://x"), ("A", "http://bad host")):
            with self.assertRaises(ValueError):
                fleet.add(name, url)
        fleet.remove(entry["id"])
        self.assertEqual(fleet.registry()["printers"], [])

    def test_each_head_in_a_row_carries_the_spool_it_holds(self):
        rows = {p["id"]: p for p in fleet.overview()["printers"]}
        for row in rows.values():
            for head, dock in row["docks"].items():
                self.assertEqual(set(dock), {"status", "color", "loaded", "name", "material"}, head)
        loaded = rows["u1-workshop"]["docks"]["T0"]
        self.assertIs(loaded["loaded"], True)
        self.assertTrue(loaded["name"])
        self.assertRegex(loaded["color"], r"^#[0-9a-fA-F]{6}$")

    def test_overview_rows(self):
        # People meet three printers with nothing wrong; faults come when they are asked for.
        calm = {p["id"]: p for p in fleet.overview()["printers"]}
        self.assertEqual([calm[i]["state"] for i in ("u1-workshop", "u1-studio", "u1-garage")],
                         ["printing", "printing", "ready"])
        self.assertEqual([calm[i]["problem"] for i in calm], [None, None, None])
        self.assertNotIn("error",
                         [d["status"] for row in calm.values() for d in row["docks"].values()])
        mock_moonraker.start_in_trouble()
        self.addCleanup(mock_moonraker.start_in_trouble, False)
        rows = {p["id"]: p for p in fleet.overview()["printers"]}
        self.assertEqual(rows["u1-workshop"]["state"], "printing")
        self.assertIsNotNone(rows["u1-workshop"]["remaining_hours"])
        self.assertEqual(rows["u1-studio"]["state"], "paused")
        # The second printer is paused on one of Snapmaker's codes, so its alert says why; a pause pressed by hand just says "Paused".
        self.assertIn("Paused: Printing Anomaly (0002-0523-0000-0038)",
                      [a["text"] for a in rows["u1-studio"]["alerts"]])
        self.assertEqual(rows["u1-studio"]["problem"]["code"], "0002-0523-0000-0038")
        self.assertIsNone(rows["u1-workshop"]["problem"])
        self.assertEqual(rows["u1-garage"]["docks"]["T3"]["status"], "error")
        self.assertTrue(0 <= rows["u1-garage"]["health"] <= 100)


if __name__ == "__main__":
    unittest.main()
