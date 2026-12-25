"""backend/fleet.py: the registry of real printers and the overview."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fleet
import mock_moonraker
from fake_moonraker import FakeMoonraker
from test_moonraker_client import fast, wait_for


class TestFleet(unittest.TestCase):
    def setUp(self):
        fleet.reset()
        mock_moonraker.reset_all()

    def tearDown(self):
        fleet.reset()

    def test_a_row_is_made_from_whatever_the_printer_reports(self):
        # A head the list doesn't hold, or no heads at all, gives a row with
        # unknowns. An error here would empty "Your printers".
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
        for url in ("ftp://x", "http://bad host", "", "192.168.1"):
            with self.assertRaises(ValueError):
                fleet.add("A", url)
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
        # People meet three printers with nothing wrong; faults come when they
        # are asked for.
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
        # The second printer is paused on one of Snapmaker's codes, so its
        # alert says why; a pause pressed by hand just says "Paused".
        self.assertIn("Paused: Printing Anomaly (0002-0523-0000-0038)",
                      [a["text"] for a in rows["u1-studio"]["alerts"]])
        self.assertEqual(rows["u1-studio"]["problem"]["code"], "0002-0523-0000-0038")
        self.assertIsNone(rows["u1-workshop"]["problem"])
        self.assertEqual(rows["u1-garage"]["docks"]["T3"]["status"], "error")
        self.assertTrue(0 <= rows["u1-garage"]["health"] <= 100)


class TestSeveralPrinters(unittest.TestCase):
    def setUp(self):
        fast(self)
        fleet.reset()
        self.addCleanup(fleet.reset)

    def stand_in(self, serial, name="Snapmaker U1"):
        fake = FakeMoonraker()
        self.addCleanup(fake.close)
        fake.serial, fake.device_name = serial, name
        return fake

    def connected(self, entry):
        self.assertTrue(
            wait_for(lambda: mock_moonraker.real_printer(entry["id"]).is_connected()))

    def names(self):
        return [p["name"] for p in fleet.registry()["printers"]]

    def test_a_printer_without_a_name_gets_its_own_or_the_next_free_one(self):
        first = fleet.add("", "192.168.1.50")
        fleet.add(None, "192.168.1.51", own_name="Garage U1")
        fleet.add("  ", "192.168.1.52")
        self.assertEqual(self.names(), ["My U1", "Garage U1", "My U1 2"])
        fleet.remove(first["id"])
        fleet.add("", "192.168.1.53")
        self.assertEqual(self.names(), ["Garage U1", "My U1 2", "My U1"])

    def test_the_newer_name_shows(self):
        entry = fleet.add("", "192.168.1.50", own_name="Garage U1")
        fleet.update(entry["id"], name="Left one")
        self.assertEqual(self.names(), ["Left one"])
        # renamed on the printer's own screen after that
        mock_moonraker.real_printer(entry["id"]).device_name = "Attic U1"
        self.assertEqual(self.names(), ["Attic U1"])
        fleet.update(entry["id"], name="Shelf")
        self.assertEqual(self.names(), ["Shelf"])
        fleet.update(entry["id"], name="")
        self.assertEqual(self.names(), ["Attic U1"])

    def test_a_printer_with_the_factory_name_cannot_lose_its_name(self):
        entry = fleet.add("Bench", "192.168.1.50")
        with self.assertRaisesRegex(ValueError, "Give the printer a name"):
            fleet.update(entry["id"], name=" ")
        self.assertEqual(self.names(), ["Bench"])

    def test_the_same_printer_at_a_second_address_is_recognised(self):
        fake = self.stand_in("SN1", "Garage U1")
        entry = fleet.add("", fake.url, serial="sn1", own_name="Garage U1")
        self.connected(entry)
        other_way = fake.url.replace("127.0.0.1", "localhost")
        with self.assertRaisesRegex(ValueError, "That is Garage U1, which is already in the list"):
            fleet.add("", other_way, serial="SN1")

    def test_a_printer_that_moved_keeps_its_place_and_its_id(self):
        gone = self.stand_in("SN1")
        entry = fleet.add("Left one", gone.url, serial="SN1")
        fleet.add("", "192.168.1.51")
        gone.close()
        self.assertTrue(
            wait_for(lambda: not mock_moonraker.real_printer(entry["id"]).is_connected()))
        there = self.stand_in("SN1")
        again = fleet.add("", there.url, serial="SN1")
        self.assertTrue(again["was_listed"])
        self.assertEqual((again["id"], again["name"]), (entry["id"], "Left one"))
        self.assertEqual(self.names(), ["Left one", "My U1"])
        self.assertEqual(mock_moonraker.default_printer_id(), entry["id"])
        self.connected(entry)

    def test_a_new_address_drops_the_key_saved_for_the_old_one(self):
        entry = fleet.add("Bench", "192.168.1.50", "abcd1234abcd1234")
        self.assertTrue(entry["api_key"])
        self.assertTrue(fleet.update(entry["id"], moonraker_url="http://192.168.1.50")["api_key"])
        moved = fleet.update(entry["id"], moonraker_url="192.168.1.60")
        self.assertEqual((moved["api_key"], moved["moonraker_url"]),
                         ("", "http://192.168.1.60:7125"))
        self.assertTrue(fleet.update(entry["id"], api_key="abcd1234abcd1234")["api_key"])
        self.assertFalse(fleet.update(entry["id"], api_key="")["api_key"])

    def test_an_address_or_key_that_cannot_work_changes_nothing(self):
        entry = fleet.add("Bench", "192.168.1.50")
        fleet.add("Other", "192.168.1.51")
        for change in ({"moonraker_url": "192.168.1"}, {"moonraker_url": "192.168.1.51"},
                       {"moonraker_url": ""}, {"api_key": "no spaces please"}):
            with self.subTest(change), self.assertRaises(ValueError):
                fleet.update(entry["id"], name="Changed", **change)
        self.assertEqual(self.names(), ["Bench", "Other"])
        with self.assertRaisesRegex(ValueError, "Unknown printer"):
            fleet.update("printer-nope", name="X")

    def test_what_a_printer_says_about_itself_is_kept_for_when_it_is_off(self):
        entry = fleet.add("", "192.168.1.50")
        self.assertTrue(fleet.remember(entry["id"], "sn1", "Garage U1"))
        self.assertFalse(fleet.remember(entry["id"], "SN1", "Garage U1"))
        mock_moonraker.detach_real_printer(entry["id"])
        fleet.sync_real_printers()
        self.assertEqual(mock_moonraker.printer_name(entry["id"]), "Garage U1")

    def test_the_list_holds_twelve(self):
        for n in range(12):
            fleet.add("", f"192.168.1.{50 + n}")
        self.assertEqual(self.names()[-1], "My U1 12")
        with self.assertRaisesRegex(ValueError, "12 printers at most"):
            fleet.add("", "192.168.1.90")


if __name__ == "__main__":
    unittest.main()
