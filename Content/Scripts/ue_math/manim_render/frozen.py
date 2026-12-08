"""
frozen.py - FrozenMesh: a big mesh that Unreal loads once and then only moves.

    cloud = FrozenMesh(verts, tris, rgb, opacity=0.5, glow=1.0)
    cloud.stretch(0.3, 2, about_point=ORIGIN)       # Unreal does the same
    cloud.set_opacity(0.2)

Any other mesh (a Surface, an odd fill) goes into every chunk of a recording
again, 30 frames each, so a scene can only afford a few thousand triangles of
them. A FrozenMesh is written once instead (frozen_000.glb), before the first
chunk that shows it; after that each frame records one row of kind frozen
(see actors.py): where it is, how it is turned and stretched, its opacity and
its glow. Hundreds of thousands of triangles cost one actor.

Its shape and its colours never change. What is done to it as a whole (shift,
scale, stretch, rotate, apply_matrix: anything affine without shear) Unreal
does to its actor. That is read off seven points kept with the mesh but in no
triangle: the middle of its box and the middles of the box's faces.
Opacity is one number for the whole mesh (the mean alpha of its rgbas), as is
glow (the material's Emissive).

In manim itself (previews, tests) it is an ordinary Surface.
"""

from __future__ import annotations

from typing import Tuple

import numpy as np
from manimlib.mobject.types.surface import Surface

from ue_math.manim_render import geometry as geo

# the middle, then -x, +x, -y, +y, -z, +z
_ANCHORS = np.vstack([np.zeros(3), np.repeat(np.eye(3), 2, axis=0) * np.tile([[-1], [1]], (3, 1))])
NUDGE = 1e-4                # manim units: how far the shader's du, dv points are


def tetrahedra(centres, size) -> Tuple[np.ndarray, np.ndarray]:
    """A small regular tetrahedron round each centre: (verts, tris), four of
    each per centre. size: centre to corner, one number or one per centre.
    Seen from any side it covers about as much as a dot of that size."""
    corners = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]], float) / np.sqrt(3)
    c = np.asarray(centres, float).reshape(-1, 3)
    s = np.broadcast_to(np.asarray(size, float), (len(c),))
    verts = (c[:, None, :] + s[:, None, None] * corners[None]).reshape(-1, 3)
    faces = np.array([[0, 1, 2], [0, 3, 1], [0, 2, 3], [1, 3, 2]])
    tris = (np.arange(len(c))[:, None, None] * 4 + faces[None]).reshape(-1, 3)
    return verts, tris


class FrozenMesh(Surface):
    """See the top of frozen.py. rgb: sRGB, one row per vertex or one for all."""

    CONFIG = {'shadow': 0.0, 'gloss': 0.0, 'reflectiveness': 0.0}

    def __init__(self, verts, tris, rgb, opacity=1.0, glow=0.0, **kwargs):
        verts = np.asarray(verts, float).reshape(-1, 3)
        self.tris = np.asarray(tris, np.int64).reshape(-1, 3)
        self.rgb = np.array(np.broadcast_to(np.asarray(rgb, float), (len(verts), 3)))
        self.glow = float(glow)
        self.key = geo._digest('frozen', verts, self.tris, self.rgb)
        lo, hi = verts.min(axis=0), verts.max(axis=0)
        self.box = (lo, hi)
        self.middle = (lo + hi) / 2
        half = (hi - lo) / 2
        # a flat mesh still needs a step across it
        self.steps = np.maximum(half, 1e-3 * max(float(half.max()), 1.0))
        self.normals = geo.smooth_normals(verts, self.tris)
        self.count = len(verts)
        self.base = np.vstack([verts, self.middle + _ANCHORS * np.tile(self.steps, (7, 1))])
        super().__init__(**kwargs)
        self.data['rgbas'] = np.column_stack([
            np.vstack([self.rgb, np.repeat(self.rgb[:1], 7, axis=0)]),
            np.full(len(self.base), float(opacity))])

    def init_points(self):
        # du, dv points a little way along two tangents, so that the shader's
        # normal (their cross product) is the mesh's own
        n = np.vstack([self.normals, np.tile([0.0, 0.0, 1.0], (7, 1))])
        a = np.cross(n, [0.0, 0.0, 1.0])
        a[np.linalg.norm(a, axis=1) < 1e-6] = (1.0, 0.0, 0.0)
        a /= np.linalg.norm(a, axis=1)[:, None]
        b = np.cross(n, a)
        self.set_points(np.vstack([self.base, self.base + NUDGE * a, self.base + NUDGE * b]))

    def compute_triangle_indices(self):
        self.triangle_indices = self.tris.reshape(-1)

    def placement(self) -> Tuple[np.ndarray, np.ndarray]:
        """(M, t): the mesh now is M @ v + t of the mesh as made."""
        a = self.get_points()[self.count:self.count + 7]
        M = np.column_stack([(a[2 * i + 2] - a[2 * i + 1]) / (2 * self.steps[i])
                             for i in range(3)])
        return M, a[0] - M @ self.middle

    def alpha(self) -> float:
        alpha = float(np.mean(self.data['rgbas'][:, 3]))
        return round(alpha * geo.ALPHA_LEVELS) / geo.ALPHA_LEVELS

    def as_part(self) -> geo.Part:
        """The mesh as made, for the .glb: opaque, its opacity comes per frame."""
        v = self.base[:self.count]
        return geo.Part(v, self.tris, self.normals, np.column_stack([self.rgb, np.ones(len(v))]))


def rotation_and_scale(A, warn=None) -> Tuple[np.ndarray, np.ndarray]:
    """A = R @ diag(s) with R a rotation: what an actor's rotation and scale
    can do. A column that is (nearly) nothing gets a direction from the
    others. Shear can't be done; warn() is told and it is left out."""
    A = np.asarray(A, float)
    s = np.linalg.norm(A, axis=0)
    tiny = s < 1e-9
    R = A / np.where(tiny, 1.0, s)
    if tiny.sum() == 1:
        i = int(np.flatnonzero(tiny)[0])
        j, k = (i + 1) % 3, (i + 2) % 3
        R[:, i] = np.cross(R[:, j], R[:, k])
        R[:, i] /= max(np.linalg.norm(R[:, i]), 1e-12)
    elif tiny.sum() > 1:
        R = np.eye(3)
    if abs(R.T @ R - np.eye(3)).max() > 1e-3:
        if warn is not None:
            warn('FrozenMesh: sheared, shown without the shear')
        U, _, Vt = np.linalg.svd(R)
        R = U @ Vt
    if np.linalg.det(R) < 0:                    # mirrored
        R[:, 2], s = -R[:, 2], s * [1, 1, -1]
    return R, s
