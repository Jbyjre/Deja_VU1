import math
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
import storage  # noqa: F401  (sets the temporary data folder first)
import mesh_history

AREA = {'mesh_min': [3, 3], 'mesh_max': [267, 267]}


def build(fn, rows=7, cols=7, **extra):
    """A mesh from a function of u and v, each -1 at the first point and +1 at the last."""
    grid = [[fn(2.0 * c / (cols - 1) - 1, 2.0 * r / (rows - 1) - 1)
             for c in range(cols)]
            for r in range(rows)]
    return dict(probed=grid, **AREA, **extra)


class Shapes(unittest.TestCase):
    def test_a_tilt_is_read_back_with_its_size_and_direction(self):
        a = mesh_history.analyse(build(lambda u, v: 0.05 * v - 0.02 * u))
        self.assertEqual(a['main'], 'tilt')
        self.assertAlmostEqual(a['shares']['tilt'], 1.0, places=3)
        # back higher than the front
        self.assertAlmostEqual(a['shape']['tilt']['y_rise'], 0.1, places=4)
        # right lower than the left
        self.assertAlmostEqual(a['shape']['tilt']['x_rise'], -0.04, places=4)
        text = ' '.join(a['words'])
        self.assertIn('the back is 0.100 mm higher than the front', text)
        self.assertIn('the right is 0.040 mm lower than the left', text)

    def test_a_bowl_a_dome_and_a_saddle_are_told_apart(self):
        bowl = mesh_history.analyse(build(lambda u, v: 0.03 * (u * u + v * v)))
        dome = mesh_history.analyse(build(lambda u, v: -0.03 * (u * u + v * v)))
        saddle = mesh_history.analyse(build(lambda u, v: 0.03 * (u * u - v * v)))
        self.assertEqual((bowl['main'], bowl['shape']['curve']['kind']), ('curve', 'bowl'))
        self.assertEqual(dome['shape']['curve']['kind'], 'dome')
        self.assertEqual(saddle['shape']['curve']['kind'], 'saddle')
        self.assertAlmostEqual(bowl['shape']['curve']['x_edges'], 0.03, places=4)
        self.assertAlmostEqual(saddle['shape']['curve']['y_edges'], -0.03, places=4)
        self.assertIn('Bowl: the left and right edges sit 0.030 mm above the middle',
                      ' '.join(bowl['words']))

    def test_a_twist_names_the_two_high_corners(self):
        a = mesh_history.analyse(build(lambda u, v: 0.02 * u * v))
        self.assertEqual(a['main'], 'twist')
        self.assertAlmostEqual(a['shape']['twist']['corners'], 0.04, places=4)
        self.assertIn('front left and back right corners sit 0.040 mm higher', ' '.join(a['words']))
        flipped = mesh_history.analyse(build(lambda u, v: -0.02 * u * v))
        self.assertIn('front right and back left corners', ' '.join(flipped['words']))

    def test_the_parts_add_up_to_the_whole(self):
        a = mesh_history.analyse(
            build(
                lambda u, v: (
                    0.04 * v + 0.02 * u * u + 0.01 * u * v + 0.012 * math.sin(7 * u + 3 * v)
                )
            )
        )
        self.assertAlmostEqual(sum(a['shares'].values()), 1.0, places=3)
        self.assertTrue(all(0 <= s <= 1 for s in a['shares'].values()))

    def test_a_single_bump_is_found_where_it_is(self):
        def bump(u, v):                   # centred on a grid point: column 5 and row 1 of 7
            return 0.08 * math.exp(-(((u - 2 / 3) ** 2) + ((v + 2 / 3) ** 2)) / 0.02)
        a = mesh_history.analyse(build(bump))
        spot = a['shape']['rest']['biggest']
        self.assertEqual((a['high_at']['row'], a['high_at']['col']), (1, 5))
        self.assertEqual(a['high_at']['where'], 'at the front right')
        # 3 + 264 * 5/6 and 3 + 264 * 1/6
        self.assertEqual((a['high_at']['x'], a['high_at']['y']), (223.0, 47.0))
        self.assertEqual((spot['row'], spot['col']), (1, 5))
        self.assertGreater(a['shares']['rest'], 0.3)
        self.assertIn('the biggest is at the front right, 0.073 mm above the smooth shape.',
                      ' '.join(a['words']))
        self.assertIn('That point is at X 223, Y 47 mm.', a['words'])

    def test_a_flat_bed_says_so_and_does_not_divide_by_zero(self):
        a = mesh_history.analyse(build(lambda u, v: 0.0))
        self.assertEqual(a['main'], 'flat')
        self.assertEqual(a['range'], 0)
        self.assertEqual(a['words'], ['Every point measured the same height.'])

    def test_figures_match_klippers_list(self):
        a = mesh_history.analyse({'probed': [[0.0, 0.1], [0.2, 0.3]]})
        self.assertEqual((a['lowest'], a['highest'], a['range'], a['mean']), (0.0, 0.3, 0.3, 0.15))
        self.assertAlmostEqual(a['std'], math.sqrt(0.0125), places=4)
        self.assertEqual(a['points'], 4)

    def test_a_small_or_thin_mesh_is_still_read(self):
        one_row = mesh_history.analyse({'probed': [[0.0, 0.02, 0.05, 0.1]]})
        self.assertEqual(one_row['rows'], 1)
        self.assertNotIn('y_rise', ' '.join(one_row['words']))
        self.assertIn('right is', ' '.join(one_row['words']))
        one_point = mesh_history.analyse({'probed': [[0.04]]})
        self.assertEqual(one_point['main'], 'flat')
        two_by_two = mesh_history.analyse({'probed': [[0, 0.1], [0, 0.1]]})
        self.assertEqual(two_by_two['main'], 'tilt')

    def test_places_are_given_in_words_and_bed_millimetres(self):
        a = mesh_history.analyse(build(lambda u, v: v))
        # the first of equally low points
        self.assertEqual(a['low_at']['where'], 'at the front left')
        self.assertEqual((a['low_at']['x'], a['low_at']['y']), (3.0, 3.0))
        self.assertEqual(mesh_history.where(3, 3, 7, 7), 'in the middle')
        self.assertEqual(mesh_history.where(6, 3, 7, 7), 'at the back')
        self.assertEqual(mesh_history.where(3, 0, 7, 7), 'on the left')
        no_area = mesh_history.analyse({'probed': [[0, 1], [2, 3]]})
        self.assertNotIn('x', no_area['high_at'])

    def test_bad_input_gives_none_not_an_error(self):
        for bad in (None, {}, {'probed': None}, {'probed': []}, {'probed': [[]]},
                    {'probed': [[1, 2], [3]]}, {'probed': [['a', 1]]},
                    {'probed': [[float('nan'), 1]]}, {'probed': [[0.0] * 41] * 2}):
            self.assertIsNone(mesh_history.analyse(bad), bad)
            self.assertIsNone(mesh_history.compare(bad, bad))


class Comparing(unittest.TestCase):
    def test_the_same_mesh_is_the_same(self):
        m = build(lambda u, v: 0.03 * v)
        c = mesh_history.compare(m, m)
        self.assertTrue(c['comparable'])
        self.assertEqual(c['abs_max'], 0)
        self.assertIn('same', c['words'][0])

    def test_a_whole_mesh_that_moved_up_is_a_shift_not_a_new_shape(self):
        older = build(lambda u, v: 0.03 * v)
        newer = build(lambda u, v: 0.03 * v + 0.05)
        c = mesh_history.compare(older, newer)
        self.assertAlmostEqual(c['mean'], 0.05, places=4)
        self.assertAlmostEqual(c['std'], 0.0, places=4)
        self.assertEqual(c['shift_share'], 1.0)
        self.assertIn('whole mesh sitting higher', ' '.join(c['words']))

    def test_the_biggest_change_is_located_with_its_sign(self):
        older = build(lambda u, v: 0.0)
        newer = build(lambda u, v: 0.0)
        newer['probed'][6][6] = -0.07
        c = mesh_history.compare(older, newer)
        self.assertEqual((c['smallest'], c['largest'], c['abs_max']), (-0.07, 0.0, 0.07))
        self.assertEqual(c['biggest']['where'], 'at the back right')
        self.assertIn(
            'The biggest change is 0.070 mm at the back right, where the bed now reads lower.',
            c['words'])
        self.assertIn('That point is at X 267, Y 267 mm.', c['words'])

    def test_meshes_of_a_different_size_or_area_are_not_compared_point_by_point(self):
        small = build(lambda u, v: 0.01 * v, rows=5, cols=5)
        big = build(lambda u, v: 0.02 * v)
        c = mesh_history.compare(small, big)
        self.assertFalse(c['comparable'])
        self.assertIn("can't be compared point by point", c['words'][0])
        moved = dict(small, mesh_max=[200, 200])
        self.assertFalse(mesh_history.compare(small, moved)['comparable'])


class Advice(unittest.TestCase):
    def test_no_mesh_means_measure_once(self):
        self.assertEqual(mesh_history.advice(None)['kind'], 'measure')

    def test_a_spread_inside_one_layer_is_fine_and_cites_klipper(self):
        a = mesh_history.analyse(build(lambda u, v: 0.05 * v))
        out = mesh_history.advice(a, None, 0.2)
        self.assertEqual(out['kind'], 'fine')
        self.assertIn('Klipper', out['why'])
        self.assertEqual(out['source']['url'], mesh_history.KLIPPER_GUIDE)

    def test_a_tilt_over_one_layer_points_at_snapmakers_page_after_a_second_measure(self):
        a = mesh_history.analyse(build(lambda u, v: 0.25 * v))
        out = mesh_history.advice(a, None, 0.2)
        self.assertEqual(out['kind'], 'tilt')
        self.assertEqual(out['source']['url'], mesh_history.TILT_GUIDE)
        self.assertIn('Measure once more', out['do'])

    def test_a_bowl_over_one_layer_does_not_blame_a_tilt(self):
        a = mesh_history.analyse(build(lambda u, v: 0.2 * (u * u + v * v)))
        out = mesh_history.advice(a, None, 0.2)
        self.assertEqual(out['kind'], 'again')
        self.assertNotIn('guide blocks', out['why'])

    def test_a_big_move_since_the_last_mesh_asks_for_another_measure(self):
        older = build(lambda u, v: 0.0)
        newer = build(lambda u, v: 0.0)
        newer['probed'][0][0] = 0.3
        out = mesh_history.advice(mesh_history.analyse(newer), mesh_history.compare(older, newer),
                                  0.2)
        self.assertEqual(out['kind'], 'again')
        self.assertIn('0.300 mm', out['why'])

    def test_the_layer_height_is_kept_inside_sane_limits(self):
        self.assertEqual(mesh_history.layer_value('0.16'), 0.16)
        for bad in ('x', None, 0, -1, 5, float('nan')):
            self.assertEqual(mesh_history.layer_value(bad), mesh_history.DEFAULT_LAYER)


class Keeping(unittest.TestCase):
    def setUp(self):
        mesh_history.reset()

    def tearDown(self):
        mesh_history.reset()

    def test_a_mesh_is_kept_with_its_date_and_listed_newest_first(self):
        first = build(lambda u, v: 0.02 * v, profile='default')
        second = build(lambda u, v: 0.04 * v, profile='default')
        a = mesh_history.keep(
            'u1-studio', first, 'measured', demo=True, bed_c=60, settle_min=5, now=1000
        )
        b = mesh_history.keep('u1-studio', second, 'seen', demo=True, now=2000)
        self.assertTrue(a['new'] and b['new'])
        out = mesh_history.listing('u1-studio', demo=True)
        self.assertEqual([e['at'] for e in out['entries']], [2000, 1000])
        self.assertEqual(out['entries'][1]['bed_c'], 60.0)
        self.assertEqual(out['entries'][1]['source_words'], 'Measured with Deja Vu1')
        self.assertIsNone(out['entries'][1]['change'])
        # the newer one carries its change from the older
        self.assertTrue(out['entries'][0]['change']['comparable'])
        self.assertIsNotNone(out['entries'][0]['analysis'])

    def test_the_same_heights_are_not_kept_twice(self):
        m = build(lambda u, v: 0.02 * v)
        mesh_history.keep('u1-studio', m, 'kept', demo=True, now=1000)
        again = mesh_history.keep('u1-studio', m, 'seen', demo=True, now=5000)
        self.assertFalse(again['new'])
        out = mesh_history.listing('u1-studio', demo=True)
        self.assertEqual(len(out['entries']), 1)
        self.assertEqual((out['entries'][0]['at'], out['entries'][0]['seen_at']), (1000, 5000))
        # the first account of it stays
        self.assertEqual(out['entries'][0]['source'], 'kept')

    def test_demo_and_real_meshes_never_mix(self):
        m = build(lambda u, v: 0.02 * v)
        mesh_history.keep('u1-studio', m, 'kept', demo=True)
        self.assertEqual(mesh_history.listing('u1-studio', demo=False)['entries'], [])
        mesh_history.keep('u1-studio', m, 'kept', demo=False)
        self.assertEqual(len(mesh_history.listing('u1-studio', demo=False)['entries']), 1)
        self.assertEqual(len(mesh_history.listing('u1-studio', demo=True)['entries']), 1)

    def test_printers_keep_their_own(self):
        m = build(lambda u, v: 0.02 * v)
        mesh_history.keep('u1-studio', m, 'kept', demo=True)
        self.assertEqual(mesh_history.listing('u1-garage', demo=True)['entries'], [])

    def test_the_oldest_go_past_the_limit_and_the_other_kind_is_left_alone(self):
        mesh_history.keep('u1-studio', build(lambda u, v: 0.5), 'kept', demo=False, now=1)
        for i in range(mesh_history.MAX_KEPT + 5):
            mesh_history.keep(
                'u1-studio', build(lambda u, v, i=i: 0.001 * i * v), 'kept', demo=True, now=100 + i
            )
        out = mesh_history.listing('u1-studio', demo=True)
        self.assertEqual(out['kept'], mesh_history.MAX_KEPT)
        self.assertEqual(min(e['at'] for e in out['entries']), 105)
        self.assertEqual(len(mesh_history.listing('u1-studio', demo=False)['entries']), 1)

    def test_forget_removes_only_the_record(self):
        m = build(lambda u, v: 0.02 * v)
        entry = mesh_history.keep('u1-studio', m, 'kept', demo=True)['entry']
        with self.assertRaises(ValueError):
            # a demo record is not a real one
            mesh_history.forget('u1-studio', entry['id'], demo=False)
        mesh_history.forget('u1-studio', entry['id'], demo=True)
        self.assertEqual(mesh_history.listing('u1-studio', demo=True)['entries'], [])
        with self.assertRaises(ValueError):
            mesh_history.forget('u1-studio', entry['id'], demo=True)

    def test_nothing_to_keep_is_said_in_words(self):
        with self.assertRaises(ValueError) as caught:
            mesh_history.keep('u1-studio', {'probed': None}, 'kept', demo=True)
        self.assertIn('no bed mesh', str(caught.exception))
        with self.assertRaises(ValueError):
            mesh_history.keep('u1-studio', build(lambda u, v: 0), 'made-up', demo=True)

    def test_a_damaged_record_is_skipped_not_fatal(self):
        import os
        mesh_history.keep('u1-studio', build(lambda u, v: 0.01 * v), 'kept', demo=True)
        path = mesh_history._path('u1-studio')
        rows = storage.load_json(path, [])
        rows.append({'id': 'bad', 'probed': 'nonsense'})
        rows.append('not even a record')
        storage.save_json(path, rows)
        self.assertEqual(len(mesh_history.listing('u1-studio', demo=True)['entries']), 1)
        self.assertTrue(os.path.exists(path))

    def test_the_listing_says_whether_the_printers_mesh_is_kept_and_what_to_do(self):
        kept = build(lambda u, v: 0.02 * v, profile='default')
        mesh_history.keep('u1-studio', kept, 'kept', demo=True, now=10)
        out = mesh_history.listing('u1-studio', demo=True, current=kept)
        self.assertEqual(out['current_kept'], out['entries'][0]['id'])
        fresh = build(lambda u, v: 0.4 * v, profile='default')
        out = mesh_history.listing('u1-studio', demo=True, current=fresh)
        self.assertIsNone(out['current_kept'])
        # a big move since the kept one comes first
        self.assertEqual(out['advice']['kind'], 'again')
        empty = mesh_history.listing('u1-garage', demo=True, current=None)
        self.assertEqual(empty['advice']['kind'], 'measure')


if __name__ == '__main__':
    unittest.main()
