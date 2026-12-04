"""
test_plot_grab.py - checks of quat and plot_grab's Grab (no Unreal needed)

    python -m ue_math.test_plot_grab        (in Content/Scripts)
"""

import unittest

import numpy as np

from ue_math import quat
from ue_math.plot_grab import Grab

FWD = np.array([1.0, 0.0, 0.0])
EYE = np.array([-500.0, 0.0, 0.0])


def ray(y, z):
    """From the eye through (0, y, z)."""
    d = np.array([0.0, y, z]) - EYE
    return EYE, d / np.linalg.norm(d)


class Quat(unittest.TestCase):

    def test_mul_is_composition(self):
        rnd = np.random.default_rng(1)
        for _ in range(50):
            a, b = quat.normalized(rnd.normal(size=4)), quat.normalized(rnd.normal(size=4))
            v = rnd.normal(size=3)
            np.testing.assert_allclose(quat.rotate(quat.mul(a, b), v),
                                       quat.rotate(a, quat.rotate(b, v)))
            np.testing.assert_allclose(
                quat.mul(a, quat.conjugate(a)), quat.IDENTITY, atol=1e-12)

    def test_axis_angle(self):
        q = quat.axis_angle([0, 0, 1], np.pi / 2)
        np.testing.assert_allclose(quat.rotate(q, [1, 0, 0]), [0, 1, 0], atol=1e-12)

    def test_between(self):
        rnd = np.random.default_rng(2)
        for _ in range(50):
            a, b = rnd.normal(size=3), rnd.normal(size=3)
            c = quat.rotate(quat.between(a, b), a)
            np.testing.assert_allclose(c / np.linalg.norm(c), b / np.linalg.norm(b))
        for a in np.eye(3):                 # opposite directions
            np.testing.assert_allclose(quat.rotate(quat.between(a, -a), a), -a,
                                       atol=1e-9)


class Ball(unittest.TestCase):

    def ball(self, y, z, far=False):
        return quat.Trackball(np.zeros(3), 100.0, FWD, *ray(y, z), far)

    def test_no_move_no_turn(self):
        np.testing.assert_allclose(self.ball(30, 40).rotation(*ray(30, 40)),
                                   quat.IDENTITY, atol=1e-12)

    def test_front_follows_pointer(self):
        q = self.ball(0, 0).rotation(*ray(30, 0))
        self.assertGreater(quat.rotate(q, [-100, 0, 0])[1], 20)     # the near side
        q = self.ball(0, 0).rotation(*ray(0, 30))
        self.assertGreater(quat.rotate(q, [-100, 0, 0])[2], 20)

    def test_back_follows_pointer(self):
        q = self.ball(0, 0, far=True).rotation(*ray(30, 0))
        self.assertGreater(quat.rotate(q, [100, 0, 0])[1], 20)

    def test_rim_spins(self):
        q = self.ball(400, 0).rotation(*ray(0, 400))        # far out: mostly a roll
        axis = q[:3] / np.linalg.norm(q[:3])
        self.assertGreater(abs(axis[0]), 0.99)
        self.assertAlmostEqual(2 * np.arccos(q[3]), np.pi / 2, delta=0.1)

    def test_smooth_across_the_edge(self):
        b = self.ball(0, 0)
        ys = np.linspace(0, 300, 3001)
        ang = np.array([2 * np.arccos(min(1, b.rotation(*ray(y, 0))[3])) for y in ys])
        step = np.diff(ang)
        self.assertTrue((step > 0).all())
        self.assertLess(np.abs(np.diff(step)).max(), 2e-3)

    def test_path_independent(self):
        b = self.ball(10, 20)
        for y, z in np.random.default_rng(3).uniform(-200, 200, (100, 2)):
            b.rotation(*ray(y, z))
        np.testing.assert_allclose(b.rotation(*ray(10, 20)), quat.IDENTITY, atol=1e-9)

    def test_behind_viewer(self):
        self.assertIsNone(self.ball(0, 0).rotation(EYE, -FWD))


class Pick(unittest.TestCase):

    def test_against_brute_force(self):
        rnd = np.random.default_rng(4)
        a, b = rnd.uniform(-80, 80, (40, 3)), rnd.uniform(-80, 80, (40, 3))
        k = np.linspace(0, 1, 2001)[:, None]
        for y, z in rnd.uniform(-60, 60, (60, 2)):
            o, d = ray(y, z)
            got = quat.pick_segment(a, b, np.full(40, 2.0), o, d, 0.0)
            best = None
            for i in range(40):
                p = a[i] + k * (b[i] - a[i]) - o
                t = p @ d
                off = np.linalg.norm(p - t[:, None] * d, axis=1)
                j = off.argmin()
                if off[j] < 2.0 and (best is None or t[j] < best[1]):
                    best = (i, t[j])
            if best is None:
                self.assertIsNone(got)
            else:
                self.assertEqual(got[0], best[0])
                self.assertAlmostEqual(got[2], best[1], delta=1.0)

    def test_along_and_empty(self):
        line = np.array([[0.0, 0, 0]]), np.array([[100.0, 0, 0]])
        self.assertIsNotNone(quat.pick_segment(*line, np.ones(1), EYE, FWD, 0.0))
        none = np.zeros((0, 3))
        self.assertIsNone(quat.pick_segment(none, none, np.zeros(0), EYE, FWD, 0.1))


class Plot:
    """A square of lines that rotates."""

    def __init__(self):
        self.rotation = quat.IDENTITY.copy()

    def grab_lines(self):
        c = np.array([[0, -100, -100], [0, 100, -100], [0, 100, 100], [0, -100, 100]], float)
        c = quat.rotate(self.rotation, c)
        return c, np.roll(c, -1, axis=0), np.ones(4)

    def grab_center(self):
        return np.zeros(3)


class Dragging(unittest.TestCase):

    def setUp(self):
        Grab.turns = True               # these are about turning

    def tearDown(self):
        Grab.turns = False

    def test_plots_do_not_turn_by_default(self):
        Grab.turns = False
        p, g = Plot(), Grab()
        g.update([p], *ray(100, 0), FWD, True)
        g.update([p], *ray(60, 0), FWD, True)
        self.assertIsNone(g.held)
        np.testing.assert_array_equal(p.rotation, quat.IDENTITY)

    def test_drag(self):
        p, g = Plot(), Grab()
        g.update([p], *ray(100, 0), FWD, False)
        g.update([p], *ray(100, 0), FWD, True)
        self.assertIs(g.held, p)
        np.testing.assert_allclose(p.rotation, quat.IDENTITY, atol=1e-12)
        g.update([p], *ray(60, 0), FWD, True)
        self.assertLess(p.rotation[3], 0.99)
        g.update([p], *ray(60, 0), FWD, False)
        self.assertIsNone(g.held)
        q = p.rotation.copy()
        g.update([p], *ray(0, 0), FWD, False)
        np.testing.assert_array_equal(p.rotation, q)

    def test_needs_a_line(self):
        p, g = Plot(), Grab()
        g.update([p], *ray(50, 0), FWD, True)       # pressed beside it
        g.update([p], *ray(100, 0), FWD, True)      # and then moved onto it
        self.assertIsNone(g.held)

    def test_refused_and_removed(self):
        p, g = Plot(), Grab()
        g.update([p], *ray(100, 0), FWD, True, lambda t, at: False)
        self.assertIsNone(g.held)
        g.update([p], *ray(100, 0), FWD, False)
        g.update([p], *ray(100, 0), FWD, True)
        self.assertIs(g.held, p)
        g.update([], *ray(100, 0), FWD, True)
        self.assertIsNone(g.held)

    def test_nearest_plot(self):
        far, near, g = Plot(), Plot(), Grab()
        lines = near.grab_lines()
        near.grab_lines = lambda: (lines[0] - FWD * 100, lines[1] - FWD * 100, lines[2])
        g.update([far, near], *ray(125, 0), FWD, True)
        self.assertIs(g.held, near)

    def test_many_drags_stay_unit(self):
        p, g = Plot(), Grab()
        rnd = np.random.default_rng(5)
        for _ in range(300):
            g.update([p], *ray(0, 0), FWD, False)
            a, b, _ = p.grab_lines()
            m = (a[0] + b[0]) / 2
            d = (m - EYE) / np.linalg.norm(m - EYE)
            g.update([p], EYE, d, FWD, True)
            g.update([p], *ray(*rnd.uniform(-150, 150, 2)), FWD, True)
        self.assertAlmostEqual(np.linalg.norm(p.rotation), 1.0, places=9)


if __name__ == '__main__':
    unittest.main()
