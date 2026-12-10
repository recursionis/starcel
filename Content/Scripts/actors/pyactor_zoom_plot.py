"""
pyactor_zoom_plot.py - a Mandelbrot set that zooms where you point and scroll

Spawn with ue_spawn.spawn_zoom_plot(). The set is computed on the GPU, into
render targets and only when the view changes; every frame in between the last
images are just moved and scaled (see ue_math.plot_view).

    plot = spawn_zoom_plot(location=FVector(0, 0, 300)).get_py_proxy()
    plot.zoom_at(0.3, 0.6, 5)       # 5 notches in at that point of the frame
    plot.reset_view()
    plot.set_colormap('inferno')    # nothing is computed again

The plane is the actor's root component, so moving, turning and scaling the
actor moves the plot. Needs the materials of materials.build_zoom_materials.
"""

import math

import numpy as np
import unreal_engine as ue
from unreal_engine import FLinearColor, FVector

import plot_scroll
from ue_math import plot_grab, quat
from ue_math.plot_view import LayerPlan, View, ZoomView

MANDELBROT = '/Game/Materials/M_ZoomMandelbrot.M_ZoomMandelbrot'
DISPLAY = '/Game/Materials/M_ZoomDisplay.M_ZoomDisplay'
# 4 colours in a loop, as swaptube's mandelbrot.cu
DEFAULT_COLORMAP = ['#ffffff', '#000088', '#000000', '#000088', '#ffffff']

PLANE = 100.0               # UU along the sides of BasicShapes/Plane
RTF_RGBA32F = 9             # ETextureRenderTargetFormat

# (roll, pitch, yaw) that puts the plane's X (right in the plot) and Y (down in
# the plot) where ue_math_plotter's orientations of the same name have them
ORIENTATIONS = {
    'wall_graph':   (90.0, 0.0, 90.0),
    'ground_table': (180.0, 0.0, 90.0),
}


def _vec(a):
    return FVector(*[float(c) for c in a])


class PyActorZoomPlot:
    x_range = (-2.2, 0.8)
    y_range = (-1.5, 1.5)
    colormap = DEFAULT_COLORMAP
    period = 60.0               # iterations in one round of the colormap
    pixels = 1024               # along both sides of the images
    iterations = (200, 120, 2000)   # at home, more per doubling, at most
    FRAME_WIDTH = 2.0           # UU
    moving_samples = 1          # per pixel and axis, while the view moves
    final_samples = 2           # and once it has stopped

    def begin_play(self):
        self.zoom = None

    # set up

    def setup(self):
        """Called by spawn_zoom_plot once the plane and settings are there."""
        from unreal_engine.classes import KismetRenderingLibrary, Material
        self._lib = KismetRenderingLibrary
        (x0, x1), (y0, y1) = self.x_range, self.y_range
        self.zoom = ZoomView(View((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0,
                                  (y1 - y0) / (x1 - x0)), self.pixels)
        self._plan = LayerPlan()
        self._plane = self.uobject.get_actor_root_component()
        world = self.uobject.get_world()

        compute = ue.load_object(Material, MANDELBROT)
        self._compute, self._targets = {}, {}
        for name in ('front', 'back'):
            self._targets[name] = self._lib.CreateRenderTarget2D(
                world, self.pixels, self.pixels, RTF_RGBA32F)
            self._compute[name] = self._plane.create_material_instance_dynamic(
                compute)
        self._mid = self._plane.create_material_instance_dynamic(
            ue.load_object(Material, DISPLAY))
        self._mid.set_material_texture_parameter('FrontTex', self._targets['front'])
        self._mid.set_material_texture_parameter('BackTex', self._targets['back'])
        self.set_colormap(self.colormap)
        self._plane.set_material(0, self._mid)
        # Unused slots: they keep these from the garbage collector, as nothing
        # but Python refers to them
        for slot, mid in enumerate(self._compute.values(), 1):
            self._plane.set_material(slot, mid)
        self._update(0.0)
        self._make_frame()
        plot_scroll.register(self)
        plot_grab.register(self)

    def set_colormap(self, colormap, period=None):
        """Name or list of '#rrggbb', see ue_math_color. It repeats, so it
        looks best if it ends with the colour it starts with."""
        from PIL import Image
        from ue_math import ue_math_color as umc
        from unreal_engine_tools import pil_image_to_texture
        umc.check_colormap(colormap)
        self.colormap = colormap
        self.period = period or self.period
        n = 512
        rgb = umc.linear_to_srgb(umc.colormap(colormap)((np.arange(n) + 0.5) / n))
        row = np.rint(rgb * 255).astype(np.uint8)[None]
        self._palette = pil_image_to_texture(Image.fromarray(row))
        self._mid.set_material_texture_parameter('PaletteTex', self._palette)
        self._mid.set_material_vector_parameter(
            'Palette', FLinearColor(100.0, 1.0 / self.period, 0.0, 0.0))

    # view

    def zoom_at(self, u, v, steps):
        """*steps* wheel notches at (u, v): 0..1 from the lower left corner."""
        self.zoom.zoom_at(u, v, steps)

    def reset_view(self):
        self.zoom.reset()
        self._plan.invalidate()
        self._update(0.0)

    def tick(self, dt):
        if getattr(self, 'zoom', None) is None:
            return
        self.zoom.tick(dt)
        self._update(dt)

    def _update(self, dt):
        view = self.zoom.view
        draws = self._plan.step(view, self.zoom.moving, dt)
        for name, layer, final in draws:
            self._draw(name, layer, final)
        if draws or view != getattr(self, '_shown', None):
            for param, layer in (('Front', self._plan.front),
                                 ('Back', self._plan.back)):
                s, du, dv = view.inside(layer)
                self._mid.set_material_vector_parameter(
                    param, FLinearColor(s, du, dv, float(self.pixels)))
            self._shown = view

    def _iterations(self, view):
        base, more, most = self.iterations
        depth = math.log2(max(1.0, self.zoom.home.width / view.width))
        return min(most, base + more * depth)

    def _draw(self, name, view, final):
        mid = self._compute[name]
        mid.set_material_vector_parameter(
            'View', FLinearColor(view.cx, view.cy, view.width, view.height))
        samples = self.final_samples if final else self.moving_samples
        mid.set_material_vector_parameter('Image', FLinearColor(
            float(self.pixels), float(samples), float(self._iterations(view)), 0.0))
        self._lib.DrawMaterialToRenderTarget(
            self.uobject.get_world(), self._targets[name], mid)

    # turning it, by dragging the frame (ue_math.plot_grab)

    def _make_frame(self):
        """Four thin bars along the edges; children of the plane."""
        from unreal_engine.classes import Material, StaticMesh, StaticMeshComponent
        from unreal_engine.enums import EComponentMobility
        s = self.uobject.get_actor_transform().scale
        mesh = ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube.Cube')
        mat = ue.load_object(Material, '/Game/Materials/M_ColorUnlit.M_ColorUnlit')
        t = self.FRAME_WIDTH / PLANE        # sizes in units of the cube
        tx, ty = t / s.x, t / s.y
        for k, (x, y, sx, sy) in enumerate((
                (0, -50, 1 + tx, ty), (0, 50, 1 + tx, ty),
                (-50, 0, tx, 1 + ty), (50, 0, tx, 1 + ty))):
            c = self.uobject.add_actor_component(StaticMeshComponent, f'Frame{k}')
            c.Mobility = EComponentMobility.Movable
            c.K2_AttachToComponent(self._plane, '', 0, 0, 0, False)
            c.SetStaticMesh(mesh)
            c.set_relative_location(FVector(x, y, 0))
            c.set_relative_scale(FVector(sx, sy, t / s.z))
            mid = c.create_material_instance_dynamic(mat)
            mid.set_material_vector_parameter('Color', FVector(0.5, 0.5, 0.5))
            c.set_material(0, mid)

    @property
    def rotation(self):
        return plot_grab.actor_quat(self.uobject)

    @rotation.setter
    def rotation(self, q):
        plot_grab.set_actor_quat(self.uobject, quat.normalized(q))

    def grab_world(self):
        return self.uobject.get_world()

    def grab_center(self):
        c = self.uobject.get_actor_location()
        return np.array([c.x, c.y, c.z])

    def grab_lines(self):
        s = self.uobject.get_actor_transform().scale
        corners = (np.array([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]])
                   * PLANE / 2 * (s.x, s.y, s.z))
        p = quat.rotate(self.rotation, corners) + self.grab_center()
        return p, np.roll(p, -1, axis=0), np.full(4, self.FRAME_WIDTH)

    def grab_valid(self):
        return self.zoom is not None and self.uobject.is_valid()

    # moving around in it, and moving it

    def grab_body(self, origin, direction):
        h = self.hit(_vec(origin), _vec(direction))
        return None if h is None else h[0]

    def pan_start(self, origin, direction, forward):
        h = self.hit(_vec(origin), _vec(direction))
        if h is None:
            return False
        self._panned = self.zoom.view.point(*h[1])
        return True

    def pan_to(self, origin, direction):
        h = self.hit(_vec(origin), _vec(direction), bounded=False)
        if h is not None:
            self.zoom.put(self._panned, *h[1])

    def move_by(self, d):
        self.uobject.set_actor_location(_vec(self.grab_center() + d))

    def origin_shifted(self, d):
        pass

    def owns(self, actor):
        return actor == self.uobject

    # plot_tooltip

    def tooltip_step(self, uu_per_pixel):
        s = self.uobject.get_actor_transform().scale
        return uu_per_pixel / (PLANE * s.x) * self.zoom.view.width

    def tooltip(self, origin, direction):
        h = self.hit(_vec(origin), _vec(direction))
        if h is None:
            return None
        from ue_math import ue_math_color as umc
        from ue_math.plot_tooltip import Tip
        x, y = self.zoom.view.point(*h[1])
        z, c, n = 0j, complex(x, y), None
        for i in range(int(self._iterations(self.zoom.view))):
            z = z * z + c
            r = abs(z)
            if r > 256.0:
                n = max(0.0, i + 1 - math.log2(math.log2(r)))
                break
        color = (0.0, 0.0, 0.0)                 # in the set
        if n is not None:
            t = np.array([(n + 100.0) / self.period % 1.0])
            color = tuple(umc.colormap(self.colormap)(t)[0])
        return Tip(h[0], np.asarray(origin) + h[0] * np.asarray(direction),
                   (x, y, 0.0), color, n, 'iterations')

    # pointing

    def hit(self, origin, direction, bounded=True):
        """Where the ray meets the frame: (distance, (u, v)) or None."""
        t = self.uobject.get_actor_transform()
        c, s = t.translation, t.scale
        right = self.uobject.get_actor_forward()        # local X
        down = self.uobject.get_actor_right()           # local Y
        normal = self.uobject.get_actor_up()

        def dot(a, b):
            return a.x * b.x + a.y * b.y + a.z * b.z
        facing = dot(direction, normal)
        if abs(facing) < 1e-6 or not s.x or not s.y:
            return None
        d = dot(FVector(c.x - origin.x, c.y - origin.y, c.z - origin.z),
                normal) / facing
        if d <= 0.0:
            return None
        rel = FVector(origin.x + direction.x * d - c.x,
                      origin.y + direction.y * d - c.y,
                      origin.z + direction.z * d - c.z)
        u = 0.5 + dot(rel, right) / (PLANE * s.x)
        v = 0.5 - dot(rel, down) / (PLANE * s.y)
        if bounded and not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0):
            return None
        return d, (u, v)

    def on_scroll(self, uv, steps):
        self.zoom_at(uv[0], uv[1], steps)

    def end_play(self, reason):
        plot_scroll.unregister(self)
        plot_grab.unregister(self)
        self.zoom = None
        for rt in getattr(self, '_targets', {}).values():
            try:
                self._lib.ReleaseRenderTarget2D(rt)
            except Exception:
                pass
