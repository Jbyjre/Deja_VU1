"""
Touching the twin (frontend/twin-touch.js): what the card for a head, a spool, the bed, the chamber or an object shows, which
controls it holds, why a control is off, and what each control sends.

The first half of the file is pure, so it runs here in Node against a table of printer states. Everything it can send is checked against the
server's own list of control routes, so a card can never offer a button that goes nowhere. The browser half (the card beside the part, the
keyboard, the press that must not open a sheet) is tools/twin-touch-check.js, run by tests/test_twin_touch_browser.py.
"""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from frontend_parts import read_frontend  # noqa: E402  (a split file comes back whole)

RUNNER = r"""
const fs = require('fs'), vm = require('vm');
const ctx = { window: {}, console, Math, performance: { now: () => 0 } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8') + '\n;this.T = TwinTouch;', ctx);
const T = ctx.T, out = {};
const heads = () => ({
  T0: { temperature: 215, target_temperature: 220, filament_color_hex: '#e03030', filament_color_name: 'Red', filament_material: 'PLA', filament_loaded: true, nozzle_diameter: 0.4, swaps: 1204, swap_retries: 3, swap_errors: 0 },
  T1: { temperature: 28, target_temperature: 0, filament_color_hex: '#30a050', filament_color_name: 'Green', filament_material: 'PETG', filament_loaded: true, nozzle_diameter: 0.4 },
  T2: { temperature: 27, target_temperature: 0, filament_color_hex: '#ffffff', filament_loaded: false, nozzle_diameter: 0.4 },
  T3: { temperature: 27, target_temperature: 0, filament_color_hex: '#202020', filament_color_name: 'Black', filament_material: 'PLA', filament_loaded: true, nozzle_diameter: 0.4, status: 'error' },
});
const base = (o = {}) => ({
  state: 'idle', active_toolhead: 'T0', toolheads: heads(), bed_temperature: 60, bed_target: 65, chamber_temperature: 31,
  toolhead_position: [100, 100, 12.3], homed_axes: 'xyz',
  tuning: { leds: [{ id: 'cavity_led', color: [1, 1, 1, 1] }], fans: [{ id: 'cavity_fan', speed: 0.4 }], part_fan: 0.5,
    runout: [{ id: 'e0_filament', detected: true, enabled: true }, { id: 'e1_filament', detected: true, enabled: false }] },
  objects: { list: [{ name: 'CUBE_ID_0_COPY_0', polygon: [[10, 10], [30, 10], [30, 40], [10, 40]] }, { name: 'LID_ID_1_COPY_0', polygon: [[60, 60], [80, 60], [80, 80], [60, 80]] }], excluded: ['LID_ID_1_COPY_0'], current: 'CUBE_ID_0_COPY_0' },
  ...o });
const printing = (o = {}) => base({ state: 'printing', current_file: 'cube.gcode', ...o });
const lost = () => base({ link_lost: true });
const broken = () => base({ state: 'error' });
const C = { unit: 'C', job: null };
const brief = v => v && { id: v.id, kind: v.kind, title: v.title, sub: v.sub, swatch: v.swatch, facts: v.facts,
  controls: v.controls.map(c => ({ id: c.id, kind: c.kind, label: c.label, disabled: c.disabled, why: c.why, on: c.on, value: c.value, min: c.min, max: c.max, unit: c.unit, ask: c.ask, off: c.off })), links: v.links };

out.headIdle = brief(T.view('head:T0', base(), C));
out.headParkedIdle = brief(T.view('head:T1', base(), C));
out.headPrinting = brief(T.view('head:T1', printing(), C));
out.headLost = brief(T.view('head:T0', lost(), C));
out.headBroken = brief(T.view('head:T0', broken(), C));
out.headFault = brief(T.view('head:T3', base(), C));
out.headUnloaded = brief(T.view('head:T2', base(), C));
out.headFahrenheit = brief(T.view('head:T0', base(), { unit: 'F' }));
out.headJob = brief(T.view('head:T1', printing(), { unit: 'C', job: { required_filament: [{ toolhead: 'T1', expected_color_name: 'Green', expected_material: 'PETG' }] } }));
out.headNotInJob = brief(T.view('head:T3', printing(), { unit: 'C', job: { required_filament: [{ toolhead: 'T1', expected_color_name: 'Green', expected_material: 'PETG' }] } }));
out.headGone = T.view('head:T9', base(), C);
out.spool = brief(T.view('spool:T0', base(), C));
out.spoolNoSensor = brief(T.view('spool:T3', base(), C));
out.spoolPrinting = brief(T.view('spool:T1', printing(), C));
out.spoolGone = T.view('spool:T9', base(), C);
out.bed = brief(T.view('bed', base(), C));
out.bedPrinting = brief(T.view('bed', printing(), C));
out.bedUnhomed = brief(T.view('bed', base({ homed_axes: 'xy' }), C));
out.bedNothing = T.view('bed', { state: 'idle', toolheads: heads() }, C);
out.chamber = brief(T.view('chamber', base(), C));
out.chamberLightOff = brief(T.view('chamber', base({ tuning: { leds: [{ id: 'cavity_led', color: [0, 0, 0, 0] }] } }), C));
out.chamberNothing = T.view('chamber', { state: 'idle', toolheads: heads() }, C);
out.objectPrinting = brief(T.view('obj:CUBE_ID_0_COPY_0', printing(), C));
out.objectIdle = brief(T.view('obj:CUBE_ID_0_COPY_0', base(), C));
out.objectSkipped = brief(T.view('obj:LID_ID_1_COPY_0', printing(), C));
out.objectGone = T.view('obj:NOPE', printing(), C);
out.unknownPart = [T.view('', base(), C), T.view('wheel', base(), C), T.view('head:T0', null, C), T.view(null, base(), C)];
out.names = ['CUBE_ID_0_COPY_0', 'CUBE_ID_2_COPY_1', 'benchy.stl', 'LID', '', 'MY_BOX.3MF_ID_0_COPY_0'].map(n => T.objectName(n));

// What each control sends.
const sent = (id, cid, v, st = base(), ctx = C) => { const p = T.plan(id, cid, v, st, ctx); if (!p) return null; const r = { ...p }; if (p.labels && p.labels.expect) { r.hasExpect = true; delete r.labels; } return r; };
out.heat = sent('head:T0', 'heat', '215');
const M = { unit: 'C', job: null, macros: [{ name: '_UNLOAD_HELPER', params: [] }, { name: 'FILAMENT_UNLOAD_ALL', params: [] },
  { name: 'UNLOAD_FILAMENT', params: [{ name: 'EXTRUDER', default: '0' }, { name: 'TEMP', default: '220' }] }, { name: 'PREHEAT_PLA', params: [] }] };
out.unloadNamed = brief(T.view('head:T1', base(), M));
out.unloadPrinting = brief(T.view('head:T1', printing(), M));
out.unloadEmpty = brief(T.view('head:T2', base(), M));
out.unloadSent = sent('head:T1', 'unload', null, base(), M);
out.unloadPlain = sent('head:T0', 'unload', null, base(), { unit: 'C', macros: [{ name: 'UNLOAD', params: [] }] });
out.unloadNone = sent('head:T1', 'unload', null, base(), C);
out.unloadNoneView = brief(T.view('head:T1', base(), { unit: 'C', macros: [{ name: 'PREHEAT_PLA', params: [] }] }));
out.heatOff = sent('head:T0', 'heat-off', '');
out.heatTooHot = sent('head:T0', 'heat', '400');
out.heatNegative = sent('head:T0', 'heat', '-5');
out.heatBlank = sent('head:T0', 'heat', '');
out.heatWords = sent('head:T0', 'heat', 'hot');
out.heatF = sent('head:T0', 'heat', '392', base(), { unit: 'F' });
out.heatFTooHot = sent('head:T0', 'heat', '600', base(), { unit: 'F' });
out.expect = (() => {
  const p = T.plan('head:T0', 'heat', '215', base(), C), at = t => ({ toolheads: { T0: { target_temperature: t } } });
  const b = T.plan('bed', 'bedheat', '70', base(), C);
  return { head: [p.labels.expect(at(215)), p.labels.expect(at(220)), p.labels.expect({ toolheads: {} })], bed: [b.labels.expect({ bed_target: 70 }), b.labels.expect({ bed_target: 65 }), b.labels.expect({})] };
})();
out.pickupExpect = (() => { const p = T.plan('head:T1', 'pickup', '', base(), C); return [p.labels.expect({ active_toolhead: 'T1' }), p.labels.expect({ active_toolhead: 'T0' })]; })();
out.load = sent('head:T1', 'load', '');
out.pickup = sent('head:T1', 'pickup', '');
out.partFan = sent('head:T0', 'partfan', '35');
out.partFanClamped = [sent('head:T0', 'partfan', '250').body, sent('head:T0', 'partfan', '-10').body, sent('head:T0', 'partfan', 'x').body];
out.spoolLoad = sent('spool:T2', 'load', '');
out.push = sent('head:T0', 'extrude', '25');
out.pull = sent('head:T0', 'extrude-off', '7.5');
out.pushBad = [sent('head:T0', 'extrude', '0'), sent('head:T0', 'extrude', '150'), sent('head:T0', 'extrude', ''), sent('head:T0', 'extrude-off', 'x')];
out.headCold = brief(T.view('head:T0', base({ toolheads: { ...heads(), T0: { ...heads().T0, temperature: 120, target_temperature: 0 } } }), C));
out.headHotPrinting = brief(T.view('head:T0', printing(), C));
out.headPaused = brief(T.view('head:T0', base({ state: 'paused', current_file: 'cube.gcode' }), C));
out.runoutOn = sent('spool:T1', 'runout', true);
out.runoutOff = sent('spool:T0', 'runout', false);
out.runoutNoSensor = sent('spool:T3', 'runout', true);
out.bedHeat = sent('bed', 'bedheat', '70');
out.bedOff = sent('bed', 'bedheat-off', '');
out.bedTooHot = sent('bed', 'bedheat', '130');
out.lightOn = sent('chamber', 'light', true);
out.lightOff = sent('chamber', 'light', false);
out.chamberFan = sent('chamber', 'chamberfan', '60');
out.chamberPartFan = sent('chamber', 'partfan', '20');
out.skip = sent('obj:CUBE_ID_0_COPY_0', 'skip', '', printing());
out.unknownControl = [sent('head:T0', 'nope', ''), sent('wheel', 'heat', '1'), sent('spool:T0', 'heat', '1')];

// Every id that can be touched, every control on its card, and what pressing it sends.
out.table = [];
const parts = ['head:T0', 'head:T1', 'spool:T0', 'spool:T1', 'bed', 'chamber', 'obj:CUBE_ID_0_COPY_0'];
for (const st of [base(), printing()]) for (const id of parts) {
  const v = T.view(id, st, C); if (!v) continue;
  for (const c of v.controls) {
    const ids = c.kind === 'number' ? [c.id, c.off.id] : [c.id];
    for (const cid of ids) {
      const value = c.kind === 'number' ? String(Math.min(60, c.max)) : c.kind === 'range' ? '40' : c.kind === 'switch' ? true : '';
      const p = T.plan(id, cid, value, st, C);
      out.table.push({ id, cid, state: st.state, path: p && p.path, error: p && p.error });
    }
  }
}
process.stdout.write(JSON.stringify(out));
"""


def control(view, cid):
    return next(c for c in view["controls"] if c["id"] == cid)


@unittest.skipUnless(shutil.which("node"), "Node is optional for browser checks")
class TwinTouchCards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(["node", "-e", RUNNER,
                                 str(ROOT / "frontend/twin-touch.js")],
                                capture_output=True,
                                text=True,
                                timeout=60,
                                check=True)
        cls.out = json.loads(result.stdout)

    # ---- a head ----
    def test_a_head_shows_its_readings_and_where_it_is(self):
        v = self.out["headIdle"]
        self.assertEqual(v["title"], "T0")
        self.assertEqual(v["sub"], "On the carriage")
        self.assertEqual(v["swatch"], "#e03030")
        self.assertEqual(dict(map(tuple, v["facts"]))["Temperature"], "215°C → 220°C")
        self.assertEqual(dict(map(tuple, v["facts"]))["Filament"], "Red PLA")
        self.assertEqual(dict(map(tuple, v["facts"]))["Swaps"], "1,204 · 3 retried · 0 failed")
        self.assertEqual(self.out["headParkedIdle"]["sub"], "Parked in its dock")
        self.assertEqual(self.out["headFault"]["sub"], "Fault at its dock")

    def test_unload_runs_the_printers_own_unload_button_found_by_name(self):
        unload = next(c for c in self.out["unloadNamed"]["controls"] if c["id"] == "unload")
        self.assertEqual(unload["label"], "Unload filament")
        self.assertFalse(unload["disabled"])
        self.assertIn("UNLOAD_FILAMENT, the printer's own button", unload["ask"])
        self.assertEqual(self.out["unloadSent"]["path"], "/api/printer/control/macro")
        self.assertEqual(self.out["unloadSent"]["body"],
                         {"name": "UNLOAD_FILAMENT", "params": {"EXTRUDER": "1"}})
        self.assertEqual(self.out["unloadPlain"]["body"], {"name": "UNLOAD", "params": {}})
        self.assertNotIn("Unload:",
                         " ".join(link["label"] for link in self.out["unloadNamed"]["links"]))

    def test_unload_waits_for_a_print_and_for_filament_and_is_absent_when_the_printer_lists_none(
            self):
        printing = next(c for c in self.out["unloadPrinting"]["controls"] if c["id"] == "unload")
        self.assertTrue(printing["disabled"])
        empty = next(c for c in self.out["unloadEmpty"]["controls"] if c["id"] == "unload")
        self.assertTrue(empty["disabled"])
        self.assertIn("no filament loaded", empty["why"])
        self.assertEqual(self.out["unloadNone"], {"error": "This printer lists no unload button"})
        self.assertFalse(any(c["id"] == "unload" for c in self.out["unloadNoneView"]["controls"]))
        self.assertIn("Unload: the printer's own buttons",
                      [link["label"] for link in self.out["unloadNoneView"]["links"]])

    def test_an_unloaded_head_says_none_loaded(self):
        self.assertEqual(
            dict(map(tuple, self.out["headUnloaded"]["facts"]))["Filament"], "None loaded")

    def test_the_working_head_offers_the_part_fan_and_a_parked_head_offers_to_be_picked_up(self):
        ids = [c["id"] for c in self.out["headIdle"]["controls"]]
        self.assertEqual(ids, ["heat", "load", "extrude", "partfan"])
        ids = [c["id"] for c in self.out["headParkedIdle"]["controls"]]
        self.assertEqual(ids, ["heat", "load", "pickup"])

    def test_heating_is_allowed_during_a_print_but_loading_and_changing_heads_wait(self):
        v = self.out["headPrinting"]
        self.assertFalse(control(v, "heat")["disabled"])
        load, pick = control(v, "load"), control(v, "pickup")
        self.assertTrue(load["disabled"])
        self.assertEqual(load["why"], "Loading filament waits until the print ends")
        self.assertTrue(pick["disabled"])
        self.assertEqual(pick["why"], "Changing heads waits until the print ends")

    def test_loading_and_changing_ask_first_with_the_reason(self):
        v = self.out["headParkedIdle"]
        self.assertIn("pulls filament from its feeder", control(v, "load")["ask"])
        self.assertIn("parks the current head and picks up T1", control(v, "pickup")["ask"])

    def test_a_faulted_head_cannot_be_picked_up_and_the_card_says_why(self):
        pick = control(self.out["headFault"], "pickup")
        self.assertTrue(pick["disabled"])
        self.assertEqual(pick["why"], "T3 reports a fault")

    def test_nothing_can_be_sent_while_the_link_is_down_or_the_printer_is_in_error(self):
        for key, why in (("headLost", "The printer is not answering"),
                         ("headBroken",
                          "The printer reports an error: restart it before sending commands")):
            v = self.out[key]
            self.assertTrue(all(c["disabled"] for c in v["controls"]), key)
            self.assertTrue(all(c["why"] == why for c in v["controls"]), key)

    def test_the_temperature_is_shown_and_typed_in_the_persons_unit(self):
        v = self.out["headFahrenheit"]
        self.assertEqual(dict(map(tuple, v["facts"]))["Temperature"], "419°F → 428°F")
        heat = control(v, "heat")
        self.assertEqual((heat["value"], heat["min"], heat["max"], heat["unit"]),
                         (428, 32, 572, "°F"))
        self.assertEqual(self.out["heatF"]["body"], {"toolhead": "T0", "target": 200})
        self.assertIn("can be set from", self.out["heatFTooHot"]["error"])

    def test_what_this_print_needs_from_a_head_is_listed_only_during_a_print(self):
        self.assertEqual(dict(map(tuple, self.out["headJob"]["facts"]))["This print"], "Green PETG")
        self.assertEqual(
            dict(map(tuple, self.out["headNotInJob"]["facts"]))["This print"],
            "Not used by this print")
        self.assertNotIn("This print", dict(map(tuple, self.out["headIdle"]["facts"])))

    def test_a_head_the_printer_does_not_have_has_no_card(self):
        self.assertIsNone(self.out["headGone"])
        self.assertIsNone(self.out["spoolGone"])

    def test_the_head_on_the_carriage_pushes_and_pulls_back_filament_from_the_stage(self):
        self.assertEqual(self.out["push"]["path"], "/api/printer/control/extrude")
        self.assertEqual(self.out["push"]["body"], {"length": 25, "speed": 5})
        self.assertEqual(self.out["pull"]["body"], {"length": -7.5, "speed": 5})
        for bad in self.out["pushBad"]:
            self.assertIn("1 to 100 mm", bad["error"])
        ex = control(self.out["headIdle"], "extrude")
        self.assertFalse(ex["disabled"])
        self.assertEqual((ex["min"], ex["max"], ex["unit"], ex["off"]["label"]),
                         (1, 100, "mm", "Pull back"))

    def test_extruding_waits_for_heat_and_for_a_paused_print(self):
        cold = control(self.out["headCold"], "extrude")
        self.assertTrue(cold["disabled"] and cold["off"]["disabled"])
        self.assertIn("Heat T0 first", cold["why"])
        self.assertIn("Pause the print", control(self.out["headHotPrinting"], "extrude")["why"])
        # a paused print may extrude, as the server allows
        self.assertFalse(control(self.out["headPaused"], "extrude")["disabled"])
        # only the head on the carriage
        self.assertNotIn("extrude", [c["id"] for c in self.out["headParkedIdle"]["controls"]])

    def test_the_head_card_points_to_the_printers_own_buttons_to_unload(self):
        self.assertIn("Unload",
                      [l["label"] for l in self.out["headIdle"]["links"] if l["go"] == "macros"][0])

    def test_it_links_to_the_spool_and_the_temperatures_sheet(self):
        self.assertEqual([l["go"] for l in self.out["headIdle"]["links"]],
                         ["spool:T0", "temps", "macros"])
        self.assertEqual([l["go"] for l in self.out["spool"]["links"]], ["head:T0"])

    # ---- a spool ----
    def test_a_spool_shows_its_colour_material_and_what_its_sensor_says(self):
        facts = dict(map(tuple, self.out["spool"]["facts"]))
        self.assertEqual(facts["Colour"], "Red")
        self.assertEqual(facts["Material"], "PLA")
        self.assertEqual(facts["In the feeder"], "Yes")
        self.assertEqual(facts["Runout check"], "On")
        self.assertEqual(self.out["spool"]["sub"], "Spool 1 of 4")

    def test_a_spool_without_a_listed_sensor_says_not_reported_and_the_switch_is_off(self):
        sw = control(self.out["spoolNoSensor"], "runout")
        self.assertTrue(sw["disabled"])
        self.assertEqual(sw["why"], "This printer does not list a runout sensor for it")
        self.assertEqual(
            dict(map(tuple, self.out["spoolNoSensor"]["facts"]))["Runout check"], "not reported")

    def test_the_runout_switch_follows_the_sensors_enabled_flag(self):
        self.assertTrue(control(self.out["spool"], "runout")["on"])
        self.assertFalse(control(self.out["spoolPrinting"], "runout")["on"])

    def test_loading_from_a_spool_waits_for_the_print_to_end(self):
        self.assertTrue(control(self.out["spoolPrinting"], "load")["disabled"])

    # ---- the bed ----
    def test_the_bed_shows_its_temperature_and_the_chamber_beside_it(self):
        facts = dict(map(tuple, self.out["bed"]["facts"]))
        self.assertEqual(facts["Temperature"], "60°C → 65°C")
        self.assertEqual(facts["Chamber"], "31°C")
        self.assertEqual(facts["Below the nozzle"], "12.30 mm")

    def test_the_gap_under_the_nozzle_is_shown_only_once_z_is_homed(self):
        self.assertNotIn("Below the nozzle", dict(map(tuple, self.out["bedUnhomed"]["facts"])))

    def test_the_bed_can_be_heated_during_a_print(self):
        self.assertFalse(control(self.out["bedPrinting"], "bedheat")["disabled"])
        self.assertEqual(control(self.out["bed"], "bedheat")["max"], 120)

    def test_a_printer_with_no_bed_reading_has_no_bed_card(self):
        self.assertIsNone(self.out["bedNothing"])

    # ---- the chamber ----
    def test_the_chamber_card_holds_the_light_the_fan_and_the_part_fan(self):
        v = self.out["chamber"]
        self.assertEqual([c["id"] for c in v["controls"]], ["light", "chamberfan", "partfan"])
        self.assertTrue(control(v, "light")["on"])
        self.assertEqual(control(v, "chamberfan")["value"], 40)
        self.assertEqual(control(v, "partfan")["value"], 50)
        self.assertEqual(dict(map(tuple, v["facts"]))["Light"], "100%")

    def test_a_dark_chamber_light_reads_off(self):
        v = self.out["chamberLightOff"]
        self.assertFalse(control(v, "light")["on"])
        self.assertEqual(dict(map(tuple, v["facts"]))["Light"], "Off")

    def test_a_printer_that_reports_nothing_about_the_chamber_has_no_card(self):
        self.assertIsNone(self.out["chamberNothing"])

    # ---- an object ----
    def test_an_object_can_be_skipped_only_while_the_print_runs(self):
        live = control(self.out["objectPrinting"], "skip")
        self.assertFalse(live["disabled"])
        self.assertIn("The other objects carry on", live["ask"])
        idle = control(self.out["objectIdle"], "skip")
        self.assertTrue(idle["disabled"])
        self.assertEqual(idle["why"], "Skipping works while the print runs")

    def test_a_skipped_object_offers_nothing_and_says_it_was_skipped(self):
        self.assertEqual(self.out["objectSkipped"]["controls"], [])
        self.assertEqual(self.out["objectSkipped"]["sub"], "Skipped")
        self.assertEqual(self.out["objectPrinting"]["sub"], "Printing now")
        self.assertEqual(
            dict(map(tuple, self.out["objectPrinting"]["facts"]))["Footprint"], "20.0 × 30.0 mm")

    def test_object_names_are_written_the_way_a_person_would(self):
        self.assertEqual(self.out["names"],
                         ["Cube #1", "Cube #3", "Benchy", "Lid", "", "My box #1"])
        self.assertIsNone(self.out["objectGone"])

    def test_things_that_are_not_parts_have_no_card(self):
        self.assertEqual(self.out["unknownPart"], [None, None, None, None])

    # ---- what a control sends ----
    def test_heating_a_head_sends_its_name_and_target_and_checks_the_printers_answer(self):
        self.assertEqual(self.out["heat"]["path"], "/api/printer/control/temperature")
        self.assertEqual(self.out["heat"]["body"], {"toolhead": "T0", "target": 215})
        self.assertEqual(self.out["expect"]["head"], [True, False, False])
        self.assertEqual(self.out["heatOff"]["body"], {"toolhead": "T0", "target": 0})

    def test_heating_the_bed_sends_its_target_and_checks_the_printers_answer(self):
        self.assertEqual(self.out["bedHeat"]["path"], "/api/printer/control/bed-temperature")
        self.assertEqual(self.out["bedHeat"]["body"], {"target": 70})
        self.assertEqual(self.out["expect"]["bed"], [True, False, False])
        self.assertEqual(self.out["bedOff"]["body"], {"target": 0})

    def test_a_target_that_cannot_be_sent_is_explained_not_sent(self):
        self.assertIn("T0 can be set from 0°C to 300°C", self.out["heatTooHot"]["error"])
        self.assertIn("T0 can be set from 0°C to 300°C", self.out["heatNegative"]["error"])
        self.assertIn("Bed can be set from 0°C to 120°C", self.out["bedTooHot"]["error"])
        for key in ("heatBlank", "heatWords"):
            self.assertEqual(self.out[key]["error"], "Type a target temperature first")
            self.assertNotIn("path", self.out[key])

    def test_loading_and_changing_heads_send_the_head_and_changing_is_checked(self):
        self.assertEqual((self.out["load"]["path"], self.out["load"]["body"]),
                         ("/api/printer/control/feed", {"toolhead": "T1"}))
        self.assertEqual((self.out["pickup"]["path"], self.out["pickup"]["body"]),
                         ("/api/printer/control/tool", {"toolhead": "T1"}))
        self.assertEqual(self.out["pickupExpect"], [True, False])
        self.assertEqual(self.out["spoolLoad"]["body"], {"toolhead": "T2"})

    def test_the_runout_switch_sends_the_sensors_own_name(self):
        self.assertEqual(self.out["runoutOn"]["body"], {"name": "e1_filament", "enabled": True})
        self.assertEqual(self.out["runoutOff"]["body"], {"name": "e0_filament", "enabled": False})
        self.assertIsNone(self.out["runoutNoSensor"])

    def test_the_light_sets_every_channel_of_the_printers_own_light(self):
        self.assertEqual(self.out["lightOn"]["body"],
                         {"name": "cavity_led", "red": 1, "green": 1, "blue": 1, "white": 1})
        self.assertEqual(self.out["lightOff"]["body"],
                         {"name": "cavity_led", "red": 0, "green": 0, "blue": 0, "white": 0})

    def test_the_fans_send_a_whole_percent_from_0_to_100(self):
        self.assertEqual(self.out["chamberFan"]["body"], {"name": "cavity_fan", "percent": 60})
        self.assertEqual(self.out["chamberPartFan"]["body"], {"percent": 20})
        self.assertEqual(self.out["partFan"]["path"], "/api/printer/control/fan")
        self.assertEqual(self.out["partFanClamped"],
                         [{"percent": 100}, {"percent": 0}, {"percent": 0}])

    def test_skipping_sends_the_objects_own_name(self):
        self.assertEqual((self.out["skip"]["path"], self.out["skip"]["body"]),
                         ("/api/printer/control/exclude", {"name": "CUBE_ID_0_COPY_0"}))

    def test_a_control_a_card_does_not_have_sends_nothing(self):
        self.assertEqual(self.out["unknownControl"], [None, None, None])

    def test_every_control_on_every_card_goes_to_a_route_the_server_has(self):
        source = (ROOT / "backend/app_part1.py").read_text(encoding="utf-8")
        routes = set(re.findall(r'^    "(/api/printer/control/[a-z-]+)":', source, re.M))
        self.assertGreater(len(routes), 20)
        self.assertGreater(len(self.out["table"]), 25)
        for row in self.out["table"]:
            self.assertIsNone(row.get("error"), row)
            self.assertIn(row["path"], routes, row)

    # ---- the files that carry it ----
    def test_the_page_loads_the_card_and_its_styles_in_the_right_order(self):
        html = (ROOT / "frontend/index.html").read_text(encoding="utf-8")
        self.assertLess(html.index('src="twin3d.js"'), html.index('src="twin-touch.js"'))
        self.assertLess(html.index('src="twin-touch.js"'), html.index('src="workshop-part1.js"'))
        self.assertLess(html.index('href="cockpit.css"'), html.index('href="twin-touch.css"'))
        self.assertLess(html.index('href="twin-touch.css"'), html.index('href="glass.css"'))

    def test_the_twin_names_a_spool_and_the_chamber_light_when_they_are_pointed_at(self):
        src = read_frontend("twin3d.js")
        self.assertIn("`spool:${names[id - 20]}`", src)
        self.assertIn("if (id === 3) return 'chamber'", src)
        self.assertIn("anchorOf(id)", src)
        self.assertIn("pick: 'chamber'",
                      (ROOT / "frontend/twin3d-scene.js").read_text(encoding="utf-8"))

    def test_the_tags_on_the_printer_can_be_reached_and_pressed_with_the_keyboard(self):
        src = read_frontend("twin3d.js")
        # a tag wholly outside the picture (a part scrolled out of a sheet) is taken out of the Tab order and hidden from screen readers
        self.assertRegex(
            src,
            r'class="t3-tag[^`]*role="button" \$\{off\(l\) \? \'tabindex="-1" aria-hidden="true"\' : \'tabindex="0"\'\}'
        )
        self.assertIn("e.key !== 'Enter' && e.key !== ' '", src)
        # a focusable tag may not sit inside a part of the page that is hidden from screen readers
        self.assertNotIn('class="twin3d-tags" aria-hidden', src)

    def test_the_card_has_no_inline_handler_and_every_text_it_draws_is_escaped(self):
        src = (ROOT / "frontend/twin-touch.js").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\son[a-z]+\s*=\s*[\"'`]", src))
        for fragment in ("${esc2(k)}", "${esc2(val)}", "${esc2(c.label)}", "${esc2(l.label)}",
                         "${esc2(l.go)}"):
            self.assertIn(fragment, src)


if __name__ == "__main__":
    unittest.main()
