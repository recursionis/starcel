"""
test_plot_view.py - checks of plot_view (no Unreal needed)

    python -m ue_math.test_plot_view        (in Content/Scripts)
"""

import math
import random
import unittest

from ue_math.plot_view import LayerPlan, View, ZoomView, float32_min_width

HOME = View(-0.7, 0.0, 3.0, 0.75)


def settle(z, dt=1 / 60):
    for n in range(1000):
        if not z.tick(dt):
            return n
    raise AssertionError('never settles')


class Zoom(unittest.TestCase):

    def test_point_under_cursor_stays(self):
        rnd = random.Random(1)
        z = ZoomView(HOME)
        for _ in range(60):
            u, v = rnd.random(), rnd.random()
            p = z.view.point(u, v)
            z.zoom_at(u, v, rnd.choice((1, 2, -1)))
            for _ in range(rnd.randrange(8)):       # also interrupted half way
                z.tick(rnd.uniform(0.001, 0.05))
                q = z.view.point(u, v)
                self.assertLess(math.dist(p, q), 1e-9 * z.view.width)

    def test_one_notch(self):
        z = ZoomView(HOME)
        z.zoom_at(0.5, 0.5, 1)
        self.assertLess(settle(z), 60)
        self.assertAlmostEqual(z.view.width, 3.0 * z.STEP)
        self.assertEqual((z.view.cx, z.view.cy), (HOME.cx, HOME.cy))

    def test_in_and_out_comes_back(self):
        z = ZoomView(HOME)
        for s in (5, -5):
            z.zoom_at(0.2, 0.9, s)
            settle(z)
        for a, b in zip((z.view.cx, z.view.cy, z.view.width),
                        (HOME.cx, HOME.cy, HOME.width)):
            self.assertAlmostEqual(a, b)

    def test_limits(self):
        z = ZoomView(HOME, pixels=1024)
        for _ in range(200):
            z.zoom_at(0.3, 0.6, 1)
            settle(z)
        lo = float32_min_width(*z.view.point(0.3, 0.6), 1024)
        self.assertAlmostEqual(z.view.width / lo, 1.0)
        w = z.view.width
        z.zoom_at(0.9, 0.1, 1)          # never zooms out on an inward notch
        settle(z)
        self.assertLessEqual(z.view.width, w)
        for _ in range(200):
            z.zoom_at(0.3, 0.6, -1)
            settle(z)
        self.assertAlmostEqual(z.view.width, z.max_width)

    def test_tick_is_frame_rate_independent(self):
        widths = []
        for n in (2, 20):
            z = ZoomView(HOME)
            z.zoom_at(0.1, 0.1, 3)
            for _ in range(n):
                z.tick(0.1 / n)
            widths.append(z.view.width)
        self.assertAlmostEqual(*widths)


class Layers(unittest.TestCase):

    def test_inside_maps_points(self):
        view, layer = View(0.1, 0.2, 0.5, 0.75), View(-0.1, 0.3, 2.0, 0.75)
        s, du, dv = view.inside(layer)
        for u, v in ((0, 0), (1, 1), (0.3, 0.8)):
            p = view.point(u, v)
            q = layer.point((u - .5) * s + .5 + du, (v - .5) * s + .5 + dv)
            self.assertAlmostEqual(math.dist(p, q), 0.0)

    def test_still_view_draws_once(self):
        plan = LayerPlan()
        self.assertEqual([d[0] for d in plan.step(HOME, False, 0.016)],
                         ['back', 'front'])
        for _ in range(10):
            self.assertEqual(plan.step(HOME, False, 0.016), [])

    def test_ends_sharp_and_back_always_covers(self):
        z, plan = ZoomView(HOME), LayerPlan()
        plan.step(z.view, False, 0.016)
        for s in (4, 4, 4, -3, -6, -6):
            z.zoom_at(0.1, 0.95, s)
            drawn = []
            while z.tick(1 / 60):
                drawn += plan.step(z.view, z.moving, 1 / 60)
                self.assertTrue(plan.back.contains(z.view))
            drawn += plan.step(z.view, z.moving, 1 / 60)
            self.assertEqual(plan.front, z.view)
            self.assertTrue(plan._final)
            self.assertTrue(any(f for n, _, f in drawn if n == 'front'))


if __name__ == '__main__':
    unittest.main()
