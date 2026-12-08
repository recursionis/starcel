"""
geometry.py - manim mobjects -> triangles -> .glb. numpy only, no Unreal.

    fill_parts, surface_parts   what actors.py has no simple actor for: [Part]
    write_glb(meshes)           binary glTF, one mesh per list of Parts

Coordinates are manim's: x right, y up, z towards the viewer. glTFRuntime maps
glTF (x, y, z) to UE (-z, x, y) * 100, which is exactly a picture on a wall seen
by someone looking along +X, so positions are written unchanged.

Colours are vertex colours; there are no textures. Curves are only flattened
and clipped here, actors.py turns them into cylinders and splines.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ue_math.ue_math_color import srgb_to_linear

TOLERANCE = 0.004           # curves may be this far off, in manim units
MAX_SEGMENTS = 12           # per quadratic Bezier curve
STROKE_UNIT = 0.01          # manim units per unit of stroke_width (its shader)
DEPTH_STEP = 0.0015         # between successive flat mobjects
MAX_DEPTH = 0.25            # all of them together
ALPHA_LEVELS = 64           # fades need no more
EPS = 1e-9

# Frustum culling is for 2D only: how far outside the frame lines may reach
CLIP_MARGIN = 0.0


@dataclass
class Part:
    """A vertex coloured mesh with one opacity."""
    verts: np.ndarray                       # (n, 3) float
    tris: np.ndarray                        # (m, 3) int
    normals: np.ndarray                     # (n, 3)
    rgba: np.ndarray                        # (1 or n, 4) float, sRGB
    hud: bool = False                       # not turned by the camera
    key: str = ''                           # same key = same part

    @property
    def alpha(self) -> float:
        return round(float(np.mean(self.rgba[:, 3])) * ALPHA_LEVELS) / ALPHA_LEVELS

    def shifted(self, dz: float) -> 'Part':
        return Part(self.verts + (0.0, 0.0, dz), self.tris, self.normals,
                    self.rgba, self.hud, self.key)


def resample(values: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Rows of *values* at t in 0..1, interpolated."""
    values = np.atleast_2d(values)
    k = len(values)
    if k == 1:
        return np.repeat(values, len(t), axis=0)
    x = np.clip(t, 0.0, 1.0) * (k - 1)
    lo = np.minimum(x.astype(int), k - 2)
    f = (x - lo)[:, None]
    return values[lo] * (1 - f) + values[lo + 1] * f


# CURVES

@dataclass
class Segments:
    """Straight pieces a -> b of a path, in order."""
    a: np.ndarray
    b: np.ndarray
    sub: np.ndarray         # which subpath
    t0: np.ndarray          # position along the whole path, 0..1
    t1: np.ndarray

    def pick(self, mask) -> 'Segments':
        return Segments(self.a[mask], self.b[mask], self.sub[mask],
                        self.t0[mask], self.t1[mask])

    def __len__(self):
        return len(self.a)


def flatten(points: np.ndarray, tol: float = TOLERANCE) -> Segments:
    """Quadratic Bezier triples (manim's VMobject points) -> Segments."""
    n = len(points) // 3
    points = points[:3 * n]
    b0, b1, b2 = points[0::3], points[1::3], points[2::3]
    bend = np.linalg.norm(b0 - 2*b1 + b2, axis=1) / 4.0
    with np.errstate(invalid='ignore'):
        counts = np.ceil(np.sqrt(bend / tol))
    counts = np.clip(np.nan_to_num(counts), 1, MAX_SEGMENTS).astype(int)
    new = np.ones(n, dtype=bool)                # first curve of a subpath
    new[1:] = np.abs(b2[:-1] - b0[1:]).max(axis=1) > 1e-6
    subpath = np.cumsum(new) - 1

    curve = np.repeat(np.arange(n), counts)
    first = np.repeat(np.cumsum(counts) - counts, counts)
    k = np.arange(len(curve)) - first
    m = counts[curve]
    s0, s1 = k / m, (k + 1) / m

    def at(s):
        s = s[:, None]
        return ((1-s)**2 * b0[curve] + 2*s*(1-s) * b1[curve] + s**2 * b2[curve])
    span = max(3 * n - 1, 1)
    seg = Segments(at(s0), at(s1), subpath[curve],
                   (3*curve + 2*s0) / span, (3*curve + 2*s1) / span)
    good = (np.linalg.norm(seg.b - seg.a, axis=1) > 1e-7)      # False for NaN
    return seg.pick(good)


def clip_segments(seg: Segments, lo, hi) -> Segments:
    """Liang-Barsky against the x, y box lo..hi."""
    d = seg.b - seg.a
    t0, t1 = np.zeros(len(seg)), np.ones(len(seg))
    keep = np.ones(len(seg), dtype=bool)
    for axis in (0, 1):
        for sign, limit in ((1, hi[axis]), (-1, -lo[axis])):
            p = sign * d[:, axis]
            q = limit - sign * seg.a[:, axis]
            flat = np.abs(p) < EPS
            keep &= ~(flat & (q < 0))
            with np.errstate(divide='ignore', invalid='ignore'):
                r = np.where(flat, 0.0, q / np.where(flat, 1.0, p))
            t1 = np.where(~flat & (p > 0), np.minimum(t1, r), t1)
            t0 = np.where(~flat & (p < 0), np.maximum(t0, r), t0)
    keep &= t1 - t0 > 1e-9
    if keep.all() and (t0 == 0).all() and (t1 == 1).all():
        return seg
    a = seg.a + d * t0[:, None]
    b = seg.a + d * t1[:, None]
    w = seg.t1 - seg.t0
    out = Segments(a, b, seg.sub, seg.t0 + w * t0, seg.t0 + w * t1).pick(keep)
    return out.pick(np.linalg.norm(out.b - out.a, axis=1) > 1e-7)


def neighbours(seg: Segments) -> Tuple[np.ndarray, np.ndarray]:
    """Index of the segment ending where each starts, and starting where it
    ends (-1: none). Closed subpaths wrap around."""
    m = len(seg)
    idx = np.arange(m)
    prev = idx - 1
    start = np.ones(m, dtype=bool)
    start[1:] = seg.sub[1:] != seg.sub[:-1]
    firsts = np.flatnonzero(start)
    lasts = np.append(firsts[1:], m) - 1
    prev[firsts] = lasts                        # checked by position below
    joined = np.abs(seg.b[prev] - seg.a).max(axis=1) < 1e-6
    prev = np.where(joined, prev, -1)
    nxt = np.full(m, -1)
    has = prev >= 0
    nxt[prev[has]] = idx[has]
    return prev, nxt


# FILLS

class _Triangulator:
    """Polygons with holes, remembering shapes already done at another place
    or size: text being moved is triangulated once."""

    def __init__(self, size: int = 4000):
        self.cache: OrderedDict = OrderedDict()
        self.size = size

    def __call__(self, pts2: np.ndarray, rings: np.ndarray) -> np.ndarray:
        lo, hi = pts2.min(axis=0), pts2.max(axis=0)
        extent = max((hi - lo).max(), EPS)
        shape = np.rint((pts2 - lo) / extent * 2000).astype(np.int32)
        key = hashlib.blake2b(shape.tobytes() + rings.tobytes(),
                              digest_size=12).digest()
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        tris = self.triangulate((pts2 - lo) / extent, rings)
        self.cache[key] = tris
        if len(self.cache) > self.size:
            self.cache.popitem(last=False)
        return tris

    @staticmethod
    def triangulate(pts2, rings) -> np.ndarray:
        if len(rings) == 1:
            from mapbox_earcut import triangulate_float32
            out = triangulate_float32(
                np.ascontiguousarray(pts2, dtype=np.float32),
                np.asarray(rings, dtype=np.uint32))
        else:
            from manimlib.utils.space_ops import earclip_triangulation
            flat = np.zeros((len(pts2), 3))
            flat[:, :2] = pts2
            out = earclip_triangulation(flat, list(rings))
        return np.asarray(out, dtype=np.int64).reshape(-1, 3)


_triangulate = _Triangulator()


def clip_polygon(pts: np.ndarray, lo, hi) -> np.ndarray:
    """Sutherland-Hodgman against the x, y box lo..hi."""
    out = [tuple(p) for p in pts]
    for axis, sign, limit in ((0, 1, hi[0]), (0, -1, -lo[0]),
                              (1, 1, hi[1]), (1, -1, -lo[1])):
        src, out = out, []
        for i, p in enumerate(src):
            q = src[i - 1]
            dp, dq = limit - sign * p[axis], limit - sign * q[axis]
            if (dp >= 0) != (dq >= 0):
                t = dq / (dq - dp)
                out.append(tuple(a + (b - a) * t for a, b in zip(q, p)))
            if dp >= 0:
                out.append(p)
        if not out:
            break
    return np.array(out, float).reshape(-1, 3)


def plane_axes(pts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Two unit vectors spanning the plane of *pts*."""
    if np.ptp(pts[:, 2]) < 1e-6:
        return np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    _, _, vt = np.linalg.svd(pts - pts.mean(axis=0), full_matrices=False)
    return vt[0], vt[1]


def fill(seg: Segments, box=None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Interior of a path: (verts, tris, path position of each vertex)."""
    rings, ends, ts = [], [], []
    count = 0
    cuts = np.flatnonzero(np.diff(seg.sub)) + 1
    for part in np.split(np.arange(len(seg)), cuts):
        ring, t = seg.a[part], seg.t0[part]
        if len(part) and np.abs(seg.b[part[-1]] - ring[0]).max() > 1e-6:
            ring = np.vstack([ring, seg.b[part[-1]]])
            t = np.append(t, seg.t1[part[-1]])
        if box is not None and len(ring) >= 3:
            lo, hi = box
            if (ring[:, :2] < lo).any() or (ring[:, :2] > hi).any():
                ring = clip_polygon(ring, lo, hi)
                t = np.full(len(ring), t[0])
        if len(ring) < 3:
            continue
        rings.append(ring)
        ts.append(t)
        count += len(ring)
        ends.append(count)
    if not rings:
        return np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros(0)
    verts = np.vstack(rings)
    u, v = plane_axes(verts)
    c = verts.mean(axis=0)
    pts2 = np.stack([(verts - c) @ u, (verts - c) @ v], axis=1)
    return verts, _triangulate(pts2, np.array(ends)), np.concatenate(ts)


# MOBJECTS -> PARTS

class PartCache:
    """Remembers the parts of mobjects that haven't changed."""

    def __init__(self, size: int = 6000):
        self.store: OrderedDict = OrderedDict()
        self.size = size
        self.rings: Dict[str, int] = {}             # meshes of PowerRings: numbers
        self.new_rings: List[Tuple[int, Part]] = []  # those not written yet
        self.frozen: Dict[str, int] = {}            # of FrozenMeshes (frozen.py)
        self.new_frozen: List[Tuple[int, Part]] = []

    def get(self, key, make):
        if key in self.store:
            self.store.move_to_end(key)
            return self.store[key]
        parts = make()
        self.store[key] = parts
        if len(self.store) > self.size:
            self.store.popitem(last=False)
        return parts


def _digest(*things) -> str:
    h = hashlib.blake2b(digest_size=10)
    for x in things:
        if isinstance(x, np.ndarray):
            h.update(str(x.shape).encode())
            h.update(np.ascontiguousarray(x).tobytes())
        else:
            h.update(repr(x).encode())
        h.update(b'|')
    return h.hexdigest()


def _is_hud(mob) -> bool:
    return float(mob.uniforms.get('is_fixed_in_frame', 0)) > 0.5


def _vertex_colors(rgba, t) -> np.ndarray:
    return np.atleast_2d(rgba) if len(np.atleast_2d(rgba)) == 1 else resample(rgba, t)


def fill_parts(mob, box) -> List[Part]:
    seg = flatten(mob.get_points())
    if not len(seg):
        return []
    verts, tris, t = fill(seg, box)
    if not len(tris):
        return []
    u, v = plane_axes(verts)
    return [Part(verts, tris, np.repeat([np.cross(u, v)], len(verts), axis=0),
                 _vertex_colors(mob.data['fill_rgba'], t))]


def glyph_size(points) -> float:
    """How large a glyph is, whatever way it's turned: its points' spread."""
    p = np.asarray(points, float)
    if len(p) < 2:
        return 0.0
    return float(np.sqrt(((p - p.mean(axis=0)) ** 2).sum(axis=1).mean()))


_solids: OrderedDict = OrderedDict()       # glyph shape in em -> its solid


def latex_parts(mob, em: float) -> List[Part]:
    """A glyph of a Tex as a solid character, bevelled and as deep as
    spawn_latex makes them (ue_math.latex.mesh). em: its size in manim units.
    The front is where manim draws the glyph, the rest is behind it."""
    from ue_math.latex import fonts, mesh
    from ue_math.ue_math_color import linear_to_srgb
    seg = flatten(mob.get_points())
    if not len(seg) or em <= EPS:
        return []
    rings = []
    for part in np.split(np.arange(len(seg)), np.flatnonzero(np.diff(seg.sub)) + 1):
        if len(part):
            rings.append(np.vstack([seg.a[part], seg.b[part[-1]]]))
    verts = np.vstack(rings)
    c = verts.mean(axis=0)
    u, v = plane_axes(verts)
    n = np.cross(u, v)
    # the front faces the way it did when the glyph was made, facing +z
    front = getattr(mob, 'latex_front', 1.0) * np.asarray(mob.get_unit_normal(), float)
    if n @ front < 0:
        v, n = -v, -n
    contours = [fonts.clean(np.stack([(r - c) @ u, (r - c) @ v], axis=1) / em)
                for r in rings]
    contours = [k for k in contours if len(k) > 2]
    if not contours:
        return []
    key = hashlib.blake2b(b''.join(np.rint(k * 4000).astype(np.int32).tobytes() + b'|'
                                   for k in contours), digest_size=12).digest()
    if key in _solids:
        _solids.move_to_end(key)
        sv, sn, st, sp = _solids[key]
    else:
        sv, sn, st, sp = _solids[key] = mesh.solid(contours, mesh.DEPTH, mesh.BEVEL)
        if len(_solids) > 2000:
            _solids.popitem(last=False)
    if not len(st):
        return []
    frame = np.stack([u, v, n])                 # rows: where x, y, z go
    rgba = np.atleast_2d(mob.data['fill_rgba']).mean(axis=0)
    shades = mesh.shades(srgb_to_linear(np.clip(rgba[:3], 0, 1)))
    rgb = np.clip(linear_to_srgb(shades), 0, 1)[sp]
    return [Part(c + (sv * em) @ frame, st, sn @ frame,
                 np.column_stack([rgb, np.full(len(rgb), rgba[3])]))]


def smooth_normals(verts, tris) -> np.ndarray:
    face = np.cross(verts[tris[:, 1]] - verts[tris[:, 0]],
                    verts[tris[:, 2]] - verts[tris[:, 0]])
    n = np.zeros_like(verts)
    for k in range(3):
        np.add.at(n, tris[:, k], face)
    ln = np.linalg.norm(n, axis=1)
    n[ln < 1e-12] = (0, 0, 1)
    return n / np.where(ln < 1e-12, 1.0, ln)[:, None]


def _real_triangles(verts, tris) -> np.ndarray:
    """Without NaNs, and without the empty ones of a half-drawn surface."""
    ok = np.isfinite(verts).all(axis=1)[tris].all(axis=1)
    tris = tris[ok]
    area = np.linalg.norm(np.cross(verts[tris[:, 1]] - verts[tris[:, 0]],
                                   verts[tris[:, 2]] - verts[tris[:, 0]]), axis=1)
    return tris[area > 1e-12]


def surface_parts(mob) -> List[Part]:
    pts = mob.get_points()
    verts = pts[:len(pts) // 3]
    tris = _real_triangles(verts, np.asarray(mob.get_triangle_indices()).reshape(-1, 3))
    if not len(tris):
        return []
    return [Part(verts, tris, smooth_normals(verts, tris),
                 _vertex_colors(mob.data['rgbas'], np.linspace(0, 1, len(verts))))]


def draw_order(mobjects) -> List[Tuple[Any, str]]:
    """(mobject, 'stroke' | 'fill' | 'other') the way manim's camera goes."""
    from manimlib.camera.camera import CameraFrame
    from manimlib.mobject.types.vectorized_mobject import VMobject
    out = []
    for top in mobjects:
        if isinstance(top, CameraFrame):
            continue
        back, fills, strokes, other = [], [], [], []
        for m in top.family_members_with_points():
            if isinstance(m, VMobject):
                if m.has_fill():
                    fills.append((m, 'fill'))
                if m.has_stroke():
                    behind = m.draw_stroke_behind_fill
                    (back if behind else strokes).append((m, 'stroke'))
            else:
                other.append((m, 'other'))
        out += other + back + fills + strokes
    return out


def is_flat(pts: np.ndarray) -> bool:
    return len(pts) > 0 and float(np.ptp(pts[:, 2])) < 1e-4


def frame_box(camera_frame) -> Optional[Tuple]:
    """x, y limits to clip to, or None when the camera has moved."""
    if not camera_is_default(camera_frame):
        return None
    w, h = camera_frame.get_shape()
    half = np.array([w / 2 + CLIP_MARGIN, h / 2 + CLIP_MARGIN])
    return -half, half


def camera_matrix(camera_frame) -> np.ndarray:
    """(3, 4): what brings the world in front of a viewer who doesn't move."""
    from manimlib.constants import FRAME_HEIGHT
    k = FRAME_HEIGHT / max(float(camera_frame.get_height()), EPS)
    R = np.asarray(camera_frame.get_inverse_camera_rotation_matrix(), float) * k
    c = np.asarray(camera_frame.get_center(), float)
    return np.column_stack([R, -R @ c])


_IDENTITY = np.eye(3, 4)


def camera_is_default(camera_frame) -> bool:
    return bool(np.allclose(camera_matrix(camera_frame), _IDENTITY, atol=1e-6))


# GLB

def write_glb(meshes: List[List[Part]]) -> Tuple[bytes, List[List[float]]]:
    """
    One glTF mesh per entry, and for each the opacity of its materials: parts
    of one opacity share a section. The materials themselves are Unreal's.

    An entry without triangles gets an invisible one, so that mesh numbers
    stay what the caller expects.
    """
    blob = bytearray()
    views, accessors, gltf_meshes, opacities = [], [], [], []

    def accessor(arr, ctype, kind, target, bounds=False) -> int:
        views.append({'buffer': 0, 'byteOffset': len(blob),
                      'byteLength': arr.nbytes, 'target': target})
        blob.extend(arr.tobytes())
        blob.extend(b'\0' * (-len(blob) % 4))
        acc = {'bufferView': len(views) - 1, 'componentType': ctype,
               'count': len(arr), 'type': kind}
        if bounds:
            acc['min'] = [float(x) for x in arr.min(axis=0)]
            acc['max'] = [float(x) for x in arr.max(axis=0)]
        accessors.append(acc)
        return len(accessors) - 1

    def floats(arr, kind, bounds=False):
        return accessor(np.ascontiguousarray(arr, dtype='<f4'), 5126, kind, 34962, bounds)

    for parts in meshes:
        groups: 'OrderedDict[float, List[Part]]' = OrderedDict()
        for part in parts:
            if len(part.tris) and part.alpha > 0:
                groups.setdefault(part.alpha, []).append(part)
        prims = []
        for items in groups.values():
            offs = np.cumsum([0] + [len(x.verts) for x in items[:-1]])
            t = np.concatenate([x.tris + o for x, o in zip(items, offs)])
            # glTFRuntime encodes vertex colours as sRGB, but M_PlotColor takes
            # them as linear: decoded twice they come out right
            rgb = np.concatenate([np.broadcast_to(x.rgba, (len(x.verts), 4))
                                  for x in items])
            rgb = srgb_to_linear(srgb_to_linear(rgb[:, :3]))
            attrs = {'POSITION': floats(np.concatenate([x.verts for x in items]), 'VEC3', True),
                     'NORMAL': floats(np.concatenate([x.normals for x in items]), 'VEC3'),
                     'COLOR_0': floats(rgb, 'VEC3')}
            prims.append({'attributes': attrs, 'indices': accessor(
                t.reshape(-1).astype('<u4'), 5125, 'SCALAR', 34963)})
        if not prims:
            prims = [{'attributes': {'POSITION': floats(np.zeros((3, 3)), 'VEC3', True)},
                      'indices': accessor(np.arange(3, dtype='<u4'), 5125, 'SCALAR', 34963)}]
        gltf_meshes.append({'primitives': prims})
        opacities.append(list(groups) or [1.0])

    doc = {'asset': {'version': '2.0', 'generator': 'Starcel manim_render'},
           'scene': 0, 'scenes': [{'nodes': []}], 'meshes': gltf_meshes,
           'accessors': accessors, 'bufferViews': views,
           'buffers': [{'byteLength': len(blob)}]}
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    return (struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(blob))
            + struct.pack('<I4s', len(js), b'JSON') + js
            + struct.pack('<I4s', len(blob), b'BIN\0') + bytes(blob)), opacities


def count_triangles(parts: List[Part]) -> int:
    return sum(len(p.tris) for p in parts)
