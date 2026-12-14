"""
test_ga_graph.py - tests for ga_graph, offline and in Unreal

OFFLINE  plain Python, no Unreal (in Content/Scripts):
    python -m ue_math.test_ga_graph

The Unreal view is exercised against a fake factory (FakeView): this checks the
sections, dragging and coordinate logic, not that Unreal itself draws anything.

RENDER  draws the examples in Unreal and checks the pixels.
Each graph is spawned in a game world and photographed with a SceneCapture2D that
sees nothing else. Checked against where ga_graph's scene says things are:

    labels          each one alone: next to its anchor, in exactly its colour
    geometry        points, lines, polygons, planes, spheres, circles, grid: all
                    there; points in their colour
    dragging        moving point A redraws what depends on it
    animation       the picture changes between two moments
    shading         tubes facing the light are bright, planes have two sides

Pictures and results.txt go to Saved/GraphRenders.

On its own, in an empty map without main.py (from the project folder):
    test-graph-renders.bat
In a running game, from the console (the graphs appear for a moment at LOCATION):
    import ue_math.test_ga_graph as t; t.run()

Needs a game world that is ticking: materials are only drawn once BeginPlay has
run, and their material takes some seconds to compile the first time.
"""

import inspect
import math
import os
import sys
import time
import traceback
import types
import unittest

import numpy as np
from kingdon import Algebra

from ue_math import ga_graph
from ue_math.ga_graph import Model, UnrealGraph, build_scene, graph

try:
    import unreal_engine as ue
    from unreal_engine import FRotator, FVector
except (ImportError, SyntaxError):     # SyntaxError: the IDE stub package
    ue = None                          # offline: the render tests can't run


# OFFLINE TESTS

P2, P3, C2, C3, V3 = (Algebra(2, 0, 1), Algebra(3, 0, 1), Algebra(3, 1),
                      Algebra(4, 1), Algebra(3))


def pt2(x, y): return P2.vector(e0=1, e1=x, e2=y).dual()
def pt3(x, y, z): return P3.vector(e0=1, e1=x, e2=y, e3=z).dual()


def up(alg, *x):
    s = sum(a * a for a in x)
    return alg.vector([*x, (s - 1) / 2, (s + 1) / 2])


def inf(alg):
    n = alg.d
    return alg.vector([0] * (n - 2) + [1, 1])


def draw(alg, *subjects, **kw):
    prims, warnings = build_scene(alg, *subjects, **kw)
    assert not warnings, warnings
    return prims


class Geometry(unittest.TestCase):
    def close(self, a, b):
        np.testing.assert_allclose(a, b, atol=1e-6)

    def on_line(self, prim, *pts):
        a, b = prim.pts
        for p in pts:
            self.close(np.cross(b - a, np.asarray(p) - a), 0)

    def test_pga_points(self):
        self.close(draw(P2, pt2(1, 2))[0].pts[0], [1, 2, 0])
        self.close(draw(P3, pt3(1, 2, 3))[0].pts[0], [1, 2, 3])
        self.close(draw(P3, -2.5 * pt3(1, 2, 3))[0].pts[0], [1, 2, 3])

    def test_pga2d_line(self):
        self.on_line(draw(P2, pt2(0, 1) & pt2(1, 1.5))[0], [0, 1, 0], [1, 1.5, 0])
        # e1*a + e2*b + e0*c is the line ax + by + c = 0
        self.on_line(draw(P2, P2.vector(e0=-1, e1=1))[0], [1, 0, 0], [1, 1, 0])

    def test_pga3d_line_plane(self):
        a, b, c = (0, .5, .2), (1, 1, .3), (.2, -1, .7)
        self.on_line(draw(P3, pt3(*a) & pt3(*b))[0], a, b)
        sq = draw(P3, pt3(*a) & pt3(*b) & pt3(*c))[0]
        n = np.cross(sq.pts[1] - sq.pts[0], sq.pts[2] - sq.pts[0])
        for p in (a, b, c):
            self.assertAlmostEqual(n @ (np.array(p) - sq.pts[0]), 0)

    def test_pga_meet_of_planes(self):
        l = P3.vector(e0=-1, e1=1) ^ P3.vector(e0=-.5, e2=1)     # x=1, y=.5
        self.on_line(draw(P3, l)[0], [1, .5, 0], [1, .5, 1])

    def test_line_clipped(self):
        pr = draw(P3, pt3(0, 0, 0) & pt3(1, 2, 0), clip=2)[0]
        self.assertAlmostEqual(np.abs(pr.pts).max(), 2)
        self.assertEqual(draw(P2, pt2(0, 9) & pt2(1, 9)), [])

    def test_ideal_point_keeps_sign(self):
        seg, head = draw(P3, pt3(0, 0, 0), P3.vector(e1=-1).dual())[1:]
        self.close(head.pts[0], [-1, 0, 0])

    def test_dual_option(self):
        self.close(draw(P3, P3.vector(e0=1, e1=1, e2=2, e3=3), dual=True)[0].pts[0],
                   [1, 2, 3])

    def test_custom_basis_order(self):
        # e.g. the ganja / bivector.net basis with e31, e032, e021
        alg = Algebra(3, 0, 1, basis=['e', 'e0', 'e1', 'e2', 'e3', 'e01', 'e02', 'e03',
                                      'e12', 'e31', 'e23', 'e021', 'e013', 'e032',
                                      'e123', 'e0123'])
        pt = lambda x, y, z: alg.vector(e0=1, e1=x, e2=y, e3=z).dual()
        self.close(draw(alg, pt(1, 2, 3))[0].pts[0], [1, 2, 3])
        self.on_line(draw(alg, pt(0, .5, .2) & pt(1, 1, .3))[0], [0, .5, .2], [1, 1, .3])

    def test_cga_rounds(self):
        for alg, e in ((C2, 2), (C3, 3)):
            p = lambda *x: up(alg, *x[:e])
            self.close(draw(alg, p(.5, 2, 1), conformal=True)[0].pts[0],
                       [.5, 2, 1 if e == 3 else 0])
            pair = draw(alg, p(0, 1, 0) ^ p(1, 1, 0), conformal=True)
            xs = sorted(q.pts[0].tolist() for q in pair)
            self.close(xs, [[0, 1, 0], [1, 1, 0]])
            circle = draw(alg, p(1, 0, 0) ^ p(3, 0, 0) ^ p(2, 1, 0), conformal=True)[0]
            self.close(np.linalg.norm(circle.pts - [2, 0, 0], axis=1), 1)
            self.close(circle.pts[:, 2], 0)

    def test_cga_sphere(self):
        s = up(C3, 1, 0, 0) ^ up(C3, 5, 0, 0) ^ up(C3, 3, 2, 0) ^ up(C3, 3, 0, 2)
        self.close(np.linalg.norm(draw(C3, s)[0].pts - [3, 0, 0], axis=1), 2)

    def test_cga_flats(self):
        self.on_line(draw(C3, up(C3, 0, 1, .5) ^ up(C3, 1, 1.5, 0) ^ inf(C3))[0],
                     [0, 1, .5], [1, 1.5, 0])
        self.close(draw(C3, up(C3, 1, 2, 3) ^ inf(C3))[0].pts[0], [1, 2, 3])
        sq = draw(C3, up(C3, 0, 0, 1) ^ up(C3, 1, 0, 1) ^ up(C3, 0, 1, 1) ^ inf(C3))[0]
        self.close(sq.pts[:, 2], 1)

    def test_cga_ipns_and_imaginary(self):
        sphere = up(C3, 1, 0, 0) - 0.5 * 4 * inf(C3)         # centre (1,0,0), r = 2
        pr = draw(C3, sphere, ipns=True)[0]
        self.close(np.linalg.norm(pr.pts - [1, 0, 0], axis=1), 2)
        pr = draw(C3, up(C3, 1, 0, 0) + 0.5 * 4 * inf(C3), ipns=True)[0]
        self.close(np.linalg.norm(pr.pts - [1, 0, 0], axis=1), 2)
        self.assertEqual(pr.color, (1, 0, 0))
        self.close(draw(C3, up(C3, 1, 2, 3), ipns=True)[0].pts[0], [1, 2, 3])

    def test_screw_draws_its_axis(self):
        axis = pt3(0, 1, .5) & pt3(1, 1, .5)                 # along x
        pr = draw(P3, axis + 3 * P3.bivector(e01=1))[0]
        self.on_line(pr, [0, 1, .5], [1, 1, .5])

    def test_vga(self):
        self.close(draw(V3, V3.vector([1, 2, 3]))[1].pts[0], [1, 2, 3])
        sq = draw(V3, V3.bivector(e12=4))[0].pts
        self.close(sq[:, 2], 0)
        self.assertAlmostEqual(np.linalg.norm(sq[1] - sq[0]), 2)

    def test_after_motor(self):
        """Products leave rounding noise in other grades / near-zero terms."""
        m = (P3.bivector(e12=.3, e13=.2, e01=.5)).exp()
        l = m >> (pt3(0, 0, 0) & pt3(0, 0, 1))
        self.assertEqual(draw(P3, l)[0].kind, 'segment')


class Subjects(unittest.TestCase):
    def test_ganja_list(self):
        A, B, C = pt2(0, 0), pt2(1, 0), pt2(0, 1)
        pr = draw(P2, 0xD0FFE1, [A, B, C], 0x224488, A, 'A', [A, B], '_no')
        self.assertEqual([p.kind for p in pr], ['mesh', 'point', 'text', 'segment'])
        self.assertEqual(pr[0].color, (0xD0 / 255, 1, 0xE1 / 255))
        self.assertEqual(pr[1].color, (0x22 / 255, 0x44 / 255, 0x88 / 255))
        self.assertAlmostEqual(draw(P2, 0x80FF0000, A)[0].opacity, 1 - 128 / 255)

    def test_functions_and_containers(self):
        A, B = pt2(0, 0), pt2(1, 0)
        self.assertEqual(len(draw(P2, lambda: [A, B])), 2)    # list of subjects
        self.assertEqual(len(draw(P2, lambda: [A, B], A)), 2) # segment + point
        self.assertEqual(len(draw(P2, A, lambda: lambda: B)), 2)
        self.assertEqual([p.text for p in draw(P2, {'A': A, 'c': 0xFF, 'B': B})],
                         ['', 'A', '', 'B'])
        cloud = P3.vector(np.array([[1, 1], [0, 1], [2, 3], [4, 5]], float)).dual()
        pr = draw(P3, cloud)
        np.testing.assert_allclose([p.pts[0] for p in pr], [[0, 2, 4], [1, 3, 5]])

    def test_curves(self):
        pr = draw(P2, lambda x: x * x)[0]
        self.assertEqual(pr.kind, 'polyline')
        np.testing.assert_allclose(pr.pts[:, 1], pr.pts[:, 0] ** 2)
        pr = draw(P2, lambda t: pt2(t, 2 * t), 'x')[0]
        np.testing.assert_allclose(pr.pts[-1], [1, 2, 0])
        # motor orbit: translation by t along x
        trans = lambda t: P3.multivector(e=1, e01=-t / 2)
        end = draw(P3, trans, 'x')[0].pts[-1]
        want = draw(P3, (trans(1) >> pt3(0, 0, 0)))[0].pts[0]
        np.testing.assert_allclose(end, want, atol=1e-9)
        self.assertAlmostEqual(np.linalg.norm(end), 1)

    def test_pole_breaks_curve(self):
        f = lambda x: float('nan') if abs(x) < .1 else 1 / x
        self.assertEqual(len(draw(P2, f)), 2)

    def test_surfaces(self):
        pr = draw(P3, lambda u, v: pt3(u, v, 0), 'x')[0]
        self.assertEqual((pr.kind, len(pr.pts)), ('mesh', 1024))
        total = sum(len(p.tris) for p in draw(P2, lambda x, y: abs(x * y)))
        self.assertEqual(total, 2 * 48 * 48)
        self.assertEqual(len(draw(P2, lambda x, y: (1, 0, 0))), 1)

    def test_bad_subjects_do_not_stop_the_rest(self):
        A = pt3(0, 0, 0)
        for bad in (P3.vector(name='x'), 0 * A, P3.multivector(e=1, e12=1),
                    [A, P3.vector(e1=1)], object(), P3.vector(e0=1),
                    P3.vector(e1=float('nan'))):
            prims, warnings = build_scene(P3, bad, A)
            self.assertEqual((len(prims), len(warnings)), (1, 1), msg=repr(type(bad)))

    def test_unsupported_algebra(self):
        with self.assertRaises(ga_graph.Unsupported):
            Model(Algebra(3, 1), {})

    def test_grid(self):
        self.assertTrue(draw(P2, pt2(0, 0), grid=True, labels=True))
        self.assertTrue(draw(P3, pt3(0, 0, 0), grid=True, labels=True))


class GanjaExamples(unittest.TestCase):
    """Expected numbers come from running the originals in ganja.js itself."""

    def scene(self, make):
        alg, subjects, opts = make()
        return draw(alg, *subjects, **opts)

    def test_cga3d_points_spheres_planes(self):
        pr = self.scene(ga_graph.cga3d_points_spheres_planes)
        pts = {b.text: a.pts[0].tolist() for a, b in zip(pr, pr[1:])
               if a.kind == 'point' and b.kind == 'text'}
        for name, want in dict(p1=[1, 0, 0], p2=[0, 1, 0], p3=[0, 0, -1],
                               p4=[0, -1, 0]).items():
            np.testing.assert_allclose(pts[name], want, atol=1e-6)
        plane, sphere = [p for p in pr if p.kind == 'mesh']
        # through p1 p2 p3:  x + y - z = 1
        np.testing.assert_allclose(plane.pts @ [1, 1, -1], 1, atol=1e-6)
        np.testing.assert_allclose(np.linalg.norm(sphere.pts, axis=1), 1, atol=1e-6)
        self.assertEqual((plane.color, sphere.color), ((0, 0x88 / 255, 0), (0, 0, 1)))
        self.assertEqual(sphere.opacity, 0.45)         # 0xE0 alone would be 0.12

    # ganja.js, coefficients of each subject of the project / reject example
    PROJECT = {
        'p':  'e2=.5 e4=-.375 e5=.625',
        'S':  'e1234=-1.355 e1235=-.355 e2345=-1.4',
        'C':  'e124=1.355 e125=.355 e245=1.4',
        'L':  'e124=.9 e125=.9 e145=-1',
        'P':  'e1234=.9 e1235=.9 e1345=-1',
        'pS': 'e12=.7 e14=-1.897 e15=-.497 e24=.3025 e25=.8025 e45=-1.96',
        'pC': 'e12=-.7 e14=1.897 e15=.497 e24=.3025 e25=.8025 e45=-1.96',
        'pP': 'e2=-.9 e4=-.095 e5=.905',
        'pL': 'e2=.9 e4=-.095 e5=.905',
        'tS': 'e1234=.25 e1235=.25 e1345=.5 e2345=-1.4',
        'tP': 'e1234=-.5 e1235=-.5 e1345=-1',
    }

    def test_cga3d_project_reject_values(self):
        elements = ga_graph.project_reject_elements()
        self.assertEqual(set(elements), set(self.PROJECT))
        for name, mv in elements.items():
            want = dict(kv.split('=') for kv in self.PROJECT[name].split())
            items = {k: float(v) for k, v in mv.items()}
            got = np.array([items.get(k, 0.0) for k in C3.canon2bin.values()])
            exp = np.array([float(want.get(k, 0)) for k in C3.canon2bin])
            i = int(np.abs(exp).argmax())       # duals may differ by a sign
            np.testing.assert_allclose(got * np.sign(got[i] * exp[i]), exp,
                                       atol=1e-5, err_msg=name)

    def test_cga3d_project_reject_drawing(self):
        pr = self.scene(ga_graph.cga3d_project_reject)
        on = {}
        for i, p in enumerate(pr):
            if p.kind == 'text':
                j = i - 1
                while pr[j].kind == 'point':
                    on.setdefault(p.text, []).append(pr[j].pts[0])
                    j -= 1
        np.testing.assert_allclose(on['p on P'], [[0, -.9, 0]], atol=1e-6)
        np.testing.assert_allclose(on['p on L'], [[0, .9, 0]], atol=1e-6)
        for name, cx in (('p on S', -1.4), ('p on C', 1.4)):
            self.assertEqual(len(on[name]), 2)
            for q in on[name]:
                self.assertAlmostEqual(np.linalg.norm(q - [cx, 0, 0]), .5)
                self.assertAlmostEqual(np.cross(q - [cx, 0, 0], [-cx, .5, 0])[2], 0)

    def test_pga3d_distances_and_angles(self):
        # time * 4 = 1.2 -> t = 0.3
        alg, subjects, opts = ga_graph.pga3d_distances_and_angles(clock=lambda: 1.2)
        pr = draw(alg, *subjects, **opts)
        labels = [p.text for p in pr if p.kind == 'text']
        self.assertEqual(labels[-5:],
                         ['2.24', '1.93', '1.60', '67.51\u00b0', '41.87\u00b0'])
        self.assertEqual([t for t in labels if t in 'ABCDE'], list('ABCDE'))
        # camera applied: ganja gives B e012=-.20855 e013=-1 e023=-1.11198
        pts = [p.pts[0] for p in pr if p.kind == 'point']
        np.testing.assert_allclose(pts[1], [1.11198, -1, .20855], atol=1e-4)
        np.testing.assert_allclose(pts[0], [0, .93204, 0], atol=1e-4)
        self.assertEqual(sum(p.kind == 'mesh' for p in pr), 3)

    def test_pga3d_points_and_lines(self):
        alg, subjects, opts = ga_graph.pga3d_points_and_lines()
        opts.update(h=0, p=0, grid=False)
        pr = draw(alg, *subjects, **opts)
        where = {b.text: a for a, b in zip(pr, pr[1:]) if b.kind == 'text'}
        self.assertEqual([p.text for p in pr if p.kind == 'text'],
                         ['Drag A,B,C,D,E', 'A', 'B', 'C', 'D', 'E', 'E&C', 'A&B&C',
                          'B+C', 'A+B+E', 'line ^ plane', 'sum of lines'])
        # ganja: e012=7.3728 e013=1.8432 e123=-18.432 -> z=.4, y=-.1
        np.testing.assert_allclose(where['line ^ plane'].pts[0], [0, -.1, .4], atol=1e-6)
        np.testing.assert_allclose(where['A+B+E'].pts[0], [0, -.4, 0], atol=1e-6)
        np.testing.assert_allclose(where['B+C'].pts[0], [0, -1, -.8], atol=1e-6)
        # ganja's l2 = -1.32 e01 +.8 e02 +1.8 e12 -.6 e13 (a screw). Compare axes.
        l2 = P3.bivector(e01=-1.32, e02=.8, e12=1.8, e13=-.6)
        ref = draw(P3, l2)[0].pts
        got = where['sum of lines'].pts
        for q in got:
            np.testing.assert_allclose(np.cross(ref[1] - ref[0], q - ref[0]), 0, atol=1e-5)
        # 0.1 * plane is drawn 0.1 * 3.15163 (ganja's p.Length) in half size
        q = where['A&B&C'].pts
        self.assertAlmostEqual(np.linalg.norm(q[1] - q[0]), .2 * 3.151634694, 5)

    def test_html_entities(self):
        self.assertEqual(draw(P2, 'a &deg;')[0].text, 'a \u00b0')


class KingdonAssignment(unittest.TestCase):
    """mv.e13 = x, see kingdon_fix"""

    def test_sparse(self):
        mv = P3.multivector(e=1.0, e13=0.0)
        mv.e13 = 0.5
        self.assertEqual((mv.e, mv.e13), (1.0, 0.5))

    def test_swapped_blade(self):
        mv = P3.multivector(e=1.0, e13=0.0)
        mv.e31 = 2.0
        self.assertEqual((mv.e31, mv.e13), (2.0, -2.0))

    def test_every_blade_of_a_full_multivector(self):
        for blade in C3.canon2bin:
            mv = C3.multivector(list(range(32)))
            setattr(mv, blade, 99)
            self.assertEqual(getattr(mv, blade), 99, blade)
            self.assertEqual(sum(v == 99 for v in mv.values()), 1)

    def test_arrays(self):
        mv = P3.vector(np.zeros((4, 3)))
        mv.e2 = np.array([1., 2, 3])
        np.testing.assert_array_equal(mv.values()[2], [1, 2, 3])
        self.assertEqual(mv.values()[[0, 1, 3]].sum(), 0)

    def test_absent_blades_still_raise(self):
        mv = P3.multivector(e=1.0, e13=0.0)
        for blade in ('e12', 'e31245', 'e9'):
            with self.assertRaises(TypeError):
                setattr(mv, blade, 1)

    def test_other_attributes(self):
        mv = P3.multivector(e=1.0)
        mv.note = 'x'
        self.assertEqual(mv.note, 'x')


class PastedGraphs(unittest.TestCase):
    """Every ganja.js graph asked for, as [colours, labels, options] of the original.
    (The distances and angles one was given twice, word for word.)"""

    WANT = {
        'cga3d_points_spheres_planes': (
            [0x00FF0000, 0xE0008800, 0xE00000FF],
            ['p1', 'p2', 'p3', 'p4', 'p', 's'], dict(conformal=True, gl=True, grid=True)),
        'cga3d_project_reject': (
            [0x00FF0000, 0x00008800, 0x000000FF, 0x00888800, 0x00008888, 0xC0FF0000,
             0xC000FF00, 0, 0, 0xE0008800, 0xE0FFFFFF],
            ['p', 'p on S', 'p on C', 'p on P', 'p on L'],
            dict(conformal=True, gl=True, grid=True)),
        'pga3d_distances_and_angles': (
            [0xD0FFE1, 0x00AA88, 0x444444, 0xFF8844, 0x224488, 0x44AA44, 0x44AAFF, 0x884488],
            ['A', 'B', 'C', 'D', 'E', '2.24', '1.93', '1.60', '67.51&deg;', '41.87&deg;'],
            dict(animate=True, grid=True, labels=True, lineWidth=3)),
        'pga3d_points_and_lines': (
            [0xD0FFE1, 0x00AA88, 0x224488, 0x884488, 0x884488, 0x00AA88, 0xFF8844],
            ['Drag A,B,C,D,E', 'A', 'B', 'C', 'D', 'E', 'E&C', 'A&B&C', 'B+C', 'A+B+E',
             'line ^ plane', 'sum of lines'],
            dict(grid=True, labels=True, h=0.6, p=-0.15, lineWidth=3, pointRadius=1,
                 fontSize=1, scale=1)),
    }

    def subjects(self, name):
        kw = {'clock': lambda: 1.2} if name == 'pga3d_distances_and_angles' else {}
        alg, subjects, opts = ga_graph.EXAMPLES[name](**kw)
        items = subjects[0]() if len(subjects) == 1 else subjects
        return items, opts

    def test_same_colours_labels_and_options(self):
        for name, (colors, labels, options) in self.WANT.items():
            with self.subTest(name):
                items, opts = self.subjects(name)
                self.assertEqual([x for x in items if isinstance(x, int)], colors)
                self.assertEqual([x for x in items if isinstance(x, str)], labels)
                for k, v in options.items():
                    self.assertEqual(opts[k], v, k)

    def test_every_subject_is_drawn(self):
        counts = {'cga3d_points_spheres_planes': (4, 0, 2, 1),
                  'cga3d_project_reject': (7, 1, 4, 1),
                  'pga3d_distances_and_angles': (6, 10, 3, 0),
                  'pga3d_points_and_lines': (8, 11, 2, 0)}
        for name, want in counts.items():
            with self.subTest(name):
                alg, subjects, opts = ga_graph.EXAMPLES[name]()
                pr, warnings = build_scene(alg, *subjects, **opts)
                self.assertEqual(warnings, [])
                got = tuple(sum(p.kind == k for p in pr) for k in ('point', 'segment', 'mesh'))
                self.assertEqual(got + (sum(p.closed for p in pr),), want)


class MoreGanjaExamples(unittest.TestCase):
    """Rigid body, rotor estimation, two robots and reflections: no reference
    numbers from ganja.js, so checked against what the geometry has to satisfy."""

    def subjects(self, make, t):
        clock = [t]
        alg, subjects, opts = make(clock=lambda: clock[0])
        return alg, subjects, opts, clock

    def test_delta_robot_keeps_its_lengths(self):
        alg, subjects, opts, clock = self.subjects(ga_graph.cga3d_delta_robot, 0)
        m = Model(alg, ga_graph._options(opts))
        for t in (0.0, 1.7, 3.3, 7.9):
            clock[0] = t
            bars = [x for x in subjects[0]() if isinstance(x, list) and len(x) == 2]
            lengths = [np.linalg.norm(m.position(a) - m.position(b)) for a, b in bars]
            np.testing.assert_allclose(lengths, [.5] * 3 + [.8] * 3, atol=1e-6)

    def test_spherical_robot_elbows_on_the_sphere(self):
        alg, subjects, opts, clock = self.subjects(ga_graph.cga3d_spherical_robot, 0)
        m = Model(alg, ga_graph._options(opts))
        seen = []
        for t in (0.0, 2.2, 5.0):
            clock[0] = t
            arms = [x for x in subjects[0]() if isinstance(x, list) and len(x) == 3][1:]
            centre = m.position(arms[0][2])
            for elbow, end, _ in arms:
                e = m.position(elbow)
                self.assertAlmostEqual(np.linalg.norm(e - centre), np.linalg.norm(
                    m.position(arms[0][1]) - centre), 6)
                self.assertAlmostEqual(np.linalg.norm(e - m.position(end)), .745356, 5)
            seen.append(m.position(arms[0][0]))
        self.assertGreater(np.linalg.norm(seen[0] - seen[1]), .05)

    def test_point_pairs_as_lines(self):
        alg, subjects, opts, clock = self.subjects(ga_graph.cga3d_spherical_robot, 1)
        items = subjects[0]()
        on = draw(alg, *items, **opts)
        off = draw(alg, *items, **{**opts, 'useUnnaturalLineDisplayForPointPairs': False})
        # T0, and up_centre ^ endpoint
        self.assertEqual(sum(p.kind == 'segment' for p in on),
                         sum(p.kind == 'segment' for p in off) + 2)

    def test_rotor_estimation_finds_the_rotor(self):
        solve = ga_graph.estimate_rotor(seed=5)
        self.assertLess(solve['cost'], 1e-12)
        alg, subjects, opts = ga_graph.pga3d_rotor_estimation(seed=5)
        m = Model(alg, ga_graph._options(opts))
        B, trails = subjects[32:62], subjects[64:]
        self.assertEqual(len(trails), 30)
        for trail, b in zip(trails, B):
            np.testing.assert_allclose(m.position(trail(1.0)), m.position(b), atol=1e-9)

    def test_rigid_body_moves_and_stays_rigid(self):
        alg, subjects, opts, clock = self.subjects(ga_graph.pga3d_rigid_body, 0)
        m = Model(alg, ga_graph._options(opts))
        first = None
        for t in (0.0, 2.0, 4.0):
            clock[0] = t
            faces = subjects[0]()[1:]
            self.assertEqual(len(faces), 12)
            v = np.array([m.position(p) for p in faces[0]])
            if first is None:
                first = v
            # the same triangle: rigid
            np.testing.assert_allclose(np.linalg.norm(v[1:] - v[0], axis=1),
                                       np.linalg.norm(first[1:] - first[0], axis=1), atol=1e-6)
        self.assertGreater(np.abs(v - first).max(), .1)
        motor = subjects[0].state[0]
        self.assertAlmostEqual(dict((motor * ~motor).items())[0], 1.0, 9)

    def test_reflections(self):
        alg, versors = ga_graph._reflection_versors()
        pts, img = ga_graph.versor_cloud(versors['identity'], 50)
        np.testing.assert_allclose(img, pts, atol=1e-9)
        self.assertTrue((np.abs(pts) <= 2).all())
        pts, img = ga_graph.versor_cloud(versors['plane'], 50)    # z = 0
        np.testing.assert_allclose(img, pts * [1, 1, -1], atol=1e-9)
        pts, img = ga_graph.versor_cloud(versors['sphere'], 50)   # unit sphere
        np.testing.assert_allclose(img, pts / (pts * pts).sum(1)[:, None], atol=1e-9)
        for name in ga_graph.REFLECTIONS:
            alg, subjects, opts, _ = self.subjects(
                lambda clock: ga_graph.cga3d_reflections(clock, reflection=name, n=80), .3)
            pr = draw(alg, *subjects, **opts)
            self.assertEqual(pr[0].text, 'identity' if name == 'identity'
                             else 'reflection in a ' + name)
            self.assertGreater(sum(len(p.pts) for p in pr if p.kind == 'cloud'), 60, name)

    def test_motor_particles(self):
        # ganja's {motor, xRange, ...} subject, as pasted from a ganja example
        test = dict(motor=1, xRange=1, yRange=1, zRange=1)
        prims, warnings = ga_graph.build_scene(
            Algebra(4, 1), lambda: [test], conformal=True, animate=True, gl=True)
        self.assertEqual(warnings, [])
        self.assertEqual([p.kind for p in prims], ['cloud'])
        self.assertEqual(prims[0].pts.shape, (625, 3))
        self.assertTrue((np.abs(prims[0].pts) <= 1).all())
        alg, versors = ga_graph._reflection_versors()
        prims, _ = ga_graph.build_scene(alg, dict(motor=versors['plane'], count=40),
                                        clock=lambda: 0.0)
        pts, img = ga_graph.versor_cloud(versors['plane'], 40, (1.0, 1.0, 1.0))
        np.testing.assert_allclose(prims[0].pts, ga_graph.particle_frame(pts, img, 0.0)[0])
        _, warnings = ga_graph.build_scene(Algebra(3, 0, 1), dict(motor=1))
        self.assertTrue(warnings)

    def test_reflections_2d_and_1d(self):
        alg, versors = ga_graph._reflection_versors_2d()
        pts, img = ga_graph.versor_cloud(versors['identity'], 50, (2.0, 2.0))
        np.testing.assert_allclose(img, pts, atol=1e-9)
        pts, img = ga_graph.versor_cloud(versors['line'], 50, (2.0, 2.0))    # y = 0
        np.testing.assert_allclose(img, pts * [1, -1], atol=1e-9)
        pts, img = ga_graph.versor_cloud(versors['circle'], 50, (2.0, 2.0))  # unit circle
        np.testing.assert_allclose(img, pts / (pts * pts).sum(1)[:, None], atol=1e-9)
        alg, versors = ga_graph._reflection_versors_1d()
        for v in versors.values():                   # nothing leaves the x axis
            self.assertFalse(any(k & 0b10 for k, x in v.items() if abs(x) > 1e-12))
        pts, img = ga_graph.versor_cloud(versors['pair'], 50, (2.0, 0.0))    # +-1
        np.testing.assert_allclose(pts[:, 1], 0)
        np.testing.assert_allclose(img[:, 0], 1 / pts[:, 0], atol=1e-9)
        np.testing.assert_allclose(img[:, 1], 0, atol=1e-9)
        pts, img = ga_graph.versor_cloud(versors['flat point'], 50, (2.0, 0.0))
        np.testing.assert_allclose(img, -pts, atol=1e-9)
        for make, names in ((ga_graph.cga2d_reflections, ga_graph.REFLECTIONS_2D),
                            (ga_graph.cga1d_reflections, ga_graph.REFLECTIONS_1D)):
            alg, subjects, opts, _ = self.subjects(make, .3)
            self.assertEqual(draw(alg, *subjects, **opts)[0].text, 'identity')  # default
            for name in names:
                alg, subjects, opts, _ = self.subjects(
                    lambda clock: make(clock, reflection=name, n=40), .3)
                pr = draw(alg, *subjects, **opts)
                self.assertEqual(pr[0].text, 'identity' if name == 'identity'
                                 else 'reflection in a ' + name)
                clouds = [p.pts for p in pr if p.kind == 'cloud']
                self.assertGreater(sum(map(len, clouds)), 30, name)
                if make is ga_graph.cga1d_reflections:
                    self.assertTrue(all(np.allclose(c[:, 1:], 0) for c in clouds))

    def test_circular_spline_is_smooth(self):
        for seed in range(5):
            alg, subjects, opts = ga_graph.pga3d_circular_spline(seed=seed)
            scene = subjects[0]
            pr, warnings = build_scene(alg, *subjects, **opts)
            self.assertEqual(warnings, [])
            kinds = [p.kind for p in pr]
            self.assertEqual((kinds.count('point'), kinds.count('text'),
                              kinds.count('segment')), (6, 5, 4 * 63))
            xy = lambda P: np.array([-(P / P.e123).e023, (P / P.e123).e013])
            arcs = [x for x in scene() if isinstance(x, list)]
            arcs = [[xy(a) for a, _ in arcs[i:i + 63]] + [xy(arcs[i + 62][1])]
                    for i in range(0, len(arcs), 63)]
            p = [xy(q) for q in scene.points]
            heading = p[0] - xy(scene.seed)               # leaves p0 away from c0
            for i, arc in enumerate(arcs):
                np.testing.assert_allclose(arc[0], p[i], atol=1e-9)
                np.testing.assert_allclose(arc[-1], p[i + 1], atol=1e-9)
                r = [np.linalg.norm(a - b) for a, b in zip(arc, arc[1:])]
                self.assertLess(max(r) - min(r), 1e-9)    # evenly along a circle
                out = arc[1] - arc[0]
                cos = out @ heading / np.linalg.norm(out) / np.linalg.norm(heading)
                self.assertGreater(cos, 0.99, f'seed {seed} arc {i}')
                heading = arc[-1] - arc[-2]

    def test_point_array_fast_path_matches(self):
        pts = np.random.default_rng(1).random((3, 20))
        cloud = up(C3, *pts)
        fast = draw(C3, cloud, conformal=True)
        slow = [p for x in cloud for p in draw(C3, x, conformal=True)]
        self.assertEqual([p.kind for p in fast], ['cloud'])
        np.testing.assert_allclose(fast[0].pts, [p.pts[0] for p in slow])
        np.testing.assert_allclose(fast[0].pts, pts.T, atol=1e-9)
        spheres = cloud - 0.1 * inf(C3)
        self.assertIsNone(Model(C3, ga_graph._options({})).point_array(spheres))


class Vec:
    def __init__(self, x=0, y=0, z=0): self.x, self.y, self.z = x, y, z


class FakeActor:
    def __init__(self, loc): self.loc, self.dead = loc, False
    def get_actor_location(self): return Vec(self.loc.x, self.loc.y, self.loc.z)
    def set_actor_location(self, v): self.loc = v
    def actor_destroy(self): self.dead = True
    def get_name(self): return 'cell'
    def get_actor_scale(self): return 1.0
    def set_actor_scale(self, s): self.scale = s
    axes = np.eye(3)


class FakeFactory(ga_graph._Placed):
    def __init__(self):
        self.origin, self._spawned = Vec(100, 0, 0), []

    def _add(self, p):
        a = FakeActor(Vec(p.x + self.origin.x, p.y + self.origin.y, p.z + self.origin.z))
        self._spawned.append(a)
        return a

    def spawn_text(self, p, t, size, color):
        a = self._add(p)
        a.text = t
        return a

    def destroy_all(self):
        for a in self._spawned:
            a.dead = True
        self._spawned.clear()


class FakeComponent:
    """Counts what _Sections asks of a ProceduralMeshComponent."""
    def __init__(self): self.created, self.updated, self.cleared = [], [], []
    def CreateMeshSection_LinearColor(self, i, v, *a): self.created.append((i, len(v)))
    def UpdateMeshSection(self, i, v, *a): self.updated.append((i, len(v)))
    def ClearMeshSection(self, i): self.cleared.append(i)


class FakeSections(ga_graph._Sections):
    """The real logic over a fake component; looks: what make_mid was asked for."""
    def __init__(self, factory):
        super().__init__(factory)
        self.looks, self.groups, self.built = {}, {}, {}

    def _spawn(self):
        self.actor, self.comp = self.factory._add(Vec()), FakeComponent()
        self.factory.root = self.actor

    def clouds(self, groups):
        """Instances need Unreal: only what would be drawn is kept."""
        self.cloud = groups

    def update(self, groups):
        from ue_math import plot_components as pc
        self.groups = {look: key for look, (key, _) in groups.items()}
        def kept(look, build):
            def f():
                self.built[look] = build()
                return self.built[look]
            return f
        groups = {look: (key, kept(look, build)) for look, (key, build) in groups.items()}
        saved = pc.make_mid, pc.SectionMesh._vectors
        def make_mid(comp, i, color, opacity):
            self.looks[i] = color, opacity
            return types.SimpleNamespace(set_material_scalar_parameter=lambda k, v: None)
        pc.make_mid = make_mid
        pc.SectionMesh._vectors = staticmethod(lambda v, n, uv: (list(v), list(n), list(uv)))
        try:
            return super().update(groups)
        finally:
            pc.make_mid, pc.SectionMesh._vectors = saved[0], staticmethod(saved[1])


class FakeView(UnrealGraph):
    def _set_text(self, actor, text):
        actor.text = text

    def _make_sections(self):
        return FakeSections(self.factory)

    TEXT_EVERY = 0.0

    def _color_text(self, actor, color):
        actor.color = color

    def _set_axes(self, actor, m):
        actor.axes = m

    def _make_button(self):
        """button=True: a sphere without sphere_buttons; colour: the state shown"""
        self.button = types.SimpleNamespace(uobject=FakeActor(Vec()), color=None)
        self._color_button()
        return self.button

    def _color_button(self):
        if self.button is not None:
            self.button.color = self.state

    def _drop_button(self):
        if self.button is not None:
            self.button.uobject.dead = True
        self.button = None

    def _make_factory(self):
        self._FVector = Vec
        self.removed = []
        self._ue = types.SimpleNamespace(
            add_ticker=lambda fn, dt: object(), remove_ticker=self.removed.append)
        return FakeFactory()


class View(unittest.TestCase):
    def setUp(self):
        self.tools = types.SimpleNamespace(tickers=[])
        self.saved = {n: sys.modules.get(n) for n in ('unreal_engine_tools', 'unreal_engine')}
        sys.modules['unreal_engine_tools'] = self.tools
        sys.modules['unreal_engine'] = None

    def tearDown(self):
        for n, m in self.saved.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m

    def view(self, alg, *subjects, **kw):
        return FakeView(algebra=alg, raw_subjects=subjects, options=kw)

    def test_kingdon_graph_method(self):
        g = P2.graph(pt2(0, 0), graph_widget=FakeView, grid=True)
        self.assertIsInstance(g, FakeView)
        self.assertEqual(g.errors, [])

    def test_drag_updates_mv_and_dependents(self):
        for alg, A, B, kw in (
                (P2, pt2(0, 0), pt2(1, 0), {}),
                (P3, pt3(0, 0, 0), pt3(1, 0, 0), {}),
                (C2, up(C2, 0, 0), up(C2, 1, 0), {'conformal': True}),
                (C3, up(C3, 0, 0, 0), up(C3, 1, 0, 0), {})):
            g = self.view(alg, A, B, lambda: [A, B], A, **kw)
            self.assertIsNotNone(g._ticker)
            g._drag_to(g._pool['point'][1], g_at(g, (1.5, 0.5, 0)))
            np.testing.assert_allclose(g.model.position(B), [1.5, .5, 0], atol=1e-9)
            seg = [p for p in g.prims if p.kind == 'segment'][0]
            np.testing.assert_allclose(seg.pts[1], [1.5, .5, 0], atol=1e-9)

    def test_2d_point_stays_in_plane(self):
        A = pt2(0, 0)
        g = self.view(P2, A)
        slot = g._pool['point'][0]
        g._drag_to(slot, g_at(g, (.2, 0, .7)))
        np.testing.assert_allclose(g.point_at(slot), g_at(g, (.2, 0, 0)))

    def test_function_results_are_not_draggable(self):
        g = self.view(P2, lambda: pt2(0, 0), 0xFF)
        self.assertIsNone(g._ticker)

    # the sphere of an animated graph (button=True)

    def played(self, example, **kw):
        clock = ga_graph.PlayClock()
        alg, subjects, opts = example(clock=clock, **kw)
        g = self.view(alg, *subjects, **{**opts, 'button': True, 'clock': clock})
        refreshes = []
        real = g.refresh
        g.refresh = lambda: (refreshes.append(1), real())[1]
        return g, clock, refreshes

    def test_still_until_the_sphere_is_clicked(self):
        g, clock, refreshes = self.played(ga_graph.pga3d_rigid_body)
        motor = g.subjects[0].state[0]
        self.assertEqual((g.state, g.button.color), ('ready', 'ready'))
        for _ in range(10):
            g._tick(1 / 30)
        self.assertEqual((clock(), refreshes), (0.0, []))   # not drawn again either
        self.assertIs(g.subjects[0].state[0], motor)
        g.click()
        self.assertEqual((g.state, g.button.color), ('playing', 'playing'))
        for _ in range(10):
            g._tick(1 / 30)
        self.assertAlmostEqual(clock(), 10 / 30)
        self.assertEqual(len(refreshes), 10)
        self.assertIsNot(g.subjects[0].state[0], motor)       # the body moved
        g.click()
        self.assertEqual((g.state, g.button.color), ('paused', 'paused'))
        g._tick(1 / 30)
        self.assertAlmostEqual(clock(), 10 / 30)
        g.click()
        self.assertEqual(g.state, 'playing')
        g._tick(5.0)                                          # a hitch isn't a jump
        self.assertAlmostEqual(clock(), 10 / 30 + ga_graph.PlayClock.MAX_STEP)

    def test_sphere_sits_outside_the_ball_and_follows(self):
        g, _, _ = self.played(ga_graph.pga3d_rigid_body)
        centre, radius = g._ball()
        at = lambda: np.array([g.button.uobject.loc.x, g.button.uobject.loc.y,
                               g.button.uobject.loc.z])
        off = at() - centre
        self.assertGreater(np.linalg.norm(off), radius)
        self.assertLess(off[1], 0)                            # left, seen along +X
        self.assertLess(off[2], 0)                            # and low
        g.factory.root.set_actor_location(Vec(100, 500, 0))
        g._tick(1 / 30)
        np.testing.assert_allclose(at() - g._ball()[0], off)
        button = g.button
        g.clear()
        self.assertTrue(button.uobject.dead)

    def test_only_animated_graphs_get_a_sphere(self):
        g = self.view(P3, pt3(0, 0, 0), button=True)
        self.assertIsNone(g.button)

    def test_reflections_resume_with_the_next_one(self):
        g, clock, _ = self.played(ga_graph.cga3d_reflections, n=40)
        label = lambda: [p.text for p in g.prims if p.kind == 'text'][0]
        self.assertEqual(label(), 'identity')
        g.click()                                             # starts it
        self.assertEqual((g.state, label()), ('playing', 'identity'))
        g.click()                                             # pauses it
        self.assertEqual((g.state, label()), ('paused', 'identity'))
        g.click()                                             # the next one plays
        self.assertEqual((g.state, label()), ('playing', 'reflection in a sphere'))
        for _ in range(len(ga_graph.REFLECTIONS) - 2):
            g.click()
            g.click()
        self.assertEqual((g.state, label()), ('playing', 'reflection in a point'))
        g.click()
        g.click()
        self.assertEqual((g.state, label()), ('playing', 'identity'))

    def test_the_identity_moves_too(self):
        """Its points stay put, as their images are themselves: they grow and
        shrink instead (ganja's fade)."""
        g, clock, _ = self.played(ga_graph.cga3d_reflections, reflection='identity',
                                  n=40)
        g.click()
        (look, (at, radii)), = g._sections.cloud.items()
        self.assertAlmostEqual(look[1], 0.25)                 # opacity
        self.assertTrue((radii >= 0).all() and (radii <= g._radius(g.prims[-1])).all())
        g._tick(0.2)
        (_, (later, grown)), = g._sections.cloud.items()
        np.testing.assert_allclose(later, at, atol=1e-6)
        self.assertGreater(np.abs(grown - radii).max(), 0.5)  # UU

    def test_show_holds_animated_examples(self):
        g = ga_graph.show('pga3d_rigid_body')
        self.assertIsInstance(g.opts['clock'], ga_graph.PlayClock)
        self.assertEqual((g.opts['button'], g.state), (True, 'ready'))
        g = ga_graph.show('pga3d_rigid_body', button=False)
        self.assertIsNone(g.opts['clock'])
        self.assertEqual(g.state, 'playing')
        g = ga_graph.show('pga3d_points_and_lines')
        self.assertFalse(g.opts['button'])

    def test_points_made_anew_are_not_draggable(self):
        B = pt2(1, 0)
        g = self.view(P2, lambda: [pt2(0, 0), B])
        self.assertEqual([s['mv'] is not None for s in g._pool['point']], [False, True])

    # A viewer at -X looks along +X; graphs face it, the origin at (100, 0, 0).

    def aim(self, g, mouse, math_point, down, eye=(-700., 0., 0.)):
        eye = np.array(eye)
        target = np.array([getattr(g_loc(g, math_point), c) for c in 'xyz'])
        d = target - eye
        mouse.update([g], eye, d / np.linalg.norm(d), np.array([1., 0, 0]), down)

    def test_mouse_drags_points(self):
        for alg, A, B, kw in (
                (P2, pt2(0, 0), pt2(1, 0), {}),
                (P3, pt3(0, 0, 0), pt3(1, 0, 0), {}),
                (C3, up(C3, 0, 0, 0), up(C3, 1, 0, 0), {})):
            g = self.view(alg, A, B, lambda: [A, B], A, **kw)
            m = ga_graph.Mouse()
            self.aim(g, m, (1, 0, 0), False)
            self.assertIs(m.hover[1]['mv'], B)
            self.aim(g, m, (1, 0, 0), True)
            self.aim(g, m, (1.5, .5, 0), True)
            np.testing.assert_allclose(g.model.position(B), [1.5, .5, 0], atol=1e-6)
            seg = [p for p in g.prims if p.kind == 'segment'][0]
            np.testing.assert_allclose(seg.pts[1], [1.5, .5, 0], atol=1e-6)
            self.aim(g, m, (0, 1, 0), False)               # let go
            self.aim(g, m, (0, 1.5, 0), False)
            np.testing.assert_allclose(g.model.position(B), [1.5, .5, 0], atol=1e-6)

    def test_points_without_a_coordinate_drag_in_their_plane(self):
        """kingdon can't add a key in place: a 3D point made without e3 stays
        at z = 0, and the mouse drags it along that plane."""
        flat = lambda x, y: P3.vector(e0=1, e1=x, e2=y).dual()
        for alg, A, B, at in (
                (P3, pt3(0, 0, 0), flat(1, 0), (1.5, .5, 0)),
                (C3, up(C3, 0, 0, 0), C3.vector(e1=1, e2=0, e4=0, e5=1), (1.5, .5, 0))):
            g = self.view(alg, A, B, lambda: [A, B], A)
            self.assertTrue(g.model.is_draggable(B))
            m = ga_graph.Mouse()
            self.aim(g, m, (1, 0, 0), True)
            self.assertIs(m.held[1]['mv'], B)
            self.aim(g, m, at, True)
            np.testing.assert_allclose(g.model.position(B), at, atol=1e-6)
            g.model.move_point(B, np.array([.2, .3, .9]))        # off its plane
            np.testing.assert_allclose(g.model.position(B), [.2, .3, 0], atol=1e-9)
        ideal = P3.vector(e1=1, e2=1).dual()                   # no weight: not a point
        self.assertFalse(self.view(P3, lambda: [ideal]).model.is_draggable(ideal))

    def test_circular_spline_points_drag(self):
        alg, subjects, opts = ga_graph.pga3d_circular_spline(seed=2)
        g = self.view(alg, *subjects, **opts)
        held = [s['mv'] for s in g._pool['point'] if s['mv'] is not None]
        want = subjects[0].points + [subjects[0].seed]
        self.assertEqual(len(held), len(want))
        self.assertTrue(all(any(h is w for h in held) for w in want))
        p2 = subjects[0].points[2]
        before = [p.pts.copy() for p in g.prims if p.kind == 'segment']
        m = ga_graph.Mouse()
        self.aim(g, m, g.model.position(p2), True)
        self.aim(g, m, (.1, -.4, 0), True)
        np.testing.assert_allclose(g.model.position(p2), [.1, -.4, 0], atol=1e-6)
        after = [p.pts for p in g.prims if p.kind == 'segment']
        self.assertFalse(all(np.allclose(a, b) for a, b in zip(before, after)))

    def shift_world(self, g, *d):
        """What UWorld::SetNewWorldOrigin does"""
        for a in g.factory._spawned:
            a.loc = Vec(a.loc.x - d[0], a.loc.y - d[1], a.loc.z - d[2])

    def test_recentred_world_moves_nothing(self):
        """Cesium moves the world's origin to a camera that is far away."""
        for name, make in ga_graph.EXAMPLES.items():
            alg, subjects, opts = make()
            if 'clock' in inspect.signature(make).parameters:   # animated: hold still
                alg, subjects, opts = make(clock=lambda: 1.2)
            g = self.view(alg, *subjects, **opts)
            before = [a.loc for a in g.factory._spawned]
            slots = [s for s in g._pool['point'] if s['mv'] is not None]
            pts, made = [g.model.position(s['mv']) for s in slots], len(g._sections.comp.created)
            shift = np.zeros(3)
            for d in (100, 43000, -300), (7, -11, 13), (0, 500, 0):
                self.shift_world(g, *d)
                shift += d
                g._tick(1)
            self.assertEqual(g.factory.origin.y, -shift[1])
            for a, was in zip([a.loc for a in g.factory._spawned], before):
                np.testing.assert_allclose([a.x, a.y, a.z],
                                           np.array([was.x, was.y, was.z]) - shift, atol=1e-5)
            for s, was in zip(slots, pts):
                np.testing.assert_allclose(g.model.position(s['mv']), was)
            self.assertEqual(g._sections.comp.updated, [])
            self.assertEqual(len(g._sections.comp.created), made)

    def test_moved_actor_takes_the_labels_along(self):
        g = self.view(P3, pt3(1, 0, 0), 'x')
        label = g._pool['text'][0]['actor']
        was = label.loc
        root = g._mesh_actor
        root.loc = Vec(root.loc.x, root.loc.y + 70, root.loc.z)        # gizmo
        g._tick(0)
        self.assertAlmostEqual(label.loc.y, was.y + 70)

    def test_redraw_after_recentring(self):
        """refresh() alone, as for a graph that isn't live"""
        x = [0.]
        g = self.view(P3, lambda: pt3(x[0], 0, 0), 'x')
        self.shift_world(g, 0, 43000, 0)
        x[0] = 1.
        g.refresh()
        self.assertAlmostEqual(g.point_at(g._pool['point'][0])[1], 100 - 43000)
        self.assertAlmostEqual(g._pool['text'][0]['actor'].loc.y, 106 - 43000)

    def test_one_actor_has_all_geometry(self):
        for name, make in ga_graph.EXAMPLES.items():
            alg, subjects, opts = make()
            if name == 'pga3d_distances_and_angles':     # not when a segment is a point
                alg, subjects, opts = make(clock=lambda: 1.2)
            g = self.view(alg, *subjects, **opts)
            labels = [s['actor'] for s in g._pool['text']]
            self.assertEqual(g.factory._spawned, [g._mesh_actor] + labels)
            drawn = sum(len(k) for k in g._sections.groups.values())
            self.assertEqual(drawn, sum(p.kind not in ('text', 'cloud') for p in g.prims))
            # clouds: instances, in components of the same actor
            clouds = getattr(g._sections, 'cloud', {})
            self.assertEqual(sum(len(c) for c, _ in clouds.values()),
                             sum(len(p.pts) for p in g.prims if p.kind == 'cloud'))

    def test_recentring_while_dragging(self):
        A = pt3(0, 0, 0)
        g, m = self.view(P3, A), ga_graph.Mouse()
        saved, ga_graph.MOUSE = ga_graph.MOUSE, m
        try:
            self.aim(g, m, (0, 0, 0), False)
            self.aim(g, m, (0, 0, 0), True)
            self.shift_world(g, 0, 43000, 0)
            g._tick(0)
            eye = (-700., -43000., 0.)
            self.aim(g, m, (0, 0, 0), True, eye)
            np.testing.assert_allclose(g.model.position(A), [0, 0, 0], atol=1e-6)
            self.aim(g, m, (.5, 0, 0), True, eye)
            np.testing.assert_allclose(g.model.position(A), [.5, 0, 0], atol=1e-6)
        finally:
            ga_graph.MOUSE = saved

    def test_mouse_keeps_the_grip(self):
        """Grabbing a point off centre doesn't make it jump."""
        A = pt3(0, 0, 0)
        g, m = self.view(P3, A), ga_graph.Mouse()
        self.aim(g, m, (.02, 0, 0), False)
        self.aim(g, m, (.02, 0, 0), True)
        self.aim(g, m, (.52, 0, 0), True)
        np.testing.assert_allclose(g.model.position(A), [.5, 0, 0], atol=1e-6)

    def test_mouse_needs_to_press_on_a_point(self):
        A = pt3(0, 0, 0)
        g, m = self.view(P3, A), ga_graph.Mouse()
        self.aim(g, m, (1, 1, 0), True)                    # pressed elsewhere ...
        self.aim(g, m, (0, 0, 0), True)                    # ... then moved over it
        self.aim(g, m, (.5, 0, 0), True)
        np.testing.assert_allclose(g.model.position(A), [0, 0, 0])

    def test_mouse_ignores_points_behind_the_viewer(self):
        g, m = self.view(P3, pt3(0, 0, 0)), ga_graph.Mouse()
        m.update([g], np.array([900., 0, 0]), np.array([1., 0, 0]),
                 np.array([1., 0, 0]), False)
        self.assertIsNone(m.hover)

    def test_mouse_2d_stays_in_plane_at_an_angle(self):
        A = pt2(0, 0)
        g, m = self.view(P2, A), ga_graph.Mouse()
        eye = (-500., -400., 100.)
        self.aim(g, m, (0, 0, 0), False, eye)
        self.aim(g, m, (0, 0, 0), True, eye)
        self.aim(g, m, (1, .5, 0), True, eye)
        np.testing.assert_allclose(g.model.position(A), [1, .5, 0], atol=1e-6)

    def test_mouse_with_turned_graph(self):
        A = pt3(0, 0, 0)
        g, m = self.view(P3, A, h=.6, p=-.15), ga_graph.Mouse()
        self.aim(g, m, (0, 0, 0), False)
        self.aim(g, m, (0, 0, 0), True)
        self.aim(g, m, (.5, .25, 0), True)
        np.testing.assert_allclose(g.point_at(g._pool['point'][0]), g_at(g, (.5, .25, 0)),
                                   atol=1e-4)

    def test_point_under_the_mouse_grows(self):
        g, m = self.view(P3, pt3(0, 0, 0)), ga_graph.Mouse()
        size = lambda: np.ptp(list(g._sections.built.values())[0][0], axis=0).max()
        small = size()
        self.aim(g, m, (0, 0, 0), False)
        self.assertAlmostEqual(size(), small * m.GROW, 5)
        self.aim(g, m, (1, 1, 0), False)
        self.assertAlmostEqual(size(), small, 5)

    def test_mouse_survives_a_shrinking_graph(self):
        pts = [pt2(0, 0), pt2(1, 0)]
        g, m = self.view(P2, lambda: list(pts)), ga_graph.Mouse()
        self.aim(g, m, (1, 0, 0), False)
        self.aim(g, m, (1, 0, 0), True)
        pts.pop()
        g.refresh()
        self.aim(g, m, (1, 1, 0), True)
        self.assertIsNone(m.held)

    # turning

    def test_drag_beside_a_point_turns_the_graph(self):
        for alg, A, kw in ((P3, pt3(0, 0, 1), {}), (C3, up(C3, 0, 0, 1), {}),
                           (V3, V3.vector([0, 0, 1]), {}),
                           (P3, pt3(0, 0, 1), {'orientation': 'ground'})):
            g, m = self.view(alg, A, **kw), ga_graph.Mouse()
            m.TURNS = True
            self.aim_world(g, m, (0, 60, 60), True)
            self.assertIs(m.turning, g)
            self.aim_world(g, m, (0, 100, 60), True)
            self.assertFalse(np.allclose(g.model.turn, np.eye(3)))
            self.assertAlmostEqual(np.linalg.det(g.model.turn), 1)
            # the point's multivector is untouched, only the view turned
            if alg is not V3:
                np.testing.assert_allclose(g.model.position(A), [0, 0, 1], atol=1e-9)
            turned = g.model.turn.copy()
            self.aim_world(g, m, (0, 0, 0), False)
            self.aim_world(g, m, (0, 100, 0), False)
            np.testing.assert_array_equal(g.model.turn, turned)

    def test_a_press_on_a_sphere_is_its_click_only(self):
        g, m = self.view(P3, pt3(0, 0, 1)), ga_graph.Mouse()
        m.TURNS = True
        o, eye = g.factory.origin, np.array([-700., 0, 0])
        d = np.array([o.x, o.y + 60, o.z + 60]) - eye
        d /= np.linalg.norm(d)
        m.update([g], eye, d, np.array([1., 0, 0]), True, busy=True)
        self.assertIsNone(m.turning)
        m.update([g], eye, d, np.array([1., 0, 0]), True)      # still the same press
        self.assertIsNone(m.turning)

    def aim_world(self, g, mouse, offset, down, eye=(-700., 0., 0.), forward=(1., 0, 0)):
        o = g.factory.origin
        d = np.array([o.x, o.y, o.z], float) + offset - eye
        mouse.update([g], np.array(eye), d / np.linalg.norm(d), np.array(forward), down)

    def drag(self, g, start, end, **kw):
        m = ga_graph.Mouse()
        m.TURNS = True
        self.aim_world(g, m, start, True, **kw)
        self.aim_world(g, m, end, True, **kw)
        self.aim_world(g, m, end, False, **kw)

    def test_near_side_follows_the_mouse(self):
        """From any side: dragging right / up moves what faces you right / up."""
        for orientation in ('wall', 'ground'):
            for eye, fwd in (((-700., 0, 0), (1., 0, 0)), ((900., 0, 0), (-1., 0, 0)),
                             ((100., 800., 0), (0, -1., 0)), ((100., -800., 0), (0, 1., 0))):
                fwd = np.array(fwd, float)
                right, upv = np.cross([0, 0, 1.], fwd), np.array([0, 0, 1.])
                for move in (right, upv):
                    g = self.view(P3, pt3(0, 0, 0), orientation=orientation)
                    near = ga_graph._ORIENT[orientation].T @ -fwd       # math
                    start = 60 * right + 60 * upv
                    self.drag(g, start, start + 30 * move, eye=eye, forward=tuple(fwd))
                    now = ga_graph._ORIENT[orientation] @ (g.model.turn @ near)
                    self.assertGreater(now @ move, .1, (orientation, eye, move))
                    other = upv if move is right else right
                    self.assertAlmostEqual(now @ other, 0, 2)

    def test_turning_goes_around_the_centre(self):
        g = self.view(P3, pt3(1, 0, 0), pt3(0, 0, 0), 'x')
        g.rotate(math.pi / 2, 0)
        np.testing.assert_allclose([p.pts[0] for p in g.prims if p.kind == 'point'],
                                   [[0, 0, -1], [0, 0, 0]], atol=1e-9)

    def test_turning_rotates_the_mesh_actor(self):
        tri = [pt3(0, 0, 0), pt3(1, 0, 0), pt3(0, 1, 0)]
        g = self.view(P3, 0xFF, tri)
        actor = g._mesh_actor
        g.rotate(.4, .3)
        g.rotate(-.1, .5)
        self.assertIs(g._mesh_actor, actor)
        self.assertEqual(len(g._sections.comp.created), 1)
        self.assertEqual(g._sections.comp.updated, [])
        p = [p for p in g.prims if p.kind == 'mesh'][0]
        unturned = p.raw @ ga_graph._ORIENT['wall'].T
        np.testing.assert_allclose(unturned @ actor.axes.T,
                                   p.pts @ ga_graph._ORIENT['wall'].T, atol=1e-9)
        self.assertAlmostEqual(np.linalg.det(actor.axes), 1)

    def test_rebuilt_mesh_keeps_the_turn(self):
        s = [1.0]
        g = self.view(P3, lambda: [0xFF, [pt3(0, 0, 0), pt3(s[0], 0, 0), pt3(0, 1, 0)]],
                      animate=True)
        g.rotate(.4, .3)
        axes = g._mesh_actor.axes
        s[0] = 2.0
        g._tick(1)
        self.assertEqual(len(g._sections.comp.updated), 1)
        np.testing.assert_allclose(g._mesh_actor.axes, axes)

    def test_points_drag_in_a_turned_graph(self):
        for alg, A in ((P3, pt3(0, 0, 0)), (C3, up(C3, 0, 0, 0))):
            g, m = self.view(alg, A, h=.2), ga_graph.Mouse()
            g.rotate(.7, -.4)
            self.aim_world(g, m, (0, 0, 0), True)
            self.assertIsNone(m.turning)
            self.aim_world(g, m, (0, 50, 25), True)
            np.testing.assert_allclose(g.point_at(g._pool['point'][0]) - g._origin(),
                                       [0, 50, 25], atol=1e-4)

    def test_turn_composes_with_an_animated_camera(self):
        alg, subjects, opts = ga_graph.pga3d_distances_and_angles(clock=lambda: 1.2)
        g = self.view(alg, *subjects, **opts)
        before = [p.pts.copy() for p in g.prims if p.kind == 'point']
        g.rotate(.5, .2)
        g._tick(1)
        for a, p in zip(before, [p for p in g.prims if p.kind == 'point']):
            np.testing.assert_allclose(p.pts, a @ g.model.turn.T, atol=1e-9)

    def test_titles_do_not_turn(self):
        g = self.view(P3, 'title', pt3(1, 0, 0))
        at = g.prims[0].pts.copy()
        g.rotate(.5, .5)
        np.testing.assert_array_equal(g.prims[0].pts, at)

    def test_3d_graphs_turn_by_default(self):
        g, m = self.view(P3, pt3(0, 0, 1)), ga_graph.Mouse()
        self.aim_world(g, m, (0, 60, 60), True)
        self.aim_world(g, m, (0, 100, 60), True)
        self.assertIs(m.turning, g)
        self.assertFalse(np.allclose(g.model.turn, np.eye(3)))

    def test_graphs_do_not_move_when_turning_is_off(self):
        g, m = self.view(P3, pt3(0, 0, 1)), ga_graph.Mouse()
        m.TURNS = False
        self.aim_world(g, m, (0, 60, 60), True)
        self.aim_world(g, m, (0, 100, 60), True)
        self.assertIsNone(m.turning)
        np.testing.assert_array_equal(g.model.turn, np.eye(3))

    def test_2d_graphs_do_not_turn(self):
        g, m = self.view(P2, pt2(0, 0)), ga_graph.Mouse()
        self.aim_world(g, m, (0, 60, 60), True)
        self.assertIsNone(m.turning)

    def test_no_turning_past_or_inside_the_graph(self):
        g, m = self.view(P3, pt3(0, 0, 0)), ga_graph.Mouse()
        self.aim_world(g, m, (0, 500, 0), True)
        self.assertIsNone(m.turning)
        m = ga_graph.Mouse()
        self.aim_world(g, m, (0, 60, 60), True, eye=(90., 0, 0))
        self.assertIsNone(m.turning)

    def test_turn_survives_update_and_resets(self):
        g = self.view(P3, pt3(1, 0, 0))
        g.rotate(.5, 0)
        turn = g.model.turn
        g.update(pt3(0, 1, 0), lineWidth=2)
        np.testing.assert_array_equal(g.model.turn, turn)
        g.reset_rotation()
        np.testing.assert_array_equal(g.model.turn, np.eye(3))

    def test_3d_graph_without_points_is_live(self):
        self.assertIsNotNone(self.view(P3, P3.vector(e1=1))._ticker)

    def test_animation_rate(self):
        n = [0]
        def scene():
            n[0] += 1
            return [pt2(0, 0)]
        g = self.view(P2, scene, animate=True, fps=30)
        n[0] = 0
        for _ in range(120):
            g._tick(1 / 120)
        self.assertTrue(28 <= n[0] <= 31, n[0])

    def test_sphere_has_an_outline(self):
        pr = draw(C3, 0xE0FFFFFF, up(C3, 1, 0, 0) ^ up(C3, -1, 0, 0) ^
                  up(C3, 0, 1, 0) ^ up(C3, 0, 0, 1))
        self.assertEqual([(p.kind, p.opacity) for p in pr],
                         [('mesh', 0.45)] + [('polyline', 1.0)] * 3)
        for p in pr:
            np.testing.assert_allclose(np.linalg.norm(p.pts, axis=1), 1, atol=1e-6)
        self.assertEqual(pr[0].color, (1, 1, 1))             # a white ball's outline
        self.assertTrue(all(p.color[0] < .5 for p in pr[1:]))        # shows on white

    def test_animation_reuses_actors(self):
        t = [0.0]
        g = self.view(P3, lambda: [pt3(t[0], 0, 0), 'p'], animate=True)
        before = list(g.factory._spawned)
        t[0] = 1.0
        g._tick(1)
        self.assertEqual(before, g.factory._spawned)
        np.testing.assert_allclose(g.point_at(g._pool['point'][0]), [100, 100, 0])

    def test_shrinking_scene_removes_actors(self):
        n = [5]
        g = self.view(P2, lambda: [x for i in range(n[0]) for x in (pt2(i, 0), 'x')],
                      animate=True)
        n[0] = 2
        g._tick(1)
        self.assertEqual(len(g.factory._spawned), 1 + 2)
        self.assertEqual(len(g._pool['point']), 2)

    def test_mesh_rebuilt_only_on_change(self):
        s = [1.0]
        g = self.view(P2, lambda: [0xFF, [pt2(0, 0), pt2(s[0], 0), pt2(0, 1)]], animate=True)
        g._tick(1)
        old, comp = g._mesh_actor, g._sections.comp
        self.assertEqual((comp.created, comp.updated), ([(0, 3)], []))
        for k in range(50):
            s[0] = 2.0 + k
            g._tick(1)
        # one actor for good, its section moved, nothing made anew
        self.assertIs(g._mesh_actor, old)
        self.assertEqual((comp.created, len(comp.updated)), ([(0, 3)], 50))
        self.assertEqual(g.factory._spawned, [old])
        self.assertFalse(old.dead)

    def test_animated_example_keeps_its_actors(self):
        t = [0.0]
        alg, subjects, opts = ga_graph.pga3d_distances_and_angles(clock=lambda: t[0])
        g = self.view(alg, *subjects, **opts)
        actors, comp = list(g.factory._spawned), g._sections.comp
        made = len(comp.created)
        for k in range(200):
            t[0] = k / 50               # up to 4: before [A, B+E] shrinks to nothing
            g._tick(1)
            self.assertEqual((g.warnings, g.errors), ([], []))
        self.assertEqual(g.factory._spawned, actors)
        # [A, B+E] shrinks to nothing and comes back, nothing else is made anew
        self.assertLess(len(comp.created) - made, 6)
        grid = g._sections.slots[next(
            x for x in g._sections.slots if np.allclose(x[0], ga_graph._linear((.6,) * 3)[:3]))]
        self.assertNotIn(grid, [i for i, _ in comp.updated])     # the camera turns the actor
        texts = [p.text for p in g.prims if p.kind == 'text']
        for text, slot in zip(texts, g._pool['text']):
            self.assertIn(getattr(slot['actor'], 'text', text), texts)
        self.assertTrue(any(hasattr(s['actor'], 'text') for s in g._pool['text']))

    def test_sections_follow_the_subjects(self):
        tri = [pt2(0, 0), pt2(1, 0), pt2(0, 1)]
        quad = tri + [pt2(-1, 0)]
        scene = [[0xFF0000, tri, 0x0000FF, tri]]
        g = self.view(P2, lambda: scene[0], animate=True)
        comp, looks = g._sections.comp, g._sections.looks
        self.assertEqual((looks[0][0], looks[1][0]), ((1, 0, 0), (0, 0, 1)))
        scene[0] = [0xFF0000, quad, 0x00FF00, tri]       # new shape, new colour
        g._tick(1)
        self.assertEqual(comp.created, [(0, 3), (1, 3), (0, 4), (2, 3)])
        self.assertEqual((comp.updated, comp.cleared), ([], [1]))
        self.assertEqual(looks[2][0], (0, 1, 0))
        scene[0] = [0xFF0000, quad]
        g._tick(1)
        self.assertEqual(comp.cleared, [1, 2])
        scene[0] = [0xFF0000, quad, 0x0000FF, tri]
        g._tick(1)
        self.assertEqual(comp.created[-1], (1, 3))       # its old section

    def test_update_to_nothing_clears_the_sections(self):
        g = self.view(P2, [pt2(0, 0), pt2(1, 0), pt2(0, 1)], 0xFF)
        g.update(0xFF)
        self.assertEqual(g._sections.have, {})
        self.assertEqual(g.factory._spawned, [g._mesh_actor])

    def test_failing_tick_stops(self):
        boom = []
        def scene():
            if boom:
                raise RuntimeError('level gone')
            return [pt2(0, 0)]
        g = self.view(P2, scene, animate=True)
        boom.append(1)
        self.assertFalse(g._tick(1))
        self.assertIsNone(g._ticker)
        self.assertEqual(len(g.removed), 1)
        self.assertEqual(self.tools.tickers, [])

    def test_rerun_cell_replaces(self):
        cell = FakeActor(Vec())
        first = self.view(P2, pt2(0, 0), at=cell)
        second = self.view(P2, pt2(1, 0), at=cell)
        self.assertEqual(first.factory._spawned, [])
        self.assertIs(UnrealGraph._by_cell['cell'], second)
        ga_graph.clear_cell(cell)
        self.assertNotIn('cell', UnrealGraph._by_cell)

    def test_orientations_flip_handedness(self):
        for m in ga_graph._ORIENT.values():
            self.assertAlmostEqual(np.linalg.det(m), -1)

    def test_examples_draw_and_tick(self):
        for name, make in ga_graph.EXAMPLES.items():
            with self.subTest(name):
                alg, subjects, opts = make()
                g = self.view(alg, *subjects, **opts)
                self.assertEqual((g.warnings, g.errors), ([], []))
                if g._ticker is not None:
                    self.assertTrue(g._tick(0))

    def test_drag_with_camera(self):
        """What you drop is where it stays, also when the graph is turned."""
        A = pt3(0, 0, 0)
        g = self.view(P3, A, h=.6, p=-.15)
        target = g_at(g, (.3, .4, .5))
        g._drag_to(g._pool['point'][0], target)
        np.testing.assert_allclose(g.point_at(g._pool['point'][0]), target)
        self.assertFalse(np.allclose(g.model.position(A), [.3, .4, .5]))

    def test_points_and_lines_example_is_draggable(self):
        alg, subjects, opts = ga_graph.pga3d_points_and_lines()
        g = self.view(alg, *subjects, **opts)
        before = [p.pts.copy() for p in g.prims if p.kind == 'segment']
        slot = next(s for s in g._pool['point'] if s['mv'] is not None)
        g._drag_to(slot, g_at(g, (.5, .5, .5)))
        after = [p.pts for p in g.prims if p.kind == 'segment']
        self.assertFalse(all(np.allclose(a, b) for a, b in zip(before, after)))

    def test_labels_take_the_current_color(self):
        g = self.view(P2, 0xFF0000, pt2(0, 0), 'a', 0x0000FF, 'b')
        self.assertEqual([s['actor'].color[:3] for s in g._pool['text']],
                         [(1, 0, 0), (0, 0, 1)])

    def test_section_per_colour_and_opacity(self):
        sphere = (up(C3, 1, 0, 0) ^ up(C3, -1, 0, 0) ^ up(C3, 0, 1, 0) ^ up(C3, 0, 0, 1))
        g = self.view(C3, 0xFF0000, up(C3, 0, 0, 0) ^ up(C3, 1, 1, 0) ^ up(C3, 0, 2, 0),
                      0xE0FF0000, sphere, sphere)
        built = g._sections.built
        # opaque red: the circle and the spheres' outlines; translucent: the spheres
        self.assertEqual([x[:2] for x in built], [((1, 0, 0), 1.0), ((1, 0, 0), 0.45)])
        v, _, n, _ = list(built.values())[1]
        np.testing.assert_allclose(np.linalg.norm(v, axis=1), 100, atol=1e-6)     # UU
        self.assertGreater(((v * n).sum(axis=1) > 0).mean(), .99)   # normals point out

    def test_points_and_segments_are_solid(self):
        g = self.view(P3, 0xFF, pt3(1, 0, 0), [pt3(0, 0, 0), pt3(0, 1, 0)])
        (v, t, n, _), = g._sections.built.values()
        near = lambda p, r: np.linalg.norm(v - p, axis=1) < r + 1e-6
        ball = near([0, 100, 0], g._radius(g.prims[0]))
        self.assertGreater(ball.sum(), 30)
        self.assertGreater((((v - [0, 100, 0]) * n).sum(axis=1)[ball] > 0).mean(), .97)  # poles
        rod = v[~ball]
        np.testing.assert_allclose(rod[:, 2].min(), 0, atol=1e-6)
        np.testing.assert_allclose(rod[:, 2].max(), 100, atol=1e-6)
        self.assertLess(np.hypot(rod[:, 0], rod[:, 1]).max(), 1.3)

    def test_scale_is_zoom(self):
        g = self.view(P2, pt2(1, 0), scale=1)
        np.testing.assert_allclose(g.point_at(g._pool['point'][0]), [100, 100, 0])


def g_loc(g, p):
    u, o = g._uu(np.array(p, float)), g.factory.origin
    return Vec(u[0] + o.x, u[1] + o.y, u[2] + o.z)


def g_at(g, p):
    return g._origin() + g._uu(np.array(p, float))


# RENDER TESTS (in Unreal)

SIZE = 768                       # pixels
FOV = 40.0
DISTANCE = 800.0                 # UU; 4 units of graph (400 UU) fill 70 % of it
LOCATION = (0.0, 0.0, 20000.0)   # away from everything else
COMPILE_TIMEOUT = 120.0          # seconds, for the first mesh to show up
SETTLE = 0.5                     # seconds, for glyphs

FINAL, BASE_COLOR = 2, 7         # ESceneCaptureSource
F = SIZE / 2 / math.tan(math.radians(FOV / 2))


def out_dir():
    d = os.path.abspath(os.path.join(ue.get_content_dir(), '..', 'Saved', 'GraphRenders'))
    os.makedirs(d, exist_ok=True)
    return d


def save(img, name):
    from PIL import Image
    Image.fromarray(img).save(os.path.join(out_dir(), name + '.png'))


class Camera:
    """Looks along +X at LOCATION, the way 'wall' graphs face, at a grey wall."""

    def __init__(self, world):
        from unreal_engine.classes import (
            DirectionalLight, KismetRenderingLibrary, SceneCapture2D)
        from ue_math.ue_math_plotter import UnrealActorFactory
        x, y, z = LOCATION
        self.factory = UnrealActorFactory(world, FVector(x, y, z), instanced=False)
        self.actors = []
        for yaw, pitch in ((0, -35), (40, -20), (-40, -20)):
            self.actors.append(world.actor_spawn(
                DirectionalLight, FVector(x, y, z), FRotator(0, pitch, yaw)))
        # Mid grey, so that black and white subjects both show
        self.wall = self.factory.spawn_cylinder(
            FVector(600, 0, 0), FVector(610, 0, 0), 3000.0, (0.2, 0.2, 0.2, 1.0))
        self.rt = KismetRenderingLibrary.CreateRenderTarget2D(world, SIZE, SIZE)
        cap = world.actor_spawn(SceneCapture2D, FVector(x - DISTANCE, y, z), FRotator(0, 0, 0))
        self.actors.append(cap)
        c = self.comp = cap.get_actor_component_by_type(
            ue.find_class('SceneCaptureComponent2D'))
        c.TextureTarget = self.rt
        c.PrimitiveRenderMode = 2          # PRM_UseShowOnlyList
        c.bCaptureEveryFrame = False
        c.bCaptureOnMovement = False
        c.FOVAngle = FOV

    def picture(self, actors, source=FINAL):
        """(SIZE, SIZE, 3) uint8 sRGB of *actors* in front of the wall."""
        self.comp.ShowOnlyActors = [self.wall] + [a for a in actors if a is not None]
        self.comp.CaptureSource = source
        self.comp.CaptureScene()
        raw = np.frombuffer(bytes(self.rt.render_target_get_data()), np.uint8)
        return raw.reshape(SIZE, SIZE, 4)[:, :, 2::-1].copy()

    def mask(self, img, source, threshold=3):
        """Where *img* differs from the bare wall."""
        bare = self.picture([], source)
        return np.abs(img.astype(int) - bare).max(axis=2) > threshold

    def destroy(self):
        self.factory.destroy_all()
        for a in self.actors:
            try:
                a.actor_destroy()
            except Exception:
                pass
        self.actors = []


def project(g, pts):
    """Math points -> (n, 2) pixel x, y; nan where outside the picture."""
    p = np.array([g._uu(q) for q in np.atleast_2d(pts)])
    depth = DISTANCE + p[:, 0]
    xy = np.stack([SIZE / 2 + F * p[:, 1] / depth, SIZE / 2 - F * p[:, 2] / depth], 1)
    bad = (depth < 10) | (xy < 4).any(axis=1) | (xy > SIZE - 4).any(axis=1)
    xy[bad] = np.nan
    return xy


def hit(mask, xy, radius=2):
    """Is there a pixel of *mask* within *radius* of xy?"""
    x, y = int(round(xy[0])), int(round(xy[1]))
    return mask[y - radius:y + radius + 1, x - radius:x + radius + 1].any()


def coverage(mask, xy, radius=2):
    """Fraction of the visible positions xy that are hit; None if none is visible."""
    xy = xy[~np.isnan(xy).any(axis=1)]
    return np.mean([hit(mask, q, radius) for q in xy]) if len(xy) else None


def check_color(img, mask, color, what, problems):
    want = np.round(np.array(color) * 255)
    got = np.median(img[mask], axis=0)
    if np.abs(got - want).max() > 4:
        problems.append(f'{what}: colour {got.astype(int)} instead of {want.astype(int)}')


def check_labels(cam, g, problems):
    """Each label photographed alone: next to its anchor, in exactly its colour."""
    n = 0
    prims = [p for p in g.prims if p.kind == 'text']
    if len(prims) != len(g._pool['text']):
        problems.append(f"{len(g._pool['text'])} label actors for {len(prims)} labels")
    for p, slot in zip(prims, g._pool['text']):
        what = f'label {p.text}'
        xy = project(g, p.pts)
        if np.isnan(xy).all():
            continue
        n += 1
        img = cam.picture([slot['actor']], BASE_COLOR)
        mask = cam.mask(img, BASE_COLOR)
        if not mask.any():
            problems.append(f'{what}: not visible')
            continue
        # glyphs start at the anchor and extend to the right
        ys, xs = np.nonzero(mask)
        size = 0.5 * g._unit * F / DISTANCE * g.opts['fontSize']
        if not (abs(xs.min() - xy[0, 0]) < size and
                ys.min() - size < xy[0, 1] < ys.max() + size):
            problems.append(f'{what}: at x {xs.min()}..{xs.max()} y {ys.min()}..{ys.max()}, '
                            f'anchor {xy[0].round()}')
        check_color(img, mask, p.color, what, problems)
    return n


def check_meshes(cam, g, problems):
    """All geometry is one actor: everything there, points in their colour."""
    parts = [p for p in g.prims if p.kind != 'text']
    if not parts:
        return 0
    img, bare = cam.picture([g._mesh_actor]), cam.picture([])
    mask = cam.mask(img, FINAL, threshold=2)
    base = cam.picture([g._mesh_actor], BASE_COLOR)
    n = 0
    for i, p in enumerate(parts):
        what = f'{p.kind} {i} {tuple(round(c * 255) for c in p.color)}'
        if p.kind == 'point':
            xy = project(g, p.pts)
            if np.isnan(xy).any():
                continue
            n += 1
            x, y = xy[0].round().astype(int)
            if not hit(mask, xy[0], 1):
                problems.append(f'{what}: not drawn')
            else:
                # what is in front of it, a sphere around it included, may hide it
                got = base[y - 1:y + 2, x - 1:x + 2].reshape(-1, 3).astype(int)
                known = np.round(np.array([q.color for q in parts]) * 255)
                if not (np.abs(got[:, None] - known[None]).max(axis=2) <= 6).any():
                    problems.append(f'{what}: colour {base[y, x]}, of nothing drawn')
            continue
        if p.kind == 'mesh':
            xy = project(g, p.pts[p.tris].mean(axis=1))        # triangle centres
        elif len(p.pts) == 2:
            xy = project(g, p.pts[0] + np.linspace(0, 1, 15)[:, None] * (p.pts[1] - p.pts[0]))
        else:
            xy = project(g, p.pts)
        c = coverage(mask, xy)
        if c is None:
            continue
        n += 1
        if p.closed:                       # must be plain to see, not just there
            q = xy[~np.isnan(xy).any(axis=1)].round().astype(int)
            seen = np.abs(img[q[:, 1], q[:, 0]].astype(int) - bare[q[:, 1], q[:, 0]]).max(axis=1)
            if np.median(seen) < 12:
                problems.append(f'{what}: barely visible, differs by {np.median(seen)}')
        if c < (0.95 if p.kind == 'mesh' else 0.4 if p.width < 1 else 0.75):  # thin lines alias
            problems.append(f'{what}: only {c:.0%} drawn')
    return n


def wait(seconds):
    t0 = time.monotonic()
    while time.monotonic() - t0 < seconds:
        yield


def spawn(name):
    alg, subjects, opts = ga_graph.EXAMPLES[name]()
    return graph(alg, *subjects, **{**opts, 'location': FVector(*LOCATION)})


def check(cam, name, report):
    """Generator: one example."""
    g = spawn(name)
    problems = [f'error: {x}' for x in g.errors] + [f'not drawn: {x}' for x in g.warnings]
    try:
        t0 = time.monotonic()
        while g._mesh_actor is not None and time.monotonic() - t0 < COMPILE_TIMEOUT:
            if cam.mask(cam.picture([g._mesh_actor]), FINAL).any():
                break
            yield
        yield from wait(SETTLE)

        if g.opts['animate']:
            before = cam.picture(g.factory._spawned)
            actor, missing, n_pictures, t0 = g._mesh_actor, 0, 0, time.monotonic()
            while time.monotonic() - t0 < 3.0:       # never a frame without it
                n_pictures += 1
                missing += cam.mask(cam.picture([g._mesh_actor]), FINAL).sum() < 1000
                yield
            if missing:
                problems.append(f'animation: mesh missing in {missing} of {n_pictures} pictures')
            if g._mesh_actor is not actor:
                problems.append('animation: the mesh actor was replaced')
            after = cam.picture(g.factory._spawned)
            changed = (np.abs(after.astype(int) - before).max(axis=2) > 10).sum()
            if changed < 200:
                problems.append(f'animation: only {changed} pixels changed in 1 s')
            problems += [f'animation error: {x}' for x in g.errors]
        g.stop()                                   # hold still from here on
        yield from wait(SETTLE)

        save(cam.picture(g.factory._spawned), name)
        n = check_labels(cam, g, problems)
        yield
        n += check_meshes(cam, g, problems)

        slots = [s for s in g._pool['point'] if s['mv'] is not None]
        if slots and not g.opts['animate']:
            before = cam.picture(g.factory._spawned)
            g._drag_to(slots[0], g.point_at(slots[0]) + [0, 30, 20])
            yield from wait(SETTLE)
            img = cam.picture(g.factory._spawned)
            save(img, name + '_dragged')
            changed = (np.abs(img.astype(int) - before).max(axis=2) > 10).sum()
            if changed < 100:
                problems.append(f'drag: only {changed} pixels changed')
            dragged = []
            n += check_labels(cam, g, dragged) + check_meshes(cam, g, dragged)
            problems += ['after drag: ' + x for x in dragged]
        report(name, n, problems)
    finally:
        g.clear()


def check_turning(cam, report):
    """Generator: everything moves together when a graph is turned."""
    problems, n = [], 0
    g = spawn('pga3d_points_and_lines')
    try:
        yield from wait(SETTLE)
        g.stop()
        start, actor = cam.picture(g.factory._spawned), g._mesh_actor
        for yaw, pitch in ((.5, 0), (0, .4), (-1.2, -.9)):
            g.rotate(yaw, pitch)
            yield from wait(SETTLE)
            n += check_labels(cam, g, problems) + check_meshes(cam, g, problems)
        img = cam.picture(g.factory._spawned)
        save(img, 'turned')
        if (np.abs(img.astype(int) - start).max(axis=2) > 10).sum() < 2000:
            problems.append('the picture did not change')
        if g._mesh_actor is not actor:
            problems.append('turning rebuilt the mesh')
        g.reset_rotation()
        yield from wait(SETTLE)
        back = cam.picture(g.factory._spawned)
        off = (np.abs(back.astype(int) - start).max(axis=2) > 40).sum()
        if off > 300:
            problems.append(f'reset_rotation: {off} pixels differ from the start')
    finally:
        g.clear()
    report('turning', n, problems)


def check_recentring(cam, report):
    """Generator: Cesium recentres the world on a far camera. Nothing may move."""
    from unreal_engine.classes import GameplayStatics
    from unreal_engine.structs import IntVector
    from unreal_engine_tools import get_world
    world, problems, n = get_world(), [], 0

    def recentre(x, y, z):
        v = IntVector()
        v.X, v.Y, v.Z = x, y, z
        GameplayStatics.SetWorldOriginLocation(world, v)

    for name in ('cga3d_points_spheres_planes', 'cga3d_project_reject',
                 'pga3d_distances_and_angles'):
        g = spawn(name)
        try:
            yield from wait(SETTLE)
            kept = [s['mv'] for s in g._pool['point'] if s['mv'] is not None]
            was = [g.model.position(m) for m in kept]
            for origin in ((0, 45000, 0), (-800, 45300, 300)):
                recentre(*origin)
                yield from wait(1.0)             # lets animation and drags run
                now = [g.model.position(m) for m in kept]
                off = max([np.abs(a - b).max() for a, b in zip(was, now)] + [0])
                if off > 1e-3:
                    problems.append(f'{name}: points dragged {off:.3g} units')
            live, g.opts['animate'] = g.opts['animate'], False
            yield
            img = cam.picture(g.factory._spawned)
            save(img, 'recentred_' + name)
            n += check_labels(cam, g, problems) + check_meshes(cam, g, problems)
            g.opts['animate'] = live
        finally:
            recentre(0, 0, 0)
            yield from wait(SETTLE)
            g.clear()
    report('recentring', n, problems)


def check_shading(cam, report):
    """Generator: things the examples only show in passing."""
    alg, ni, no, up = ga_graph._cga3d()
    problems, n = [], 0
    shot = lambda *subjects, **kw: graph(alg, *subjects, **{
        'location': FVector(*LOCATION), **kw})

    g = shot(0xFFFFFF, up(1.5) ^ up(-1.5) ^ up(0.0, 1.5), lineWidth=8)    # circle
    try:
        yield from wait(SETTLE)
        img = cam.picture([g._mesh_actor])
        save(img, 'shading_tube')
        mask = cam.mask(img, FINAL)
        n += 1
        # normals inside out: mostly black, with light on the inner rims
        if not mask.any() or np.median(img[mask]) < 120:
            problems.append('tube: dark on the side facing the light')
    finally:
        g.clear()

    for side, h in (('front', 0.0), ('back', math.pi / 2)):     # h turns by 2 h
        plane = up(1.0, -1.0) ^ up(1.0, 1.0) ^ up(-1.0, 0.0) ^ ni
        g = shot(0x80FF0000, plane, h=h)
        try:
            yield from wait(SETTLE)
            img = cam.picture([g._mesh_actor])
            save(img, 'shading_plane_' + side)
            n += 1
            if cam.mask(img, FINAL).sum() < 10000:
                problems.append(f'translucent plane: invisible from the {side}')
            c = img[SIZE // 2, SIZE // 2].astype(int)
            if c[0] - c[1] < 40:
                problems.append(f'translucent plane: not red from the {side}: {c}')
        finally:
            g.clear()
    report('shading', n, problems)


def steps(log):
    """Generator: every example, one step per frame. Returns success."""
    from unreal_engine_tools import get_world
    cam = Camera(get_world())
    failed = []

    def report(name, n, problems):
        log(f'{"FAIL" if problems else "PASS"} {name}: {n} elements checked')
        for p in problems:
            log('    ' + p)
        if problems:
            failed.append(name)

    try:
        for name in ga_graph.EXAMPLES:
            try:
                yield from check(cam, name, report)
            except Exception:
                report(name, 0, [traceback.format_exc()])
            yield
        for extra in (check_shading, check_turning, check_recentring):
            try:
                yield from extra(cam, report)
            except Exception:
                report(extra.__name__, 0, [traceback.format_exc()])
    finally:
        cam.destroy()
    total = len(ga_graph.EXAMPLES) + 3
    log(f'{total - len(failed)} of {total} checks passed, pictures in {out_dir()}')


class RenderTests:
    """PyActor for test-graph-renders.bat: runs everything, then quits."""

    def begin_play(self):
        self.gen, self.frames = None, 0
        self.file = open(os.path.join(out_dir(), 'results.txt'), 'w', encoding='utf8')

    def log(self, text):
        print(text)
        self.file.write(text + '\n')
        self.file.flush()

    def tick(self, dt):
        self.frames += 1
        if self.frames < 10 or self.file.closed:
            return
        try:
            if self.gen is None:
                self.gen = steps(self.log)
            next(self.gen)
            return
        except StopIteration:
            pass
        except Exception:
            self.log('FAIL ' + traceback.format_exc())
        self.file.close()
        self.uobject.quit_game()


def run():
    """Run in the current game world; results go to the log."""
    from unreal_engine_tools import tickers
    gen = steps(print)

    def tick(dt):
        try:
            next(gen)
            return True
        except StopIteration:
            pass
        except Exception:
            print(traceback.format_exc())
        if handle in tickers:
            tickers.remove(handle)
        return False

    handle = ue.add_ticker(tick, 0.0)
    tickers.append(handle)                  # removed by Main.end_play


if __name__ == '__main__':
    unittest.main()
