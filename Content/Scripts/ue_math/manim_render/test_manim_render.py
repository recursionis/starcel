"""
Tests for manim_render. Plain Python, no Unreal, no OpenGL (in Content/Scripts):

    python -m ue_math.manim_render.test_manim_render            about 15 s
    python -m ue_math.manim_render.test_manim_render --scenes   and record all
                                                                examples, 2 min

Playback runs against a fake view: states, timing and what is asked of Unreal
are checked, not that Unreal draws it.
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest

import numpy as np

from ue_math.manim_render import actors, client, compat, stage, worker
from ue_math.manim_render import geometry as geo

TMP = tempfile.mkdtemp(prefix='manim_render_')
compat.install(os.path.join(TMP, 'tmp'))

from manimlib import *                                              # noqa: E402
from manimlib.mobject.boolean_ops import Difference                 # noqa: E402
from ue_math.manim_render.recorder import record_scene              # noqa: E402

SCENES = '--scenes' in sys.argv


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


def actors_of(*mobjects, frame=None, warnings=None):
    """(prims, parts)"""
    return actors.frame_actors(mobjects, CameraFrame() if frame is None else frame,
                               geo.PartCache(), ([] if warnings is None else warnings).append)


def kinds(*mobjects, **kw):
    out = {}
    for p in actors_of(*mobjects, **kw)[0]:
        out[p.kind] = out.get(p.kind, 0) + 1
    return out


def manim(p):
    """UE -> manim coordinates"""
    return np.asarray(p) @ actors.TO_UE / actors.UNIT


def ends(row):
    """Both ends of a cylinder or cone, in manim coordinates."""
    z = client.rotator_matrix(*row[3:6])[:, 2] * row[8] * 50
    return manim(row[0:3] - z), manim(row[0:3] + z)


def area(part):
    v = part.verts[part.tris]
    return np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1).sum() / 2


def read_glb(data):
    """(document, function giving an accessor as an array), checking sizes."""
    magic, version, total = struct.unpack('<4sII', data[:12])
    assert (magic, version, total) == (b'glTF', 2, len(data))
    n, kind = struct.unpack('<I4s', data[12:20])
    assert kind == b'JSON' and n % 4 == 0
    doc = json.loads(data[20:20 + n])
    m, kind = struct.unpack('<I4s', data[20 + n:28 + n])
    blob = data[28 + n:]
    assert kind == b'BIN\0' and len(blob) == m == doc['buffers'][0]['byteLength']

    def array(i):
        a = doc['accessors'][i]
        v = doc['bufferViews'][a['bufferView']]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        dt = np.dtype({5126: '<f4', 5123: '<u2', 5125: '<u4'}[a['componentType']])
        assert v['byteOffset'] % 4 == 0
        assert a['count'] * k * dt.itemsize == v['byteLength']
        assert v['byteOffset'] + v['byteLength'] <= m
        return np.frombuffer(blob, dt, a['count'] * k, v['byteOffset']).reshape(-1, k)
    return doc, array, blob


def check_glb(test, data):
    doc, array, blob = read_glb(data)
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            acc = doc['accessors'][p['attributes']['POSITION']]
            pos = array(p['attributes']['POSITION'])
            test.assertTrue(np.isfinite(pos).all())
            np.testing.assert_allclose(pos.min(axis=0), acc['min'], atol=1e-6)
            np.testing.assert_allclose(pos.max(axis=0), acc['max'], atol=1e-6)
            idx = array(p['indices'])
            test.assertEqual(len(idx) % 3, 0)
            test.assertLess(int(idx.max()), len(pos))
            for name in p['attributes']:
                test.assertEqual(len(array(p['attributes'][name])), len(pos))
    return doc, array, blob


class Shims(unittest.TestCase):

    def test_shapes_construct(self):
        for make in (Square, Circle, Arrow, Dodecahedron, VCube, NumberPlane, Axes):
            self.assertGreater(len(make().get_family()), 0)

    def test_fill_transform_between_different_shapes(self):
        a, b = Square(fill_opacity=1), RegularPolygon(7, fill_opacity=1)
        t = Transform(a, b)
        t.begin()
        for alpha in (0.0, 0.3, 1.0):
            t.interpolate(alpha)
        t.finish()
        np.testing.assert_allclose(a.get_center(), b.get_center(), atol=1e-6)

    def test_gradient_transform_with_more_points(self):
        a = Line().set_stroke([RED, GREEN, BLUE])
        b = VMobject().set_points_as_corners([LEFT, UP, RIGHT, DOWN, LEFT]).set_stroke([RED, BLUE])
        t = Transform(a, b)
        t.begin()
        t.interpolate(0.5)

    def test_text(self):
        self.assertEqual(len(Text('abc')), 3)

    def test_tex_has_one_part_per_glyph(self):
        self.assertEqual([len(p) for p in Tex('a^2', '+', 'b^2')], [2, 1, 2])

    def test_tex_is_typeset_by_ue_math_latex(self):
        for tex in (r'\frac{a}{b}', r'a \over b', r'\int_0^\infty e^{-x^2}\,dx', r'\sqrt{2}',
                    r'\sum_{n=1}^N', r'\left(\frac{1}{2}\right)', r'\text{det}', r'\nabla\times E',
                    r'x \leftarrow y', r'\overline{z}', r'\rightarrow',
                    r'\begin{cases} a & x > 0 \\ b \end{cases}'):     # beyond mathtext
            self.assertGreater(Tex(tex).get_width(), 0.05, tex)
        # an x is 4.3 pt high at 10 pt, times 48 * 0.001
        self.assertAlmostEqual(Tex('x').get_height(), 0.207, delta=0.02)
        self.assertEqual(len(TexText('Hi there').family_members_with_points()), 7)
        unknown = Tex(r'\nosuchcommand').family_members_with_points()[0]
        np.testing.assert_allclose(unknown.data['fill_rgba'][0, :3], [1, 0.19, 0.15],
                                   atol=0.02)                    # red, as spawn_latex

    def test_matrix_brackets(self):
        m = Matrix([['1', '2'], ['3', '4']])
        left, right = m.brackets
        self.assertLess(left.get_x(), m.get_x())
        self.assertGreater(right.get_x(), m.get_x())
        self.assertGreater(left.get_height(), 1)


class Actors(unittest.TestCase):

    def test_line_is_a_cylinder(self):
        line = Line([-2, 1, 0], [3, 2, 1], stroke_width=10)
        prims, parts = actors_of(line)
        self.assertEqual(([p.kind for p in prims], parts), (['cylinder'], []))
        a, b = ends(prims[0].row)
        np.testing.assert_allclose(a, [-2, 1, 0], atol=1e-6)
        np.testing.assert_allclose(b, [3, 2, 1], atol=1e-6)
        self.assertAlmostEqual(prims[0].row[6] * 50, 0.05 * actors.STROKE_SCALE * actors.UNIT)

    def test_square_outline_is_four_cylinders(self):
        self.assertEqual(kinds(Square()), {'cylinder': 4})

    def test_circle_outline_is_splines_on_the_circle(self):
        from ue_math.plot_components import hermite
        prims, _ = actors_of(Circle(radius=2))
        self.assertEqual({p.kind for p in prims}, {'spline'})
        self.assertLess(len(prims), 24)
        for p in prims:
            r = p.row
            pts = manim(hermite(r[0:3], r[3:6], r[6:9], r[9:12], np.linspace(0, 1, 6)))
            np.testing.assert_allclose(np.linalg.norm(pts[:, :2], axis=1), 2, atol=0.02)

    def test_splines_join(self):
        rows = [p.row for p in actors_of(Circle())[0]]
        for a, b in zip(rows, rows[1:]):
            np.testing.assert_allclose(a[6:9], b[0:3], atol=1e-6)
            u, v = a[9:12] / np.linalg.norm(a[9:12]), b[3:6] / np.linalg.norm(b[3:6])
            self.assertGreater(u @ v, 0.99)

    def test_dots_are_spheres(self):
        prims, _ = actors_of(Dot([1, 2, 0], radius=0.2))
        self.assertEqual(prims[0].kind, 'sphere')
        np.testing.assert_allclose(manim(prims[0].row[:3])[:2], [1, 2], atol=1e-6)
        self.assertAlmostEqual(prims[0].row[6] * 50, 0.2 * actors.UNIT)
        self.assertEqual(kinds(DotCloud(np.random.default_rng(0).random((7, 3)))), {'sphere': 7})

    def test_arrow_is_cylinder_and_cone(self):
        prims, _ = actors_of(Arrow(LEFT, RIGHT, buff=0))
        self.assertEqual([p.kind for p in prims], ['cylinder', 'cone'])
        np.testing.assert_allclose(ends(prims[1].row)[1][:2], [1, 0], atol=1e-5)
        np.testing.assert_allclose(ends(prims[0].row)[0][:2], [-1, 0], atol=0.02)

    def test_filled_rectangle_is_a_cube(self):
        m = Rectangle(3, 2, fill_opacity=1, stroke_width=0).rotate(0.5)
        prims, _ = actors_of(m)
        self.assertEqual([p.kind for p in prims], ['cube'])
        np.testing.assert_allclose(sorted(prims[0].row[6:8]), [2, 3], atol=1e-6)
        x = client.rotator_matrix(*prims[0].row[3:6])[:, 0]
        dot = np.abs((m.get_points()[2] - m.get_points()[0]) @ manim(x))
        self.assertTrue(min(abs(dot * 100 - v) for v in (0, 2, 3)) < 1e-4, dot)

    def test_filled_circle_is_a_flat_cylinder(self):
        prims, _ = actors_of(Circle(radius=2, fill_opacity=1, stroke_width=0))
        self.assertEqual([p.kind for p in prims], ['cylinder'])
        np.testing.assert_allclose(prims[0].row[6:9], [4, 4, actors.THIN], atol=1e-6)
        axis = client.rotator_matrix(*prims[0].row[3:6])[:, 2]
        self.assertAlmostEqual(abs(axis[0]), 1)         # faces the viewer, along X

    def test_polygon_is_not_taken_for_a_circle(self):
        for n in (6, 8, 12):
            prims, parts = actors_of(RegularPolygon(n, fill_opacity=1, stroke_width=0))
            self.assertEqual((prims, len(parts)), ([], 1))

    def test_text_glyphs_are_solid(self):
        # Text is extruded from its own outline, as Tex is: never stretched,
        # so it has manim's proportions whatever the font
        t = Text('Hey').scale(1.7).shift(2 * UP)
        prims, parts = actors_of(t)
        self.assertEqual((prims, len(parts)), ([], 3))
        em = 48 * compat.TEXT_EM * 0.0076 * 1.7         # manim units
        for p, glyph in zip(parts, t):
            lo, hi = p.verts.min(axis=0), p.verts.max(axis=0)
            np.testing.assert_allclose(hi[:2] - lo[:2], [glyph.get_width(), glyph.get_height()],
                                       rtol=0.02, atol=0.01 * em)
            self.assertAlmostEqual(hi[2], 0, delta=0.01)    # front where manim draws (+ layering)
            self.assertAlmostEqual(hi[2] - lo[2], 0.18 * em, delta=2e-3)

    def test_tex_glyphs_are_solid(self):
        tex = Tex('x^2+7').scale(2).rotate(0.5, axis=UP)
        prims, parts = actors_of(tex)
        self.assertEqual((prims, len(parts)), ([], 4))
        em = 10 * 0.001 * 48 * 2                      # manim units
        normal = np.array([np.sin(0.5), 0, np.cos(0.5)])
        for p, glyph in zip(parts, tex.family_members_with_points()):
            d = (p.verts - glyph.get_center()) @ normal
            self.assertAlmostEqual(d.max(), 0, delta=1e-6)     # front where manim draws
            self.assertAlmostEqual(-d.min(), 0.18 * em, delta=1e-3)
            v, t = p.verts, p.tris
            face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
            real = np.linalg.norm(face, axis=1) > 1e-12          # not the empty ones
            self.assertTrue(((face * p.normals[t].mean(axis=1)).sum(axis=1)[real] > 0).all())
        a, b = Tex('a').copy(), Tex('b').shift(RIGHT)  # glyphs stay solid when moved
        t = Transform(a, b)
        t.begin()
        t.interpolate(0.5)
        self.assertEqual(len(actors_of(a)[1]), 1)

    def test_text_stays_solid_while_it_transforms(self):
        a, b = Text('S'), Text('T').shift(RIGHT)
        t = Transform(a, b)
        t.begin()
        for alpha in (0.5, 1.0):
            t.interpolate(alpha)
            prims, parts = actors_of(a)
            self.assertEqual((prims, len(parts)), ([], 1))
            self.assertLess(parts[0].verts[:, 2].min(), -0.01)     # it has depth

    def test_clipped_to_the_frame(self):
        prims, _ = actors_of(Line(40 * LEFT, 40 * RIGHT), Circle(radius=5))
        for p in prims:
            pts = ends(p.row) if p.kind == 'cylinder' else (manim(p.row[:3]), manim(p.row[6:9]))
            for q in pts:
                self.assertLessEqual(abs(q[0]), FRAME_WIDTH / 2 + 1e-4)
                self.assertLessEqual(abs(q[1]), FRAME_HEIGHT / 2 + 1e-4)
        _, parts = actors_of(Square(30, fill_opacity=1, stroke_width=0))
        self.assertAlmostEqual(area(parts[0]), FRAME_WIDTH * FRAME_HEIGHT, places=3)

    def test_not_clipped_once_the_camera_moves(self):
        frame = CameraFrame()
        frame.set_euler_angles(phi=1.0)
        prims, _ = actors_of(Line(40 * LEFT, 40 * RIGHT), frame=frame)
        self.assertGreater(np.abs(ends(prims[0].row)[0]).max(), 39)

    def test_later_mobjects_are_closer(self):
        x = [p.row[0] for p in actors_of(Dot(), Dot(), Dot())[0]]
        self.assertTrue(x[0] > x[1] > x[2])             # towards the viewer is -X

    def test_gradient_is_split_by_color(self):
        prims, _ = actors_of(Line(stroke_width=4).insert_n_curves(40).set_stroke([RED, BLUE]))
        self.assertGreater(len({tuple(p.row[9:12]) for p in prims}), 10)
        self.assertEqual(kinds(Line().insert_n_curves(40)), {'cylinder': 1})

    def test_colors_are_linear(self):
        row = actors_of(Dot(color='#BCBCBC').set_fill(opacity=0.5))[0][0].row
        np.testing.assert_allclose(row[9:13], [0.503, 0.503, 0.503, 0.5], atol=1e-3)

    def test_invisible_things_have_no_actors(self):
        self.assertEqual(kinds(Dot().set_opacity(0), Line().set_stroke(opacity=0)), {})

    def test_fixed_in_frame(self):
        prims, _ = actors_of(Dot(), Dot().fix_in_frame())
        self.assertEqual([p.hud for p in prims], [False, True])

    def test_other_fills_and_surfaces_are_meshes(self):
        for mob, expected in ((Annulus(inner_radius=1, outer_radius=2), 3 * PI),
                              (Difference(Square(4), Circle()), 16 - PI),
                              (RegularPolygon(6), 3 * np.sqrt(3) / 2)):
            mob.set_fill(RED, 1).set_stroke(width=0)
            prims, parts = actors_of(mob)
            self.assertEqual(prims, [])
            self.assertAlmostEqual(area(parts[0]), expected, delta=0.02 * expected)
        _, (part,) = actors_of(Sphere(radius=2, resolution=(31, 31)))
        self.assertAlmostEqual(area(part), 16 * PI, delta=1)

    def test_moved_fill_reuses_its_triangles(self):
        geo._triangulate.cache.clear()
        a = RegularPolygon(7, fill_opacity=1, stroke_width=0)
        actors_of(a)
        n = len(geo._triangulate.cache)
        actors_of(a.shift(RIGHT).scale(0.5))
        self.assertEqual(len(geo._triangulate.cache), n)

    def test_nan_points_are_left_out(self):
        m = VMobject().set_points_as_corners([LEFT, ORIGIN, RIGHT])
        m.data['points'][4] = np.nan
        for p in actors_of(m)[0]:
            self.assertTrue(np.isfinite(p.row).all())

    def test_unsupported_is_reported(self):
        class Odd(Mobject):
            CONFIG = {'shader_folder': 'mandelbrot_fractal'}

            def init_points(self):
                self.set_points([LEFT, RIGHT])
        warnings = []
        self.assertEqual(actors_of(Odd(), warnings=warnings), ([], []))
        self.assertIn('Odd', warnings[0])

    def test_axis_rotator(self):
        for d in np.random.default_rng(0).normal(size=(50, 3)):
            d /= np.linalg.norm(d)
            np.testing.assert_allclose(
                client.rotator_matrix(*actors.axis_rotator(d))[:, 2], d, atol=1e-9)


class Glb(unittest.TestCase):

    def test_no_textures_and_one_section_per_opacity(self):
        mobs = [RegularPolygon(5, fill_color=c, fill_opacity=o, stroke_width=0)
                for c, o in ((RED, 1), (BLUE, 0.5), (GREEN, 1))]
        data, opacity = geo.write_glb([actors_of(*mobs)[1], []])
        doc, array, _ = check_glb(self, data)
        self.assertEqual(opacity, [[1.0, 0.5], [1.0]])
        self.assertFalse({'images', 'textures', 'materials'} & set(doc))
        self.assertEqual(len(doc['meshes']), 2)

    def test_vertex_colors_survive_gltfruntimes_encoding(self):
        from ue_math.ue_math_color import linear_to_srgb, srgb_to_linear
        m = RegularPolygon(5, fill_color='#80C040', fill_opacity=1, stroke_width=0)
        doc, array, _ = check_glb(self, geo.write_glb([actors_of(m)[1]])[0])
        c = array(doc['meshes'][0]['primitives'][0]['attributes']['COLOR_0'])[0]
        np.testing.assert_allclose(
            linear_to_srgb(c), srgb_to_linear(np.array([0x80, 0xC0, 0x40]) / 255), atol=2e-3)


class FakeItem:
    log = []

    def set(self, row):
        FakeItem.log.append(('set', float(row[0])))

    def visible(self, on):
        FakeItem.log.append(('visible', on))


class Pools(unittest.TestCase):

    def show(self, pool, slots, values):
        FakeItem.log = []
        pool.show(np.array(slots, int), np.array(values, '<f4').reshape(-1, 1))
        return FakeItem.log

    def test_only_changes_reach_unreal(self):
        pool = stage.Pool(FakeItem)
        self.assertEqual(self.show(pool, [0, 1], [5, 6]),
                         [('set', 5), ('visible', True), ('set', 6), ('visible', True)])
        self.assertEqual(self.show(pool, [0, 1], [5, 7]), [('set', 7)])
        self.assertEqual(self.show(pool, [1], [7]), [('visible', False)])
        self.assertEqual(self.show(pool, [0, 1], [5, 7]), [('set', 5), ('visible', True)])
        self.assertEqual(len(pool.items), 2)


def scene(construct, base=Scene):
    return type('TestScene', (base,), {'construct': construct})


def record(scene_class, fps=30):
    d = tempfile.mkdtemp(dir=TMP)
    ok = record_scene(scene_class, d, fps)
    r = client.Recording(d)
    r.poll()
    return ok, r


class Recorder(unittest.TestCase):

    def frames(self, r, layer):
        """{slot: row} of every frame"""
        out = []
        for c in r.chunks:
            with np.load(os.path.join(r.directory, c['file'])) as z:
                arrays = {k: z[k] for k in z.files}
            for k in range(c['frames']):
                slots, rows = stage.frame_layers(arrays, k).get(layer, ([], []))
                out.append({int(a): b for a, b in zip(slots, rows)})
        return out

    def test_an_actor_follows_its_mobject(self):
        def construct(self):
            self.add(NumberPlane())
            self.play(Dot().animate.shift(3 * RIGHT), rate_func=linear)
        ok, r = record(scene(construct))
        self.assertTrue(ok)
        self.assertEqual(r.n_frames, 31)                # and the end state
        spheres = self.frames(r, 'world_sphere')
        self.assertEqual({tuple(f) for f in spheres}, {(0,)})
        x = [f[0][1] for f in spheres]                  # manim's x is UE's y
        np.testing.assert_allclose(np.diff(x[:30]), 10, atol=0.01)
        self.assertAlmostEqual(x[-1], 300, places=2)
        lines = self.frames(r, 'world_cylinder')
        for f in lines[1:]:                             # the plane stays put
            for slot, row in f.items():
                np.testing.assert_array_equal(row, lines[0][slot])

    def test_slots_are_stable_and_reused(self):
        def construct(self):
            a, b = Dot(), Dot(RIGHT)
            self.add(a, b)
            self.wait(0.1)
            self.remove(a)
            self.wait(0.1)
            self.add(Dot(UP))
            self.wait(0.1)
        ok, r = record(scene(construct))
        spheres = self.frames(r, 'world_sphere')
        self.assertEqual(sorted(spheres[0]), [0, 1])
        self.assertEqual(sorted(spheres[4]), [1])
        self.assertEqual(sorted(spheres[-1]), [0, 1])
        self.assertEqual(r.done['actors']['world_sphere'], 2)

    def test_mesh_numbers(self):
        def construct(self):
            self.add(RegularPolygon(5, fill_opacity=1, stroke_width=0))
            self.play(Rotate(RegularPolygon(7, fill_opacity=1, stroke_width=0), 1))
        ok, r = record(scene(construct))
        c = r.chunks[0]
        self.assertGreaterEqual(c['static'], 0)
        self.assertGreater(len(set(c['moving'])), 10)
        with open(os.path.join(r.directory, c['mesh']), 'rb') as fh:
            doc, *_ = check_glb(self, fh.read())
        self.assertEqual(len(doc['meshes']), len(c['opacity']))

    def test_long_scenes_are_split(self):
        def construct(self):
            self.play(Rotate(Square(), PI, run_time=5))
        ok, r = record(scene(construct))
        self.assertGreater(len(r.chunks), 3)
        self.assertEqual([c['start'] for c in r.chunks],
                         list(np.cumsum([0] + [c['frames'] for c in r.chunks[:-1]])))
        self.assertEqual(r.done['frames'], r.n_frames)
        self.assertAlmostEqual(r.done['duration'], 5, delta=0.1)

    def test_fps(self):
        def construct(self):
            self.play(Rotate(Square(), PI, run_time=2))
        self.assertEqual(record(scene(construct), fps=10)[1].n_frames, 21)

    def test_camera_moves(self):
        def construct(self):
            self.add(Square(), Text('xy').fix_in_frame())
            self.play(self.camera.frame.animate.set_euler_angles(theta=0.5, phi=1.0))
        ok, r = record(scene(construct, ThreeDScene))
        cams = [c['camera'] for c in r.chunks if c['camera']]
        self.assertTrue(cams)
        last = np.array(cams[-1][-1]).reshape(3, 4)
        np.testing.assert_allclose(last[:, :3] @ last[:, :3].T, np.eye(3), atol=1e-4)
        self.assertFalse(np.allclose(last[:, :3], np.eye(3), atol=0.1))
        self.assertTrue(any(c['hud_static'] >= 0 or max(c['hud_moving']) >= 0
                            for c in r.chunks))                  # the solid letters

    def test_camera_matrix_is_manims(self):
        frame = CameraFrame()
        frame.set_euler_angles(theta=0.4, phi=0.9, gamma=0.2)
        frame.scale(0.5).shift(RIGHT + 2 * UP)
        m = geo.camera_matrix(frame)
        p = np.array([1.0, 2.0, 3.0])
        # shader: rotate (point - offset), then everything relative to frame height
        expected = frame.get_inverse_camera_rotation_matrix() @ (p - frame.get_center()) * 2
        np.testing.assert_allclose(m[:, :3] @ p + m[:, 3], expected, atol=1e-9)

    def test_error_is_reported(self):
        def construct(self):
            self.add(Square())
            self.wait(0.5)
            raise KeyError('oops')
        ok, r = record(scene(construct))
        self.assertFalse(ok)
        self.assertIn('oops', r.error)
        self.assertIsNone(r.done)

    def test_updaters_and_value_trackers(self):
        def construct(self):
            t = ValueTracker(0)
            d = Dot().add_updater(lambda m: m.set_x(t.get_value()))
            self.add(d)
            self.play(t.animate.set_value(3), rate_func=linear)
        ok, r = record(scene(construct))
        self.assertTrue(ok)
        np.testing.assert_allclose(r.done['bounds'][1][0], 3.08, atol=0.02)

    def test_sound_is_a_warning(self):
        def construct(self):
            self.add_sound('x.wav')
            self.wait(0.1)
        self.assertIn('sounds', record(scene(construct))[1].done['warnings'][0])


class WorkerProcess(unittest.TestCase):

    def job(self, code, name=None):
        return client.make_job(name, code=code, root=os.path.join(TMP, 'cache'))

    def run_worker(self, *jobs, timeout=120):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        p = subprocess.run([sys.executable, '-W', 'ignore', worker.__file__, '--serve'],
                           input='\n'.join(json.dumps(j) for j in jobs) + '\n', env=env,
                           capture_output=True, text=True, timeout=timeout, cwd=TMP)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)    # ended with its stdin
        return p.stdout

    def test_serve(self):
        good = self.job('from manimlib import *\nclass A(Scene):\n'
                        '    def construct(self):\n        self.play(ShowCreation(Circle()))\n')
        text = self.job('from manimlib import *\nclass B(Scene):\n'
                        '    def construct(self):\n'
                        '        self.play(Write(Text("hi")), FadeIn(Tex("x^2")))\n', 'B')
        syntax = self.job('class C(:\n')
        missing = self.job('from manimlib import *\nclass D(Scene): pass\n', 'E')
        exits = self.job('raise SystemExit(3)')
        self.run_worker(good, syntax, missing, exits, text)
        got = []
        for j in (good, syntax, missing, exits, text):
            r = client.Recording(j['dir'])
            r.poll()
            got.append('done' if r.done else r.error.strip().splitlines()[-1].split(':')[0])
            self.assertFalse(os.path.exists(os.path.join(j['dir'], 'lock')))
        self.assertEqual(got, ['done', 'SyntaxError', 'ValueError', 'SystemExit', 'done'])

    def test_claim_respects_a_living_owner(self):
        d = os.path.join(TMP, 'owned')
        os.makedirs(d)
        with open(os.path.join(d, 'lock'), 'w') as fh:
            fh.write(str(os.getppid()))
        self.assertFalse(worker.claim(d))
        with open(os.path.join(d, 'lock'), 'w') as fh:
            fh.write('999999999')
        self.assertTrue(worker.claim(d))

    def test_prune_oldest_first(self):
        root = os.path.join(TMP, 'prune')
        for i, name in enumerate(('old', 'new', 'unrelated')):
            os.makedirs(os.path.join(root, name))
            for f in ('chunk_000.glb',) + (() if name == 'unrelated' else ('index.jsonl',)):
                p = os.path.join(root, name, f)
                with open(p, 'wb') as fh:
                    fh.write(b'x' * 1000)
                os.utime(p, (1000 + i, 1000 + i))
        worker.prune(root, limit=2500)
        self.assertEqual(sorted(os.listdir(root)), ['new', 'unrelated'])


class FakeView:
    """Records what a player asks of Unreal."""

    def __init__(self):
        self.calls, self.color, self.frame = [], None, None

    def set_color(self, color):
        self.color = {v: k for k, v in client.COLORS.items()}[color]

    def show(self, i, chunk, directory, k, camera):
        assert os.path.exists(os.path.join(directory, chunk['file']))
        self.frame = chunk['start'] + k

    def load(self, i, chunk, directory):
        self.calls.append(('load', i))

    def unload(self):
        self.calls.append('unload')

    def place_panel(self, depth):
        self.depth = depth

    def tick(self, dt):
        pass

    def close(self):
        self.calls.append('close')


class FakeWorker:
    def __init__(self):
        self.jobs, self.released, self.alive = [], [], True

    def submit(self, job, user):
        self.jobs.append(job)

    def release(self, user, closing=False):
        self.released.append((user, closing))

    def running(self):
        return self.alive


class Player(unittest.TestCase):

    def setUp(self):
        self.worker, self.real = FakeWorker(), client.WORKER
        client.WORKER = self.worker
        self.dir = tempfile.mkdtemp(dir=TMP)
        self.job = dict(dir=self.dir, path='x.py', scene='S', fps=10)

    def tearDown(self):
        client.WORKER = self.real

    def write(self, *lines):
        with open(os.path.join(self.dir, 'index.jsonl'), 'w') as fh:
            fh.write(''.join(json.dumps(x) + '\n' for x in lines))
        st = os.stat(os.path.join(self.dir, 'index.jsonl'))
        os.utime(os.path.join(self.dir, 'index.jsonl'), ns=(st.st_atime_ns, time.time_ns()))

    def chunk(self, i, n=10, start=None):
        name = f'chunk_{i:03d}.glb'
        open(os.path.join(self.dir, name), 'w').close()
        return dict(chunk=i, file=name, mesh=None, start=i * n if start is None else start,
                    frames=n, static=-1, moving=[-1] * n, hud_static=-1,
                    hud_moving=[-1] * n, opacity=[], camera=None,
                    bounds=[[0, 0, -2], [1, 1, 1]])

    def finished(self, frames=20):
        return dict(done=True, frames=frames, duration=frames / 10, seconds=1, warnings=[])

    def player(self, **kw):
        return client.ManimPlayer(None, self.job, view=FakeView(), **kw)

    def test_cached_scene_is_ready_at_once(self):
        self.write(dict(run='a'), self.chunk(0), self.chunk(1), self.finished())
        p = self.player()
        self.assertEqual((p.state, p.view.color, p.view.frame), ('ready', 'ready', 19))
        self.assertEqual(self.worker.jobs, [])
        self.assertEqual(p.view.depth, 2)

    def test_click_plays_pauses_resumes_and_replays(self):
        self.write(dict(run='a'), self.chunk(0), self.chunk(1), self.finished())
        p = self.player()
        p.click()
        self.assertEqual((p.state, p.view.frame), ('playing', 0))
        for _ in range(5):
            p.tick(0.1)
        self.assertEqual(p.view.frame, 5)
        p.click()
        p.tick(0.2)
        self.assertEqual((p.state, p.view.frame), ('paused', 5))
        p.click()
        p.tick(0.1)
        self.assertEqual((p.state, p.view.frame), ('playing', 6))
        for _ in range(30):
            p.tick(0.1)
        self.assertEqual((p.state, p.view.frame), ('ready', 19))
        p.click()
        self.assertEqual((p.state, p.view.frame), ('playing', 0))

    def test_next_chunk_is_loaded_ahead(self):
        self.write(dict(run='a'), self.chunk(0), self.chunk(1), self.finished())
        p = self.player()
        p.click()
        for _ in range(6):
            p.tick(0.1)
        self.assertIn(('load', 1), p.view.calls)

    def test_plays_while_still_recording(self):
        p = self.player()
        self.assertEqual((p.state, len(self.worker.jobs)), ('baking', 1))
        p.click()
        self.write(dict(run='a'), self.chunk(0))
        p.tick(0.3)
        self.assertEqual(p.state, 'playing')
        for _ in range(20):
            p.tick(0.1)
        self.assertEqual((p.state, p.view.frame), ('playing', 9))     # waits
        self.write(dict(run='a'), self.chunk(0), self.chunk(1), self.finished())
        for _ in range(30):
            p.tick(0.1)
        self.assertEqual((p.state, p.view.frame), ('ready', 19))
        self.assertEqual(self.worker.released, [(p, False)])

    def test_still_when_recorded_without_a_click(self):
        p = self.player()
        self.write(dict(run='a'), self.chunk(0), self.finished(10))
        p.tick(0.3)
        self.assertEqual((p.state, p.view.frame), ('ready', 9))

    def test_autoplay(self):
        self.write(dict(run='a'), self.chunk(0), self.finished(10))
        self.assertEqual(self.player(autoplay=True).state, 'playing')

    def test_old_error_is_not_shown_again(self):
        self.write(dict(run='a'), dict(error='from last time'))
        p = self.player()
        p.tick(0.3)
        self.assertEqual(p.state, 'baking')
        self.write(dict(run='b'), dict(error='this time'))
        p.tick(0.3)
        self.assertEqual((p.state, p.view.color), ('error', 'error'))
        p.click()                                   # tries again
        self.assertEqual((p.state, len(self.worker.jobs)), ('baking', 2))

    def test_half_recorded_leftovers_are_ignored(self):
        self.write(dict(run='a'), self.chunk(0))
        p = self.player(autoplay=True)
        p.tick(0.3)
        self.assertEqual((p.state, len(self.worker.jobs)), ('baking', 1))

    def test_dead_worker(self):
        p = self.player()
        self.worker.alive = False
        p.tick(0.3)
        self.assertEqual(p.state, 'error')

    def test_incomplete_line(self):
        with open(os.path.join(self.dir, 'index.jsonl'), 'w') as fh:
            fh.write(json.dumps(dict(run='a')) + '\n' + json.dumps(self.chunk(0))[:40])
        r = client.Recording(self.dir)
        r.poll()
        self.assertEqual((r.run, r.chunks), ('a', []))

    def test_close_stops_the_worker(self):
        p = self.player()
        p.close()
        self.assertEqual((self.worker.released, p.view.calls[-1]), ([(p, True)], 'close'))

    def test_hitch_does_not_skip_far(self):
        self.write(dict(run='a'), self.chunk(0), self.chunk(1), self.finished())
        p = self.player(autoplay=True)
        p.tick(5.0)
        self.assertLessEqual(p.view.frame, 2)


class World(unittest.TestCase):

    def test_rotator(self):
        rng = np.random.default_rng(0)
        for _ in range(200):
            R = client.rotator_matrix(*(rng.uniform(-180, 180), rng.uniform(-89, 89),
                                        rng.uniform(-180, 180)))
            np.testing.assert_allclose(client.rotator_matrix(*actors.matrix_rotator(R)), R, atol=1e-9)

    def test_camera_transform(self):
        """The actor's transform does to UE positions what the camera does."""
        frame = CameraFrame()
        frame.set_euler_angles(theta=0.4, phi=0.9, gamma=-0.3)
        frame.scale(0.5).shift([1, 2, 3])
        m = geo.camera_matrix(frame)
        offset, rot, scale = client.camera_transform(m.ravel(), 40.0)
        for p in np.random.default_rng(0).normal(size=(20, 3)):
            local = client.TO_UE @ p * 100          # as glTFRuntime imports it
            got = client.rotator_matrix(*rot) @ (local * scale) + offset
            want = client.TO_UE @ (m[:, :3] @ p + m[:, 3]) * 40
            np.testing.assert_allclose(got, want, atol=1e-6)

    def test_job_key_depends_on_source_scene_and_fps(self):
        code = 'x = 1'
        dirs = {client.make_job(s, code=c, fps=f, root=TMP)['dir']
                for s, c, f in (('A', code, 30), ('B', code, 30), ('A', code + ' ', 30),
                                ('A', code, 15), ('A', code, 30))}
        self.assertEqual(len(dirs), 4)

    def test_example_names_exist(self):
        module = worker.load_module(client.EXAMPLES_PATH)
        self.assertEqual(len(client.example_names()), 12)
        for name in client.example_names():
            self.assertTrue(issubclass(worker.find_scene(module, name), Scene))


@unittest.skipUnless(SCENES, 'run with --scenes')
class Examples(unittest.TestCase):
    pass


def _example_test(name):
    def test(self):
        module = worker.load_module(client.EXAMPLES_PATH)
        ok, r = record(worker.find_scene(module, name))
        self.assertTrue(ok, r.error)
        self.assertEqual(r.done['warnings'], [])
        self.assertLess(r.done['peak_actors'], 600)
        self.assertGreater(r.done['duration'], 5)
        for c in r.chunks:
            if c['mesh']:
                with open(os.path.join(r.directory, c['mesh']), 'rb') as fh:
                    check_glb(self, fh.read())
    return test


for _name in client.example_names():
    setattr(Examples, f'test_{_name}', _example_test(_name))


if __name__ == '__main__':
    unittest.main(argv=[a for a in sys.argv if a != '--scenes'])
