"""
test_tooltip.py - checks of plot_tooltip

Text only, no Unreal needed:
    python -m ue_math.test_tooltip          (in Content/Scripts)

In Unreal, as the game's main PyActor (TooltipTests), see test_zoom_render:
what the tooltip says against the plotted functions, as drawn and after rotating,
zooming and moving; then every example for errors and time. Results and
pictures: Saved/TooltipRenders.
"""

import math
import os
import time
import traceback
import unittest

import numpy as np

from ue_math import plot_tooltip as pt
from ue_math import quat


class Text(unittest.TestCase):

    def test_numbers(self):
        for x, want in ((0.0, '0'), (1.5, '1.5'), (-0.0, '0'), (1234567, '1.235e+06'),
                        (math.nan, 'undefined'), (math.inf, 'infinity'),
                        (1 - 2j, '1 - 2i'), (0.5 + 0.25j, '0.5 + 0.25i')):
            self.assertEqual(pt.number(x), want)

    def test_positions(self):
        self.assertEqual(pt.position(1.23456, 0.01), '1.23')
        self.assertEqual(pt.position(1.23456, 30.0), '1')
        self.assertEqual(pt.position(-0.0001, 0.01), '0.00')
        self.assertEqual(pt.position(-0.743643887, 1e-8), '-0.74364389')

    def test_lines(self):
        t = pt.Tip(1.0, None, (1, 2, 0), (1.0, 0.0, 0.0), 0.25)
        self.assertEqual(pt.format_tip(t, 0.1).split('\n'),
                         ['x 1.0', 'y 2.0', 'z 0.0', 'color #ff0000', 'value 0.25'])
        t = pt.Tip(1.0, None, (1, 2, 0))
        self.assertEqual(len(pt.format_tip(t).split('\n')), 3)

    def test_triangle(self):
        v = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 5], [1, 0, 5], [0, 1, 5]])
        d, p, i, w = quat.pick_triangle(v, np.array([[3, 4, 5], [0, 1, 2]]),
                                        np.array([.2, .3, -1]), np.array([0, 0, 1.]))
        np.testing.assert_allclose(d, [1, 6])
        self.assertEqual(list(i), [1, 0])
        np.testing.assert_allclose(w[0], [.5, .2, .3])

    def test_find_nearest_visible(self):
        class T:
            def __init__(self, d):
                self.d = d

            def tooltip(self, o, d):
                return None if self.d is None else pt.Tip(self.d, None, (0, 0, 0))
        a, b, c = T(5.0), T(2.0), T(None)
        self.assertIs(pt.find([a, b, c], 0, 0)[0], b)
        self.assertIs(pt.find([a, b, c], 0, 0, lambda tip, t: t is not b)[0], a)
        self.assertIsNone(pt.find([c], 0, 0))


# IN UNREAL

CENTER = np.array([0.0, 0.0, 20000.0])


def steps(log, out_dir):
    import click_helpers
    import plot_scroll
    import ue_math.ue_math_examples as ex
    from PIL import Image
    from ue_math import ga_graph, plot_grab
    from ue_math import ue_math_color as umc
    from ue_math.ue_math_plotter import create_plotter
    from ue_spawn import spawn_zoom_plot
    from unreal_engine import FRotator, FVector
    from unreal_engine.classes import (
        CameraActor, KismetRenderingLibrary, SceneCapture2D)
    from unreal_engine_tools import get_world
    import unreal_engine as ue
    world = get_world()
    results = []
    tip_ = pt.TOOLTIP

    def vec(a):
        return FVector(*[float(c) for c in a])

    def check(name, ok, text=''):
        results.append(bool(ok))
        log(f'{"PASS" if ok else "FAIL"} {name}: {text}')

    mouse = {'down': False, 'ray': None}
    click_helpers.is_mouse_down = lambda pc: mouse['down']
    plot_grab._buttons = lambda pc: (mouse['down'], False)
    plot_scroll.pointer_ray = lambda pc: (
        None if mouse['ray'] is None else tuple(vec(v) for v in mouse['ray']))
    pc = world.get_player_controller() if hasattr(world, 'get_player_controller') else None
    eye = CENTER + [-500.0, 30.0, 60.0]
    view = world.actor_spawn(CameraActor, vec(eye), FRotator(0, 0, 0))
    from unreal_engine.classes import GameplayStatics
    pc = GameplayStatics.GetPlayerController(world, 0)
    pc.SetViewTargetWithBlend(view, 0.0)
    for _ in range(5):
        yield

    def aim(at, frm=None):
        o = eye if frm is None else frm
        d = np.asarray(at, dtype=float) - o
        mouse['ray'] = (o, d / np.linalg.norm(d))

    def look(at):
        """Point there, wait, and return what the tooltip shows."""
        aim(at)
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < 0.2:
            yield
        return tip_.shown

    def picture(name, actors=None):
        rt = KismetRenderingLibrary.CreateRenderTarget2D(world, 900, 600)
        cap = world.actor_spawn(SceneCapture2D, vec(eye), FRotator(0, 0, 0))
        c = cap.get_actor_component_by_type(ue.find_class('SceneCaptureComponent2D'))
        c.TextureTarget, c.FOVAngle, c.CaptureSource = rt, 60.0, 0
        c.PrimitiveRenderMode = 2
        c.ShowOnlyActors = list(actors) + [tip_.text, tip_.back, tip_.swatch]
        c.CaptureScene()
        raw = np.frombuffer(bytes(rt.render_target_get_data()), np.uint8)
        Image.fromarray(raw.reshape(600, 900, 4)[:, :, 2::-1].copy()).save(
            os.path.join(out_dir, name + '.png'))
        cap.actor_destroy()

    def world_of(p, xyz):
        """Where math point xyz is drawn now."""
        b = p.bounds
        basis = np.array([b._ox, b._oy, b._oz], dtype=float)
        uu = np.asarray(xyz, dtype=float) @ basis * b.home[3] * p.zoom_level + p.shift
        return p._to_world(uu)

    def new(flat=True, **kw):
        a = dict(world=world, origin=vec(CENTER), x_range=(-2, 2), y_range=(-2, 2),
                 z_range=(-1, 1), units_per_uu=80.0,
                 orientation='wall_graph' if flat else 'ground_table')
        a.update(kw)
        return create_plotter(**a)

    POSES = (('as drawn', quat.IDENTITY, 1.0, (0, 0, 0)),
             ('turned', quat.axis_angle([0.2, 0.5, 1.0], 0.5), 1.0, (0, 0, 0)),
             ('zoomed', quat.IDENTITY, 1.8, (0.0, 25.0, -15.0)),
             ('all', quat.axis_angle([0.1, 0.3, 1.0], -0.4), 0.7, (0.0, 10.0, 20.0)))

    def posed(name, p, points, judge):
        """judge(tip, xyz) -> problem or None, for math points in every pose."""
        for pose, q, zoom, shift in POSES:
            p.rotation = q
            p.set_view(zoom, shift)
            for _ in range(3):
                yield
            p.redraw()
            for _ in range(3):
                yield
            bad, seen = [], 0
            for xyz in points:
                uu = p._to_uu(world_of(p, xyz))
                if not (uu > p._frame[0] - 0.5).all() or not (uu < p._frame[1] + 0.5).all():
                    continue
                seen += 1
                tip = yield from look(world_of(p, xyz))
                if tip is None:
                    bad.append(f'nothing at {xyz}')
                    continue
                problem = judge(tip, np.asarray(xyz, dtype=float))
                if problem:
                    bad.append(f'{xyz}: {problem}')
                elif str(tip_._t3d.Text) != tip_._said or not tip_._said:
                    bad.append(f'text {tip_._t3d.Text!r}')
            if not seen and pose == 'zoomed':       # all of it is out of view
                continue
            check(f'{name} {pose}', seen and not bad, f'{seen} points {bad}')

    def near(a, b, tol):
        return abs(a - b) <= tol

    # heatmap
    def f(x, y):
        return np.sin(2 * x) * np.cos(y)
    p = new()
    p.heatmap(f, resolution=200, colormap='viridis', vmin=-1, vmax=1)
    p.show()
    want = umc.colormap('viridis')
    pts = [(0.5, 0.5, 0), (-1.2, 0.8, 0), (1.0, -1.1, 0), (0.1, 0.2, 0)]

    def judge(tip, xyz):
        if np.abs(np.asarray(tip.xyz) - xyz).max() > 0.01:
            return f'xyz {tip.xyz}'
        v = f(xyz[0], xyz[1])
        if not near(tip.value, v, 0.06):
            return f'value {tip.value}, not {v}'
        if np.abs(np.asarray(tip.color) - want(np.array([(v + 1) / 2]))[0]).max() > 0.06:
            return f'color {tip.color}'
    yield from posed('heatmap', p, pts, judge)
    p.rotation = quat.IDENTITY
    p.reset_view()
    yield
    tip = yield from look(world_of(p, pts[0]))
    log('    says: ' + tip_._said.replace('\n', ' | '))
    picture('heatmap', p.factory._spawned)
    tip = yield from look(CENTER + [0, 0, 900.0])
    check('leaving hides it', tip is None and tip_.text.bHidden)
    tip = yield from look(world_of(p, pts[0]))
    from maps.hacker_map.ui import CUBE, spawn_mesh
    cube = spawn_mesh(CUBE, vec((eye + world_of(p, pts[0])) / 2),
                      scale=FVector(.3, .3, .3), collision=True)
    tip = yield from look(world_of(p, pts[0]))
    check('blocked', tip is None)
    cube.actor_destroy()
    tip = yield from look(world_of(p, pts[0]))
    check('unblocked', tip is not None and not tip_.text.bHidden)
    mouse['down'] = True
    yield
    yield
    check('dragging hides it', tip_.shown is None)
    mouse['down'] = False
    yield
    tip_.enabled = False
    tip = yield from look(world_of(p, pts[0]))
    check('off', tip is None)
    tip_.enabled = True
    tip = yield from look(world_of(p, pts[0]))
    n = len(world.all_actors())
    for k in range(20):
        yield from look(world_of(p, pts[k % 4]))
    check('spawned once', len(world.all_actors()) == n)
    p.recolor(colormap='magma')
    tip = yield from look(world_of(p, pts[1]))
    v = f(pts[1][0], pts[1][1])
    check('recolored', np.abs(np.asarray(tip.color) - umc.colormap('magma')(
        np.array([(v + 1) / 2]))[0]).max() < 0.06, f'{tip.color}')
    p.clear()
    tip = yield from look(CENTER)
    check('cleared', tip is None)

    # complex
    p = new()
    p.domain_color(lambda z: z * z - 1, resolution=200)
    p.show()

    def judge(tip, xyz):
        v = complex(xyz[0], xyz[1]) ** 2 - 1
        if abs(tip.value - v) > 0.12:
            return f'value {tip.value}, not {v}'
    yield from posed('domain_color', p, pts, judge)
    p.clear()

    # surfaces
    def g(x, y):
        return 0.6 * np.sin(x) * np.cos(y)
    for mode in ('mesh_section', 'glb', 'triangles', 'spheres', 'sphere_lines'):
        p = new(flat=False, orientation='wall_graph')
        p.mesh_mode = mode
        p.colormap_surface(g, resolution=40 if mode in ('mesh_section', 'glb') else 14)
        p.show()
        yield

        def judge(tip, xyz):
            x, y, z = tip.xyz
            if not near(z, g(x, y), 0.02 if mode in ('mesh_section', 'glb') else 0.06):
                return f'z {z}, not {g(x, y)}'
            if tip.color is None:
                return 'no color'
            if np.abs(np.asarray(tip.xyz) - xyz).max() > 0.1:
                return f'xyz {tip.xyz}'
        sp = [(a, b, g(a, b)) for a, b in ((0.4, 0.3), (-0.7, 0.5), (0.2, -0.6))]
        yield from posed(f'surface {mode}', p, sp, judge)
        if mode == 'glb':
            p.rotation = quat.axis_angle([0, 1, 0.3], 0.6)
            p.reset_view()
            yield
            yield from look(world_of(p, sp[0]))
            picture('surface', p.factory._spawned)
        p.clear()
    p = new(flat=False, orientation='wall_graph')
    p.plot3d(g, resolution=40, color_fn=lambda x, y: x - 2 * y, colormap='plasma')
    p.show()

    def judge(tip, xyz):
        x, y, _ = tip.xyz
        if not near(tip.value, x - 2 * y, 0.05):
            return f'value {tip.value}, not {x - 2 * y}'
    yield from posed('color function', p, sp, judge)
    p.rotation = quat.IDENTITY
    p.reset_view()
    p.recolor('x*y')
    yield
    tip = yield from look(world_of(p, sp[0]))
    check('recolor function', near(tip.value, tip.xyz[0] * tip.xyz[1], 1e-6), f'{tip}')
    p.clear()
    p = new(flat=False, orientation='wall_graph', z_range=(-2, 2))
    p.isosurface(lambda x, y, z: x*x + y*y + z*z, iso_value=1.0, resolution=36)
    p.show()

    def judge(tip, xyz):
        if not near(sum(c * c for c in tip.xyz), 1.0, 0.06) or tip.value != 1.0:
            return f'{tip.xyz} {tip.value}'
    yield from posed('isosurface', p, [(0.1, 0.2, -0.97), (-0.4, 0.3, -0.86)], judge)
    p.clear()

    # curves, points, arrows
    for curve in ('tube', 'spline'):
        p = new()
        p.curve_mode = curve
        p.grid(True, mode='2d')
        p.plot(lambda x: math.sin(2 * x), color=(0.2, 0.6, 0.1, 1.0))
        p.show()

        def judge(tip, xyz):
            x, y, z = tip.xyz
            if not near(y, math.sin(2 * x), 0.03) or not near(x, xyz[0], 0.06):
                return f'xyz {tip.xyz}'
            if np.abs(np.asarray(tip.color) - (0.2, 0.6, 0.1)).max() > 1e-6:
                return f'color {tip.color}'
            if tip.value is not None:
                return f'value {tip.value}'
        yield from posed(f'curve {curve}', p, [
            (a, math.sin(2 * a), 0) for a in (-1.3, -0.4, 0.31, 1.1)], judge)
        if curve == 'tube':
            p.rotation = quat.IDENTITY
            p.reset_view()
            yield
            tip = yield from look(world_of(p, (0.3, -0.63, 0)))
            check('empty plane', tip is not None and tip.color is None
                  and np.allclose(tip.xyz, (0.3, -0.63, 0), atol=0.01)
                  and len(tip_._said.split('\n')) == 3 and tip_.swatch.bHidden, f'{tip}')
            yield from look(world_of(p, (0.31, math.sin(0.62), 0)))
            picture('curve', p.factory._spawned)
        p.clear()
    p = new()
    dots = [(0.5, 0.5), (-1.0, 0.25), (1.0, -1.0), (0.1, 0.2)]
    p.scatter(dots, color=(0.9, 0.1, 0.1, 1.0), linewidth=0.02)
    p.show()

    def judge(tip, xyz):
        if not np.allclose(tip.xyz, xyz, atol=1e-6) or not np.allclose(
                tip.color, (0.9, 0.1, 0.1)):
            return f'{tip}'
    yield from posed('scatter', p, [d + (0,) for d in dots], judge)
    p.clear()
    p = new()
    p.contour(lambda x, y: x*x + y*y, levels=[0.5, 1.0, 2.0])
    p.show()

    def judge(tip, xyz):
        if tip.value != round(xyz[0] ** 2 + xyz[1] ** 2, 3):
            return f'value {tip.value}'
    yield from posed('contour', p, [
        (math.sqrt(r) * math.cos(a), math.sqrt(r) * math.sin(a), 0)
        for r, a in ((0.5, 0.4), (1.0, 2.0), (2.0, 4.0))], judge)
    p.clear()
    p = new()
    p.vector_field(lambda x, y: (2 * y, -2 * x), density=5)
    p.show()
    yield

    m = math.hypot(1, 1)
    tip = yield from look(world_of(p, (1.0 + 0.1 / m, 1.0 - 0.1 / m, 0)))
    check('vector field', tip is not None and tip.value is not None
          and near(tip.value, 2 * m, 1e-6), f'{tip}')
    p.clear()

    # the GPU Mandelbrot set
    actor = spawn_zoom_plot(vec(CENTER))
    z = actor.get_py_proxy()
    for _ in range(40):
        yield
    ok, bad = 0, []
    for zoomed in (0, 6):
        if zoomed:
            z.zoom_at(0.3, 0.7, zoomed)
            while z.zoom.moving:
                yield
        for u, v in ((0.2, 0.8), (0.55, 0.9), (0.9, 0.2), (0.45, 0.52)):
            t = actor.get_actor_transform()
            right, down = (quat.rotate(z.rotation, e) for e in ([1, 0, 0], [0, 1, 0]))
            at = CENTER + right * (u - .5) * 300 - down * (v - .5) * 300
            tip = yield from look(at)
            x, y = z.zoom.view.point(u, v)
            n = ex.escape_time(np.zeros(1), np.array([x + 1j * y]),
                               int(z._iterations(z.zoom.view)))[0]
            if tip is None or abs(tip.xyz[0] - x) + abs(tip.xyz[1] - y) > (
                    1e-5 * z.zoom.view.width):
                bad.append(f'{(u, v)} {tip}')
            elif (tip.value is None) != bool(np.isnan(n)) or (
                    tip.value is not None and not near(tip.value, max(n, 0), 0.5)):
                bad.append(f'{(u, v)} {tip.value}, not {n}')
            else:
                ok += 1
    check('mandelbrot', ok == 8, f'{ok} of 8 {bad}')
    yield from look(CENTER + [0, -40.0, 30.0])
    log('    says: ' + str(tip_._said).replace('\n', ' | '))
    picture('mandelbrot', [actor])
    actor.actor_destroy()
    yield

    # ga graphs: what is at every point must be a point
    for name in ga_graph.EXAMPLES:
        gr = ga_graph.show(name, location=vec(CENTER))
        for _ in range(3):
            yield
        pts = [q for q in gr.prims if q.kind == 'point']
        hits, bad = 0, []
        c, r = gr._ball()
        for q in pts[:6]:
            w = gr.handle._world(q.pts)[0]
            # from further out on its own side, so that nothing is in front
            o = w + (w - c) / (np.linalg.norm(w - c) + 1e-9) * 3 * r + [-2 * r, 0, 0]
            aim(w, o)
            tip = gr.handle.tooltip(*mouse['ray'])
            if tip is None:
                bad.append('nothing')
            else:
                hits += 1
                if np.linalg.norm(np.asarray(tip.at) - w) < 1.0 and not np.allclose(
                        tip.color, ga_graph._linear(q.color)[:3], atol=1e-6):
                    others = [k for k in pts if np.allclose(gr.handle._world(k.pts)[0], w, atol=1)]
                    if len(others) < 2:
                        bad.append(f'color {tip.color} {q.color}')
        check(f'ga {name}', hits and not bad, f'{hits} points {bad}')
        gr.clear()
        yield

    # everything else: no errors, and quick
    slow = []
    original = ex.create_plotter
    jobs = [(n, f, True) for n, f in ex.SWAPTUBE_EXAMPLES] + [
        (f.__name__[5:], f, False) for _, f in ex.ALL_TESTS]
    silent, errors = [], []
    for name, fn, swap in jobs:
        plots = []

        def make(*a, **k):
            k.update(world=world, origin=vec(CENTER), units_per_uu=45.0,
                     debug=False, advanced_debug=False)
            q = original(*a, **k)
            q.mesh_mode = 'glb'
            plots.append(q)
            return q
        try:
            if swap:
                plots = [fn(ex.plotter_factory(world, vec(CENTER)))]
            else:
                ex.create_plotter = make
                fn()
        except Exception:
            errors.append(f'{name}: {traceback.format_exc()[-200:]}')
            continue
        finally:
            ex.create_plotter = original
        yield
        for p in plots:
            if p._frame is None:
                continue
            lo, hi = p._frame
            size = np.linalg.norm(hi - lo)
            rnd = np.random.default_rng(1)
            got, worst = 0, 0.0
            for k in range(25):
                at = p._to_world(lo + rnd.random(3) * (hi - lo))
                o = p.grab_center() + [-1.2 * size, 0.3 * size, 0.9 * size]
                if k == 0 and p.factory.lines:      # the first thing drawn
                    at = p.grab_lines()[0][-1]
                aim(at, o)
                t0 = time.perf_counter()
                try:
                    tip = p.tooltip(*mouse['ray'])
                    if tip is not None:
                        got += 1
                        pt.format_tip(tip, p.tooltip_step(1.0))
                except Exception:
                    errors.append(f'{name}: {traceback.format_exc()[-300:]}')
                    break
                worst = max(worst, time.perf_counter() - t0)
            if not got:
                silent.append(name)
            slow.append((worst, name))
            p.clear()
        yield
    check('every example', not errors, '\n'.join(errors))
    check('something to say', len(silent) <= 4, f'nothing hit by 25 rays: {silent}')
    slow.sort(reverse=True)
    check('quick', slow[0][0] < 0.03,
          ', '.join(f'{n} {1e3 * s:.1f} ms' for s, n in slow[:5]))
    check('no exception', not plot_grab._failed)
    log(f'{sum(results)} of {len(results)} checks passed')


class TooltipTests:
    """PyActor: runs everything, then quits."""

    def begin_play(self):
        import unreal_engine as ue
        self.dir = os.path.abspath(os.path.join(
            ue.get_content_dir(), '..', 'Saved', 'TooltipRenders'))
        os.makedirs(self.dir, exist_ok=True)
        self.gen, self.frames = None, 0
        self.file = open(os.path.join(self.dir, 'results.txt'), 'w', encoding='utf8')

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
                self.gen = steps(self.log, self.dir)
            next(self.gen)
            return
        except StopIteration:
            pass
        except Exception:
            self.log('FAIL ' + traceback.format_exc())
        self.file.close()
        self.uobject.quit_game()


if __name__ == '__main__':
    unittest.main()
