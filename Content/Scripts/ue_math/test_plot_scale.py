"""Offline tests of log axes: MathPlotter.xscale / yscale (no Unreal).

Run from Content/Scripts:  python ue_math/test_plot_scale.py
"""
import math
import os
import sys
import unittest

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.dirname(os.path.abspath(__file__)) in map(os.path.abspath, sys.path[:1]):
    sys.path.pop(0)
sys.path.insert(0, SCRIPTS)

import numpy as np                                                    # noqa: E402
from ue_math import ue_math_plotter as mp                             # noqa: E402

BIG = [(2834747239748, 27893643746),
       (832478347879439847, 398473897498347389047),
       (7234678, 23897823987),
       (238748972347, 3467243762)]


def recorder(p):
    """Record what p's factory would spawn: spheres, cylinders, texts, curves."""
    got = {'spheres': [], 'cylinders': [], 'texts': [], 'curves': []}
    f = p.factory
    f.spawn_sphere = lambda pos, r, *a, **k: got['spheres'].append(pos)
    f.spawn_cylinder = lambda a, b, r, *x, **k: got['cylinders'].append((a, b))
    f.spawn_text = lambda pos, text, *a, **k: got['texts'].append(text)
    f.spawn_segments_as_tube = (lambda segs, b, st, mode='3d':
                                got['curves'].extend(segs))
    return got


class Conversions(unittest.TestCase):
    def test_to_and_from(self):
        self.assertAlmostEqual(mp.to_scale(1000, 'log'), 3.0)
        self.assertEqual(mp.to_scale(5, 'linear'), 5)
        self.assertTrue(math.isnan(mp.to_scale(0, 'log')))
        self.assertTrue(math.isnan(mp.to_scale(-2, 'log')))
        a = mp.to_scale(np.array([1, 10, -1, 1e20]), 'log')
        self.assertTrue(np.allclose(a[[0, 1, 3]], [0, 1, 20]) and np.isnan(a[2]))
        self.assertAlmostEqual(mp.from_scale(2.0, 'log'), 100.0)
        self.assertAlmostEqual(mp.to_scale(398473897498347389047, 'log'),
                               math.log10(398473897498347389047))

    def test_tick_text(self):
        self.assertEqual([mp.log_tick_text(k) for k in (-3, 0, 2, 3, 4, 20)],
                         ['0.001', '1', '100', '1000', '1e4', '1e20'])
        self.assertEqual(mp.log_tick_text(0.5), '3.16')

    def test_bad_scale(self):
        with self.assertRaises(ValueError):
            mp.create_plotter().xscale('logarithmic')


class Plotter(unittest.TestCase):
    def test_big_points_loglog(self):
        p = mp.create_plotter(x_range=(1e6, 1e18), y_range=(1e9, 1e21),
                              xscale='log', yscale='log')
        self.assertEqual(p.get_xscale(), 'log')
        self.assertEqual((p.bounds.x_range, p.bounds.y_range), ((6, 18), (9, 21)))
        got = recorder(p)
        p.grid(True).scatter(BIG).show()
        xs = sorted(round(s.x, 3) for s in got['spheres'])
        want = sorted(round(math.log10(x) * 100, 3) for x, _ in BIG)
        self.assertEqual(xs, want)              # one sphere each, apart
        self.assertIn('1e18', got['texts'])
        self.assertIn('1e20', got['texts'])
        self.assertLess(len(got['cylinders']), 60)   # grid: decades

    def test_scale_after_plotting(self):
        p = mp.create_plotter(x_range=(-5, 100), y_range=(-5, 1e4))
        got = recorder(p)
        p.plot(lambda x: x ** 2)
        p.scatter([(10, 100), (0, 5), (-1, 3)])
        p.loglog().show()
        self.assertEqual(p.bounds.x_range, (-1.0, 2.0))  # (0.1, 100): positive part
        self.assertEqual(len(got['spheres']), 1)         # x <= 0 has no place
        self.assertAlmostEqual(got['spheres'][0].x, 100.0)   # log10(10) * 100
        pts = [(q.x, q.y) for seg in got['curves'] for q in seg.points]
        self.assertTrue(pts)
        for X, Y in pts:                    # y = x^2 is the line Y = 2X
            self.assertAlmostEqual(Y, 2 * X, places=6)
        # evenly spread in powers of ten, not bunched near x = 100
        self.assertLess(min(X for X, _ in pts), -0.9)

    def test_semilogy_and_xlim(self):
        p = mp.create_plotter(x_range=(0, 10), y_range=(1, 1e6))
        p.semilogy().xlim(0, 5)
        self.assertEqual(p.bounds.x_range, (0.0, 5.0))
        self.assertEqual(p.bounds.y_range, (0.0, 6.0))
        got = recorder(p)
        p.plot(lambda x: 10 ** x).show()
        for seg in got['curves']:
            for q in seg.points:
                self.assertAlmostEqual(q.y, q.x, places=6)
        with self.assertRaises(ValueError):
            p.ylim(0, 10)                   # 0 can't be on a log axis

    def test_heatmap_inputs_are_data(self):
        p = mp.create_plotter(x_range=(1, 1000), y_range=(1, 1000), xscale='log')
        seen = []
        p._draw_image = lambda values, xr, yr, base, op: seen.append((values, xr))
        p.heatmap(lambda x, y: x, resolution=4).show()
        values, xr = seen[0]
        self.assertEqual(tuple(xr), (0.0, 3.0))
        self.assertTrue(np.allclose(values[0], [1, 10, 100, 1000]))

    def test_linear_untouched(self):
        p = mp.create_plotter()
        item = {'type': 'scatter', 'points': [(-1, -2)]}
        self.assertIs(p._scaled(item), item)
        self.assertEqual(item['points'], [(-1, -2)])


if __name__ == '__main__':
    unittest.main()
