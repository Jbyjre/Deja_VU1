"""
Reading a print file of any size for the 3D twin (backend/preview_store.py, backend/preview_reader.py and the
streamed read in backend/print_preview.py): a file arrives in pieces, is never held whole, its answer is the
same as reading the whole text, and a big file is read by a background job that reports its progress.
"""

import contextlib
import os
import sys
import threading
import unittest
from unittest.mock import patch

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mock_moonraker       # noqa: E402
import moonraker_client as mc   # noqa: E402
import preview_reader       # noqa: E402
import preview_store        # noqa: E402
import print_preview        # noqa: E402
import sample_files         # noqa: E402
from test_print_preview import file_with, square   # noqa: E402
from test_real_printer import RealPrinterAPI, wait_for   # noqa: E402


def ring(cx, cy, r, z, kind, sides=120):
    """One round loop of one feature: `sides` straight pieces, fine enough that a looser tolerance drops points."""
    import math
    lines = [f";TYPE:{kind}", f"G1 Z{z:.2f} F600", f"G1 X{cx + r:.3f} Y{cy:.3f} F6000"]
    for k in range(1, sides + 1):
        a = 2 * math.pi * k / sides
        _E[0] += 0.3
        lines.append(
            f"G1 X{cx + r * math.cos(a):.3f} Y{cy + r * math.sin(a):.3f} E{_E[0]:.2f} F1800")
    return lines


_E = [0.0]


def two_colour_file(layers=30, with_colours=True, round_walls=False):
    """A small multi-colour print: two heads, outer walls, infill, top surfaces, supports and a prime tower on every layer."""
    head = ["; filament_colour = #FF0000;#00FF00"] if with_colours else []
    out = []
    for n in range(layers):
        z = 0.2 * (n + 1)
        wall = (ring(135, 135, 20, z, "Outer wall") if round_walls else square(
            100, 100, 20, z, "Outer wall"))
        out.append([f"T{n % 2}"] + wall + square(102, 102, 16, z, "Inner wall")
                   + square(104, 104, 12, z, "Sparse infill", loops=2)
                   + square(106, 106, 8, z, "Top surface") + square(60, 60, 10, z, "Support")
                   + square(180, 60, 12, z, "Prime tower"))
    return "\n".join(head) + "\n" + file_with(*out)


def pieces(data, size):
    return [data[i:i + size] for i in range(0, len(data), size)]


def as_bytes(text):
    return text.encode("utf-8", "surrogateescape")


class TestKept(unittest.TestCase):
    def test_only_every_step_th_layer_is_kept_and_later_paths_follow_the_same_rule(self):
        kept = preview_store.Kept()
        for layer in range(8):
            kept.add(0, layer, -1, [(0.0, 0.0, 0.0), (1.0, 0.0, 1.0)])
        self.assertEqual(kept.points, 16)
        kept.thin_layers(4)
        self.assertEqual([p[1] for p in kept.paths()], [0, 4])
        self.assertEqual(kept.points, 4)
        kept.add(0, 8, -1, [(0.0, 0.0, 0.0), (2.0, 0.0, 1.0)])
        kept.add(0, 9, -1, [(0.0, 0.0, 0.0), (2.0, 0.0, 1.0)])
        self.assertEqual([p[1] for p in kept.paths()], [0, 4, 8])
        self.assertEqual(kept.points, 6)
        self.assertEqual(list(kept.paths())[2][3], [(0.0, 0.0, 0.0), (2.0, 0.0, 1.0)])
        kept.thin_layers(8)
        self.assertEqual([p[1] for p in kept.paths()], [0, 8])
        self.assertEqual(kept.points, 4)

    def test_paths_come_back_as_they_were_kept(self):
        kept = preview_store.Kept()
        a = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.5), (2.0, 0.0, 1.0)]
        b = [(5.0, 5.0, 2.0), (5.0, 6.0, 2.5)]
        kept.add(0, 3, -1, a)
        kept.add(2, 4, 7, b)
        self.assertEqual(list(kept.paths()), [(0, 3, -1, a), (2, 4, 7, b)])
        self.assertEqual(kept.points, 5)

    def test_a_thinning_store_drops_points_on_a_line_and_paths_that_shrink_to_one(self):
        kept = preview_store.Kept(0.04)
        kept.add(0, 0, -1, [(0.0, 0.0, 0.0), (1.0, 0.0, 1.0), (2.0, 0.0, 2.0), (3.0, 1.0, 3.0)])
        self.assertEqual(
            [p[:2] for p in next(kept.paths())[3]], [(0.0, 0.0), (2.0, 0.0), (3.0, 1.0)]
        )
        kept.add(0, 0, -1, [(7.0, 7.0, 0.0)])            # a single point can draw nothing
        self.assertEqual(len(list(kept.paths())), 1)

    def test_rethinning_keeps_both_ends_and_the_order(self):
        kept = preview_store.Kept(0.01)
        wavy = [(float(i), 0.05 * (i % 2), float(i)) for i in range(40)]
        kept.add(1, 2, 3, wavy)
        kept.add(0, 5, 4, [(0.0, 0.0, 0.0), (9.0, 9.0, 1.0)])
        before = kept.points
        kept.rethin(0.2)
        first, second = list(kept.paths())
        self.assertLess(kept.points, before)
        self.assertEqual((first[0], first[1], first[2]), (1, 2, 3))
        self.assertEqual((first[3][0], first[3][-1]), (wavy[0], wavy[-1]))
        self.assertEqual((second[0], second[1], second[2]), (0, 5, 4))
        self.assertEqual(kept.tol, 0.2)


class TestPieces(unittest.TestCase):
    TEXT = "G90\r\nM82 ; café — comment\nG1 X1 Y1 E1\n;TYPE:Outer wall\n\nG1 X2 Y2 E2 F900\n"

    def test_the_lines_are_the_same_wherever_the_file_is_cut(self):
        for text in (self.TEXT, self.TEXT.rstrip("\n"), "", "\n", "no newline at all"):
            data = as_bytes(text)
            want = list(print_preview._iter_lines(text))
            for size in (1, 2, 3, 5, 64, 4096):
                with self.subTest(text=text[:12], size=size):
                    self.assertEqual(list(print_preview._lines_from_chunks(pieces(data, size))),
                                     want)

    def test_bytes_that_are_not_utf8_keep_their_place(self):
        data = b"G90\nM82 ; \xff\xfe odd\nG1 X1 Y1 E1\nG1 X5 Y1 E2\n"
        whole = print_preview.build_lines(print_preview._lines_from_chunks([data]))
        cut = print_preview.build_lines(print_preview._lines_from_chunks(pieces(data, 3)))
        self.assertEqual(whole, cut)
        self.assertEqual(whole["timeline"]["bytes"], len(data))

    def test_a_line_that_never_ends_is_refused_instead_of_growing(self):
        with patch.object(print_preview, "MAX_LINE_BYTES", 100):
            with self.assertRaises(ValueError):
                list(print_preview._lines_from_chunks(pieces(b"; " + b"x" * 1000, 30)))


class TestStreamedEqualsWhole(unittest.TestCase):
    def setUp(self):
        print_preview._cache.clear()
        print_preview._cache_order.clear()
        self.addCleanup(print_preview._cache.clear)

    def same(self, text, size, version):
        whole = print_preview.for_file("whole.gcode", text, "test", version)
        data = as_bytes(text)
        streamed = print_preview.for_stream("streamed.gcode", iter(pieces(data, size)), "test",
                                            version)
        for got in (whole, streamed):
            got.pop("file"), got.pop("source")
        self.assertEqual(streamed, whole)
        return streamed

    def test_a_two_colour_print_reads_the_same_in_pieces(self):
        text = two_colour_file()
        for size in (65536, 5003, 211):
            got = self.same(text, size, ("v", size))
            self.assertEqual(sorted(got["tools"]), ["T0", "T1"])
            self.assertEqual(got["file_colours"], ["#FF0000", "#00FF00"])
            self.assertEqual(set(got["kinds"]), {"wall", "fill", "support", "tower"})

    def test_every_sample_file_reads_the_same_in_pieces(self):
        for name in ("3dbenchy_pla.gcode", "two_benchies_two_colours.gcode",
                     "hex_coaster_three_colour.gcode"):
            with self.subTest(name):
                self.same(sample_files.build(name).decode("utf-8"), 65536, (name, 1))

    def test_a_file_whose_version_is_unknown_is_never_remembered(self):
        first = print_preview.for_stream("a.gcode", iter(pieces(as_bytes(two_colour_file(3)), 999)),
                                         "test", (None, None))
        again = print_preview.for_stream("a.gcode", iter(pieces(as_bytes(two_colour_file(6)), 999)),
                                         "test", (None, None))
        self.assertEqual((len(first["layers"]), len(again["layers"])), (3, 6))
        self.assertIsNone(print_preview.cached("test", "a.gcode", (None, None)))


class TestBoundedRead(unittest.TestCase):
    def test_a_long_print_is_thinned_while_it_is_read_and_says_so(self):
        text = two_colour_file(60, round_walls=True)
        whole = print_preview.build(text)
        self.assertGreater(whole["kinds"]["wall"], 3000)
        peak = [0]
        real_add = preview_store.Kept.add

        def spy(kept, *args):
            real_add(kept, *args)
            # the walls' store: the other kinds start at twice that
            if kept.tol == print_preview.WALL_TOLERANCE_MM:
                peak[0] = max(peak[0], kept.points)

        with patch.object(print_preview, "MAX_WALL_POINTS", 3000), patch.object(
            print_preview, "WORK_FACTOR", 1
        ), patch.object(preview_store.Kept, "add", spy):
            got = print_preview.build_lines(print_preview._lines_from_chunks(
                pieces(as_bytes(text), 777)),
                                            bounded=True)
        self.assertTrue(got["simplified"])
        self.assertLessEqual(got["kinds"]["wall"], 3000)
        self.assertGreater(got["kinds"]["wall"], 500,
                           "the walls were thinned away instead of simplified")
        self.assertLessEqual(peak[0], 3000 + 130, "the walls were held far past their working room")
        self.assertEqual(len(got["layers"]), len(whole["layers"]))
        self.assertEqual(got["timeline"]["bytes"], whole["timeline"]["bytes"])
        self.assertEqual(got["timeline"]["seconds"], whole["timeline"]["seconds"])
        self.assertEqual(sorted(got["tools"]), sorted(whole["tools"]))

    def walls_by_layer(self, got):
        layers = set()
        for entry in got["tools"].values():
            layers.update(path[0] for path in entry["walls"])
        return sorted(layers)

    def test_walls_that_cannot_be_thinned_enough_keep_every_second_or_fourth_layer(self):
        # Square walls have corners that no tolerance can drop, so only fewer layers can bring them under the budget.
        text = two_colour_file(64)
        whole = print_preview.build(text)
        every = self.walls_by_layer(whole)
        self.assertEqual(len(every), 64)
        peak = [0]
        real_add = preview_store.Kept.add

        def spy(kept, *args):
            real_add(kept, *args)
            # the walls' store: the other kinds start at twice that
            if kept.tol == print_preview.WALL_TOLERANCE_MM:
                peak[0] = max(peak[0], kept.points)

        with patch.object(print_preview, "MAX_WALL_POINTS", 100), patch.object(
            print_preview, "WORK_FACTOR", 1
        ), patch.object(preview_store.Kept, "add", spy):
            got = print_preview.build_lines(print_preview._lines_from_chunks(
                pieces(as_bytes(text), 999)),
                                            bounded=True)
        kept = self.walls_by_layer(got)
        self.assertTrue(got["simplified"])
        self.assertIn("wall", got["kinds"],
                      "the walls were dropped instead of drawn every few layers")
        self.assertLessEqual(got["kinds"]["wall"], 100)
        self.assertGreater(len(kept), 3)
        self.assertLess(len(kept), 64)
        self.assertEqual(len({b - a for a, b in zip(kept, kept[1:])}), 1,
                         "the layers kept are not evenly spaced")
        self.assertLessEqual(peak[0], 100 + 10)
        self.assertEqual(len(got["layers"]), 64, "every layer's height is still known")

    def test_a_kind_that_cannot_fit_even_every_64th_layer_is_left_out_whole(self):
        text = two_colour_file(64)
        with patch.object(print_preview, "MAX_WALL_POINTS",
                          1), patch.object(print_preview, "MAX_LAYER_STEP", 4):
            got = print_preview.build_lines(print_preview._lines_from_chunks(
                pieces(as_bytes(text), 999)),
                                            bounded=True)
        self.assertNotIn("wall", got["kinds"])
        self.assertTrue(got["simplified"])
        self.assertIn("fill", got["kinds"])

    def test_a_print_inside_its_working_room_is_not_called_simplified(self):
        got = print_preview.build_lines(print_preview._lines_from_chunks(
            pieces(as_bytes(two_colour_file(20)), 1000)),
                                        bounded=True)
        self.assertFalse(got["simplified"])
        self.assertEqual(got["kinds"].keys(),
                         print_preview.build(two_colour_file(20))["kinds"].keys())

    def test_the_extrusion_stretches_are_merged_as_they_pile_up_with_the_same_result(self):
        lines = ["G90", "M82", "G92 E0", "G1 Z0.2 F600", ";TYPE:Outer wall"]
        e = 0.0
        for i in range(900):
            e += 0.2
            lines += [
                f"G1 X{10 + i % 50} Y{10 + (i // 50)} E{e:.2f} F1800",
                f"G1 X{10 + i % 50} Y{80 + (i // 50)} F600"
            ]
        text = "\n".join(lines) + "\n"
        with patch.object(print_preview, "MAX_EXTRUSION_RUNS",
                          40), patch.object(print_preview, "RUN_MERGE_FACTOR", 2):
            whole = print_preview.build(text)["timeline"]["extrusion"]
            bounded = print_preview.build_lines(print_preview._lines_from_chunks(
                pieces(as_bytes(text), 500)),
                                                bounded=True)["timeline"]["extrusion"]
        self.assertLessEqual(len(whole) // 2, 40)
        self.assertEqual(bounded, whole)


@contextlib.contextmanager
def _paced(real, gate, slice_size=4096, only=None):
    """Wraps mock_moonraker.stream_gcode: pieces of `slice_size` bytes, each waiting for `gate` (a Semaphore) when the name matches."""
    def make(name):
        @contextlib.contextmanager
        def one():
            with real(name) as (status, headers, chunks):
                def paced():
                    for chunk in chunks:
                        for at in range(0, len(chunk), slice_size):
                            if only is None or name == only:
                                gate.acquire(timeout=10)
                            yield chunk[at:at + slice_size]
                yield status, headers, paced()
        return one()
    with patch.object(mock_moonraker, "stream_gcode", make):
        yield


class TestBigFileJob(RealPrinterAPI):
    """A real printer's file bigger than INLINE_FILE_BYTES is read in the background and the route reports how far it is."""

    def setUp(self):
        super().setUp()
        print_preview._cache.clear()
        print_preview._cache_order.clear()
        preview_reader.reset()
        self.addCleanup(preview_reader.reset)
        self.addCleanup(print_preview._cache.clear)

    def put(self, name, text, meta=True):
        data = as_bytes(text)
        self.fake.files[name] = data
        if meta:
            self.fake.metadata[name] = {"size": len(data), "modified": 1_700_000_000.0}
        return data

    def start_print(self, name):
        self.fake.begin_print(name)
        self.assertTrue(
            wait_for(
                lambda: mock_moonraker.real_printer(self.pid).snapshot()["state"] == "printing"))

    def preview(self):
        status, body = self.request(f"/api/print/preview?printer={self.pid}")
        self.assertEqual(status, 200, body)
        return body

    def ask(self, name, total, wait=0):
        return preview_reader.answer(self.pid, name, (total, 1_700_000_000.0), total, wait=wait)

    def test_a_file_over_the_size_is_read_by_a_job_and_the_route_gets_the_layers(self):
        data = self.put("long.gcode", two_colour_file(40))
        self.start_print("long.gcode")
        with patch.object(print_preview, "INLINE_FILE_BYTES", 1000):
            body = self.preview()
        self.assertEqual(body["file"], "long.gcode")
        self.assertEqual(len(body["layers"]), 40)
        self.assertEqual(body["file_colours"], ["#FF0000", "#00FF00"])
        self.assertEqual(body["timeline"]["bytes"], len(data))
        self.assertEqual(body["source"], f"printer:{self.pid}")

    def test_a_file_up_to_the_size_is_still_read_in_one_request_with_no_job(self):
        self.put("short.gcode", two_colour_file(4))
        self.start_print("short.gcode")
        body = self.preview()
        self.assertEqual(len(body["layers"]), 4)
        self.assertEqual(preview_reader._jobs, {})

    def test_a_second_ask_for_a_finished_file_is_answered_from_memory(self):
        self.put("long.gcode", two_colour_file(10))
        self.start_print("long.gcode")
        with patch.object(print_preview, "INLINE_FILE_BYTES", 1000):
            first = self.preview()
            with patch.object(mock_moonraker,
                              "stream_gcode",
                              side_effect=AssertionError("read again")):
                second = self.preview()
        self.assertEqual(first["layers"], second["layers"])

    def test_the_progress_is_told_in_words_until_the_layers_are_ready(self):
        text = two_colour_file(160)
        data = self.put("long.gcode", text)
        gate = threading.Semaphore(5)                  # five pieces of 4 KB may pass, the rest wait
        real = mock_moonraker.stream_gcode
        with _paced(real, gate):
            first = self.ask("long.gcode", len(data))
            self.assertIn("reading", first)
            self.assertTrue(
                wait_for(lambda: self.ask("long.gcode", len(data))["reading"]["bytes"] >= 5 * 4096))
            mid = self.ask("long.gcode", len(data))
            self.assertNotIn("layers", mid)
            self.assertEqual(mid["retry_s"], print_preview.RETRY_SECONDS)
            self.assertEqual(mid["reading"]["total"], len(data))
            self.assertGreaterEqual(mid["reading"]["percent"], 1)
            self.assertLess(mid["reading"]["percent"], 100)
            self.assertIn(f"{mid['reading']['percent']} %", mid["reason"])
            self.assertIn("still being read", mid["reason"])
            for _ in range(len(data) // 4096 + 5):
                gate.release()
            self.assertTrue(wait_for(lambda: "layers" in self.ask("long.gcode", len(data))))
        done = self.ask("long.gcode", len(data))
        self.assertEqual(len(done["layers"]), 160)
        self.assertEqual(done["timeline"]["bytes"], len(data))

    def test_a_newer_file_on_the_same_printer_stops_the_old_read(self):
        old = self.put("old.gcode", two_colour_file(40))
        new = self.put("new.gcode", two_colour_file(3))
        gate = threading.Semaphore(2)
        with _paced(mock_moonraker.stream_gcode, gate, only="old.gcode"):
            self.ask("old.gcode", len(old))
            self.assertTrue(
                wait_for(lambda: list(preview_reader._jobs.values())[0].received >= 2 * 4096))
            got = self.ask("new.gcode", len(new), wait=5)
            self.assertEqual(len(got["layers"]), 3)
            first = preview_reader._jobs[
                (f"printer:{self.pid}", "old.gcode", (len(old), 1_700_000_000.0))
            ]
            self.assertTrue(first.stop)
            for _ in range(len(old) // 4096 + 5):
                gate.release()
            self.assertTrue(first.finished.wait(10))
        self.assertEqual(first.state, "failed")

    def test_a_failed_read_says_why_and_is_not_started_again_at_once(self):
        calls = []

        def broken(name):
            calls.append(name)
            raise mc.PrinterUnreachable("The printer did not answer")

        with patch.object(mock_moonraker, "stream_gcode", broken):
            got = self.ask("long.gcode", 5000, wait=5)
            self.assertIn("could not be read: The printer did not answer", got["reason"])
            self.assertEqual(got["retry_s"], print_preview.RETRY_SECONDS)
            self.ask("long.gcode", 5000, wait=5)
            self.assertEqual(len(calls), 1,
                             "a failed read must not be started again inside the wait")
            with patch.object(preview_reader, "FAILURE_RETRY_SECONDS", 0):
                self.ask("long.gcode", 5000, wait=5)
            self.assertEqual(len(calls), 2)

    def test_a_connection_that_stops_part_way_is_a_failure_not_a_short_print(self):
        data = as_bytes(two_colour_file(10))

        @contextlib.contextmanager
        def cut_short(name):
            yield 200, {"content-length": str(len(data) + 50000)}, iter(pieces(data, 4096))

        with patch.object(mock_moonraker, "stream_gcode", cut_short):
            got = self.ask("cut.gcode", len(data) + 50000, wait=5)
        self.assertIn("stopped sending the file part-way", got["reason"])
        self.assertNotIn("layers", got)

    def test_a_file_past_the_ceiling_is_not_started(self):
        with patch.object(print_preview, "MAX_STREAM_BYTES", 10 * 1024 ** 2):
            got = preview_reader.answer(
                self.pid, "huge.gcode", (11 * 1024**2, 1.0), 11 * 1024**2, wait=0
            )
        self.assertIn("more than the", got["reason"])
        self.assertNotIn("retry_s", got)
        self.assertEqual(preview_reader._jobs, {})

    def test_a_file_that_runs_past_the_ceiling_while_it_streams_stops(self):
        data = self.put("grows.gcode", two_colour_file(40))
        with patch.object(print_preview, "MAX_STREAM_BYTES", 20000):
            # the printer said 100 bytes and sent far more
            got = self.ask("grows.gcode", 100, wait=5)
        self.assertIn("could not be read: That file is larger than", got["reason"])
        self.assertGreater(len(data), 20000)

    def test_progress_without_a_size_counts_bytes(self):
        data = self.put("nosize.gcode", two_colour_file(30), meta=False)
        gate = threading.Semaphore(3)
        with _paced(mock_moonraker.stream_gcode, gate):
            self.assertTrue(
                wait_for(lambda: "reading" in preview_reader.answer(
                    self.pid, "nosize.gcode", (None, None), None, wait=0) and preview_reader.
                         answer(self.pid, "nosize.gcode",
                                (None, None), None, wait=0)["reading"]["bytes"] >= 3 * 4096))
            got = preview_reader.answer(self.pid, "nosize.gcode", (None, None), None, wait=0)
            self.assertNotIn("percent", got["reading"])
            self.assertIn("so far", got["reason"])
            for _ in range(len(data) // 4096 + 5):
                gate.release()
            self.assertTrue(
                wait_for(lambda: "layers" in preview_reader.answer(
                    self.pid, "nosize.gcode", (None, None), None, wait=0)))


class TestThePageKeepsAsking(unittest.TestCase):
    def test_a_file_being_read_is_asked_about_at_a_steady_pace_not_a_growing_back_off(self):
        from frontend_parts import read_frontend
        src = read_frontend("workshop.js")
        self.assertRegex(src, r"if \(data\.reading\) twin\.printTries = 0;")
        self.assertRegex(src, r"data\.retry_s\) \{\s*if \(data\.reading\)")


if __name__ == "__main__":
    unittest.main()
