"""
actors.py - manim mobjects -> the Unreal actors that stand in for them.

    frame_actors(mobjects, camera_frame, cache, warn) -> ([Prim], [Part])

Unreal draws everything; manim only says what there is and how it moves.

    straight lines            cylinder
    curves                    spline mesh, as few as fit the curve
    Dot, DotCloud, GlowDot    sphere
    arrows                    cylinder and cone
    filled rectangle, circle  cube, cylinder (both flat)
    letters of Text and Tex   Text3D, where the letter is recognised
    other fills, surfaces     mesh (Part, see geometry), vertex coloured

Coordinates in a row are Unreal's, 100 UU per manim unit, relative to the
actor all of them are attached to.

    solids   location 3, rotation 3 (roll pitch yaw), scale 3, linear RGBA 4
    text     the same, then the character code
    spline   start, its tangent, end, its tangent, up (3 each), radii 2, RGBA 4
"""

from __future__ import annotations

import math
from collections import namedtuple
from typing import List, Optional, Tuple

import numpy as np

from ue_math.manim_render import geometry as geo
from ue_math.plot_components import fit_spline
from ue_math.ue_math_color import srgb_to_linear

SOLIDS = ('cylinder', 'sphere', 'cone', 'cube')
COLUMNS = dict(cylinder=13, sphere=13, cone=13, cube=13, text=14, spline=21)
KINDS = tuple(COLUMNS)

UNIT = 100.0                # UU per manim unit, before the scene is scaled
THIN = 0.02                 # thickness of flat things, manim units
# manim's stroke widths are pixels of a 1080p frame. A scene in the world is
# seen far smaller than full screen, so lines are drawn thicker than that.
STROKE_SCALE = 3.0
MIN_RADIUS = 0.012          # manim units
PIECES = 5                  # straight pieces a spline mesh bends in
SPLINE_TOLERANCE = 0.006    # manim units

# manim (x, y, z) -> UE (-z, x, y)
TO_UE = np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float)

# kind, (mobject id, part number): the same thing in the next frame, row, hud
Prim = namedtuple('Prim', 'kind key row hud')


def ue(p) -> np.ndarray:
    return np.asarray(p, float) @ TO_UE.T * UNIT


def color(rgba) -> np.ndarray:
    c = np.clip(np.nan_to_num(np.asarray(rgba, float)), 0, 1)
    return np.append(srgb_to_linear(c[:3]), np.rint(c[3] * 64) / 64)


def matrix_rotator(R) -> Tuple[float, float, float]:
    """(roll, pitch, yaw) in degrees; the columns of R are the turned axes."""
    x, y, z = R[:, 0], R[:, 1], R[:, 2]
    pitch = math.atan2(x[2], math.hypot(x[0], x[1]))
    yaw = math.atan2(x[1], x[0])
    side = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    return tuple(math.degrees(a) for a in
                 (math.atan2(float(z @ side), float(y @ side)), pitch, yaw))


def axis_rotator(d) -> Tuple[float, float, float]:
    """Turns the Z axis to the unit vector d."""
    pitch = math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))) - 90.0
    return 0.0, pitch, math.degrees(math.atan2(d[1], d[0]))


def solid(location, rotation, scale, rgba) -> np.ndarray:
    return np.concatenate([location, rotation, scale, rgba])


def rod(a, b, radius, rgba, tip=None) -> Optional[np.ndarray]:
    """A cylinder (or, with tip = its radius, a cone) from a to b (UE)."""
    d = b - a
    n = np.linalg.norm(d)
    if n < 1e-3:
        return None
    r = (tip if tip is not None else radius) / 50.0
    return solid((a + b) / 2, axis_rotator(d / n), (r, r, n / 100.0), rgba)


# LETTERS

class Letters:
    """Recognises a letter's outline wherever and however large it is drawn,
    by its area, centre and second moments relative to its bounding box."""

    TOLERANCE = 0.012

    def __init__(self):
        self.table = np.zeros((0, 7))
        self.chars: List[str] = []

    @staticmethod
    def signature(points) -> Optional[np.ndarray]:
        seg = geo.flatten(np.asarray(points, float))
        if len(seg) < 3:
            return None
        lo, hi = seg.a[:, :2].min(axis=0), seg.a[:, :2].max(axis=0)
        size = hi - lo
        if size.min() < 1e-6:
            return None
        # Open subpaths are closed by a fill, so close them here as well
        a, b = (seg.a[:, :2] - lo) / size, (seg.b[:, :2] - lo) / size
        ends = np.flatnonzero(np.append(seg.sub[1:] != seg.sub[:-1], True))
        starts = np.append(0, ends[:-1] + 1)
        a, b = np.vstack([a, b[ends]]), np.vstack([b, a[starts]])
        x, y, u, v = a[:, 0], a[:, 1], b[:, 0], b[:, 1]
        c = x * v - u * y
        area = c.sum() / 2
        if abs(area) < 1e-4:
            return None
        s = np.sign(area)
        return s * np.array([
            s * math.atan2(size[0], size[1]) / 1.5, area,
            ((x + u) * c).sum() / 6, ((y + v) * c).sum() / 6,
            ((x*x + x*u + u*u) * c).sum() / 12, ((y*y + y*v + v*v) * c).sum() / 12,
            ((x*v + 2*x*y + 2*u*v + u*y) * c).sum() / 24])

    def learn(self, points, char: str):
        s = self.signature(points)
        if s is not None and self.find(points) is None:
            self.table = np.vstack([self.table, s])
            self.chars.append(char)

    def find(self, points) -> Optional[str]:
        if not self.chars:
            return None
        s = self.signature(points)
        if s is None:
            return None
        d = np.abs(self.table - s).max(axis=1)
        i = int(np.argmin(d))
        return self.chars[i] if d[i] < self.TOLERANCE else None


LETTERS = Letters()


# ONE MOBJECT

def stroke(mob, box, dz) -> List[Tuple[str, np.ndarray]]:
    """Cylinders for the straight runs of a path, splines for the bent ones."""
    seg = geo.flatten(mob.get_points(), 0.002)
    if box is not None:
        seg = geo.clip_segments(seg, *box)
    if not len(seg):
        return []
    rgba, width = np.atleast_2d(mob.data['stroke_rgba']), mob.data['stroke_width']

    def look(t):
        r = geo.resample(width, np.array([t]))[0, 0] * geo.STROKE_UNIT / 2 * STROKE_SCALE
        return max(r, MIN_RADIUS) * UNIT, color(geo.resample(rgba, np.array([t]))[0])
    if geo.resample(width, np.linspace(0, 1, 9)).max() < 1e-3:
        return []
    up = ue((0, 0, 1)) / UNIT
    d = seg.b - seg.a
    d = d / np.linalg.norm(d, axis=1)[:, None]
    joined = np.zeros(len(seg), bool)
    joined[1:] = np.abs(seg.a[1:] - seg.b[:-1]).max(axis=1) < 1e-6
    cos = np.zeros(len(seg))
    cos[1:] = (d[1:] * d[:-1]).sum(axis=1)
    # A run ends at a gap, at a corner, and (gradients) at a change of colour
    breaks = ~joined | (cos < 0.8)
    if len(rgba) > 1 and np.ptp(rgba, axis=0).max() > 0.02:
        bins = (seg.t0 * 48).astype(int)
        breaks[1:] |= bins[1:] != bins[:-1]
    # ... and where it suddenly widens, which is how manim makes an arrow's tip
    w0, w1 = geo.resample(width, seg.t0)[:, 0], geo.resample(width, seg.t1)[:, 0]
    breaks[1:] |= w0[1:] > 1.5 * w1[:-1] + 0.01
    starts = np.flatnonzero(breaks)
    out = []
    for i, j in zip(starts, np.append(starts[1:], len(seg))):
        pts = np.vstack([seg.a[i:j], seg.b[j - 1:j]]) + (0, 0, dz)
        radius, rgb = look((seg.t0[i] + seg.t1[j - 1]) / 2)
        if rgb[3] <= 0:
            continue
        if (d[i:j] @ d[i]).min() > 0.99999:
            pointed = w1[j - 1] < 0.1 * w0[i]
            tip = (max(w0[i] * geo.STROKE_UNIT / 2 * STROKE_SCALE, 2 * MIN_RADIUS) * UNIT
                   if pointed else None)
            row = rod(ue(pts[0]), ue(pts[-1]), radius, rgb, tip)
            if row is not None:
                out.append(('cone' if pointed else 'cylinder', row))
            continue
        p, dirs, lens, ups = fit_spline(ue(pts), SPLINE_TOLERANCE * UNIT, PIECES, up)
        for k, m in enumerate(lens):
            out.append(('spline', np.concatenate(
                [p[k], dirs[k] * m, p[k + 1], dirs[k + 1] * m, ups[k],
                 (radius, radius), rgb])))
    return out


def rectangle(pts) -> Optional[Tuple]:
    """(centre, unit x, unit y, width, height) of a four cornered path."""
    seg = geo.flatten(pts)
    if not len(seg):
        return None
    d = seg.b - seg.a
    corners = [seg.a[0]]
    for k in range(1, len(seg)):
        if np.linalg.norm(np.cross(d[k], d[k - 1])) > 1e-6 * (d[k] @ d[k]) ** .5 * (d[k-1] @ d[k-1]) ** .5:
            corners.append(seg.a[k])
        if seg.sub[k] != seg.sub[0] or len(corners) > 4:
            return None
    if len(corners) != 4:
        return None
    a, b, c, e = corners
    x, y = b - a, e - a
    w, h = np.linalg.norm(x), np.linalg.norm(y)
    if min(w, h) < 1e-6 or np.abs(a + c - b - e).max() > 1e-4 * (w + h) \
            or abs(x @ y) > 1e-4 * w * h:
        return None
    return (a + c) / 2, x / w, y / h, w, h


def circle(pts) -> Optional[Tuple]:
    """(centre, normal, radius) when the path is one."""
    p = pts[0::3]
    if len(p) < 6 or np.abs(pts[-1] - pts[0]).max() > 1e-4:
        return None
    if (np.abs(pts[2:-1:3] - pts[3::3]).max(axis=1) > 1e-4).any():
        return None                             # several subpaths
    c = p.mean(axis=0)
    r = np.linalg.norm(p - c, axis=1)
    if r.mean() < 1e-6 or np.ptp(r) > 1e-3 * r.mean():
        return None
    n = np.cross(p[0] - c, p[1] - c)
    if np.abs((p - c) @ n).max() > 1e-3 * r.mean() ** 3:
        return None
    # its curves must bulge as a circle's do, which a polygon's don't
    mid = (pts[0::3] + 2 * pts[1::3] + pts[2::3]) / 4
    if np.abs(np.linalg.norm(mid - c, axis=1) - r.mean()).max() > 0.02 * r.mean():
        return None
    return c, n / np.linalg.norm(n), float(r.mean())


def fill(mob, box, dz) -> Optional[List[Tuple[str, np.ndarray]]]:
    """None: no simple shape, it takes a mesh."""
    from manimlib.mobject.geometry import Dot
    pts = np.asarray(mob.get_points(), float)
    rgba = np.atleast_2d(mob.data['fill_rgba'])
    if np.ptp(rgba, axis=0).max() > 0.02:
        return None
    rgb = color(rgba.mean(axis=0))
    if rgb[3] <= 0:
        return []
    off = np.array([0, 0, dz])
    if box is not None and ((pts[:, :2] < box[0]).any() or (pts[:, :2] > box[1]).any()):
        return None                             # has to be cut off
    char = LETTERS.find(pts)
    if char is not None:
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        w, h = (hi - lo)[:2] * UNIT
        return [('text', np.append(solid(ue((lo + hi) / 2 + off), (0, 0, 0),
                                         (THIN * UNIT, w, h), rgb), ord(char)))]
    round_ = circle(pts)
    if round_ is not None:
        c, n, r = round_
        c, r = ue(c + off), r * UNIT
        if isinstance(mob, Dot):
            return [('sphere', solid(c, (0, 0, 0), (r / 50,) * 3, rgb))]
        return [('cylinder', solid(c, axis_rotator(TO_UE @ n),
                                   (r / 50, r / 50, THIN), rgb))]
    rect = rectangle(pts) if len(pts) else None
    if rect is not None:
        c, x, y, w, h = rect
        ex, ey = TO_UE @ x, TO_UE @ y
        R = np.column_stack([ex, ey, np.cross(ex, ey)])
        return [('cube', solid(ue(c + off), matrix_rotator(R), (w, h, THIN), rgb))]
    return None


def dots(mob, box, dz) -> List[Tuple[str, np.ndarray]]:
    pts = np.asarray(mob.get_points(), float)
    n = len(pts)
    if not n:
        return []
    at = np.linspace(0, 1, n)
    radii = (geo.resample(mob.data['radii'], at)[:, 0] if 'radii' in mob.data
             else np.full(n, 0.03))
    rgba = geo.resample(mob.data['rgbas'], at)
    if float(mob.uniforms.get('glow_factor', 0)) > 0:
        radii = radii * 0.4                     # the bright part of a glow
    ok = np.isfinite(pts).all(axis=1) & (radii > 1e-4)
    if box is not None:
        ok &= ((pts[:, :2] >= box[0]) & (pts[:, :2] <= box[1])).all(axis=1)
    return [('sphere', solid(ue(pts[i] + (0, 0, dz)), (0, 0, 0),
                             (radii[i] * UNIT / 50,) * 3, color(rgba[i])))
            for i in np.flatnonzero(ok)]


# A FRAME

def frame_actors(mobjects, camera_frame, cache: geo.PartCache, warn):
    """What to show: (prims, parts). warn(message) for what isn't shown."""
    from manimlib.mobject.types.point_cloud_mobject import PMobject
    from manimlib.mobject.types.surface import Surface
    from manimlib.mobject.types.vectorized_mobject import VMobject

    world_box = geo.frame_box(camera_frame)
    w, h = camera_frame.frame_shape
    hud_box = (np.array([-w/2, -h/2]), np.array([w/2, h/2]))
    order = geo.draw_order(mobjects)
    n = 1 << max(0, math.ceil(math.log2(max(len(order), 1))))
    step = min(geo.DEPTH_STEP, geo.MAX_DEPTH / n)

    prims, parts, seen = [], [], set()
    for i, (mob, kind) in enumerate(order):
        if (id(mob), kind) in seen:
            continue
        seen.add((id(mob), kind))
        pts = np.asarray(mob.get_points(), float)
        hud, flat = geo._is_hud(mob), geo.is_flat(pts)
        box = hud_box if hud else world_box if flat else None
        dz = i * step if flat and (hud or world_box is not None) else 0.0
        name = type(mob).__name__
        try:
            if isinstance(mob, VMobject):
                data = ([mob.data['fill_rgba']] if kind == 'fill' else
                        [mob.data['stroke_rgba'], mob.data['stroke_width']])
                key = geo._digest(kind, name, pts, box is None, hud, dz, *data)
                found = cache.get(key, lambda: (fill if kind == 'fill' else stroke)(
                    mob, box, dz))
                if found is None:
                    key = geo._digest('mesh', pts, box is None, hud, dz, *data)
                    parts += cache.get(key, lambda: _keyed(
                        [p.shifted(dz) for p in geo.fill_parts(mob, box)], key, hud))
                    continue
            elif isinstance(mob, PMobject):
                found = dots(mob, box, dz)
            elif isinstance(mob, Surface):
                if mob.texture_paths:
                    warn(f'{name}: images are not shown')
                    continue
                key = geo._digest('surface', pts, mob.data['rgbas'], hud)
                parts += cache.get(key, lambda: _keyed(geo.surface_parts(mob), key, hud))
                continue
            else:
                if getattr(mob, 'shader_folder', ''):
                    warn(f'{name} is not shown (it has its own shader or image)')
                continue
        except Exception as e:
            warn(f'{name} {kind} is not shown: {e!r}')
            continue
        count = dict.fromkeys(KINDS, 0)
        for what, row in found:
            prims.append(Prim(what, (id(mob), kind, count[what]), row, hud))
            count[what] += 1
    return prims, parts


def _keyed(parts, key, hud):
    for k, p in enumerate(parts):
        p.key, p.hud = f'{key}.{k}', hud
    return parts
