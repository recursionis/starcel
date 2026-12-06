"""
plot_interact.py - rotating, zooming and moving around in plots

    PlotInteraction     what MathPlotter inherits
    GAGraphHandle       the same for a ga_graph.UnrealGraph

Every plot has a frame: a box in the world that stays where it is, outlined if
the plot has no grid. What it shows is its view, a scale and a shift of the
content. While the view changes, the content is only moved and scaled; as soon
as there is time it is sampled again for the new view, and cut off at the frame.

Coordinates called uu are relative to the plot's origin and unrotated.

Mouse (ue_math.plot_grab, plot_scroll):
    left drag on it             move around in the plot (the plot stays put;
                                plot_grab.Grab.turns lets a line drag rotate)
    wheel                       zoom where the pointer is
"""

from __future__ import annotations

import math
import time

import numpy as np

from ue_math import plot_clip, quat
from ue_math.plot_tooltip import Tip

FRAME_COLOR = (0.35, 0.35, 0.35, 1.0)
FRAME_RADIUS = 0.6          # UU
STEP = 0.8                  # width per wheel notch
EASE = 0.06                 # seconds
TIP_TOLERANCE = 0.006       # radians, to point at a line or point
MIN_ZOOM, MAX_ZOOM = 0.05, 1e9
IDLE = 0.15                 # seconds without a change before a slow redraw
FAST = 0.025                # seconds a quick redraw may take to be done at
LIVE_INTERVAL = 1 / 15      # this interval while moving; slower ones less often
SLOW = 0.3                  # seconds from which a quick redraw would stall a drag
IMAGE_BUDGET = 0.015        # seconds for sampling an image while moving

_IMAGE_TYPES = ('heatmap', 'domain_color')
_SPREAD_TYPES = ('spread', 'ga_spread')


def _fv(a):
    from unreal_engine import FVector
    return FVector(*[float(c) for c in a])


def _arr(v):
    return np.array([v.x, v.y, v.z], dtype=float)


# ACTORS THAT MOVE TOGETHER

class Pivot:
    """An actor that others are attached to."""

    def __init__(self, world, at):
        from unreal_engine.classes import Actor, SceneComponent
        from unreal_engine.enums import EComponentMobility
        self.actor = world.actor_spawn(Actor)
        root = self.actor.add_actor_root_component(SceneComponent, 'Pivot')
        root.Mobility = EComponentMobility.Movable
        self.home = np.array(at, dtype=float)
        self.pose(self.home, quat.IDENTITY, 1.0)

    def pose(self, at, q, scale):
        from unreal_engine import FQuat, FTransform
        self.now = (np.array(at), np.array(q), float(scale))
        self.actor.set_actor_transform(FTransform(
            _fv(at), FQuat(*[float(c) for c in q]), _fv([scale] * 3)))

    def attach(self, actors):
        """Attach *actors*, which are where they belong in the home pose."""
        now = self.now
        self.pose(self.home, quat.IDENTITY, 1.0)
        for a in actors:
            try:
                a.attach_to_actor(self.actor, '', 1, 1, 1, False)   # KeepWorld
            except Exception:                   # gone
                pass
        self.pose(*now)

    def destroy(self):
        try:
            self.actor.actor_destroy()
        except Exception:
            pass


# PLOTS

class PlotInteraction:
    """
    Needs from the plotter: world, bounds, factory, _queue, _show_grid,
    _grid_mode, _is_flat(), _draw_content(labels) and _draw_chrome().
    """

    frame_visible = True        # outline plots that have no grid

    def _init_interaction(self):
        self._rotation = quat.IDENTITY.copy()
        self._frame = None              # (lo, hi) uu, set by show()
        self._center = None             # uu
        self._chrome = []               # actors that aren't content
        self._chrome_lines = 0
        self._pivots = None             # (chrome, content)
        self._known = set()             # ids of attached actors
        self._grab_cache = self._tip_cache = None
        self._reset_view_state()

    def _reset_view_state(self):
        self.zoom_level, self.shift = 1.0, np.zeros(3)      # uu' = zoom * uu + shift
        self._drawn = (1.0, np.zeros(3))                    # when last drawn
        self._drawn_labels = True
        self._target = 1.0
        self._anchor = np.zeros(3)
        self._pan = None
        self._since_change = self._since_draw = 0.0
        self._last_tick = None
        self._draw_time = None
        self._quick_time = None         # of the last redraw(quick=True)

    # set up, by show() and clear()

    def _setup_interaction(self, first_content):
        """After the content was drawn (actors from index *first_content* on)."""
        self._tip_cache = None
        f = self.factory
        content = f._spawned[first_content:]
        if self._frame is None:
            box = self._content_box()
            if box is None:
                return
            self._frame = box
            self._center = (box[0] + box[1]) / 2
        n, lines = len(f._spawned), f.lines
        f.lines = []
        f.seal()                    # chrome shapes in an actor of their own,
        try:                        # which _sync attaches to the other pivot
            self._draw_chrome()
            if self.frame_visible and not self._show_grid:
                self._draw_frame()
        finally:
            f.seal()
            f.lines = f.lines + lines           # chrome first
        self._chrome_lines = len(f.lines) - len(lines)
        for line in f.lines[:self._chrome_lines]:
            line.plain = True
        known = {id(a) for a in self._chrome}       # drawn by hand, not by show(),
        self._chrome += [a for a in f._spawned[:first_content]      # so it can't
                         if id(a) not in known]     # be drawn again: it stays
        self._chrome += f._spawned[n:]
        if self._pivots is not None or self._turned():
            self._sync()
        from ue_math import plot_grab
        import plot_scroll
        if plot_grab.register(self):
            plot_scroll.register(self)

    def _teardown_interaction(self):
        import sys
        for name in ('ue_math.plot_grab', 'plot_scroll'):
            if name in sys.modules:
                sys.modules[name].unregister(self)
        for p in self._pivots or ():
            p.destroy()
        self._pivots, self._known = None, set()
        self._frame = self._center = self._grab_cache = self._tip_cache = None
        self._chrome, self._chrome_lines = [], 0
        self.factory.clip = None
        home = getattr(self.bounds, 'home', None)
        if home is not None:
            self.bounds.set_view(1.0, np.zeros(3), None)
        self._reset_view_state()

    def _range_box(self):
        b = self.bounds
        c = np.array([[x, y, z] for x in b.x_range for y in b.y_range
                      for z in ((0.0,) if self._is_flat() else b.z_range)])
        c = b.array_to_uu(c)
        return c.min(axis=0), c.max(axis=0)

    def _content_box(self):
        """The frame: the ranges of a plot with a grid, else what was drawn, but
        not outliers (poles) far outside the ranges."""
        lo, hi = self._range_box()
        ext = self.factory.extent
        if not self._show_grid and ext is not None:
            size = np.maximum(hi - lo, 0.25 * (hi - lo).max())
            far = (math.inf if any(i['type'] in _SPREAD_TYPES for i in self._queue)
                   else 1.0)
            elo, ehi = ext[0], ext[1]
            if far is not math.inf:
                elo = np.maximum(elo, lo - far * size)
                ehi = np.minimum(ehi, hi + far * size)
            if (ehi >= elo).all() and (ehi - elo).max() > 1.0:
                lo, hi = elo, ehi
            pad = 0.02 * (hi - lo).max()
            if any(i['type'] in _IMAGE_TYPES for i in self._queue):
                pad = 0.0
            lo, hi = lo - pad, hi + pad
        if self._is_flat():
            n = self._flat_axis()
            lo, hi = lo.copy(), hi.copy()
            lo[n] = hi[n] = 0.0
        return lo, hi

    def _flat_axis(self):
        """Index of the uu axis across a flat plot."""
        return int(np.argmax(np.abs(self.bounds._oz)))

    def _draw_frame(self):
        (a, b), n = self._frame, self._flat_axis() if self._is_flat() else None
        axes = [k for k in range(3) if k != n]
        for k in axes:
            others = [j for j in axes if j != k]
            for bits in range(2 ** len(others)):
                p = a.copy()
                for m, j in enumerate(others):
                    if bits >> m & 1:
                        p[j] = b[j]
                q = p.copy()
                q[k] = b[k]
                self.factory.spawn_cylinder(_fv(p), _fv(q), FRAME_RADIUS, FRAME_COLOR)

    # rotation

    @property
    def rotation(self) -> np.ndarray:
        """How far the plot is turned about its middle: a quaternion
        (x, y, z, w). Setting it turns everything drawn."""
        return self._rotation.copy()

    @rotation.setter
    def rotation(self, q):
        self._rotation = quat.normalized(q)
        if self._frame is not None:
            self._pose()

    def _turned(self):
        return not np.array_equal(self._rotation, quat.IDENTITY)

    # where things are

    def _origin(self):
        return _arr(self.factory.origin)

    def grab_center(self):
        """World position it turns about."""
        return self._origin() + self._center

    def _to_uu(self, p):
        return quat.rotate(quat.conjugate(self._rotation),
                           p - self.grab_center()) + self._center

    def _to_world(self, p):
        return quat.rotate(self._rotation, p - self._center) + self.grab_center()

    def _motion(self):
        """(scale, shift): uu now = scale * uu as drawn + shift."""
        k, t = self._drawn
        s = self.zoom_level / k
        return s, self.shift - s * t

    def _sync(self):
        """Make the pivots, and attach actors that are new to them."""
        if self._pivots is None:
            c = self.grab_center()
            self._pivots = Pivot(self.world, c), Pivot(self.world, c)
        chrome = {id(a) for a in self._chrome}
        new = [a for a in self.factory._spawned if id(a) not in self._known]
        if new:
            self._pivots[0].attach([a for a in new if id(a) in chrome])
            self._pivots[1].attach([a for a in new if id(a) not in chrome])
        self._known = {id(a) for a in self.factory._spawned}

    def _pose(self):
        self._sync()
        c = self.grab_center()
        s, d = self._motion()
        self._pivots[0].pose(c, self._rotation, 1.0)
        at = c + quat.rotate(self._rotation, d + (s - 1.0) * self._center)
        self._pivots[1].pose(at, self._rotation, s)

    # view

    def set_view(self, zoom=1.0, shift=(0.0, 0.0, 0.0)):
        """Scale and shift (uu) of the content, relative to its home view."""
        self.zoom_level = float(np.clip(zoom, MIN_ZOOM, MAX_ZOOM))
        self._target = self.zoom_level
        self.shift = np.array(shift, dtype=float)
        self._changed()

    def reset_view(self):
        self.set_view()
        self.redraw()

    def zoom_at(self, uu, steps):
        """*steps* wheel notches, positive = in; *uu* stays where it is."""
        self._anchor = np.array(uu, dtype=float)
        self._target = float(np.clip(self._target * STEP ** -steps,
                                     MIN_ZOOM, MAX_ZOOM))

    def _changed(self):
        self._since_change = 0.0
        if self._frame is not None and self.world:
            self._pose()

    def _advance(self, dt):
        """Ease towards the zoom target."""
        if self.zoom_level == self._target:
            return
        left = math.log(self._target / self.zoom_level)
        k = (self._target if abs(left) < 1e-3 else
             self.zoom_level * math.exp(left * (1 - math.exp(-dt / EASE))))
        self.shift = self._anchor + k / self.zoom_level * (self.shift - self._anchor)
        self.zoom_level = k
        self._changed()

    def _stale(self):
        return (self.zoom_level != self._drawn[0]
                or not np.array_equal(self.shift, self._drawn[1]))

    def grab_tick(self):
        now = time.perf_counter()
        dt = 0.0 if self._last_tick is None else min(now - self._last_tick, 0.1)
        self._last_tick = now
        self._advance(dt)
        self._since_change += dt
        self._since_draw += dt
        if self._pivots is not None:
            self._sync()                        # e.g. made by recolor()
        moving = self._since_change < IDLE or self.zoom_level != self._target
        if not moving:
            if self._stale() or not self._drawn_labels:
                self.redraw()
        elif self._stale() and self._since_draw > self._live_interval():
            self.redraw(quick=True)

    def _live_interval(self):
        """Seconds between redraws while it moves. Until it is redrawn, the
        content is only moved, past the frame: without these, a drag moves
        all of a grid plot. Plots that take long are redrawn less often, so
        that most frames stay smooth; ones that would stall it (SLOW) not."""
        if all(i['type'] in _IMAGE_TYPES for i in self._queue):
            return LIVE_INTERVAL                # at a lower resolution
        t = self._quick_time
        if t is None:                           # find out how long it takes
            return LIVE_INTERVAL
        if t >= SLOW:
            return math.inf
        return LIVE_INTERVAL * max(1.0, t / FAST)

    def redraw(self, quick=False):
        """Sample the content for the current view."""
        if self._frame is None:
            return
        f, b = self.factory, self.bounds
        t0 = time.perf_counter()
        chrome = {id(a) for a in self._chrome}
        old = [a for a in f._spawned if id(a) not in chrome]
        home = self.zoom_level == 1.0 and not self.shift.any()
        f._spawned[:] = self._chrome
        del f.lines[self._chrome_lines:]
        f.reset_batches()
        self._grab_cache = self._tip_cache = None
        mode = f.mesh_mode
        if mode == 'glb' and not home:
            f.mesh_mode = 'mesh_section'        # smooth colours, and no files
        f.clip = None if home else self._clip_box()
        b.set_view(self.zoom_level, self.shift, None if home else self._view_box())
        self._quick, self._repaint = quick, [
            (p.fn, p.colormap, p.suggested) for p in self._paints]
        try:
            self._draw_content(labels=not quick)
        finally:
            f.mesh_mode = mode
            self._quick, self._repaint = False, None
        self._drawn = (self.zoom_level, self.shift.copy())
        self._drawn_labels = not quick
        self._pose()                            # attaches, before the old goes
        for a in old:
            try:
                a.actor_destroy()
            except Exception:
                pass
        self._since_draw = 0.0
        self._draw_time = time.perf_counter() - t0
        if quick:
            self._quick_time = self._draw_time

    def _clip_box(self):
        lo, hi = self._frame[0] - 0.01, self._frame[1] + 0.01
        if self._is_flat():
            n = self._flat_axis()
            lo[n], hi[n] = -np.inf, np.inf
        return lo, hi

    def _view_box(self):
        """Math ranges that fill the frame: ((x0, x1), (y0, y1), (z0, z1))."""
        b = self.bounds
        basis = np.array([b._ox, b._oy, b._oz], dtype=float)
        ends = [(e - self.shift) @ basis.T / (b.home[3] * self.zoom_level)
                for e in self._frame]
        out = [tuple(sorted((float(ends[0][k]), float(ends[1][k])))) for k in range(3)]
        if self._is_flat():
            out[2] = b.home[2]
        return out

    # pointing

    def _local_ray(self, origin, direction):
        return self._to_uu(origin), quat.rotate(quat.conjugate(self._rotation), direction)

    def body_hit(self, origin, direction):
        """Where a ray meets the frame: (distance, uu point) or None. In a box
        that is the middle of the part of the ray inside; see surface_hit."""
        o, d = self._local_ray(np.asarray(origin), np.asarray(direction))
        lo, hi = self._frame
        if self._is_flat():
            n = self._flat_axis()
            if abs(d[n]) < 1e-6:
                return None
            t = (lo[n] - o[n]) / d[n]
            p = o + t * d
            ok = ((p >= lo) & (p <= hi))[[k for k in range(3) if k != n]].all()
            return (t, p) if t > 0 and ok else None
        with np.errstate(divide='ignore', invalid='ignore'):
            a, c = (lo - o) / d, (hi - o) / d
        near, far = np.nanmax(np.minimum(a, c)), np.nanmin(np.maximum(a, c))
        if near > far or near <= 0:             # missed it, or from inside
            return None
        return near, o + (near + far) / 2 * d

    def surface_hit(self, origin, direction):
        """body_hit, but on what is drawn there, if anything is. None when
        something else is in the way inside the box."""
        h = self.body_hit(origin, direction)
        if h is None or self._is_flat():
            return h
        at = self._mesh_hit(origin, direction)
        if at is not None:
            h = h[0], at
        from unreal_engine.enums import ECollisionChannel
        end = np.linalg.norm(self._frame[1] - self._frame[0]) + h[0]
        hit = self.uobject.line_trace_single_by_channel(
            _fv(origin), _fv(origin + direction * end), ECollisionChannel.ECC_Visibility)
        if hit is not None and hit.actor is not None and hit.distance >= h[0] - 1.0:
            p = self._to_uu(_arr(hit.location))
            nearer = (at is None or hit.distance < np.linalg.norm(
                self._to_world(at) - origin) - 1.0)
            if (nearer and plot_clip.inside(p, self._frame, 1.0)
                    and not self.owns(hit.actor)):
                return None
        return h

    def _mesh_hit(self, origin, direction, detail=False):
        """The first point (uu) of a mesh on the ray and in the frame, or None.
        (Not a trace: not every kind of mesh has collision.)"""
        o, d = self._local_ray(np.asarray(origin), np.asarray(direction))
        s, shift = self._motion()
        o = (o - shift) / s                     # meshes are where they were drawn
        best = None
        for entry in self.factory.meshes:
            dist, pts, tri, weights = quat.pick_triangle(entry[0], entry[1], o, d)
            for k, (x, p) in enumerate(zip(dist, pts * s + shift)):
                if plot_clip.inside(p, self._frame, 1.0):
                    if best is None or x < best[0]:
                        best = x, p, entry, entry[1][tri[k]], weights[k]
                    break
        if detail:
            return best
        return None if best is None else best[1]

    # plot_tooltip

    def _math(self, uu):
        """Math-space position of a uu point, in the current view."""
        b = self.bounds
        basis = np.array([b._ox, b._oy, b._oz], dtype=float)
        return (uu - self.shift) @ basis.T / (b.home[3] * self.zoom_level)

    def tooltip_step(self, uu_per_pixel):
        return uu_per_pixel / (self.bounds.home[3] * self.zoom_level)

    def tooltip(self, origin, direction):
        if self._frame is None:
            return None
        origin, direction = np.asarray(origin), np.asarray(direction)
        o, d = self._local_ray(origin, direction)
        if not self._near_frame(o, d):
            return None
        mark, mesh = self._tip_mark(o, d), self._tip_mesh(origin, direction)
        tips = [t for t in (mark, mesh, self._tip_image(o, d)) if t is not None]
        if self._is_flat():                     # all in one plane: what is on top
            return tips[0] if tips else self._tip_plane(o, d)
        # Curves on a surface are a little in front of it, or sunk in
        return min(tips, default=None, key=lambda t: t.distance - (
            0.02 * t.distance if t is mark else 0.0))

    def _tip(self, distance, uu, color=None, value=None):
        return Tip(float(distance), self._to_world(uu), self._math(uu), color, value)

    def _tip_mark(self, o, d):
        """A point, or else a line, that isn't part of the grid."""
        f = self.factory
        if self._tip_cache is None or self._tip_cache[0] != (len(f.lines), len(f.points)):
            lines = [x for x in f.lines if not x.plain]
            points = [x for x in f.points if not x.plain]
            self._tip_cache = ((len(f.lines), len(f.points)), lines, points) + (
                (np.concatenate([p[:-1] for p, _ in lines]),
                 np.concatenate([p[1:] for p, _ in lines]),
                 np.concatenate([np.full(len(p) - 1, r) for p, r in lines]),
                 np.repeat(np.arange(len(lines)), [len(p) - 1 for p, _ in lines]))
                if lines else (None,) * 4) + (
                (np.array([p for p, _ in points]), np.array([r for _, r in points]))
                if points else (None,) * 2)
        _, lines, points, a, b, r, owner, c, cr = self._tip_cache
        s, shift = self._motion()
        if c is not None:
            v = c * s + shift - o
            t = v @ d
            off = np.linalg.norm(v - t[:, None] * d, axis=1)
            ok = (t > 1.0) & (off <= np.maximum(cr * s, TIP_TOLERANCE * t))
            if ok.any():
                i = int(np.argmin(np.where(ok, t, np.inf)))
                return self._tip(t[i], c[i] * s + shift, points[i].color, points[i].value)
        if a is not None:
            h = quat.pick_segment(a * s + shift, b * s + shift, r * s, o, d, TIP_TOLERANCE)
            if h is not None:
                line = lines[owner[h[0]]]
                return self._tip(h[2], h[1], line.color, line.value)
        return None

    def _tip_mesh(self, origin, direction):
        h = self._mesh_hit(origin, direction, detail=True)
        if h is None:
            return None
        x, p, (_, _, mesh, solid), corners, w = h
        color = solid if mesh.colors is None else w @ mesh.colors[corners]
        value = mesh.value
        if value is not None and np.ndim(value):
            value = w @ value[corners] if np.ndim(value) == 1 else None
        tip = self._tip(x * self._motion()[0], p, tuple(color[:3]), value)
        for paint in self._paints:
            if paint.mesh is mesh and paint.fn is not None:     # by recolor()
                from ue_math import ue_math_color as umc
                got = umc.evaluate(paint.fn, [np.array([c]) for c in tip.xyz])
                tip.value = got[0] if got.ndim == 1 else None
        return tip

    def _plane(self, o, d):
        """Where a ray meets z = 0 in the frame: (distance, uu) or None."""
        n = np.array(self.bounds._oz, dtype=float)
        facing = d @ n
        if abs(facing) < 1e-6:
            return None
        t = (self.shift - o) @ n / facing
        p = o + t * d
        return (t, p) if t > 0 and plot_clip.inside(p, self._frame, 0.5) else None

    def _tip_plane(self, o, d):
        h = self._plane(o, d)
        return None if h is None else self._tip(*h)

    def _tip_image(self, o, d):
        h = self._plane(o, d) if self._images else None
        if h is None:
            return None
        x, y, _ = self._math(h[1])
        for mesh, values, (x0, x1), (y0, y1) in reversed(self._images):
            rows, cols = values.shape
            u, v = (x - x0) / (x1 - x0), (y - y0) / (y1 - y0)
            e = 1e-6
            if -e <= u <= 1 + e and -e <= v <= 1 + e:
                i = int(np.clip(round(v * (rows - 1)), 0, rows - 1))
                j = int(np.clip(round(u * (cols - 1)), 0, cols - 1))
                color = None if mesh.texture is None else tuple(mesh.texture[i, j])
                return self._tip(h[0], h[1], color, values[i, j])
        return None

    def _near_frame(self, o, d):
        """Does the ray come near the frame, and what may stick out of it?"""
        lo, hi = self._frame
        c, r = (lo + hi) / 2, np.linalg.norm(hi - lo) * 0.75 + 5.0
        t = (c - o) @ d
        return t + r > 0 and np.linalg.norm(c - o - t * d) < r

    def owns(self, actor):
        return actor in self.factory._spawned

    @property
    def uobject(self):
        """Any actor of the plot that stays."""
        return self._chrome[0] if self._chrome else (
            self._pivots[0].actor if self._pivots else self.factory._spawned[0])

    # plot_scroll

    def hit(self, origin, direction):
        h = self.surface_hit(_arr(origin), _arr(direction))
        return h

    def on_scroll(self, uu, steps):
        self.zoom_at(uu, steps)

    # plot_grab

    def grab_world(self):
        return self.world

    def grab_lines(self):
        """World space segments (a, b, radius)."""
        lines = self.factory.lines
        if not lines:
            return None
        if self._grab_cache is None or self._grab_cache[0] != len(lines):
            self._grab_cache = (
                len(lines),
                np.concatenate([p[:-1] for p, _ in lines]),
                np.concatenate([p[1:] for p, _ in lines]),
                np.concatenate([np.full(len(p) - 1, r) for p, r in lines]),
                sum(len(p) - 1 for p, _ in lines[:self._chrome_lines]))
        _, a, b, r, n = self._grab_cache
        s, d = self._motion()
        if s != 1.0 or d.any():
            a, b = a.copy(), b.copy()
            a[n:], b[n:] = s * a[n:] + d, s * b[n:] + d
        return self._to_world(a), self._to_world(b), r

    def grab_valid(self):
        if self._frame is None or not self.factory._spawned:
            return False
        try:
            return bool(self.uobject.is_valid())
        except Exception:
            return False

    def grab_body(self, origin, direction):
        h = self.surface_hit(origin, direction)
        return None if h is None else h[0]

    def pan_start(self, origin, direction, forward):
        h = self.surface_hit(origin, direction)
        if h is None:
            return False
        if self._is_flat():
            n = np.zeros(3)
            n[self._flat_axis()] = 1.0
        else:
            n = quat.rotate(quat.conjugate(self._rotation), forward)
        self._target = self.zoom_level          # stop zooming
        self._pan = (h[1], n, self.shift.copy())
        return True

    def pan_to(self, origin, direction):
        at, n, shift = self._pan
        o, d = self._local_ray(origin, direction)
        facing = d @ n
        if abs(facing) < 1e-3:
            return
        t = (at - o) @ n / facing
        if t <= 0:
            return
        new = shift + o + t * d - at
        if np.abs(new - self.shift).max() > 1e-6:
            self.shift = new
            self._changed()

    def move_by(self, d):
        """Move the plot itself."""
        self._sync()
        self.factory.origin = _fv(self._origin() + d)
        for p in self._pivots:
            p.home = p.home + d
        self._pose()

    def origin_shifted(self, d):
        """The world's origin moved by *d*, and every actor with it."""
        self.factory.origin = _fv(self._origin() - d)
        for p in self._pivots or ():
            p.home = p.home - d
            p.now = (p.now[0] - d,) + p.now[1:]


# GA GRAPHS

class GAGraphHandle:
    """Makes a ga_graph.UnrealGraph a target. 3D graphs are rotated, and points
    dragged, by ga_graph itself."""

    def __init__(self, graph):
        self.graph = graph

    @property
    def _flat(self):
        return self.graph.model.d != 3

    def grab_world(self):
        return getattr(self.graph.factory, 'world', None)

    def grab_valid(self):
        f = self.graph.factory
        if f is None or not f._spawned:
            return False
        try:
            return bool(f._spawned[0].is_valid())
        except Exception:
            return False

    @property
    def uobject(self):
        s = self.graph.factory._spawned
        return s[0] if s else None

    def owns(self, actor):
        return actor in self.graph.factory._spawned

    def grab_center(self):
        return _arr(self.graph.factory.origin)

    def _world(self, pts):
        from ue_math.ga_graph import _ORIENT
        g = self.graph
        m = g.tilt @ _ORIENT[g.opts['orientation']]
        return np.asarray(pts) @ m.T * g._unit + self.grab_center()

    # plot_tooltip

    def tooltip_step(self, uu_per_pixel):
        return uu_per_pixel / self.graph._unit

    def _tip(self, distance, at, color=None):
        from ue_math.ga_graph import _linear
        xyz = self.graph._math(_fv(at))
        return Tip(float(distance), at, xyz,
                   None if color is None else _linear(color)[:3])

    def tooltip(self, origin, direction):
        g, best = self.graph, None
        c, radius = g._ball()
        t = (c - origin) @ direction
        if np.linalg.norm(c - origin - t * direction) > 1.8 * radius:
            return None
        for p in g.prims:
            if p.kind not in ('point', 'segment', 'polyline', 'mesh') or not len(p.pts):
                continue
            w = self._world(p.pts)
            front = 1.0                         # of its distance
            if p.kind == 'mesh':
                d, at, _, _ = quat.pick_triangle(w, p.tris, origin, direction)
                if not len(d):
                    continue
                d, at = d[0], at[0]
            elif p.kind == 'point':
                at = w[0]
                d = (at - origin) @ direction
                off = np.linalg.norm(at - origin - d * direction)
                if d <= 1.0 or off > max(g._radius(p), TIP_TOLERANCE * d):
                    continue
                front = 0.97
            else:
                if len(w) < 2:
                    continue
                h = quat.pick_segment(w[:-1], w[1:], np.full(len(w) - 1, g._radius(p)),
                                      origin, direction, TIP_TOLERANCE)
                if h is None:
                    continue
                at, d, front = h[1], h[2], 0.98
            if best is None or d * front < best[0]:
                best = d * front, self._tip(d, at, p.color)
        if best is not None:
            return best[1]
        h = self._hit(origin, direction) if self._flat else None
        return None if h is None else self._tip(*h)

    def grab_lines(self):
        if not self._flat:
            return None
        a, b, r = [], [], []
        for p in self.graph.prims:
            if p.kind in ('segment', 'polyline') and len(p.pts) > 1:
                w = self._world(p.pts)
                a.append(w[:-1])
                b.append(w[1:])
                r.append(np.full(len(w) - 1, self.graph._radius(p)))
        if not a:
            return None
        return np.concatenate(a), np.concatenate(b), np.concatenate(r)

    @property
    def rotation(self):
        return quat.from_matrix(self.graph.tilt)

    @rotation.setter
    def rotation(self, q):
        self.graph.tilt = quat.to_matrix(quat.normalized(q))
        self.graph.replace_all()

    def _normal(self):
        n = self.graph._plane_normal()
        return n / np.linalg.norm(n)

    def grab_body(self, origin, direction):
        h = self._hit(origin, direction)
        return h[0] if h is not None and self._flat else None

    def _hit(self, origin, direction):
        """(distance, world point): on the plane in 2D, on the plane through the
        centre facing the ray in 3D."""
        c, (_, radius) = self.grab_center(), self.graph._ball()
        n = self._normal() if self._flat else direction
        facing = direction @ n
        if abs(facing) < 1e-6:
            return None
        t = (c - origin) @ n / facing
        p = origin + t * direction
        if t <= 0 or np.linalg.norm(p - c) > radius * 1.05:
            return None
        return t, p

    def pan_start(self, origin, direction, forward):
        """A graph has nothing to move around in, and isn't dragged itself."""
        return False

    def pan_to(self, origin, direction):
        pass

    def origin_shifted(self, d):
        pass                                    # it follows by itself

    # plot_scroll

    def hit(self, origin, direction):
        return self._hit(_arr(origin), _arr(direction))

    def on_scroll(self, at, steps):
        g, k = self.graph, STEP ** -steps
        scale = float(np.clip(g.opts['scale'] * k, 0.02, 100.0))
        k = scale / g.opts['scale']
        g.opts['scale'] = scale
        g.factory.origin = _fv(at + k * (_arr(g.factory.origin) - at))
        g.replace_all(resized=True)


def attach_ga(graph):
    """Called by UnrealGraph when it is made."""
    import plot_scroll
    from ue_math import plot_grab
    graph.handle = GAGraphHandle(graph)
    if plot_grab.register(graph.handle):
        plot_scroll.register(graph.handle)


def detach_ga(graph):
    import plot_scroll
    from ue_math import plot_grab
    if getattr(graph, 'handle', None) is not None:
        plot_grab.unregister(graph.handle)
        plot_scroll.unregister(graph.handle)
        graph.handle = None
