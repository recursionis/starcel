"""
rings.py - PowerRings: hundreds of curves that Unreal bends on the GPU.

    rings = PowerRings(n=-4, rings=125, radius=5.0, unit=1.6)
    rings.add_updater(lambda m: m.set_n(tracker.get_value()))

The circles |z| = r, for r = scale * radius * k / rings (k = 1 ... rings),
carried along by z -> (z + i (z^n - shift)) e^(-i turn) (principal branch,
arg z in (-pi, pi)). scale_of(n) gives scale (1 without it). unit: manim units per unit of the
complex plane, whose 0 is at *center*. What lands further out than *limit*
(plane units) is left out. A ring's colour is HSL (hue, saturation,
lightness) with hue = hue_offset + hue_per_unit * r: it changes as r does.

As splines every ring would be some twenty actors, each of them moved from
Python every frame, so a few dozen rings is all Unreal keeps up with. Instead
the recorder writes ring_mesh() once (rings_000.glb): every ring a thin flat
ribbon on its circle of scale 1, not yet carried along. Each frame only n,
turn and the like are recorded, and the material M_ManimRings
(build_rings_material.py) bends the ribbons and colours them in its vertex
shader, the way warp() and colors() do it here in numpy.

In manim itself (previews, tests) it is an ordinary VMobject: set_n()
recomputes its points and colours.
"""

from __future__ import annotations

import numpy as np
from manimlib.constants import ORIGIN
from manimlib.mobject.types.vectorized_mobject import VMobject

from ue_math.manim_render import geometry as geo

# Angles stay this far (radians) from the branch cut at +-pi: there the GPU,
# which reads a vertex's angle back from its position, can't tell -pi from pi
EDGE = 1e-4


def ring_radii(rings: int, radius: float) -> np.ndarray:
    return radius * np.arange(1, rings + 1) / rings


def angles(samples: int) -> np.ndarray:
    return np.linspace(-np.pi + EDGE, np.pi - EDGE, samples)


def carried(r, theta, n, shift=0.0, turn=0.0) -> np.ndarray:
    """(z + i (z^n - shift)) e^(-i turn) at z = r e^(i theta): a row per ring,
    a column per angle."""
    r = np.asarray(r, float)[:, None]
    theta = np.asarray(theta, float)[None, :]
    w = r * np.exp(1j * theta) + 1j * (r ** n * np.exp(1j * n * theta) - shift)
    return w * np.exp(-1j * turn)


def colors(r, hue_offset, hue_per_unit, saturation, lightness) -> np.ndarray:
    """sRGB of the rings of radius r: the HLSL of build_rings_material.COLOR
    (before it makes them linear), in numpy."""
    h = np.mod(hue_offset + hue_per_unit * np.asarray(r, float), 1.0)[:, None]
    pure = np.clip(np.abs(np.mod(h * 6 + [0.0, 4.0, 2.0], 6.0) - 3) - 1, 0, 1)
    return lightness + saturation * (pure - 0.5) * (1 - abs(2 * lightness - 1))


class PowerRings(VMobject):
    """See the top of rings.py. The mobject's shift() doesn't move it,
    *center* does; *shift* is the one in z^n - shift."""

    def __init__(self, n=0.0, rings=125, radius=5.0, unit=1.0, limit=12.0,
                 samples=401, center=ORIGIN, scale_of=None, shift=0.0, turn=0.0,
                 hue=(0.0, -1.0),
                 saturation=0.6, lightness=0.62, stroke_width=1.0,
                 stroke_opacity=0.5, **kwargs):
        self.rings, self.radius = int(rings), float(radius)
        self.unit, self.limit, self.samples = float(unit), float(limit), int(samples)
        self.center = np.array(center, float)
        self.scale_of = scale_of
        self.shift, self.turn = float(shift), float(turn)
        self.hue = (float(hue[0]), float(hue[1]))
        self.saturation, self.lightness = float(saturation), float(lightness)
        self.n = self.scale = None
        super().__init__(stroke_width=stroke_width, stroke_opacity=stroke_opacity,
                         fill_opacity=0.0, **kwargs)
        self.set_n(n)

    def set_n(self, n, turn=None):
        """n, and turn (radians) when given."""
        n = float(n)
        turn = self.turn if turn is None else float(turn)
        if (n, turn) == (self.n, self.turn):
            return self
        self.n, self.turn = n, turn
        self.scale = float(self.scale_of(n)) if self.scale_of else 1.0
        r = ring_radii(self.rings, self.radius) * self.scale
        w = carried(r, angles(self.samples), n, self.shift, turn)
        inside = np.isfinite(w) & (np.abs(w) < self.limit)
        keep = inside[:, :-1] & inside[:, 1:]       # pieces with both ends in
        ring = np.nonzero(keep)[0]
        a, b = w[:, :-1][keep], w[:, 1:][keep]      # ring by ring: a gap between
        z = np.stack([a, (a + b) / 2, b], axis=1).reshape(-1) * self.unit
        points = np.stack([z.real, z.imag, np.zeros(len(z))], axis=1) + self.center
        opacity = float(np.max(self.data['stroke_rgba'][:, 3]))
        rgba = np.empty((len(points), 4))
        rgba[:, :3] = np.repeat(colors(r, *self.hue, self.saturation, self.lightness)[ring],
                                3, axis=0)
        rgba[:, 3] = opacity
        self.set_points(points)
        self.data['stroke_rgba'] = rgba if len(rgba) else np.array([[1.0, 1.0, 1.0, opacity]])
        return self


def ring_mesh(rings: int, radius: float, unit: float, samples: int,
              half_width: float, rgb) -> geo.Part:
    """
    The rings of scale 1 as flat ribbons on their circles |z| = r, in manim
    units from the centre, not yet carried along: what M_ManimRings bends.
    Vertex (ring k, angle j, side s) is number 2 (k samples + j) + s; it lies
    at angle j, pushed in (s = 0) or out (s = 1) from radius r_k by
    half_width, or by less where the rings are closer than that. The material
    reads k, the angle and the side back from where the vertex is. rgb: a
    colour per ring, shown only when the material is missing.
    """
    r = ring_radii(rings, radius)
    e = min(half_width / unit, 0.4 * radius / rings)    # plane units
    c = np.exp(1j * angles(samples))
    v = np.stack([(r - e)[:, None] * c, (r + e)[:, None] * c], axis=2).reshape(-1) * unit
    verts = np.stack([v.real, v.imag, np.zeros(len(v))], axis=1)
    k, j = np.meshgrid(np.arange(rings), np.arange(samples - 1), indexing='ij')
    i = (2 * (k * samples + j)).reshape(-1)             # inner, at angle j
    tris = np.concatenate([np.stack([i, i + 1, i + 3], axis=1),
                           np.stack([i, i + 3, i + 2], axis=1)])
    rgba = np.ones((len(verts), 4))
    rgba[:, :3] = np.repeat(np.asarray(rgb, float), 2 * samples, axis=0)
    return geo.Part(verts, tris, np.tile([0.0, 0.0, 1.0], (len(verts), 1)), rgba)


def decode(xy, unit, rings, radius):
    """(ring radius of scale 1, angle, side) of vertices of ring_mesh() at xy."""
    z = np.asarray(xy, float)[:, :2] / unit
    rho = np.hypot(z[:, 0], z[:, 1])
    gap = radius / rings
    r = np.clip(np.round(rho / gap), 1.0, rings) * gap
    return r, np.arctan2(z[:, 1], z[:, 0]), np.where(rho >= r, 1.0, -1.0)


def warp(xy, n, unit, rings, radius, scale, limit, half_width, shift=0.0,
         turn=0.0) -> np.ndarray:
    """
    Where M_ManimRings puts the vertices of ring_mesh() that are at xy (manim
    units from the centre): the HLSL of build_rings_material.WARP, in numpy.
    Keep the two the same.
    """
    r0, t, side = decode(xy, unit, rings, radius)
    r = r0 * scale
    c, s = np.cos(t), np.sin(t)
    rn = r ** n
    ca, sa = np.cos(n * t), np.sin(n * t)
    w = np.stack([r * c - rn * sa, r * s + rn * ca - shift], axis=1)
    d = np.stack([-r * s - n * rn * ca, r * c - n * rn * sa], axis=1)
    ct, st = np.cos(turn), np.sin(turn)
    w = np.stack([w[:, 0] * ct + w[:, 1] * st, w[:, 1] * ct - w[:, 0] * st], axis=1)
    d = np.stack([d[:, 0] * ct + d[:, 1] * st, d[:, 1] * ct - d[:, 0] * st], axis=1)
    lw = np.hypot(w[:, 0], w[:, 1])
    w *= np.where(lw > limit, limit / np.maximum(lw, 1e-30), 1.0)[:, None]
    dl = np.hypot(d[:, 0], d[:, 1])
    across = np.where((dl > 1e-6)[:, None],
                      np.stack([-d[:, 1], d[:, 0]], axis=1) / np.maximum(dl, 1e-30)[:, None], 0.0)
    return w * unit + (side * half_width)[:, None] * across
