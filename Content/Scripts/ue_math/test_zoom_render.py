"""
test_zoom_render.py - render the zoomable Mandelbrot plot in Unreal and check it

    shader      the picture against numpy, at home and zoomed in
    layout      which way round the picture is, and where its frame is
    scroll      a ray through a point of the frame zooms there
    moved       between images the last one is moved to where it belongs
    blocked     something in front of the plot takes the wheel away from it
    gc          it still redraws after a garbage collection
    time        time of one image, until the GPU has finished it

Runs as the game's main PyActor (ZoomTests) in an empty map, the way
test-graph-renders.bat runs test_ga_graph. Pictures and results.txt go to
Saved/ZoomRenders.
"""

import math
import os
import time
import traceback

import numpy as np

import unreal_engine as ue
from unreal_engine import FRotator, FVector

SIZE = 512
CENTER = (0.0, 0.0, 20000.0)
FRAME_W, FRAME_H = 384, 288         # pixels of the plot in the picture
COMPILE_TIMEOUT = 180.0


def out_dir():
    d = os.path.abspath(os.path.join(ue.get_content_dir(), '..', 'Saved', 'ZoomRenders'))
    os.makedirs(d, exist_ok=True)
    return d


def save(img, name):
    from PIL import Image
    Image.fromarray(img).save(os.path.join(out_dir(), name + '.png'))


def expected(plot):
    """(FRAME_H, FRAME_W, 3) sRGB of the plot's view, by numpy; row 0 on top."""
    from ue_math import ue_math_color as umc
    view = plot.zoom.view
    u = (np.arange(FRAME_W) + 0.5) / FRAME_W - 0.5
    v = 0.5 - (np.arange(FRAME_H) + 0.5) / FRAME_H
    c = (view.cx + u * view.width)[None] + 1j * (view.cy + v * view.height)[:, None]
    z = np.zeros_like(c)
    out, val = np.zeros(c.shape, bool), np.zeros(c.shape)
    for i in range(int(plot._iterations(view))):
        live = ~out
        if not live.any():
            break
        z[live] = z[live] ** 2 + c[live]
        gone = live & (np.abs(z) > 256)
        val[gone] = i + 1 - np.log2(np.log2(np.abs(z[gone])))
        out |= gone
    rgb = umc.colormap(plot.colormap)((np.maximum(val, 0) + 100) / plot.period % 1.0)
    rgb = np.array(rgb)
    rgb[~out] = 0.0
    return umc.linear_to_srgb(rgb)


def score(got, want):
    """Correlation, 1 = the same picture."""
    if got.std() < 1e-6 or want.std() < 1e-6:
        return 0.0
    return float(np.corrcoef(got.ravel(), want.ravel())[0, 1])


class Camera:
    """Looks along +X at CENTER, 200 UU away; 256 px of its picture are 200 UU."""

    def __init__(self, world):
        from unreal_engine.classes import KismetRenderingLibrary, SceneCapture2D
        x, y, z = CENTER
        self.rt = KismetRenderingLibrary.CreateRenderTarget2D(world, SIZE, SIZE)
        self.actor = world.actor_spawn(SceneCapture2D, FVector(x - 200, y, z),
                                       FRotator(0, 0, 0))
        c = self.comp = self.actor.get_actor_component_by_type(
            ue.find_class('SceneCaptureComponent2D'))
        c.TextureTarget = self.rt
        c.PrimitiveRenderMode = 2       # PRM_UseShowOnlyList
        c.bCaptureEveryFrame = False
        c.bCaptureOnMovement = False
        c.FOVAngle = 90.0
        c.CaptureSource = 0             # SCS_SceneColorHDR: no tone mapping

    def picture(self, actor):
        self.comp.ShowOnlyActors = [actor]
        self.comp.CaptureScene()
        raw = np.frombuffer(bytes(self.rt.render_target_get_data()), np.uint8)
        return raw.reshape(SIZE, SIZE, 4)[:, :, 2::-1].copy()


def frame_of(img):
    y, x = (SIZE - FRAME_H) // 2, (SIZE - FRAME_W) // 2
    return img[y:y + FRAME_H, x:x + FRAME_W] / 255.0


def steps(log):
    from unreal_engine_tools import get_world
    from ue_math.plot_view import View
    from ue_spawn import spawn_zoom_plot
    import plot_scroll
    world = get_world()
    results = []

    def check(name, ok, text=''):
        results.append(bool(ok))
        log(f'{"PASS" if ok else "FAIL"} {name}: {text}')

    cam = Camera(world)
    actor = spawn_zoom_plot(FVector(*CENTER), x_range=(-2.2, 0.8),
                            y_range=(-1.125, 1.125), pixels=512)
    check('spawn', actor is not None)
    if actor is None:
        return
    plot = actor.get_py_proxy()

    def compare(name, least):
        img = cam.picture(actor)
        save(img, name)
        want = expected(plot)
        save(np.rint(want * 255).astype(np.uint8), name + '_numpy')
        got = frame_of(img)
        s = score(got, want)
        flipped = max(score(got[:, ::-1], want), score(got[::-1], want),
                      score(got[::-1, ::-1], want))
        check(name, s > least, f'correlation {s:.3f}, best flipped {flipped:.3f}')
        return img, s, flipped

    # Shaders compile in the background; until then nothing sensible is drawn
    t0 = time.time()
    want = expected(plot)
    while time.time() - t0 < COMPILE_TIMEOUT:
        plot._plan.invalidate()
        for _ in range(15):
            yield
        if score(frame_of(cam.picture(actor)), want) > 0.6:
            break
    log(f'ready after {time.time() - t0:.0f} s')
    plot._plan.invalidate()
    yield
    img, s, flipped = compare('home', 0.85)
    ys, xs = np.nonzero(img.astype(int).sum(axis=2) > 30)
    box = (xs.min(), xs.max(), ys.min(), ys.max()) if len(xs) else None
    check('frame', box is not None and max(abs(int(a) - b) for a, b in zip(
        box, (64, 447, 112, 399))) <= 3, f'bright pixels in {box}')

    # a ray from the camera through a point right of and above the middle
    pc = actor.get_player_controller()
    origin = FVector(CENTER[0] - 200, CENTER[1], CENTER[2])
    du, dv = 0.3, 0.35
    d = np.array([200.0, du * 300, dv * 225])
    d /= np.linalg.norm(d)
    direction = FVector(*[float(a) for a in d])
    uv = (0.5 + du, 0.5 + dv)
    h = plot.hit(origin, direction)
    check('hit', h is not None and math.dist(h[1], uv) < 1e-4, f'{h}')
    check('miss', plot.hit(origin, FVector(0.0, 1.0, 0.0)) is None
          and plot.hit(origin, FVector(-1.0, 0.0, 0.0)) is None)

    real_ray = plot_scroll.pointer_ray
    r = real_ray(pc)
    check('camera ray', r is not None, f'cursor {pc.bShowMouseCursor}: {r}')
    pc.bShowMouseCursor = not pc.bShowMouseCursor
    try:
        r = real_ray(pc)
        log(f'    cursor {pc.bShowMouseCursor}: {r}')
    finally:
        pc.bShowMouseCursor = not pc.bShowMouseCursor
    plot_scroll.pointer_ray = lambda pc: (origin, direction)

    p = plot.zoom.view.point(*uv)
    check('scroll taken', plot_scroll.scroll(+1, pc))
    for _ in range(600):
        yield
        if not plot.zoom.moving:
            break
    q = plot.zoom.view.point(*uv)
    check('zoomed there', abs(plot.zoom.magnification - 1.25) < 1e-3
          and math.dist(p, q) < 1e-3, f'x{plot.zoom.magnification:.3f} {p} {q}')

    # a view that looks different upside down
    target = (0.5 + (-0.16 + 0.7) / 3.0, 0.5 + 1.03 / 2.25)

    def zoom_in():
        plot.reset_view()
        plot.zoom_at(target[0], target[1], 8)
        while plot.zoom.moving:
            yield
        for _ in range(3):
            yield
    yield from zoom_in()
    _, s, flipped = compare('zoomed', 0.8)
    check('layout', s > flipped + 0.15, f'{s:.3f} against {flipped:.3f}')

    plot.reset_view()
    plot._plan.INTERVAL = 1e9
    plot.zoom_at(target[0], target[1], 3)
    for _ in range(2):
        plot.zoom.tick(0.03)
        plot._update(0.03)
    check('not redrawn', plot.zoom.moving and plot._plan.front == plot.zoom.home)
    compare('moved', 0.7)
    plot.reset_view()
    plot.zoom_at(0.5, 0.5, -2)
    for _ in range(2):
        plot.zoom.tick(0.03)
        plot._update(0.03)
    compare('moved_out', 0.7)
    del plot._plan.INTERVAL

    plot.reset_view()
    spot = FVector(*[float(a) for a in np.array(CENTER) + [-200, 0, 0] + d * 100])
    from maps.hacker_map.ui import CUBE, spawn_mesh
    cube = spawn_mesh(CUBE, spot, scale=FVector(0.3, 0.3, 0.3), collision=True)
    yield
    check('blocked', not plot_scroll.scroll(+1, pc))
    cube.actor_destroy()
    yield
    check('unblocked', plot_scroll.scroll(+1, pc))

    from unreal_engine.classes import KismetSystemLibrary
    KismetSystemLibrary.CollectGarbage()
    for _ in range(20):
        yield
    yield from zoom_in()
    compare('after_gc', 0.8)

    # time: draw, then read the camera's picture back, which the GPU does
    # after the draw; less the same with next to nothing to compute
    lib = plot._lib
    front = plot._targets['front']

    def ms(draw):
        times = []
        for _ in range(9):
            cam.rt.render_target_get_data()
            t = time.perf_counter()
            draw()
            cam.rt.render_target_get_data()
            times.append(1e3 * (time.perf_counter() - t))
        return sorted(times)[4]

    for pixels in (512, 1024):
        rt = lib.CreateRenderTarget2D(world, pixels, pixels, 9)
        plot.pixels, plot._targets['front'] = pixels, rt
        plot._draw('front', View(50, 50, 1, 1), False)
        base = ms(lambda: plot._draw('front', View(50, 50, 1, 1), False))
        log(f'TIME {pixels} nothing (subtracted below): {base:.1f} ms')
        for label, view in (
                ('home', plot.zoom.home),
                ('seahorses', View(-.743643887, .131825904, 1e-3, .75)),
                ('all inside', View(-0.1225, 0.7449, 0.05, .75))):
            for final in (False, True):
                t = ms(lambda: plot._draw('front', view, final))
                log(f'TIME {pixels} {label}{" final" if final else ""}: '
                    f'{t - base:.1f} ms, {plot._iterations(view):.0f} iterations')
                yield
    plot.pixels, plot._targets['front'] = 512, front

    actor.actor_destroy()
    yield
    check('destroyed', not plot_scroll.scroll(+1, pc) and not plot_scroll._targets)
    log(f'{sum(results)} of {len(results)} checks passed')


class ZoomTests:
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
