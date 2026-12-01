"""
test_interact_render.py - rotate, zoom, pan and move every kind of plot in Unreal

Every MathPlotter example (ue_math_examples.ALL_TESTS), every swaptube example
and every ga_graph example is drawn, then handled with a replaced mouse:

    rotate      drag on a line that can be seen
    pan         drag on the rest of it: the content follows, the frame stays
    zoom        wheel: the point pointed at stays, the redraw has no errors and
                nothing outside the frame
    reset       back to the first view
    move        right drag: everything moves along

Runs as the game's main PyActor (InteractTests), see test_zoom_render.
Results and pictures: Saved/InteractRenders. Set INTERACT_ONLY to one name.
"""

import os
import time
import traceback

import numpy as np

import unreal_engine as ue
from unreal_engine import FRotator, FVector

from ue_math import plot_grab, quat

CENTER = np.array([0.0, 0.0, 20000.0])


def out_dir():
    d = os.path.abspath(os.path.join(ue.get_content_dir(), '..', 'Saved', 'InteractRenders'))
    os.makedirs(d, exist_ok=True)
    return d


def vec(a):
    return FVector(*[float(c) for c in a])


def arr(v):
    return np.array([v.x, v.y, v.z])


class Camera:
    def __init__(self, world):
        from unreal_engine.classes import KismetRenderingLibrary, SceneCapture2D
        self.rt = KismetRenderingLibrary.CreateRenderTarget2D(world, 400, 400)
        self.actor = world.actor_spawn(SceneCapture2D, vec(CENTER), FRotator(0, 0, 0))
        c = self.comp = self.actor.get_actor_component_by_type(
            ue.find_class('SceneCaptureComponent2D'))
        c.TextureTarget = self.rt
        c.PrimitiveRenderMode = 2
        c.bCaptureEveryFrame = c.bCaptureOnMovement = False
        c.FOVAngle = 50.0

    def picture(self, actors, at, distance, source=0):
        self.actor.set_actor_location(vec(at - [distance, 0, 0]))
        self.comp.CaptureSource = source
        self.comp.ShowOnlyActors = list(actors)
        self.comp.CaptureScene()
        raw = np.frombuffer(bytes(self.rt.render_target_get_data()), np.uint8)
        return raw.reshape(400, 400, 4)[:, :, 2::-1].copy()

    def both(self, actors, at, distance):
        """Emissive (images) and base colour (lit things) in one."""
        return np.maximum(self.picture(actors, at, distance, 0),
                          self.picture(actors, at, distance, 7))


def steps(log):
    import click_helpers
    import plot_scroll
    import ue_math.ue_math_examples as ex
    from ue_math import ga_graph
    from unreal_engine.classes import DirectionalLight
    from unreal_engine_tools import get_world
    from PIL import Image
    world = get_world()
    only = os.environ.get('INTERACT_ONLY')
    results, sheet = [], []
    mouse = {'down': False, 'right': False, 'ray': None,
             'forward': np.array([1.0, 0, 0])}
    click_helpers.is_mouse_down = lambda pc: mouse['down']
    plot_grab._buttons = lambda pc: (mouse['down'], mouse['right'])
    plot_grab._ray = lambda pc: (
        None if mouse['ray'] is None else (*mouse['ray'], mouse['forward']))
    plot_scroll.pointer_ray = lambda pc: (vec(mouse['ray'][0]), vec(mouse['ray'][1]))
    world.actor_spawn(DirectionalLight, vec(CENTER), FRotator(0, -40, 20))
    cam = Camera(world)

    def aim(eye, at):
        d = np.asarray(at, dtype=float) - eye
        mouse['ray'] = (np.asarray(eye, dtype=float), d / np.linalg.norm(d))

    def settle(p, seconds=0.5):
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < seconds:
            yield

    def press(target, eye, at, right=False, hold=False):
        mouse['down'] = mouse['right'] = False
        aim(eye, at)
        yield
        mouse['right' if right else 'down'] = True
        yield
        yield
        g = plot_grab.GRAB
        got = g.mode if g.held is target else None
        if not hold:
            mouse['down'] = mouse['right'] = False
            yield
        return got

    def release():
        mouse['down'] = mouse['right'] = False
        yield
        yield

    def plotter(name, make):
        problems = []
        p = make()
        for _ in range(4):
            yield
        if p._frame is None:
            return [f'not interactive ({len(p.factory._spawned)} actors, '
                    f'{[i["type"] for i in p._queue]})']
        if p.render_errors:
            problems.append(f'render errors {p.render_errors}')
        lo, hi = p._frame
        size = float(np.linalg.norm(hi - lo))
        c = p.grab_center()
        # ground plots are seen from above, at an angle
        n = np.array([1.0, 0, 0])
        if p._is_flat():
            n = np.eye(3)[p._flat_axis()]
        eye = c - (n if n[0] else -n) * 1.6 * size + [0.0, 0.09 * size, 0.0]
        if n[0]:
            eye = eye + [0, 0, 0.12 * size]
        dist = 1.35 * size
        mouse['forward'] = (c - eye) / np.linalg.norm(c - eye)
        pics = [cam.both(p.factory._spawned, c, dist)]
        n_actors = len(p.factory._spawned)
        times = []

        # rotate by a line
        a, b, _ = p.grab_lines()
        mids = (a + b) / 2
        order = np.argsort(np.linalg.norm(mids - eye, axis=1))
        tries = list(order[:40]) + list(order[:: max(1, len(order) // 20)])
        mode = None
        for i in tries:
            mode = yield from press(p, eye, mids[i], hold=True)
            if mode == 'turn':
                break
        if mode != 'turn':
            problems.append('no line to rotate it by')
        else:
            side = np.cross([0, 0, 1.0], c - eye)
            side = (side / np.linalg.norm(side) if np.linalg.norm(side) > 1e-6
                    else np.array([0, 1.0, 0]))
            aim(eye, mids[i] + side * 0.15 * size)
            yield
            yield
            turned = 2 * np.degrees(np.arccos(min(1, abs(p.rotation[3]))))
            if turned < 3:
                problems.append(f'turned only {turned:.1f} deg')
        yield from release()
        pics.append(cam.both(p.factory._spawned, c, dist))
        q_ = p.rotation

        # pan: somewhere on it that is no line
        p.rotation = quat.IDENTITY
        rnd = np.random.default_rng(3)
        mode, at = None, None
        for _ in range(60):
            at = p._to_world(lo + (0.2 + 0.6 * rnd.random(3)) * (hi - lo))
            mode = yield from press(p, eye, at, hold=True)
            if mode == 'pan':
                break
            yield from release()
        if mode != 'pan':
            problems.append('nothing to pan it by')
        else:
            frame0 = [arr(x.get_actor_location()) for x in p._chrome]
            before = p.shift.copy()
            s0, d0 = p._motion()
            side = np.array([0, 0.12 * size, 0.0])
            aim(eye, at + side)
            yield
            yield
            if np.linalg.norm(p.shift - before) < 0.02 * size:
                problems.append(f'panned only {np.linalg.norm(p.shift - before):.1f}')
            if [1 for x, w in zip(p._chrome, frame0)
                    if np.linalg.norm(arr(x.get_actor_location()) - w) > 0.5]:
                problems.append('the frame moved while panning')
        yield from release()
        yield from settle(p)
        if p._stale():
            problems.append('not redrawn after panning')
        if p.render_errors:
            problems.append(f'after panning: {p.render_errors}')
        times.append(p._draw_time or 0)
        pics.append(cam.both(p.factory._spawned, c, dist))
        p.reset_view()

        # zoom: three notches at a point of the frame
        aim(eye, c + (at - c) * 0.5)
        h = p.hit(vec(mouse['ray'][0]), vec(mouse['ray'][1]))
        if h is None:
            problems.append('wheel misses it')
        else:
            u0 = h[1]
            taken = [plot_scroll.scroll(+1) for _ in range(3)]
            if not all(taken):
                problems.append(f'wheel {taken}')
            had = bool(p.factory.meshes) and p._mesh_hit(*mouse['ray']) is not None
            yield from settle(p, 0.8)
            if had:
                at_ = p._mesh_hit(*mouse['ray'])
                if at_ is None or np.linalg.norm(at_ - u0) > 0.06 * size:
                    problems.append(f'surface pointed at is now at {at_}, was {u0}')
            want = 0.8 ** -3
            if abs(p.zoom_level - want) > 0.01:
                problems.append(f'zoomed x{p.zoom_level:.3f}')
            # the same content point is still there
            q = p.zoom_level * u0 + p.shift
            if np.linalg.norm(q - u0) > 0.01 * size:
                problems.append(f'anchor moved {np.linalg.norm(q - u0):.1f}')
            if p._stale() or p.render_errors:
                problems.append(f'redraw stale {p._stale()} {p.render_errors}')
            # nothing outside of the frame
            e = None
            lines = p.factory.lines[p._chrome_lines:]
            if lines:
                pts = np.concatenate([l for l, _ in lines])
                flat = p._flat_axis() if p._is_flat() else None
                over = np.maximum(p._frame[0] - pts, pts - p._frame[1])
                if flat is not None:
                    over[:, flat] = 0
                if over.max() > 1.0:
                    problems.append(f'lines {over.max():.1f} UU outside the frame')
            times.append(p._draw_time or 0)
        pics.append(cam.both(p.factory._spawned, c, dist))
        p.reset_view()
        yield
        back = cam.both(p.factory._spawned, c, dist)
        n_back = len(p.factory._spawned)
        if abs(n_back - n_actors) > 0.02 * n_actors + 1:
            problems.append(f'{n_back} actors after reset, {n_actors} at first')
        diff = np.abs(back.astype(int) - pics[0]).max(axis=2) > 40
        if diff.mean() > 0.02:
            problems.append(f'{100 * diff.mean():.1f} % of the picture differs after reset')

        # move
        locs = [arr(x.get_actor_location()) for x in p.factory._spawned]
        mode = yield from press(p, eye, at, right=True, hold=True)
        if mode != 'move':
            problems.append(f'right drag: {mode}')
        else:
            o0 = p._origin()
            aim(eye, at + [0, 0.1 * size, 0])
            yield
            yield
            d = p._origin() - o0
            off = max(np.linalg.norm(arr(x.get_actor_location()) - w - d)
                      for x, w in zip(p.factory._spawned, locs))
            if np.linalg.norm(d) < 0.03 * size or off > 0.5:
                problems.append(f'moved {np.linalg.norm(d):.1f}, off by {off:.2f}')
        yield from release()
        p.set_view(1.4, (10.0, 5.0, 0.0))       # draws at its new place
        yield from settle(p)
        if p._stale():
            problems.append('not redrawn after moving')
        sheet.append(np.concatenate(pics, axis=1))
        log(f'    {name}: {n_actors} actors, redraw ' +
            ', '.join(f'{1e3 * t:.0f} ms' for t in times))
        p.clear()
        yield
        if p in plot_grab._targets or p in plot_scroll._targets:
            problems.append('still registered')
        return problems

    def ga(name, scene):
        problems = []
        g = scene()
        for _ in range(4):
            yield
        h = g.handle
        if h is None or not h.grab_valid():
            return ['not interactive']
        c, r = g._ball()
        normal = g._plane_normal()
        fwd = np.array([1.0, 0, 0]) if normal is None or abs(normal[0]) > .5 else -abs(normal)
        eye = c - fwd * 4 * r + [0, 0.1 * r, 0.1 * r]
        mouse['forward'] = (c - eye) / np.linalg.norm(c - eye)
        if h._flat and h.grab_lines() is not None:
            a, b, _ = h.grab_lines()
            mode = None
            for m in ((a + b) / 2)[:40]:
                mode = yield from press(h, eye, m, hold=True)
                if mode == 'turn':
                    break
            if mode != 'turn':
                problems.append('no line to rotate it by')
            else:
                aim(eye, m + [0, 0.3 * r, 0.3 * r])
                yield
                yield
                if abs(h.rotation[3]) > 0.999:
                    problems.append('did not turn')
            yield from release()
            h.rotation = quat.IDENTITY
        mode = yield from press(h, eye, c + [0, 0.37 * r, 0.41 * r], right=True, hold=True)
        # only bodies of 2D graphs can be pressed beside their lines
        if h._flat:
            o0 = h.grab_center()
            if mode != 'move':
                problems.append(f'right drag: {mode}')
            else:
                aim(eye, c + [0, 0.6 * r, 0.41 * r])
                yield
                yield
                if np.linalg.norm(h.grab_center() - o0) < 0.1 * r:
                    problems.append('did not move')
        yield from release()
        c, r = g._ball()
        aim(eye, c + [0, 0.2 * r, 0.1 * r])
        s0 = g.opts['scale']
        if not plot_scroll.scroll(+1):
            problems.append('wheel not taken')
        yield
        if not np.isclose(g.opts['scale'], s0 / 0.8):
            problems.append('did not zoom')
        if g.errors:
            problems.append(f'errors {g.errors}')
        g.clear()
        yield
        if h in plot_grab._targets:
            problems.append('still registered')
        return problems

    def made(fn, swap):
        """Runs an example test and yields each plotter it makes."""
        original, plots = ex.create_plotter, []

        def make(*a, **k):
            k.update(world=world, origin=vec(CENTER), units_per_uu=45.0,
                     debug=False, advanced_debug=False)
            p = original(*a, **k)
            p.mesh_mode = 'glb'
            plots.append(p)
            return p
        ex.create_plotter = make
        try:
            fn()
        finally:
            ex.create_plotter = original
        return plots

    def report(name, problems):
        results.append(not problems)
        log(f'{"FAIL" if problems else "PASS"} {name}')
        for q in problems:
            log('    ' + q)

    def guarded(name, gen):
        try:
            problems = yield from gen
        except Exception:
            problems = [traceback.format_exc()]
        mouse['down'] = mouse['right'] = False
        report(name, problems)
        yield
        plot_grab.GRAB.release()

    for name, fn in ex.SWAPTUBE_EXAMPLES:
        if not only or only == name:
            make = ex.plotter_factory(world, vec(CENTER))
            yield from guarded('swaptube_' + name, plotter(name, lambda: fn(make)))
            if len(sheet) == 9:
                Image.fromarray(np.concatenate(sheet)).save(
                    os.path.join(out_dir(), 'swaptube.png'))
    sheet.clear()
    for label, fn in ex.ALL_TESTS:
        name = fn.__name__[5:]
        if only and only != name:
            continue
        try:
            plots = made(fn, None)
        except Exception:
            report(name, [traceback.format_exc()])
            continue
        shown = [p for p in plots if p.factory._spawned]
        if not shown:
            log(f'SKIP {name}: draws nothing')
        # drawn at the same place: hide all but one by moving them away
        for k, p in enumerate(shown[1:]):
            if p._frame is not None:
                p.move_by(np.array([0, 0, -5000.0 * (k + 1)]))
        for k, p in enumerate(shown):
            if k and p._frame is not None:
                p.move_by(np.array([0, 0, 5000.0 * k]))
            yield from guarded(f'{name}{k or ""}', plotter(name, lambda: p))
        if len(sheet) >= 8:
            Image.fromarray(np.concatenate(sheet)).save(
                os.path.join(out_dir(), f'{name}.png'))
            sheet.clear()
    # mesh modes
    from ue_math.ue_math_plotter import create_plotter
    for mode in ('mesh_section', 'triangles', 'spheres', 'sphere_lines'):
        def make():
            p = create_plotter(world=world, origin=vec(CENTER), x_range=(-2, 2),
                               y_range=(-2, 2), z_range=(-1, 1), units_per_uu=80.0)
            p.mesh_mode = mode
            p.grid(True, mode='3d')
            p.colormap_surface(lambda x, y: np.sin(x) * np.cos(y), resolution=10)
            return p.show()
        if not only or only == mode:
            yield from guarded('mode_' + mode, plotter(mode, make))
    for name in ga_graph.EXAMPLES:
        if not only or only == 'ga':
            yield from guarded('ga_' + name, ga(name, lambda: ga_graph.show(
                name, location=vec(CENTER))))
    if sheet:
        Image.fromarray(np.concatenate([s for s in sheet])).save(
            os.path.join(out_dir(), 'rest.png'))
    if plot_grab._failed:
        report('plot_grab', ['raised an exception, see the log'])
    log(f'{sum(results)} of {len(results)} checks passed')


class InteractTests:
    """PyActor: runs everything, then quits."""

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
