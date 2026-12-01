"""
test_plot_clip.py - checks of plot_clip (no Unreal needed)

    python -m ue_math.test_plot_clip        (in Content/Scripts)
"""

import unittest

import numpy as np

from ue_math import plot_clip as pc

BOX = (np.full(3, -1.0), np.full(3, 1.0))


def area(v, t):
    return 0.5 * np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]],
                                         v[t[:, 2]] - v[t[:, 0]]), axis=1).sum()


class Lines(unittest.TestCase):

    def test_segments(self):
        a, b = pc.clip_segment([-3, 0, 0], [3, 0, 0], BOX)
        np.testing.assert_allclose([a, b], [[-1, 0, 0], [1, 0, 0]])
        self.assertIsNone(pc.clip_segment([-3, 2, 0], [3, 2, 0], BOX))
        a, b = pc.clip_segment([0, 0, 0], [.5, .5, .5], BOX)
        np.testing.assert_allclose([a, b], [[0, 0, 0], [.5, .5, .5]])

    def test_open_axis(self):
        box = (np.array([-1, -1, -np.inf]), np.array([1, 1, np.inf]))
        self.assertIsNotNone(pc.clip_segment([0, 0, -9], [0, 0, 9], box))

    def test_polyline_length(self):
        rnd = np.random.default_rng(1)
        for _ in range(50):
            p = np.cumsum(rnd.normal(0, 0.6, (30, 3)), axis=0)
            got = pc.clip_polyline(p, BOX)
            length = sum(np.linalg.norm(np.diff(q, axis=0), axis=1).sum() for q in got)
            k = np.linspace(0, 1, 4001)[:, None]        # brute force
            want = 0.0
            for a, b in zip(p[:-1], p[1:]):
                q = a + k * (b - a)
                want += np.mean([(np.abs(q) <= 1).all(axis=1)]) * np.linalg.norm(b - a)
            self.assertAlmostEqual(length, want, delta=0.02)
            for q in got:
                self.assertTrue((np.abs(q) <= 1 + 1e-9).all())

    def test_polyline_stays_in_one_piece(self):
        p = np.stack([np.linspace(-.9, .9, 20)] * 3, axis=1)
        self.assertEqual(len(pc.clip_polyline(p, BOX)), 1)
        p = np.array([[0, 0, 0], [.5, 0, 0], [3, 0, 0], [3, 0, .5], [.5, 0, .5], [0, 0, .5]])
        got = pc.clip_polyline(p, BOX)
        self.assertEqual([len(q) for q in got], [3, 3])


class Meshes(unittest.TestCase):

    def test_all_inside(self):
        self.assertIsNone(pc.clip_triangles(np.eye(3) * .5, [[0, 1, 2]], BOX))

    def test_area_and_extra(self):
        n = 21
        x, y = np.meshgrid(np.linspace(-2, 2, n), np.linspace(-2, 2, n))
        v = np.stack([x, y, 0.3 * x], -1).reshape(-1, 3)
        i = np.arange(n * n).reshape(n, n)
        t = np.concatenate([
            np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3),
            np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
        for box in (BOX, (np.array([-.33, -.71, -9]), np.array([.47, 1.23, 9]))):
            cv, ct, ce = pc.clip_triangles(v, t, box, v[:, :2] * 7)
            size = np.minimum(box[1], 2) - np.maximum(box[0], -2)
            self.assertAlmostEqual(area(cv, ct), size[0] * size[1] * np.hypot(1, .3))
            np.testing.assert_allclose(ce, cv[:, :2] * 7, atol=1e-9)
            self.assertTrue((cv >= box[0] - 1e-9).all() and (cv <= box[1] + 1e-9).all())
            nz = np.cross(cv[ct[:, 1]] - cv[ct[:, 0]], cv[ct[:, 2]] - cv[ct[:, 0]])[:, 2]
            self.assertTrue((nz >= -1e-12).all())           # winding kept

    def test_outside_and_nan(self):
        v = np.array([[5., 5, 5], [6, 5, 5], [5, 6, 5]])
        cv, ct, _ = pc.clip_triangles(v, [[0, 1, 2]], BOX)
        self.assertEqual(len(ct), 0)
        v = np.array([[0, 0, 0], [.5, 0, 0], [0, np.nan, 0]])
        cv, ct, _ = pc.clip_triangles(v, [[0, 1, 2]], BOX)
        self.assertEqual(len(ct), 0)


class Ticks(unittest.TestCase):

    def test_spacing(self):
        self.assertEqual(pc.nice_spacing(1.0, 1.0), 1.0)
        for z, want in ((2, .5), (10, .1), (100, .01), (0.1, 10), (0.5, 2)):
            self.assertAlmostEqual(pc.nice_spacing(1.0, z), want)
        for z in np.geomspace(.01, 1e9, 50):
            self.assertTrue(1 / 1.9 < pc.nice_spacing(1.0, z) * z < 1.9)

    def test_text(self):
        for x, s, want in ((3.0, 1.0, '3'), (-10.0, 1.0, '-10'), (0.5, .5, '0.5'),
                           (0.25, .25, '0.25'), (1.002, .002, '1.002'),
                           (1e-17, 1.0, '0'), (20.0, 10.0, '20')):
            self.assertEqual(pc.tick_text(x, s), want)


if __name__ == '__main__':
    unittest.main()
