"""
The Slicer's cost figure and history-corrected time (frontend/slicer-estimates.js). The page's cost repeats backend/cost_calculator.py's formula,
so this checks the two against each other on thousands of inputs: one head against compute_job_cost itself, several heads against the sum of
their unrounded costs. The words and the edge cases run in Node (tests/slicer_estimates_check.js).
"""

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "backend"))

import cost_calculator  # noqa: E402

CHECK = os.path.join(HERE, "slicer_estimates_check.js")


def _node(*args):
    return subprocess.run(["node", CHECK, *args], capture_output=True, text=True, timeout=120)


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class TestSlicerEstimates(unittest.TestCase):
    def test_every_check_passes(self):
        proc = _node()
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(("ok", "FAIL"))]
        self.assertGreaterEqual(len(lines), 20, proc.stdout + proc.stderr)
        failed = [ln for ln in lines if ln.startswith("FAIL")]
        self.assertEqual(failed, [], "\n".join(failed))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_the_page_and_the_server_agree_on_the_figure(self):
        rng = random.Random(1212)
        materials = ["PLA", "PETG", "ABS", "TPU", "pla", " Petg ", ""]
        cases, expected = [], []
        for _ in range(4000):
            settings = {
                "filament_price_per_kg": {
                    "PLA": round(rng.uniform(5, 60), 2),
                    "PETG": round(rng.uniform(5, 60), 2),
                    "ABS": round(rng.uniform(5, 60), 2),
                },
                "electricity_rate_per_kwh": round(rng.uniform(0, 0.6), 3),
                "printer_watts": rng.choice([0, 100, 250, 310, 400]),
            }
            hours = round(rng.uniform(0.05, 40), 2)
            grams = round(rng.choice([rng.uniform(0.5, 900), rng.randint(1, 400) * 0.25]), 1)
            material = rng.choice(materials)
            cases.append({
                "settings": settings, "heads": [{"head": 0, "material": material, "grams": grams}],
                "hours": hours
            })
            server = cost_calculator.compute_job_cost(material, grams, hours, settings=settings)
            expected.append({
                "filament": server["material_cost"], "energy": server["energy_cost"],
                "total": server["total_cost"]
            })
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "cases.json")
            with open(path, "w") as handle:
                json.dump(cases, handle)
            proc = _node(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        got = json.loads(proc.stdout)
        wrong = [(c, g, e) for c, g, e in zip(cases, got, expected) if g != e]
        self.assertEqual(wrong[:3], [], "%d of %d cases differ" % (len(wrong), len(cases)))

    def test_several_heads_add_their_unrounded_costs(self):
        settings = {
            "filament_price_per_kg": {"PLA": 23.17, "PETG": 31.4}, "electricity_rate_per_kwh": 0.21,
            "printer_watts": 275
        }
        heads = [
            {"head": 0, "material": "PLA", "grams": 33.3},
            {"head": 1, "material": "PETG", "grams": 12.9},
            {"head": 3, "material": "PLA", "grams": 5.55},
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "cases.json")
            with open(path, "w") as handle:
                json.dump([{"settings": settings, "heads": heads, "hours": 3.4}], handle)
            got = json.loads(_node(path).stdout)[0]
        material = (33.3 / 1000) * 23.17 + (12.9 / 1000) * 31.4 + (5.55 / 1000) * 23.17
        self.assertEqual(got["filament"], round(material, 2))
        self.assertEqual(got["energy"], round((275 / 1000.0) * 3.4 * 0.21, 2))
        self.assertEqual(got["total"], round(material + (275 / 1000.0) * 3.4 * 0.21, 2))

    def test_the_fallback_price_matches_the_server(self):
        with open(os.path.join(os.path.dirname(HERE), "frontend", "slicer-estimates.js"),
                  encoding="utf-8") as handle:
            source = handle.read()
        self.assertIn("FALLBACK_PRICE_PER_KG = %d;" % cost_calculator._FALLBACK_PRICE_PER_KG,
                      source)

    def test_the_history_minimum_matches_the_server(self):
        import recall
        with open(os.path.join(os.path.dirname(HERE), "frontend", "slicer-estimates.js"),
                  encoding="utf-8") as handle:
            source = handle.read()
        self.assertIn("MIN_HISTORY = %d;" % recall.MIN_PRINTS_FOR_A_FACT, source)

    def test_the_bed_table_is_the_servers_table(self):
        import control_safety
        proc = _node("--bed")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        page = json.loads(proc.stdout)
        self.assertEqual({k: tuple(v) for k, v in page["table"].items()}, control_safety.BED_TABLE)
        self.assertEqual(page["aliases"], control_safety.ALIASES)


if __name__ == "__main__":
    unittest.main()
