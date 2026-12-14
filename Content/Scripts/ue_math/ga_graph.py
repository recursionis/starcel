"""
ga_graph.py - ganja.js style inline graphing of kingdon multivectors in Unreal
==============================================================================

    from kingdon import Algebra
    from ue_math.ga_graph import graph

    alg = Algebra(2, 0, 1)
    point = lambda x, y: alg.vector(e0=1, e1=x, e2=y).dual()
    A, B, C = point(-1, -1), point(1, -1), point(0, 1)

    graph(alg,
          0xD0FFE1, [A, B, C],                     # colour, then a polygon
          0x224488, A, 'A', B, 'B', C, 'C',        # labelled points
          0x882244, lambda: A & B, 'a line',       # re-evaluated on every update
          grid=True)

The subject list is the one ganja.js (and kingdon's own ``alg.graph``) uses:

    int                 0xRRGGBB colour for what follows. As in ganja's GL mode a
                        top byte is transparency: 0xAARRGGBB, AA=00 is opaque.
    str                 label at the last element ('_...' is not drawn)
    MultiVector         drawn according to its algebra, see below. One holding an
                        array of shape (n_coeffs, N) is drawn as N elements; N
                        finite CGA points as one cloud of sphere instances.
    Particles(mv, sizes)  such a cloud, each point at its own size (not ganja's)
    [P, Q]              line segment;  [P, Q, R, ...]  polygon (triangle fan)
    function()          replaced by its result, each time the graph updates
    function(t)         t in 0..1: points -> curve, motors -> orbit of the origin
                        numbers -> y = f(x) over options['range']
    function(u, v)      same, as a surface; numbers / RGB triples -> heat map
    dict                {name: element}: elements with their names as labels
    {'motor': M, 'xRange': 1, 'yRange': 1, 'zRange': 1}   (CGA) ganja's motor
                        particles: a cloud in the box, each point sliding half way
                        to M x ~M and starting again. M may be a number (1 is the
                        identity) or any versor; optional 'count' (625 in 3D, 300 in 2D)

    PGA (d,0,1), d=2,3     points, lines, planes, ideal points (as arrows)
    CGA (d+1,1), d=2,3     points, point pairs, circles, spheres and flats.
                           Outer product form, or ipns=True. Imaginary rounds are
                           red. (3,1) needs conformal=True (it is also spacetime).
    VGA (d,0,0), d=2,3     vectors as arrows, bivectors as squares of that area

Options, as in ganja:  animate, grid, labels, scale (zoom), lineWidth, pointRadius,
fontSize, clip, range, dual, conformal, ipns, no, ni, camera (3D PGA motor, or a
function returning one), h and p (heading / pitch), useUnnaturalLineDisplayForPointPairs
(a segment between the points of a pair). There is no camera to move in
a world, so these turn the graph. Other browser options (gl, ...) are ignored.
Options for Unreal:  uu (UU per unit, default 100), fps, planeSize, location
(FVector), orientation ('wall': y up, z towards the viewer who looks along +X |
'ground': z up, y forward), at (actor to draw next to), world, debug, button and
clock: an animated graph with button=True is still until the sphere at its lower
left is clicked, like a manim scene; see UnrealGraph.click. Its subjects should
read the time from clock, a PlayClock, which only runs while it plays. show()
draws the animated examples so.

Inline in a Text3D code cell, where ``actor`` is the cell itself; running the
cell again replaces its graph:

    graph(alg, A, 'A', B, 'B', A & B, at=actor)

Points given directly in the subject list are draggable: hold the left mouse button
on one and move. With the cursor hidden, aim the middle of the view at it instead.
The multivector is updated in place, so every function() subject depending on it
follows. Of a function returning
the whole list, the points it returns again each time (rather than new ones) are.

Dragging anywhere else on a 3D graph turns it around its centre, as in ganja.
(With Mouse.TURNS = False it does nothing: graphs never move.)

kingdon's own method works too:   alg.graph(A, B, graph_widget=UnrealGraph)

Nothing at module level imports Unreal, so build_scene() runs in any Python.
Not implemented: ganja's implicit ("up") renderer.

Examples ported from ganja.js are at the end of this file:
    from ue_math import ga_graph
    ga_graph.show('cga3d_project_reject')      # one
    graphs = ga_graph.show_all()               # all, side by side along +Y
"""

from __future__ import annotations

import html
import inspect
import math
import random
import time
import traceback
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

import numpy as np
from kingdon import Algebra
from kingdon.multivector import MultiVector

from ue_math import kingdon_fix    # noqa: F401  (mv.e13 = x)

_P = '[ga_graph] '
_EPS = 1e-6
_RED = (1.0, 0.0, 0.0)

DEFAULTS = dict(
    animate=False, grid=False, labels=False, scale=1.0, uu=100.0, lineWidth=1.0,
    pointRadius=1.0, fontSize=1.0, clip=2.0, planeSize=1.0, range=(-1.0, 1.0),
    camera=None, h=0.0, p=0.0, dual=False, conformal=None, ipns=False, no=None, ni=None, fps=30.0,
    location=None, orientation='wall', at=None, world=None, debug=False,
    button=False, clock=None,
)


# SCENE: primitives in math space, independent of the renderer

@dataclass
class Prim:
    """kind: 'point' | 'segment' | 'text' | 'polyline' | 'mesh' | 'cloud' (many
    points alike, from a multivector array; drawn as instances, not draggable)"""
    kind:    str
    pts:     np.ndarray                  # (n, 3)
    color:   Tuple = (0.5, 0.5, 0.5)     # sRGB 0..1
    opacity: float = 1.0
    text:    str = ''
    tris:    Optional[np.ndarray] = None # 'mesh' only, (m, 3)
    width:   float = 1.0                 # multiplies lineWidth / pointRadius
    mv:      Any = None                  # draggable multivector
    raw:     Any = None                  # pts before Model.spin
    offset:  Any = 0.0                   # added after the camera (labels)
    fixed:   bool = False                # not moved by the camera (titles)
    closed:  bool = False                # 'mesh' around a volume (spheres)
    outline: bool = False                # opaque whatever the current alpha
    sizes:   Any = None                  # 'cloud': (n,) of each point, times width


class Particles:
    """A subject: a CGA point array (n_coeffs, N) drawn as a cloud whose points
    have their own sizes, N numbers (1: the usual size, 0: not seen)."""

    def __init__(self, mv, sizes):
        self.mv, self.sizes = mv, np.asarray(sizes, float)


class Unsupported(ValueError):
    """A subject that can't be drawn; build_scene turns it into a warning."""


def _null_space(m: np.ndarray, tol: float = _EPS) -> np.ndarray:
    """Orthonormal columns spanning {x : m x = 0}."""
    _, s, vt = np.linalg.svd(m, full_matrices=True)
    rank = int((s > tol).sum())
    return vt[rank:].T


def _pad3(v) -> np.ndarray:
    out = np.zeros(3)
    out[:len(v)] = v
    return out


def _unpack(mv: MultiVector) -> dict:
    """{binary key: float} of the non-negligible coefficients."""
    try:
        items = {k: float(v) for k, v in mv.items()}
    except TypeError:
        raise Unsupported('symbolic multivectors have no position; '
                          'substitute numbers first')
    if not all(map(math.isfinite, items.values())):
        raise Unsupported('multivector has non-finite coefficients')
    big = max(map(abs, items.values()), default=0.0)
    return {k: v for k, v in items.items() if abs(v) > 1e-10 * big}


def _is_mv_array(mv: MultiVector) -> bool:
    return len(mv.shape) > 1


class Model:
    """Turns the blades of one algebra into primitives.

    Everything goes through the blade's factor space {v : v ^ X = 0}, so it needs
    no per-dimension coefficient tables and works for any basis order.
    """

    def __init__(self, alg, opts: dict):
        self.alg, self.opts = alg, opts
        self.n = alg.d
        self.metric = np.array([float(s) for s in alg.signature])
        self.bits = [1 << i for i in range(self.n)]
        self.pss = (1 << self.n) - 1
        self._wedge_cache = {}
        self.turn = np.eye(3)                 # by the mouse, after camera()
        self.view = np.eye(3), np.zeros(3)    # both
        self.spin = np.eye(3)                 # their rotation: raw -> pts
        self.lasting = None                   # see _build
        self.particles = {}                   # motor particle clouds, see _Builder
        conformal = opts.get('conformal')
        if conformal is None:
            conformal = (alg.p, alg.q, alg.r) == (4, 1, 0)
        if (alg.q, alg.r) == (0, 1):
            self.kind, self.d = 'pga', self.n - 1
            self.w = int(np.argmin(np.abs(self.metric)))
            self.euclid = [i for i in range(self.n) if i != self.w]
        elif conformal and (alg.q, alg.r) == (1, 0):
            self.kind, self.d = 'cga', self.n - 2
            self.no, self.ni = self._null_basis()
        elif (alg.q, alg.r) == (0, 0):
            self.kind, self.d = 'vga', self.n
        else:
            hint = (' (pass conformal=True for CGA)'
                    if (alg.q, alg.r) == (1, 0) else '')
            raise Unsupported(f'no renderer for Algebra{(alg.p, alg.q, alg.r)}{hint}')
        if self.d not in (2, 3):
            raise Unsupported(f'{self.kind.upper()} of {self.d}D space: '
                              'only 2D and 3D can be drawn')

    # coefficients

    def grade_of(self, items: dict) -> int:
        grades = {bin(k).count('1') for k in items}
        if len(grades) != 1:
            raise Unsupported(f'mixed grades {sorted(grades)} are not a '
                              'geometric element (use a function(t) for motors)')
        return grades.pop()

    def _vec(self, mv: MultiVector) -> np.ndarray:
        items = _unpack(mv)
        return np.array([items.get(b, 0.0) for b in self.bits])

    def factors(self, items: dict) -> np.ndarray:
        """Columns spanning {v : v ^ X = 0}; its dimension is X's grade."""
        g = self.grade_of(items)
        if g not in self._wedge_cache:
            keys = [k for k in self.alg.canon2bin.values()
                    if bin(k).count('1') == g]
            out = [k for k in self.alg.canon2bin.values()
                   if bin(k).count('1') == g + 1]
            t = np.zeros((len(out), self.n, len(keys)))
            for j, k in enumerate(keys):
                for i, b in enumerate(self.bits):
                    if not b & k:
                        t[out.index(b | k), i, j] = self.alg.signs[(b, k)]
            self._wedge_cache[g] = (keys, t)
        keys, t = self._wedge_cache[g]
        x = np.array([items.get(k, 0.0) for k in keys])
        space = _null_space(t @ (x / np.linalg.norm(x)))
        if space.shape[1] != g:
            raise Unsupported(f'grade {g} element is not a blade')
        return space

    # points

    def _homogeneous(self, items: dict) -> Tuple[float, np.ndarray]:
        """(w, xyz) of a PGA point: its Hodge undual."""
        c = np.array([items.get(self.pss ^ b, 0.0) *
                      self.alg.signs[(b, self.pss ^ b)] for b in self.bits])
        return c[self.w], c[self.euclid]

    def position(self, mv: MultiVector) -> np.ndarray:
        """Position of a (finite) point, as used in segments and polygons."""
        if not isinstance(mv, MultiVector):
            raise Unsupported(f'expected a point, got {type(mv).__name__}')
        if self.opts.get('dual') and self.kind == 'pga':
            mv = mv.dual()
        items = _unpack(mv)
        if not items:
            raise Unsupported('zero multivector where a point was expected')
        grade = self.grade_of(items)
        if self.kind == 'vga' and grade == 1:
            return _pad3([items.get(b, 0.0) for b in self.bits])
        if self.kind == 'pga' and grade == self.d:
            w, xyz = self._homogeneous(items)
            if abs(w) > _EPS * np.linalg.norm(xyz):
                return _pad3(xyz / w)
        if self.kind == 'cga' and grade == 1:
            v = np.array([items.get(b, 0.0) for b in self.bits])
            w = -(v * self.metric) @ self.ni
            if abs(w) > _EPS * np.abs(v).max():
                return _pad3((v / w)[:self.d])
        raise Unsupported('segments, polygons and curves need finite points')

    def point_array(self, mv: MultiVector) -> Optional[np.ndarray]:
        """(N, 3) positions of an array of finite CGA points, else None."""
        if self.kind != 'cga' or self.opts.get('ipns') or mv.grades != (1,):
            return None
        try:
            values = dict(zip(mv.keys(), mv.values()))
            n = mv.shape[1]
            v = np.array([np.broadcast_to(np.asarray(values.get(b, 0.0), float), (n,))
                          for b in self.bits])
        except (TypeError, ValueError):
            return None
        w = -(self.ni * self.metric) @ v
        scale = np.abs(v).max(axis=0)
        null = np.abs((v * v * self.metric[:, None]).sum(0)) < 1e-7 * (v * v).sum(0)
        if not (np.isfinite(v).all() and (np.abs(w) > _EPS * scale).all() and null.all()):
            return None                        # spheres, or points at infinity
        out = np.zeros((n, 3))
        out[:, :self.d] = (v / w)[:self.d].T
        return out

    def is_draggable(self, mv: MultiVector) -> bool:
        """Same rule as kingdon's GraphWidget: a pure, single, finite point."""
        if _is_mv_array(mv) or self.opts.get('dual') or self.opts.get('ipns'):
            return False
        grade = {'pga': self.d, 'cga': 1}.get(self.kind)
        if mv.grades != (grade,):
            return False
        try:
            self.position(mv)
            p = self.element(mv)
        except (Unsupported, TypeError, ValueError):
            return False
        if len(p) != 1 or p[0].kind != 'point':
            return False
        # kingdon's keys are fixed: a point made without some coordinate (no e3,
        # say) can't leave the plane where it is 0, but moves in that plane
        return self._weight_keys() <= set(mv.keys()) and any(self._free_axes(mv))

    def _weight_keys(self) -> set:
        """Keys a finite point has at the origin: e123 in 3D PGA, e4 e5 in CGA."""
        return {k for k, v in self._point_items(np.zeros(3)).items() if v != 0}

    def _free_axes(self, mv: MultiVector) -> List[bool]:
        """Per coordinate: can *mv* hold it, i.e. has it every key it changes?"""
        keys, origin = set(mv.keys()), self._point_items(np.zeros(3))
        return [{k for k, v in self._point_items(np.eye(3)[i]).items()
                 if v != origin.get(k, 0.0)} <= keys for i in range(self.d)]

    def _point_items(self, xyz) -> dict:
        xyz = np.asarray(xyz, float)[:self.d]
        if self.kind == 'pga':
            c = np.zeros(self.n)
            c[self.w], c[self.euclid] = 1.0, xyz
            return {self.pss ^ b: c[i] * self.alg.signs[(b, self.pss ^ b)]
                    for i, b in enumerate(self.bits)}
        v = self.no + 0.5 * (xyz @ xyz) * self.ni
        v[:self.d] += xyz
        return {b: v[i] for i, b in enumerate(self.bits)}

    def move_point(self, mv: MultiVector, xyz) -> None:
        """Write a new position into *mv* in place. Coordinates it has no keys
        for stay 0: the point slides along the plane (or line) it is held to."""
        xyz = np.array(xyz, float)[:self.d]
        xyz[~np.array(self._free_axes(mv))] = 0.0
        items = self._point_items(xyz)
        values = mv._values
        if isinstance(values, np.ndarray) and values.dtype.kind != 'f':
            values = mv._values = values.astype(float)
        for j, k in enumerate(mv.keys()):
            values[j] = items.get(k, 0.0)

    def origin_through(self, motor: MultiVector) -> np.ndarray:
        """Image of the origin under *motor* (function(t) subjects)."""
        if self.kind == 'vga':
            raise Unsupported('a rotor leaves the origin of VGA in place; '
                              'apply it to a vector instead')
        items = self._point_items(np.zeros(3))
        origin = self.alg.multivector(keys=tuple(items), values=list(items.values()))
        return self.position(self._sandwich(motor, origin))

    def _sandwich(self, motor, point):
        # preserves grade; drop rounding noise in the others
        return (motor * point * ~motor).grade(self.d if self.kind == 'pga' else 1)

    def camera(self) -> Tuple[np.ndarray, np.ndarray]:
        """(R, t) applied to the whole scene."""
        cam, h, p = self.opts['camera'], self.opts['h'], self.opts['p']
        cam = _resolve(cam) if cam is not None else None
        if cam is None:
            if self.d == 2 or not (h or p):
                return np.eye(3), np.zeros(3)
            # exp(p e23) exp(h e13): turns by twice the angle, as in ganja's PGA
            ch, sh, cp, sp = (math.cos(2 * h), math.sin(2 * h),
                              math.cos(2 * p), math.sin(2 * p))
            return (np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]]) @
                    np.array([[ch, 0, sh], [0, 1, 0], [-sh, 0, ch]])), np.zeros(3)
        if (self.kind, self.d) != ('pga', 3):
            raise Unsupported('camera motors need 3D PGA; use h and p')
        pts = []
        for xyz in np.vstack([np.zeros(3), np.eye(3)]):
            items = self._point_items(xyz)
            pts.append(self.position(self._sandwich(cam, self.alg.multivector(
                keys=tuple(items), values=list(items.values())))))
        return (np.array(pts[1:]) - pts[0]).T, pts[0]

    # elements

    def element(self, mv: MultiVector, cursor=None) -> List[Prim]:
        if self.opts.get('dual') and self.kind == 'pga':
            mv = mv.dual()
        items = _unpack(mv)
        if not items:
            raise Unsupported('zero multivector')
        return getattr(self, '_' + self.kind)(items, cursor)

    def _pga(self, items, cursor):
        grade = self.grade_of(items)
        if grade == self.d:
            w, xyz = self._homogeneous(items)
            if abs(w) <= _EPS * np.linalg.norm(xyz):      # ideal: a direction
                start = np.zeros(3) if cursor is None else cursor
                return _arrow(start, start + _pad3(xyz))
            return [Prim('point', _pad3(xyz / w)[None])]
        if grade == 0:
            raise Unsupported('scalars have no position')
        if grade == 2 and self.d == 3:
            items = self._screw_axis(items)
        # The hyperplanes containing the element -> its homogeneous points
        pts = _null_space(self.factors(items).T)
        weights = pts[self.w]
        if pts.shape[1] == 0 or np.linalg.norm(weights) < _EPS:
            raise Unsupported('element at infinity')
        base = (pts @ weights / (weights @ weights))[self.euclid]
        dirs = (pts @ _null_space(weights[None]))[self.euclid]
        # ganja: an unnormalized plane is drawn as large as its norm
        size = (math.sqrt(sum(items.get(self.bits[i], 0.0) ** 2 for i in self.euclid))
                if grade == 1 else 1.0)
        return self._flat(base, dirs, size)

    def _screw_axis(self, items) -> dict:
        """The line a 3D PGA bivector turns around (sums of skew lines are screws)."""
        e0 = self.bits[self.w]
        pairs = [(k, self.pss ^ k, self.alg.signs[(k, self.pss ^ k)])
                 for k in self.alg.canon2bin.values()
                 if bin(k).count('1') == 2 and not k & e0]
        d2 = sum(items.get(k, 0.0) ** 2 for k, _, _ in pairs)
        if d2 < _EPS ** 2 * sum(v * v for v in items.values()):
            return items                                  # ideal line
        pitch = sum(items.get(k, 0.0) * items.get(m, 0.0) * s for k, m, s in pairs) / d2
        out = {k: items.get(k, 0.0) for k, _, _ in pairs}
        out.update({m: items.get(m, 0.0) - pitch * s * items.get(k, 0.0)
                    for k, m, s in pairs})
        return out

    def _vga(self, items, cursor):
        grade = self.grade_of(items)
        if grade == 1:
            return _arrow(np.zeros(3), _pad3([items.get(b, 0.0) for b in self.bits]))
        if grade == 2:
            area = math.sqrt(sum(v * v for v in items.values()))
            side = np.eye(3)[:, :self.d] @ self.factors(items)
            return _square(np.zeros(3), side, math.sqrt(area) / 2)
        raise Unsupported(f'grade {grade} of VGA is not drawn')

    def _null_basis(self):
        no, ni = self.opts.get('no'), self.opts.get('ni')
        if (no is None) != (ni is None):
            raise Unsupported('give both no and ni, or neither')
        if no is not None:
            return self._vec(no), self._vec(ni)
        if self.metric[-1] >= 0 or (self.metric[:-1] <= 0).any():
            raise Unsupported('CGA basis must be e1..ed, e+, e-; '
                              'otherwise pass no= and ni=')
        ep, em = np.eye(self.n)[-2:]
        return 0.5 * (em - ep), em + ep

    def _cga(self, items, cursor):
        g = np.diag(self.metric)
        space = self.factors(items)
        if self.opts.get('ipns'):
            space = _null_space(space.T @ g)
        if space.shape[1] in (0, self.n):
            raise Unsupported('scalars and pseudoscalars have no position')
        along = space.T @ g @ self.ni                 # v . ni for each factor
        if np.linalg.norm(along) < _EPS:
            raise Unsupported('element at infinity')
        tangent = space @ _null_space(along[None])    # factors with v . ni = 0
        # Remove the ni component; what is left is the Euclidean directions
        u, s, _ = np.linalg.svd(tangent[:self.d], full_matrices=False)
        dirs = u[:, s > _EPS]
        if tangent.shape[1] > dirs.shape[1]:          # contains ni: a flat
            v = space @ along
            base = (v / -(v @ g @ self.ni))[:self.d]
            return self._flat(base, dirs)

        gram = space.T @ g @ space
        ev, evec = np.linalg.eigh(gram)
        j = int(np.argmin(np.abs(ev)))
        if abs(ev[j]) < 1e-7:                         # radius 0: a point
            v = space @ evec[:, j]
            return [Prim('point', _pad3((v / -(v @ g @ self.ni))[:self.d])[None])]
        # Project ni on the space. Reflecting ni in a round gives its centre.
        p = space @ np.linalg.solve(gram, along)
        c = 2 * p - self.ni
        centre = _pad3((c / -(c @ g @ self.ni))[:self.d])
        p = p / -(p @ g @ self.ni)
        r2 = -(p @ g @ p)
        r, imaginary = math.sqrt(abs(r2)), r2 < 0
        dirs3 = np.eye(3)[:, :self.d] @ dirs
        n = dirs.shape[1]
        if n == 1:
            out = [Prim('point', (centre + s * r * dirs3[:, 0])[None])
                   for s in (1, -1)]
            if self.opts.get('useUnnaturalLineDisplayForPointPairs'):
                out.insert(0, Prim('segment', np.array([o.pts[0] for o in out])))
        elif n == 2:
            out = _circle(centre, dirs3, r, dashed=imaginary)
        else:
            out = _sphere(centre, r)
        if imaginary:
            for o in out:
                o.color = _RED
        return out

    def _flat(self, base, dirs, size=1.0) -> List[Prim]:
        q, _ = np.linalg.qr(dirs) if dirs.shape[1] else (dirs, None)
        base = base - q @ (q.T @ base)                # closest to the origin
        q3, base = np.eye(3)[:, :self.d] @ q, _pad3(base)
        n = q.shape[1]
        if n == 0:
            return [Prim('point', base[None])]
        if n == 1:
            return _clipped_line(base, q3[:, 0], self.opts['clip'])
        if n == 2:
            if self.d == 2:
                raise Unsupported('element is the whole plane')
            return _square(base, q3, self.opts['planeSize'] * size)
        raise Unsupported('element is the whole space')


# Shapes

def _arrow(a, b):
    return [Prim('segment', np.array([a, b])), Prim('point', np.array([b]), width=0.6)]


def _clipped_line(p, d, clip):
    """The part of p + t d inside the box [-clip, clip]^3."""
    lo, hi = -np.inf, np.inf
    for x, v in zip(p, d):
        if abs(v) < 1e-12:
            if abs(x) > clip:
                return []
            continue
        t0, t1 = sorted(((-clip - x) / v, (clip - x) / v))
        lo, hi = max(lo, t0), min(hi, t1)
    return [Prim('segment', np.array([p + lo * d, p + hi * d]))] if lo < hi else []


def _square(centre, side, half):
    a, b = side[:, 0] * half, side[:, 1] * half
    pts = centre + np.array([-a - b, a - b, a + b, b - a])
    return [Prim('mesh', pts, tris=np.array([[0, 1, 2], [0, 2, 3]]), opacity=0.6)]


def _circle(centre, dirs, r, dashed=False, n=64):
    t = np.linspace(0, 2 * np.pi, n + 1)
    pts = centre + r * (np.outer(np.cos(t), dirs[:, 0]) +
                        np.outer(np.sin(t), dirs[:, 1]))
    if not dashed:
        return [Prim('polyline', pts)]
    return [Prim('polyline', pts[i:i + 3]) for i in range(0, n, 4)]


def _grid_tris(nu, nv):
    i = (np.arange(nu - 1)[:, None] * nv + np.arange(nv - 1)).ravel()
    return np.concatenate([np.stack([i, i + 1, i + nv], 1),
                           np.stack([i + 1, i + nv + 1, i + nv], 1)])


def _sphere(centre, r, nu=24, nv=13):
    a, b = np.meshgrid(np.linspace(0, 2 * np.pi, nu + 1),
                       np.linspace(0, np.pi, nv), indexing='ij')
    pts = np.stack([np.sin(b) * np.cos(a), np.cos(b), np.sin(b) * np.sin(a)], -1)
    # Three great circles, as a faint sphere is easily lost on a busy background
    return [Prim('mesh', centre + r * pts.reshape(-1, 3),
                 tris=_grid_tris(nu + 1, nv), opacity=0.4, closed=True)] + [
        Prim('polyline', c.pts, width=0.5, outline=True)
        for axes in ((0, 1), (1, 2), (2, 0))
        for c in _circle(centre, np.eye(3)[:, axes], r)]


# SUBJECT LIST -> SCENE

def _arity(fn) -> int:
    """Number of required positional arguments."""
    try:
        params = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        return 0
    return sum(p.default is p.empty and
               p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) for p in params)


def _resolve(o):
    """Call function() subjects until something else comes out."""
    for _ in range(32):
        if isinstance(o, MultiVector) or not callable(o) or _arity(o):
            return o
        o = o()
    raise Unsupported('functions nested too deep')


def _is_number(o) -> bool:
    return (isinstance(o, (int, float, np.integer, np.floating))
            and not isinstance(o, bool))


def _expand(subjects) -> list:
    """Top level subject list: graph(f), graph([..]) and graph({..}) unwrapped."""
    if len(subjects) == 1:
        s = _resolve(subjects[0])
        if isinstance(s, dict):
            return [s]
        # graph([A, B]) is the list of subjects (ganja), not one segment, and so
        # is what a function returns.
        return list(s) if isinstance(s, (list, tuple)) else [s]
    return list(subjects)


class _Builder:
    LINE_STEP = 0.14

    def __init__(self, model: Model, opts: dict):
        self.model, self.opts = model, opts
        self.prims: List[Prim] = []
        self.warnings: List[str] = []
        self.color, self.opacity = (0.5, 0.5, 0.5), 1.0
        self.element_cursor = None            # where ideal points start
        # Labels: anchor (turns with the camera) + offset (doesn't). Before any
        # element, text is a title in the top left corner.
        self.anchor = None
        self.offset = np.array([-1.95, 1.5, 0.0])

    def put(self, prims, mv=None):
        for p in prims:
            if p.color != _RED:
                p.color = self.color
            if self.opacity < 1.0 and not p.outline:
                # Explicit alpha replaces the default. ganja examples use 12 %, on
                # a plain page: lost in front of a sky.
                p.opacity = max(self.opacity, 0.45 if p.closed else 0.25)
            if p.outline and sum(p.color) > 1.5:     # shows on a bright sky too
                p.color = tuple(0.45 * c for c in p.color)
            p.mv = mv
            self.prims.append(p)
        if prims:
            # ganja: labels sit next to the last element drawn
            c = np.concatenate([p.pts for p in prims if not p.outline]).mean(axis=0)
            self.element_cursor = c
            self.anchor, self.offset = c, np.array([0.06, 0.06, 0.0])

    def add(self, o, top=False):
        o = _resolve(o)
        if o is None or isinstance(o, bool):
            return
        if isinstance(o, str):
            if not o.startswith('_'):
                at = np.zeros(3) if self.anchor is None else self.anchor
                self.prims.append(Prim(
                    'text', at[None].copy(), self.color, text=html.unescape(o),
                    offset=self.offset, fixed=self.anchor is None))
            self.offset = self.offset - [0, self.LINE_STEP * self.opts['fontSize'], 0]
        elif _is_number(o):
            c = int(o)
            self.color = tuple(((c >> s) & 255) / 255 for s in (16, 8, 0))
            self.opacity = 1.0 - ((c >> 24) & 255) / 255
        elif isinstance(o, Particles):
            pts = self.model.point_array(o.mv)
            if pts is None:
                self.add(o.mv)
            else:
                self.put([Prim('cloud', pts, sizes=o.sizes)])
        elif isinstance(o, MultiVector):
            if _is_mv_array(o):
                pts = self.model.point_array(o)
                if pts is None:
                    for x in o:
                        self.guard(x)
                else:                         # without N kingdon calls, nor N prims
                    self.put([Prim('cloud', pts)])
            else:
                drag = o if top and self.model.is_draggable(o) else None
                self.put(self.model.element(o, self.element_cursor), drag)
        elif isinstance(o, dict) and 'motor' in o:
            self.motor_particles(o)
        elif isinstance(o, dict):
            for name, x in o.items():
                x = _resolve(x)
                n = len(self.prims)
                self.guard(x, top)
                # no label after a colour, or after an element that failed
                if len(self.prims) > n:
                    self.guard(str(name))
        elif isinstance(o, (list, tuple)):
            self.polygon(o)
        elif callable(o):
            self.function(o)
        else:
            raise Unsupported(f'cannot draw {type(o).__name__}')

    def motor_particles(self, o):
        """ganja's {motor, xRange, yRange, zRange[, count]}: a seeded cloud in the
        box, each particle sliding half way to its image under the versor."""
        m = self.model
        if m.kind != 'cga':
            raise Unsupported('motor particles need CGA (conformal=True)')
        motor = _resolve(o['motor'])
        if _is_number(motor):
            motor = m.alg.multivector(e=float(motor))
        ranges = tuple(float(o.get(k, 1.0)) for k in ('xRange', 'yRange', 'zRange')[:m.d])
        n = int(o.get('count', 625 if m.d == 3 else 300))
        key = (tuple((k, float(v)) for k, v in motor.items()), ranges, n)
        if key not in m.particles:
            if len(m.particles) > 16:         # an animated motor: a new cloud each frame
                m.particles.clear()
            m.particles[key] = versor_cloud(motor, n, ranges)
        clock = self.opts['clock'] or time.monotonic
        p, sizes = particle_frame(*m.particles[key], clock())
        self.put([Prim('cloud', np.array([_pad3(x) for x in p]), sizes=sizes)])

    def guard(self, o, top=False):
        """add(), but one bad subject doesn't lose the rest of the graph."""
        try:
            self.add(o, top)
        except Unsupported as e:
            self.warnings.append(str(e))

    def points(self, seq) -> List[np.ndarray]:
        out = []
        for x in seq:
            x = _resolve(x)
            if isinstance(x, MultiVector) and _is_mv_array(x):
                out += self.points(list(x))
            else:
                out.append(self.model.position(x))
        return out

    def polygon(self, seq):
        pts = np.array(self.points(seq))
        if len(pts) == 0:
            return
        if len(pts) == 1:
            self.put([Prim('point', pts)])
        elif len(pts) == 2:
            self.put([Prim('segment', pts)])
        else:
            tris = np.array([[0, i, i + 1] for i in range(1, len(pts) - 1)])
            self.put([Prim('mesh', pts, tris=tris)])

    def _sample(self, x):
        """Point or motor -> position."""
        x = _resolve(x)
        if not isinstance(x, MultiVector):
            raise Unsupported(f'function returned {type(x).__name__}, '
                              'expected a multivector or a number')
        items = _unpack(x)
        if items and all(bin(k).count('1') % 2 == 0 for k in items):
            # In 2D PGA points are even too: pure bivectors are points.
            if not (self.model.kind == 'pga' and self.model.d == 2 and
                    {bin(k).count('1') for k in items} == {2}):
                return self.model.origin_through(x)
        return self.model.position(x)

    def function(self, fn):
        arity = _arity(fn)
        if arity not in (1, 2):
            raise Unsupported(f'functions of {arity} parameters are not drawn')
        lo, hi = self.opts['range']
        if arity == 1:
            n = getattr(fn, 'dx', 64)
            if _is_number(_resolve(fn(lo))):
                pts = np.array([[x, float(fn(x)), 0.0]
                                for x in np.linspace(lo, hi, n)])
            else:
                pts = np.array([self._sample(fn(t)) for t in np.linspace(0, 1, n)])
            # break the curve at poles
            ok = np.isfinite(pts).all(axis=1)
            runs = np.split(np.arange(n), np.flatnonzero(np.diff(ok)) + 1)
            self.put([Prim('polyline', pts[r]) for r in runs if len(r) > 1 and ok[r[0]]])
            return
        if isinstance(_resolve(fn(lo, lo)), MultiVector):
            nu, nv = getattr(fn, 'dx', 32), getattr(fn, 'dy', 32)
            pts = np.array([self._sample(fn(u, v)) for u in np.linspace(0, 1, nu)
                            for v in np.linspace(0, 1, nv)])
            self.put([Prim('mesh', pts, tris=_grid_tris(nu, nv))])
        else:
            self.heatmap(fn, lo, hi)

    def heatmap(self, fn, lo, hi):
        n = getattr(fn, 'dx', 48)
        h = (hi - lo) / n
        cells = {}                   # quantised: one mesh / material per colour
        for i in range(n):
            for j in range(n):
                v = np.asarray(fn(lo + (i + .5) * h, lo + (j + .5) * h), float)
                if not np.isfinite(v).all():
                    continue
                levels = 31 if v.ndim == 0 else 7
                rgb = np.broadcast_to(v if v.ndim == 0 else v[:3], (3,))
                key = tuple(np.round(np.clip(rgb, 0, 1) * levels) / levels)
                x, y = lo + i * h, lo + j * h
                cells.setdefault(key, []).append(
                    [[x, y, 0], [x + h, y, 0], [x + h, y + h, 0], [x, y + h, 0]])
        for rgb, quads in cells.items():
            k = np.arange(len(quads))[:, None] * 4
            self.prims.append(Prim(
                'mesh', np.array(quads, float).reshape(-1, 3), rgb, self.opacity,
                tris=np.concatenate([k + [0, 1, 2], k + [0, 2, 3]])))

    def grid(self):
        # hairlines whatever lineWidth is, as in ganja
        c, thin = (0.6, 0.6, 0.6), 0.4 / self.opts['lineWidth']
        if self.model.d == 3:
            # ganja: the floor, back and left side of a box
            for k, t in enumerate(np.linspace(-1, 1, 11)):
                w = thin * (2.0 if k % 10 == 0 else 1.5 if k == 5 else 1.0)
                for p in ([[t, -1, -1], [t, -1, 1]], [[-1, -1, t], [1, -1, t]],
                          [[t, -1, -1], [t, 1, -1]], [[-1, t, -1], [1, t, -1]],
                          [[-1, -1, t], [-1, 1, t]], [[-1, t, -1], [-1, t, 1]]):
                    self.prims.append(Prim('polyline', np.array(p, float), c, width=w))
            return
        n = self.opts['clip']
        ticks = np.arange(-math.floor(n * 2) / 2, n + 1e-9, 0.5)
        for t in ticks:
            for a, b in (([t, -n, 0], [t, n, 0]), ([-n, t, 0], [n, t, 0])):
                self.prims.append(Prim('polyline', np.array([a, b], float), c,
                                       width=2 * thin if t == 0 else thin))
        if self.opts['labels']:
            for t in ticks[ticks != 0]:
                for p in ([t, -0.12, 0], [-0.2, t, 0]):
                    self.prims.append(Prim('text', np.array([p], float), c,
                                           text=f'{t:g}', width=0.6))


def build_scene(alg, *subjects, **options) -> Tuple[List[Prim], List[str]]:
    """(primitives, warnings) for a subject list. Pure Python, no Unreal."""
    opts = _options(options)
    return _build(Model(alg, opts), subjects, opts)


def _build(model, subjects, opts):
    b = _Builder(model, opts)
    if opts['grid']:
        b.grid()
    try:
        items = _expand(subjects)
    except Unsupported as e:
        return b.prims, [str(e)]
    # What function() subjects return is usually made anew each time, so dragging it
    # would change nothing. The exception are points of a function returning the
    # whole list that live outside of it: found by calling it twice, the first time.
    one_fn = (len(subjects) == 1 and callable(subjects[0])
              and not isinstance(subjects[0], MultiVector))
    if one_fn and model.lasting is None:
        again = _expand(subjects)
        model.lasting = [x for x in items if isinstance(x, MultiVector)
                         and any(x is y for y in again)]
    for o in items:
        if one_fn:
            top = any(o is x for x in model.lasting)
        else:
            top = isinstance(o, (MultiVector, dict))
        b.guard(o, top=top)
    # Last: subjects may set the camera, as ganja examples do
    R, t = np.eye(3), np.zeros(3)
    try:
        R, t = model.camera()
    except Unsupported as e:
        b.warnings.append(str(e))
    T = model.turn
    model.view = T @ R, T @ t
    # A view that only turns is one actor rotating: nothing to rebuild
    rigid = np.allclose(R @ R.T, np.eye(3), atol=1e-6)
    model.spin = T @ R if rigid else T
    for p in b.prims:
        if not p.fixed:
            p.raw = p.pts + t @ R if rigid else p.pts @ R.T + t
            p.pts = p.raw @ model.spin.T
        p.pts = p.pts + p.offset
    return b.prims, b.warnings


def _options(options: dict) -> dict:
    # Unknown options (width, height, style, ...) are ignored: kingdon notebooks
    # pass options meant for the browser.
    opts = {**DEFAULTS, **options}
    if opts['orientation'] not in _ORIENT:
        raise ValueError(f"orientation must be one of {sorted(_ORIENT)}")
    return opts


# UNREAL VIEW

# Rows are UE X, Y, Z (left handed) in terms of right handed math x, y, z. Both
# have determinant -1, so rotations turn the right way round in the world.
_ORIENT = {
    'wall':   np.array([[0, 0, -1], [1, 0, 0], [0, 1, 0]], float),
    'ground': np.array([[0, 1, 0], [1, 0, 0], [0, 0, 1]], float),
}

_LINE_R, _POINT_R = 0.012, 0.035       # math units, as in ganja


def _linear(rgb, a=1.0):
    """sRGB (hex colours) -> linear, which UE materials expect."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                 for c in rgb) + (float(a),)


_BALL = []


def _unit_ball():
    """(vertices, triangles) of the ball a point is, radius 1, in Unreal's
    handedness. Made once: it is the same for every point."""
    if not _BALL:
        # _sphere is in right handed math space, points in Unreal's
        fine = _sphere(np.zeros(3), 1.0, 12, 7)[0]
        _BALL[:] = fine.pts * [1, 1, -1], fine.tris
    return _BALL


def _solid(p, pts, r):
    """MeshData of a Prim's points in UU; r: its radius."""
    from ue_math.ue_math_core import MeshData, TubeMeshBuilder
    if p.kind == 'mesh':
        return MeshData(pts, p.tris, np.zeros_like(pts))
    if p.kind == 'point':
        ball, tris = _unit_ball()
        v = ball * r + pts[0]
        return MeshData(v, tris, np.zeros_like(v))
    return TubeMeshBuilder(radius=r, sides=6, end_cap='none' if p.kind == 'polyline'
                           else 'flat').build([tuple(x) for x in pts])


def _merge(meshes):
    """(vertices, triangles, normals, uvs) of MeshDatas, for a mesh section."""
    from ue_math.plot_components import merge_meshes, section_arrays
    from ue_math.ue_math_core import MeshData
    v, t, n = merge_meshes(meshes)
    arrays = section_arrays(MeshData(v, t, n))
    if arrays is None:
        z = np.zeros((0, 3))
        return z, z.astype(int), z, z[:, :2]
    return arrays[1:]


class _Placed:
    """A factory whose origin is wherever its root actor is right now. Cesium
    recentres the world on a camera that is far out, which moves every actor at
    once: positions remembered from before would be wrong.

    (Don't ask GameplayStatics.GetWorldOriginLocation: UnrealEnginePython returns
    structs, other than vectors and the like, as pointers to memory that is gone.)
    """
    root, _origin = None, None

    @property
    def origin(self):
        if self.root is not None:
            try:
                return self.root.get_actor_location()
            except Exception:                  # gone (level change)
                pass
        return self._origin

    @origin.setter
    def origin(self, at):
        self._origin = at
        if self.root is not None:
            self.root.set_actor_location(at)


class _Sections:
    """The graph's one actor with geometry: a ProceduralMeshComponent with a section
    per look (linear colour, opacity, style). Positions in it are relative to the
    actor. Kept for good; only sections that changed are written."""

    # How much of their colour things have without light: ganja's lines and points
    # are not lit at all. Translucent faces would be grey on their dark side.
    GLOW = {'line': 0.5, 'face': 0.25, 'glass': 0.5, 'ball': 0.25}

    def __init__(self, factory):
        self.factory = factory
        self.actor = self.comp = None
        self.slots = {}                        # look -> section number
        self.have = {}                         # look -> (key, vertex count, triangles)
        self.instanced = {}                    # look -> [component, instances, shown]

    def update(self, groups):
        """groups: {look: (key, build)}, build() -> (vertices, triangles, normals,
        uvs), only called when the key changed. Returns the actor."""
        from ue_math.plot_components import SectionMesh, make_mid
        if self.actor is None:
            self._spawn()
        for look in [x for x in self.have if x not in groups]:
            self._clear(look)
        for look, (key, build) in groups.items():
            old = self.have.get(look)
            if old is not None and old[0] == key:
                continue
            v, t, n, uv = build()
            if not len(t):
                self._clear(look)
                continue
            i = self.slots.setdefault(look, len(self.slots))
            arrays = SectionMesh._vectors(v, n, uv)
            if old is not None and old[1] == len(v) and np.array_equal(old[2], t):
                self.comp.UpdateMeshSection(i, *arrays, [], [])
            else:
                self.comp.CreateMeshSection_LinearColor(
                    i, arrays[0], t.reshape(-1).tolist(), arrays[1], arrays[2],
                    [], [], [], [], [], False)
                rgb, opacity, style = look
                mid = make_mid(self.comp, i, rgb, opacity)
                mid.set_material_scalar_parameter('Emissive', self.GLOW[style])
            self.have[look] = key, len(v), t
        return self.actor

    def _clear(self, look):
        if self.have.pop(look, None) is not None:
            self.comp.ClearMeshSection(self.slots[look])

    SPHERE = '/Engine/BasicShapes/Sphere.Sphere'       # radius 50 UU
    CLOUD_MATERIAL = '/Game/Materials/M_Color_Translucent.M_Color_Translucent'
    _batch = True              # BatchUpdateInstancesTransforms works (else one call each)

    def clouds(self, groups):
        """groups: {look: (centres (n, 3), radii (n,))}, UU relative to the actor.
        Each point is an instance of one sphere, a component per look, so a frame
        costs a transform per point instead of a mesh of all of them. Instances
        are never removed: spare ones are scaled to nothing."""
        if not groups and not any(e[2] for e in self.instanced.values()):
            return
        if self.actor is None:
            self._spawn()
        from unreal_engine import FRotator, FTransform, FVector
        turn, nothing, sizes = FRotator(0, 0, 0), FVector(0, 0, 0), {}

        def size(k):
            if k not in sizes:
                sizes[k] = FVector(k, k, k)
            return sizes[k]
        for look in list(self.instanced) + [x for x in groups if x not in self.instanced]:
            pts, radii = groups.get(look, (np.zeros((0, 3)), np.zeros(0)))
            entry = self.instanced.get(look)
            if entry is None:
                entry = self.instanced[look] = [self._instanced(look), 0, 0]
            comp, have, shown = entry
            if not len(pts) and not shown:
                continue
            # rounded: points of different sizes share few FVectors
            ts = [FTransform(FVector(*c), turn, size(k))
                  for c, k in zip(pts.tolist(), np.round(radii / 50.0, 3).tolist())]
            ts += [FTransform(nothing, turn, nothing)] * (min(shown, have) - len(ts))
            if len(ts) > have:                 # the new ones are added where they go
                self._add(comp, ts[have:])
                entry[1] = comp.GetInstanceCount()
            self._move(comp, ts[:have])
            entry[2] = len(pts)

    def _add(self, comp, ts):
        before = comp.GetInstanceCount()
        try:
            comp.AddInstances(ts, False)
        except Exception:
            pass
        for t in ts[comp.GetInstanceCount() - before:]:
            comp.AddInstance(t)

    def _move(self, comp, ts):
        if not ts:
            return
        if _Sections._batch:
            try:
                if comp.BatchUpdateInstancesTransforms(0, ts, False, True, True):
                    return
            except Exception:
                pass
            _Sections._batch = False
            print(_P + 'BatchUpdateInstancesTransforms failed: one call per instance')
        last = len(ts) - 1
        for i, t in enumerate(ts):
            comp.UpdateInstanceTransform(i, t, False, i == last, True)

    def _instanced(self, look):
        import unreal_engine as ue
        from unreal_engine import FLinearColor
        from unreal_engine.classes import InstancedStaticMeshComponent, Material, StaticMesh
        from unreal_engine.enums import EComponentMobility
        from ue_math.plot_components import _KEEP_RELATIVE
        comp = self.actor.add_actor_component(
            InstancedStaticMeshComponent, f'Cloud{len(self.instanced)}')
        # Components start out Static, which can't be attached to a Movable one
        comp.Mobility = EComponentMobility.Movable
        comp.K2_AttachToComponent(self.comp, '', _KEEP_RELATIVE, _KEEP_RELATIVE,
                                  _KEEP_RELATIVE, False)
        comp.SetCollisionEnabled(0)            # else a body per moving instance
        comp.CastShadow = False
        comp.SetStaticMesh(ue.load_object(StaticMesh, self.SPHERE))
        # Not make_mid: the plot materials aren't built for instanced meshes,
        # which then draw grey. This one is, and unlit like ganja's points.
        rgb, opacity, style = look
        mid = comp.create_material_instance_dynamic(
            ue.load_object(Material, self.CLOUD_MATERIAL))
        mid.set_material_vector_parameter('Color', FLinearColor(*rgb, 1.0))
        mid.set_material_scalar_parameter('Opacity', float(opacity))
        comp.set_material(0, mid)
        return comp

    def _spawn(self):
        from unreal_engine.classes import Actor, ProceduralMeshComponent
        from unreal_engine.enums import EComponentMobility
        f = self.factory
        self.actor = f.world.actor_spawn(Actor)
        f._spawned.append(self.actor)
        self.comp = self.actor.add_actor_root_component(ProceduralMeshComponent, 'Graph')
        self.comp.Mobility = EComponentMobility.Movable
        self.comp.CastShadow = False
        self.actor.set_actor_location(f.origin)
        f.root = self.actor


class PlayClock:
    """Seconds of play: the clock= of an animated example drawn with button=True.
    Its graph moves it on while it plays, so a pause holds it where it is."""

    MAX_STEP = 0.25                   # a hitch isn't a jump

    def __init__(self):
        self.time = 0.0

    def __call__(self) -> float:
        return self.time

    def advance(self, dt):
        self.time += min(dt, self.MAX_STEP)


class UnrealGraph:
    """A graph in the world. Usable as ``alg.graph(..., graph_widget=UnrealGraph)``.

    All geometry is in one actor, relative to it, so it can't come apart. Only the
    labels are actors of their own.
    """

    _by_cell = {}                     # at=actor name -> graph, see the docstring

    def __init__(self, algebra=None, raw_subjects=(), options=None):
        self.algebra = algebra
        self.subjects = tuple(raw_subjects)
        self.opts = _options(options or {})
        self.model = Model(algebra, self.opts)
        self.prims: List[Prim] = []
        self.warnings: List[str] = []
        self.errors: List[str] = []
        self._seen = set()
        self._pool = {'point': [], 'text': []}     # what can be dragged, the labels
        self._mesh_actor, self._sections = None, None
        self._meshes = {}             # shape -> MeshData, see _draw_meshes
        self._mesh_turn = np.eye(3)
        self._labels_at = None        # origin when they were placed
        self.tilt = np.eye(3)         # of the whole graph, in the world
        self.handle = None            # plot_interact.GAGraphHandle
        self._ticker = None           # ticker handle, or _HOSTED
        self._since = 0.0             # since the last animation frame
        # button=True: still until the sphere is clicked, see click()
        self.played, self.playing = False, not self.opts['button']
        self.button, self._button_at = None, None     # a SphereButton; where it is
        self.factory = self._make_factory()
        self._replace_cell_graph()
        if self.factory is not None and self.opts['button'] and self.opts['animate']:
            self.button = self._make_button()
        self.refresh()
        if self.factory is not None and (
                self.opts['animate'] or self.model.d == 3
                or any(p.mv is not None for p in self.prims)):
            self._start()
        if self.factory is not None:
            from ue_math import plot_interact
            plot_interact.attach_ga(self)

    # setup

    def _make_factory(self):
        try:
            import unreal_engine as ue
            from unreal_engine import FVector
        except (ImportError, SyntaxError):     # SyntaxError: the IDE stub package
            print(_P + 'Unreal not available, building the scene only')
            return None
        from ue_math.ue_math_plotter import UnrealActorFactory
        from unreal_engine_tools import get_world
        self._ue, self._FVector = ue, FVector
        loc, at = self.opts['location'], self.opts['at']
        if loc is None and at is not None:
            # below the cell, clear of its text
            loc = at.get_actor_location()
            loc.z -= (self.opts['clip'] + 0.5) * self._unit
        world = self.opts['world'] or get_world()
        if world is None:
            raise RuntimeError('ga_graph: no Unreal world')

        class Factory(_Placed, UnrealActorFactory):
            pass
        return Factory(world, loc if loc is not None else FVector(0, 0, 200),
                       debug=self.opts['debug'])

    def _replace_cell_graph(self):
        at = self.opts['at']
        self._cell = at.get_name() if at is not None else None
        if self._cell is not None:
            old = UnrealGraph._by_cell.pop(self._cell, None)
            if old is not None:
                old.clear()
            UnrealGraph._by_cell[self._cell] = self

    # public

    def update(self, *subjects, **options):
        """New subjects (and options, if given), like kingdon's GraphWidget."""
        if options:
            self.opts = _options({**self.opts, **options})
            turn, self.model = self.model.turn, Model(self.algebra, self.opts)
            self.model.turn = turn
        self.subjects = subjects
        self.model.lasting = None
        self.refresh()
        return self

    def refresh(self):
        """Re-evaluate the subjects and redraw."""
        prims, self.warnings = _build(self.model, self.subjects, self.opts)
        self.prims = prims
        for w in self.warnings:
            if w not in self._seen:            # once, not once per frame
                self._seen.add(w)
                print(_P + 'not drawn: ' + w)
        if self.factory is not None:
            self._draw()
        return self

    def stop(self):
        """Stop animating / following dragged points."""
        if self._ticker is _HOSTED:
            self._ticker = None
            if self in _live:
                _live.remove(self)
        elif self._ticker is not None:
            from unreal_engine_tools import tickers
            ticker, self._ticker = self._ticker, None
            if ticker in tickers:              # else end_play removed it already
                tickers.remove(ticker)
                self._ue.remove_ticker(ticker)

    def clear(self):
        """Remove the graph from the world."""
        if self.handle is not None:
            from ue_math import plot_interact
            plot_interact.detach_ga(self)
        self.stop()
        self._drop_button()
        if self.factory is not None:
            at, self.factory.root = self.factory.origin, None
            self.factory.origin = at
            self.factory.destroy_all()
        for pool in self._pool.values():
            pool.clear()
        self._meshes = {}
        self._mesh_actor = self._sections = None
        if UnrealGraph._by_cell.get(self._cell) is self:
            del UnrealGraph._by_cell[self._cell]

    def __repr__(self):
        return f'<UnrealGraph {len(self.prims)} elements>'

    # drawing

    @property
    def _unit(self) -> float:
        return self.opts['uu'] * self.opts['scale']

    def _uu(self, p) -> np.ndarray:
        return self.tilt @ (_ORIENT[self.opts['orientation']] @ p) * self._unit

    def _math(self, loc) -> np.ndarray:
        o = self.factory.origin
        rel = np.array([loc.x - o.x, loc.y - o.y, loc.z - o.z])
        rel = self.tilt.T @ rel
        R, t = self.model.view
        return R.T @ (_ORIENT[self.opts['orientation']].T @ rel / self._unit - t)

    def _fv(self, p):
        return self._FVector(*map(float, self._uu(p)))

    def _radius(self, p: Prim) -> float:
        line = _LINE_R * self.opts['lineWidth']
        # ganja draws points over lines; here they have to be bigger
        r = (max(_POINT_R * self.opts['pointRadius'], 1.6 * line)
             if p.kind in ('point', 'cloud') else line)
        return r * p.width * self._unit

    def _draw(self):
        self.errors = []
        points, pool = [p for p in self.prims if p.kind == 'point'], self._pool['point']
        for i, p in enumerate(points):
            if i >= len(pool):
                pool.append({'grow': 1.0})
            pool[i].update(p=p, mv=p.mv)
        del pool[len(points):]
        self._draw_meshes()                    # first: makes the root

        texts, pool = [p for p in self.prims if p.kind == 'text'], self._pool['text']
        for i, p in enumerate(texts):
            if i >= len(pool):
                pool.append({'actor': None, 'state': None, 'since': 0.0})
            self._place(pool[i], p)
        for slot in pool[len(texts):]:
            self._destroy(slot['actor'])
        del pool[len(texts):]
        self._labels_at = self._origin()
        self._place_button()

    def _origin(self) -> np.ndarray:
        o = self.factory.origin
        return np.array([o.x, o.y, o.z], float)

    TEXT_EVERY = 0.25                          # seconds between changes of a label

    def _place(self, slot, p: Prim):
        at, look, old = tuple(np.round(p.pts.ravel(), 6)), (p.color, p.width), slot['state']
        text = p.text
        if old is not None and old[1] == look:
            if text != old[2]:
                # Text3D builds its glyphs anew, which is slow: not every frame
                now = time.monotonic()
                if now - slot['since'] < self.TEXT_EVERY:
                    text = old[2]
                else:
                    self._set_text(slot['actor'], text)
                    slot['since'] = now
            if at != old[0] or slot.get('moved'):
                v, o = self._fv(p.pts[0]), self.factory.origin
                slot['actor'].set_actor_location(
                    self._FVector(v.x + o.x, v.y + o.y, v.z + o.z))
        else:
            self._destroy(slot['actor'])
            color = _linear(p.color)
            slot['actor'] = self.factory.spawn_text(
                self._fv(p.pts[0]), text, size=12.0 * self.opts['fontSize'] * p.width,
                color=color)
            if slot['actor'] is None:
                self.errors.append('could not spawn text')
                slot['state'] = None
                return
            self._color_text(slot['actor'], color)
        slot.update(state=(at, look, text), moved=False)

    def _set_text(self, actor, text):
        t3d = actor.get_actor_component('Text3DComponent')
        if t3d is not None:                    # else spawn_text's fallback marker
            t3d.Text = text

    def _color_text(self, actor, color):
        """spawn_text leaves the Blueprint's black. The Text3D setters also apply
        to glyphs it builds later."""
        from unreal_engine.classes import KismetMaterialLibrary, Material
        t3d = actor.get_actor_component('Text3DComponent')
        if t3d is None:                        # spawn_text's fallback marker
            return
        try:
            mid = KismetMaterialLibrary.CreateDynamicMaterialInstance(
                self.factory.world,
                self._ue.load_object(Material, '/Game/Materials/M_Color.M_Color'))
            mid.set_material_vector_parameter('Color', self._FVector(*color[:3]))
            for side in ('Front', 'Bevel', 'Extrude', 'Back'):
                getattr(t3d, f'Set{side}Material')(mid)
        except Exception as e:
            self.errors.append(f'label colour: {e}')

    def _destroy(self, actor):
        if actor is None:
            return
        try:
            self.factory._spawned.remove(actor)
        except ValueError:
            pass
        try:
            actor.actor_destroy()
        except Exception:                      # already gone (level change)
            pass

    def _draw_meshes(self):
        groups = {}                            # look -> [(key, build MeshData)]
        clouds = {}                            # look -> ([centres], [radii]), UU
        points = iter(self._pool['point'])
        o = _ORIENT[self.opts['orientation']] * self._unit
        # Meshes by shape (relative to their first point), from the last draw: a
        # part that only moved, or shares its look with one that changed, is not
        # built again. Kept while the shape is drawn.
        cache, self._meshes = self._meshes, {}
        for p in self.prims:
            if p.kind == 'text':
                continue
            grow = next(points)['grow'] if p.kind == 'point' else 1.0
            raw = p.pts if p.raw is None else p.raw
            if p.kind == 'cloud':              # instances, see _Sections.clouds
                c = clouds.setdefault((_linear(p.color)[:3], p.opacity, 'line'), ([], []))
                keep = np.isfinite(raw).all(axis=1)
                sizes = np.ones(len(raw)) if p.sizes is None else p.sizes
                c[0].append(raw[keep] @ o.T)
                c[1].append(self._radius(p) * sizes[keep])
                continue
            if p.kind == 'segment' and np.linalg.norm(raw[1] - raw[0]) < 1e-4:
                continue                       # no direction
            r = 0.0 if p.kind == 'mesh' else self._radius(p) * grow
            style = ('line' if p.kind != 'mesh' else 'ball' if p.closed else
                     'glass' if p.opacity < 1 else 'face')
            tris = None if p.tris is None else p.tris.tobytes()
            # rounded: what only turns must not look changed
            key = (p.kind, r, self._unit, np.round(raw, 9).tobytes(), tris)
            at = raw[0] if np.isfinite(raw[0]).all() else np.zeros(3)
            rel = raw - at
            shape = (p.kind, r, self._unit, self.opts['orientation'],
                     np.round(rel, 9).tobytes(), tris)
            self._meshes[shape] = cache.get(shape)
            groups.setdefault((_linear(p.color)[:3], p.opacity, style), []).append(
                (key, lambda p=p, rel=rel, at=at @ o.T, r=r, shape=shape:
                 self._shaped(shape, at, lambda: _solid(p, rel @ o.T, r))))
        if self._sections is None:
            self._sections = self._make_sections()
        was = self._mesh_actor
        try:
            self._mesh_actor = self._sections.update({
                look: ([k for k, _ in parts],
                       lambda parts=parts: _merge([b() for _, b in parts]))
                for look, parts in groups.items()})
            self._sections.clouds({look: (np.concatenate(c), np.concatenate(r))
                                   for look, (c, r) in clouds.items()})
        except Exception as e:
            self.errors.append(f'mesh: {e}')
            if repr(e) not in self._seen:      # once, not once per frame
                self._seen.add(repr(e))
                print(_P + 'mesh failed:\n' + traceback.format_exc())
        if self._mesh_actor is not was:
            self._mesh_turn = np.eye(3)
        self._turn_mesh()

    def _shaped(self, shape, at, build):
        """MeshData of *shape*, built once while it is drawn, moved by *at* (UU)."""
        from ue_math.ue_math_core import MeshData
        m = self._meshes.get(shape)
        if m is None:
            m = self._meshes[shape] = build()
        return MeshData(m.vertices + at, m.indices, m.normals, m.uvs)

    def _make_sections(self):
        return _Sections(self.factory)

    def _turn_mesh(self):
        o = _ORIENT[self.opts['orientation']]
        turn = self.tilt @ o @ self.model.spin @ o.T
        if self._mesh_actor is None or np.array_equal(turn, self._mesh_turn):
            return
        self._set_axes(self._mesh_actor, turn)
        self._mesh_turn = turn

    def _set_axes(self, actor, m):
        """Rotate *actor* so that its axes are the columns of *m* (world)."""
        from unreal_engine.classes import KismetMathLibrary
        v = lambda c: self._FVector(*map(float, c))
        actor.set_actor_rotation(KismetMathLibrary.MakeRotFromXZ(v(m[:, 0]), v(m[:, 2])))

    # animation and dragging

    def _start(self):
        if _host(getattr(self.factory, 'world', None)):
            self._ticker = _HOSTED
            _live.append(self)
            return
        from unreal_engine_tools import tickers     # the editor's world doesn't tick
        self._ticker = self._ue.add_ticker(self._tick, 1.0 / self.opts['fps'])
        tickers.append(self._ticker)           # removed by Main.end_play

    def _tick(self, dt):
        if self._ticker is None:
            return False
        try:
            self._since += dt
            playing = self.opts['animate'] and self.playing
            if playing and self.opts['clock'] is not None:
                self.opts['clock'].advance(dt)
            due = playing and self._since >= 0.99 / self.opts['fps']
            if due:
                self._since = 0.0
            moved = np.abs(self._origin() - self._labels_at).max() > 0.01
            if moved:                          # the labels follow, whatever moved it
                for slot in self._pool['text']:
                    slot['moved'] = True
            if due or moved:
                self.refresh()
            return True
        except Exception:
            # Typically the level went away under us. Don't raise every frame.
            print(_P + 'stopped:\n' + traceback.format_exc())
            self.stop()
            return False

    # the sphere (button=True)

    BUTTON_R = 0.12                   # its radius, in units of the graph
    BUTTON_AT = (-0.85, -0.85)        # lower left, x and y in units of clip

    def click(self):
        """What a click on the sphere does, as with manim's: the first starts the
        animation, one while it plays pauses it, the next resumes it. Resuming
        also calls click() of the subjects that have one (cga3d_reflections:
        the next reflection)."""
        if self.playing:
            self.playing = False
        elif not self.played:
            self.played = self.playing = True
        else:
            self.playing = True
            passed = [s.click for s in self.subjects
                      if callable(getattr(s, 'click', None))]
            for f in passed:
                f()
            if passed:
                self.refresh()
        self._color_button()

    @property
    def state(self) -> str:
        """ready (not played yet), playing or paused, as manim's player has"""
        return 'playing' if self.playing else 'paused' if self.played else 'ready'

    def _make_button(self):
        """A play sphere, as a manim scene has: same clicks, same colours."""
        import unreal_engine as ue
        from unreal_engine.classes import StaticMesh, StaticMeshActor
        from unreal_engine.enums import EComponentMobility
        from system_tools.sphere_buttons import SphereButton
        from ue_math.plot_components import make_mid
        actor = self.factory.world.actor_spawn(StaticMeshActor)
        smc = actor.StaticMeshComponent
        smc.Mobility = EComponentMobility.Movable        # before SetStaticMesh
        smc.SetStaticMesh(ue.load_object(StaticMesh, _Sections.SPHERE))
        s = self.BUTTON_R * self._unit / 50.0            # the sphere is 50 UU
        actor.set_actor_scale(self._FVector(s, s, s))    # before SphereButton reads it
        mid = make_mid(smc, 0, (0.0, 0.0, 0.0))
        self.button = SphereButton(actor, 'ga_graph', self.click, mid)
        self._color_button()
        return self.button

    def _color_button(self):
        if self.button is not None:
            self.button.show_state(self.state)

    def _place_button(self):
        """Keep the sphere at the graph's lower left, outside the ball a drag
        turns it in. Only moved when the graph was."""
        if self.button is None:
            return
        c = self.opts['clip']
        at = self._origin() + self._uu(np.array([*self.BUTTON_AT, 0.0]) * c)
        key = np.round(at, 3).tobytes()
        if key != self._button_at:
            self._button_at = key
            self.button.uobject.set_actor_location(self._FVector(*map(float, at)))

    def _drop_button(self):
        button, self.button = self.button, None
        if button is not None:
            button.destroy()

    def point_at(self, slot) -> np.ndarray:
        """World position of a point."""
        return self._origin() + self._uu(slot['p'].pts[0])

    def grow(self, slot, k):
        """Show a point k times its size."""
        slot['grow'] = k
        self._draw_meshes()

    def _drag_to(self, slot, loc):
        """Mouse: put a point at world position *loc* (array)."""
        self.model.move_point(slot['mv'], self._math(self._FVector(*map(float, loc))))
        self.refresh()

    def rotate(self, yaw, pitch, right=None):
        """Turn a 3D graph around its centre: *yaw* around its own up axis, which
        moves the near side to the right, then *pitch* around the viewer's *right*
        (world vector), which moves it up. Radians, on top of earlier turns."""
        if self.model.d != 3:
            return self
        o = _ORIENT[self.opts['orientation']]
        up = np.array([0., 1, 0] if self.opts['orientation'] == 'wall' else [0., 0, 1])
        right = np.array([1., 0, 0]) if right is None else o.T @ right
        t = _rotation(right, -pitch) @ self.model.turn @ _rotation(up, yaw)
        u, _, vt = np.linalg.svd(t)            # keep rounding from adding up
        self.model.turn = u @ vt
        self.refresh()
        return self

    def reset_rotation(self):
        self.model.turn = np.eye(3)
        self.refresh()
        return self

    def _ball(self):
        """World (centre, radius) of where a drag turns the graph."""
        c = self.factory.origin
        return np.array([c.x, c.y, c.z], float), self.opts['clip'] * self._unit

    def _plane_normal(self, slot=None):
        """World normal of the plane 2D points live in. In 3D that of the plane
        *slot*'s point is held to (made without one coordinate), else None."""
        o = _ORIENT[self.opts['orientation']]
        if self.model.d != 3:
            return self.tilt @ o[:, 2]
        if slot is None or slot.get('mv') is None:
            return None
        held = [i for i, free in enumerate(self.model._free_axes(slot['mv'])) if not free]
        if len(held) != 1:
            return None
        n = self.tilt @ o @ np.linalg.inv(self.model.view[0]).T[:, held[0]]
        return n / np.linalg.norm(n)

    def replace_all(self, resized=False):
        """Redraw after the origin, tilt or (resized) scale changed."""
        for slot in self._pool['text']:
            slot['moved'] = True
            if resized:
                slot['state'] = None
        self.refresh()


# LIVE GRAPHS: animated by, and dragged through, one PyActor per world

_HOSTED = object()
_live: List[UnrealGraph] = []
_host_actor = None


def _host(world) -> bool:
    """Make sure *world* has a PyActorGAGraph. False if it can't tick one."""
    global _host_actor
    if world is None:
        return False
    from unreal_engine_tools import EWorldType
    if world.get_world_type() not in (EWorldType.Game, EWorldType.PIE):
        return False
    try:
        if _host_actor is not None and _host_actor.is_valid():
            return True
    except Exception:                          # of a play session that has ended
        pass
    _live.clear()
    from ue_spawn import spawn_pyactor
    _host_actor = spawn_pyactor('actors.pyactor_ga_graph', 'PyActorGAGraph')
    return _host_actor is not None


def world_tick(uobject, dt) -> None:
    for g in list(_live):
        g._tick(dt)
    if not _live:
        return
    try:
        pc = uobject.get_player_controller()
        on_button = _tick_buttons(pc, dt)
        ray = _mouse_ray(pc)
        if ray is not None:
            MOUSE.update(_live, *ray, down=_mouse_down(pc), busy=on_button)
    except Exception:
        if not MOUSE.failed:                   # once, not once per frame
            MOUSE.failed = True
            print(_P + 'mouse:\n' + traceback.format_exc())


def _tick_buttons(pc, dt) -> bool:
    """Click and shrink the spheres of the live graphs. True while the cursor
    is on any clickable sphere (a manim scene's or a file icon's too): a press
    there is that sphere's click."""
    from system_tools import sphere_buttons
    if pc is not None:
        for g in _live:
            if g.button is not None:
                g.button.tick(dt, pc)
    return sphere_buttons.hovered() is not None


def world_end(uobject) -> None:
    global _host_actor
    _host_actor = None
    from system_tools import sphere_buttons
    for g in _live:
        if g.button is not None:               # its actor goes with the world
            sphere_buttons.unregister(g.button)
    _live.clear()
    MOUSE.release()


def _mouse_down(pc) -> bool:
    from click_helpers import is_mouse_down
    return is_mouse_down(pc)


def _mouse_ray(pc):
    """(origin, direction, view direction) as arrays, or None."""
    if pc is None:
        return None
    from system_tools.sphere_buttons import viewport_size
    w, h = viewport_size(pc)
    ok, origin, forward = pc.DeprojectScreenPositionToWorld(w / 2, h / 2)
    if not ok:
        return None
    direction = forward
    if pc.bShowMouseCursor:
        ok, x, y = pc.GetMousePosition()
        if not ok:                             # outside the window
            return None
        ok, origin, direction = pc.DeprojectScreenPositionToWorld(x, y)
        if not ok:
            return None
    arr = lambda v: np.array([v.x, v.y, v.z], float)
    return arr(origin), arr(direction), arr(forward)


def _rotation(axis, angle) -> np.ndarray:
    """Right handed rotation matrix (Rodrigues)."""
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * (k @ k)


class Mouse:
    """Drags points and turns 3D graphs. Knows rays, not Unreal."""

    TURN = 1.5                   # radians per graph radius dragged
    TURNS = True                 # may a drag beside the points turn a 3D graph?
                                 # (off: graphs never move when dragged)

    TOLERANCE = 0.012            # radians around the cursor, some 10 pixels
    GROW = 1.6                   # of the point under the cursor

    def __init__(self):
        self.failed = False
        self.held = self.hover = None          # (graph, slot)
        self.turning = None                    # graph
        self.was_down = False

    def update(self, graphs, origin, direction, forward, down, busy=False):
        """busy: the cursor is on a sphere (sphere_buttons.hovered()): a press
        there is its click, so it starts no drag or turn."""
        pressed, self.was_down = down and not self.was_down and not busy, down
        if self.held is not None:
            g, slot = self.held
            if not down or g not in graphs or not any(slot is x for x in g._pool['point']):
                self.release()
            else:
                at = g._origin()               # what is kept is relative to it
                hit = self._on_plane(origin - at, direction)
                if hit is not None:
                    new = hit + self.grip
                    if np.abs(new - self.last).max() > 1e-3:
                        self.last = new
                        g._drag_to(slot, at + new)
                return
        if self.turning is not None:
            if down and self.turning in graphs:
                self._turn(origin, direction, forward)
                return
            self.turning = None
        found = self.pick(graphs, origin, direction, forward)
        self._highlight(found)
        if pressed and found is not None:
            g, slot = found
            at = g.point_at(slot) - g._origin()
            normal = g._plane_normal(slot)
            if normal is not None and g.model.d == 3 and abs(normal @ forward) < 0.15:
                normal = None        # its plane seen edge on: move_point projects instead
            self.normal = forward if normal is None else normal
            self.point = self.last = at
            hit = self._on_plane(origin - g._origin(), direction)
            if hit is not None:
                self.held, self.grip = found, at - hit
        elif pressed and self.TURNS:
            self.turning = self.pick_graph(graphs, origin, direction)
            self.before = direction

    def pick_graph(self, graphs, origin, direction):
        """The nearest 3D graph whose ball the ray hits from outside."""
        best, nearest = None, math.inf
        for g in graphs:
            if g.model.d != 3:
                continue
            centre, radius = g._ball()
            v = centre - origin
            along = v @ direction
            h2 = radius ** 2 - (v @ v - along ** 2)
            if h2 < 0 or v @ v < radius ** 2 or along < 0:
                continue
            if along - math.sqrt(h2) < nearest:
                best, nearest = g, along - math.sqrt(h2)
        return best

    def _turn(self, origin, direction, forward):
        right = np.cross([0., 0, 1], forward)      # left handed: up x forward
        if np.linalg.norm(right) < 1e-3:           # looking straight up or down
            return
        right /= np.linalg.norm(right)
        up = np.cross(forward, right)
        centre, radius = self.turning._ball()
        moved = (direction - self.before) * np.linalg.norm(centre - origin) / radius
        yaw, pitch = self.TURN * (moved @ right), self.TURN * (moved @ up)
        if abs(yaw) + abs(pitch) > 1e-4:
            self.before = direction
            self.turning.rotate(yaw, pitch, right)

    def pick(self, graphs, origin, direction, forward):
        best, best_score = None, 1.0
        for g in graphs:
            for slot in g._pool['point']:
                if slot['mv'] is None:
                    continue
                v = g.point_at(slot) - origin
                depth = v @ forward
                if depth <= 1.0:
                    continue
                off = np.linalg.norm(v - (v @ direction) * direction)
                score = off / max(1.5 * g._radius(slot['p']), self.TOLERANCE * depth)
                if score < best_score:
                    best, best_score = (g, slot), score
        return best

    def release(self):
        self.held = self.turning = None
        self._highlight(None)

    def _on_plane(self, origin, direction):
        d = direction @ self.normal
        if abs(d) < 1e-3:
            return None
        t = (self.point - origin) @ self.normal / d
        return origin + t * direction if t > 0 else None

    def _highlight(self, found):
        old, self.hover = self.hover, found
        if old is not None and found is not None and old[1] is found[1]:
            return
        for x, k in (old, 1.0), (found, self.GROW):
            if x is not None and any(x[1] is s for s in x[0]._pool['point']):
                x[0].grow(x[1], k)


MOUSE = Mouse()


def graph(alg, *subjects, **options) -> UnrealGraph:
    """Draw *subjects* of the kingdon algebra *alg*; see the module docstring."""
    return UnrealGraph(algebra=alg, raw_subjects=subjects, options=options)


def clear_cell(actor) -> None:
    """Remove the graph drawn with at=actor, if any."""
    g = UnrealGraph._by_cell.get(actor.get_name())
    if g is not None:
        g.clear()


# EXAMPLES, ported from ganja.js
#
# Each returns (algebra, subjects, options). How the ganja.js notation maps:
#     !x  x.dual()      a<<b  a.lc(b)      ~x  x.conjugate()      a&b, a^b, a*b  same
#     x.Normalized  x.normalized()         x.Length  length(x)
# Mind the precedence: in Python * binds tighter than &, and & tighter than ^. In
# ganja.js ^ & << share one level that binds tighter than *.

def length(x):
    """ganja's .Length"""
    return math.sqrt(abs((x * x.conjugate()).e))


def pga2d_triangle():
    alg = Algebra(2, 0, 1)
    point = lambda x, y: alg.vector(e0=1, e1=x, e2=y).dual()
    A, B, C = point(-1.0, -1.0), point(1.0, -1.0), point(0.0, 1.0)
    return alg, [0xD0FFE1, lambda: [A, B, C],
                 0x224488, A, 'A', B, 'B', C, 'C',
                 0x882244, lambda: A & B, lambda: B & C, lambda: C & A], dict(grid=True)


# 3D CGA: points, spheres and planes

def _cga3d():
    alg = Algebra(4, 1)
    ni = alg.vector(e4=1, e5=1)
    no = alg.vector(e4=-0.5, e5=0.5)

    def up(x=0.0, y=0.0, z=0.0):
        return no + alg.vector(e1=x, e2=y, e3=z) + 0.5 * (x*x + y*y + z*z) * ni
    return alg, ni, no, up


def cga3d_points_spheres_planes():
    alg, ni, no, up = _cga3d()
    p1, p2, p3, p4 = up(1.0), up(0.0, 1.0), up(0.0, 0.0, -1.0), up(0.0, -1.0)
    s = lambda: p1 ^ p2 ^ p3 ^ p4        # sphere through four points
    p = lambda: p1 ^ p2 ^ p3 ^ ni        # plane through three points
    return alg, [0x00FF0000, p1, 'p1', p2, 'p2', p3, 'p3', p4, 'p4',
                 0xE0008800, p, 'p',
                 0xE00000FF, s, 's'], dict(conformal=True, gl=True, grid=True)


# 3D CGA: projection and rejection

def _project_reject():
    alg, ni, no, up = _cga3d()
    nino = ni ^ no
    sphere = lambda P, r: (P - r**2 * 0.5 * ni).dual()
    plane = lambda v, h=0: (v - h * ni).dual()

    def project_point_on_round(point, sphere):
        return ((-point) ^ ni).lc(sphere).lc(sphere)

    def project_point_on_flat(point, plane):
        x = (((-point).lc(plane).lc(plane)) ^ nino) * nino
        x = x.grade(1)
        return up(x.e1, x.e2, x.e3)

    def plane_through_point_tangent_to_x(point, x):
        return (point ^ ni).lc(x) * (point ^ ni)

    p = up(0.0, 0.5)
    S = sphere(up(-1.4), 0.5)                                   # left sphere
    C = sphere(up(1.4), 0.5) & plane(alg.vector(e3=1))          # right circle
    L = up(0.0, 0.9) ^ up(-1.0, 0.9) ^ ni                       # top line
    P = plane(alg.vector(e2=1), 0.9)                            # bottom plane
    derived = dict(
        pS=lambda: project_point_on_round(p, S),
        pC=lambda: project_point_on_round(p.conjugate(), C),
        pP=lambda: project_point_on_flat(p, P),
        pL=lambda: project_point_on_flat(p.conjugate(), L),
        tS=lambda: plane_through_point_tangent_to_x(p, S),
        tP=lambda: plane_through_point_tangent_to_x(p, P))
    return alg, dict(p=p, S=S, C=C, L=L, P=P), derived


def project_reject_elements():
    _, given, derived = _project_reject()
    return {**given, **{k: f() for k, f in derived.items()}}


def cga3d_project_reject():
    alg, g, d = _project_reject()
    return alg, [0x00FF0000, g['p'], 'p',
                 0x00008800, d['pS'], 'p on S',
                 0x000000FF, d['pC'], 'p on C',
                 0x00888800, d['pP'], 'p on P',
                 0x00008888, d['pL'], 'p on L',
                 0xC0FF0000, d['tS'],             # plane through p tangent to S
                 0xC000FF00, d['tP'],             # plane through p tangent to P
                 0, g['L'], 0, g['C'],
                 0xE0008800, g['P'],
                 0xE0FFFFFF, g['S']], dict(conformal=True, gl=True, grid=True)


# 3D PGA: distances and angles (animated)

def pga3d_distances_and_angles(clock=time.monotonic):
    alg = Algebra(3, 0, 1)
    # literally the original's trivectors; its x and z are swapped with respect
    # to the dual of (1, x, y, z)
    point = lambda x, y, z: alg.trivector(e123=1, e012=-x, e013=y, e023=z)

    dist_pp = lambda P1, P2: length(P1.normalized() & P2.normalized())
    dist_pP = lambda P, p: length(P.normalized() & p.normalized())
    dist_ll = lambda l1, l2: length((l1.normalized() * l2.normalized()).dual())
    angle = lambda a, b: math.degrees(math.acos(
        max(-1.0, min(1.0, a.normalized().lc(b.normalized()).e))))

    B, C, D, E = (point(.8, -1, -.8), point(-.8, -1, -.8),
                  point(.8, -1, .8), point(-.8, -1, .8))
    a = B & C & D                                               # ground plane
    camera = alg.multivector(e=1.0, e13=0.0)

    def scene():
        t = clock() / 4
        A = point(0, math.sin(t * 4), 0)
        camera.e, camera.e13 = math.cos(t), math.sin(t)         # rotate around Y
        return [
            0xD0FFE1, [A, B, C],
            0x00AA88, [A, B], [A, C], [A, D], [B, C], [B, D], [C, E], [A, E], [E, D],
            0x444444, A, 'A', B, 'B', C, 'C', D, 'D', E, 'E',
            0xFF8844, [A, E], f'{dist_pp(A, E):.2f}',           # distance A to E
            0x224488, [A, B + E], f'{dist_pP(A, a):.2f}',       # distance A to a
            0x44AA44, C + E, f'{dist_ll(C & E, D & B):.2f}',    # distance CE to DB
            0x44AAFF, [A + D + E, B + C + 5*D + 5*E, D + E],
            f'{angle(A & E & D, a):.2f}&deg;',
            0x884488, [A, 2*A + D, 2*A + B], f'{angle(A & D, B & A):.2f}&deg;',
        ]
    return alg, [scene], dict(animate=True, grid=True, labels=True, lineWidth=3,
                              camera=camera)


# 3D PGA: points and lines (draggable)

def pga3d_points_and_lines():
    alg = Algebra(3, 0, 1)
    point = lambda x, y, z: alg.vector(e0=1, e1=x, e2=y, e3=z).dual()
    A, B, C, D, E = (point(0, .8, 0), point(.8, -1, -.8), point(-.8, -1, -.8),
                     point(.8, -1, .8), point(-.8, -1, .8))

    def scene():
        ec, p = E & C, A & B & C             # join points into lines and planes
        avg, bc = A + B + E, B + C           # sums of points are averages
        l = avg & bc
        intersect = l ^ (A & E & D)          # meet of a line and a plane
        l2 = l.normalized() + ec.normalized()
        return [
            'Drag A,B,C,D,E',
            0xD0FFE1, [A, B, D],
            0x00AA88, [A, B], [A, C], [A, D], [A, E], [B, C], [C, E], [E, D], [D, B],
            0x224488, A, 'A', B, 'B', C, 'C', D, 'D', E, 'E',
            0x884488, ec, 'E&C', p * 0.1, 'A&B&C',
            0x884488, bc, 'B+C', avg, 'A+B+E', l,
            0x00AA88, intersect, 'line ^ plane',
            0xFF8844, l2, 'sum of lines',
        ]
    return alg, [scene], dict(grid=True, labels=True, h=0.6, p=-0.15, lineWidth=3,
                              pointRadius=1, fontSize=1, scale=1)



def unit(x):
    """ganja's .Normalized outside PGA: x / x.Length"""
    return x / length(x)


def _clocked(clock, rate):
    """Number of fixed steps due since the first call (at most 10 per call)."""
    start, done = clock(), [0]

    def due():
        target = int((clock() - start) * rate)
        n = min(target - done[0], 10)
        done[0] = target
        return max(n, 0)
    return due


# 3D PGA: rigid body (animated)
#
# Position/orientation and linear/angular velocity each in one multivector: dual
# quaternion rigid body physics. The box turns about its unstable middle axis.

_BOX_FACES = [[0, 1, 2], [1, 2, 3], [4, 5, 6], [5, 6, 7], [0, 1, 4], [4, 5, 1],
              [2, 6, 7], [2, 3, 7], [0, 4, 2], [4, 2, 6], [1, 5, 7], [1, 3, 7]]
_BIV = ('e01', 'e02', 'e03', 'e12', 'e13', 'e23')     # ganja's order


def _ganja_dual_bivector(c):
    """ganja's Dual of a 3D PGA bivector (coefficients in _BIV order)"""
    return np.array([c[5], -c[4], c[3], c[2], -c[1], c[0]])


def pga_normalized(m):
    """ganja's .Normalized of a 3D PGA motor: also removes the e0123 drift."""
    alg = m.algebra
    sq = dict((m * ~m).items())
    s, t = sq.get(0, 0.0), sq.get(alg.canon2bin['e0123'], 0.0)
    if s == 0:
        return m
    return m * alg.multivector(e=1 / math.sqrt(s), e0123=-t / (2 * s ** 1.5))


def rigid_body(mass=1.0, size=(0.6, 2.0, 1.0)):
    """(state, step): state = [motor, velocity bivector in the body frame];
    step(state, h) advances it with RK4 and renormalizes the motor."""
    alg = Algebra(3, 0, 1)
    keys = [alg.canon2bin[k] for k in _BIV]
    # ganja: 1/12*mass*Bivector(x²+y², x²+z², y²+z², 12, 12, 12), 0 -> 1
    inertia = mass / 12 * np.array([size[0]**2 + size[1]**2, size[0]**2 + size[2]**2,
                                    size[1]**2 + size[2]**2, 12, 12, 12])
    inertia[inertia == 0] = 1

    def coeffs(b):
        d = dict(b.items())
        return np.array([float(d.get(k, 0.0)) for k in keys])

    def bivector(c):
        return alg.bivector(**dict(zip(_BIV, map(float, c))))

    A = lambda v: bivector(_ganja_dual_bivector(coeffs(v)) * inertia)
    Ai = lambda x: bivector(_ganja_dual_bivector(coeffs(x) / inertia))

    def d_state(g, v):
        a = A(v)
        return g * v, Ai((a * v - v * a).grade(2))

    def step(y, h):
        f = lambda y: d_state(*y)
        shift = lambda y, k, s: [a + s * b for a, b in zip(y, k)]
        k1 = f(y)
        k2 = f(shift(y, k1, 0.5 * h))
        k3 = f(shift(y, k2, 0.5 * h))
        k4 = f(shift(y, k3, h))
        g, v = [a + (h / 3) * (b2 + b3 + (b1 + b4) * 0.5)
                for a, b1, b2, b3, b4 in zip(y, k1, k2, k3, k4)]
        return [pga_normalized(g.grade(0, 2, 4)), v.grade(2)]

    state = [alg.multivector(e=1.0, e01=1.0),
             alg.bivector(e01=-.035, e13=-.35, e12=-.27)]
    return alg, state, step


def pga3d_rigid_body(clock=time.monotonic, mass=1.0, size=(0.6, 2.0, 1.0)):
    alg, state, step = rigid_body(mass, size)
    point = lambda x, y, z: alg.vector(e0=1, e1=x, e2=y, e3=z).dual()
    corners = [point(*(s * (((i >> j) & 1) - 0.5) for j, s in enumerate(size)))
               for i in range(8)]
    due = _clocked(clock, 60)        # ganja: a step of 0.05 each frame, at 60 fps

    def scene():
        for _ in range(due()):
            state[:] = step(state, 0.05)
        m = state[0]
        moved = [(m * c * ~m).grade(3) for c in corners]
        return [0xCC00FF] + [[moved[i] for i in f] for f in _BOX_FACES]
    scene.state = state
    return alg, [scene], dict(animate=True)


# 3D PGA: rotor estimation between point clouds (animated camera)
#
# The original runs gradient descent with automatic differentiation, in an
# algebra over dual numbers. kingdon has none: the gradient is taken by central
# differences, which for this cost is the same to ~1e-9.

def _rotor(alg, b):
    """exp(b) of a Euclidean bivector, b·b = -θ²"""
    theta = math.sqrt(sum(float(v) ** 2 for v in b.values()))
    if theta < 1e-12:
        return alg.multivector(e=1.0) + 0 * b
    return math.cos(theta) + (math.sin(theta) / theta) * b


def estimate_rotor(n=30, steps=100, rate=0.1, seed=None):
    """Random points A, B = R A ~R for a random rotor R, and the bivector G with
    exp(G) found by gradient descent from 0. -> dict(A, B, G, cost) (numpy)"""
    rng = np.random.default_rng(seed)
    r = lambda *shape: rng.random(shape) * 2 - 1
    vga = Algebra(3)
    A = r(3, n)
    R = _rotor(vga, vga.bivector(e12=float(r()), e13=float(r()), e23=float(r())))
    B = (R * vga.vector(A) * ~R).grade(1)
    B = np.array([B.e1, B.e2, B.e3], float)

    def cost(g):
        R = _rotor(vga, vga.bivector(e12=g[0], e13=g[1], e23=g[2]))
        x = (R * vga.vector(A) * ~R).grade(1)
        d = np.array([x.e1, x.e2, x.e3], float) - B
        return float((d * d).sum()) / n

    g, eps = np.zeros(3), 1e-6
    for _ in range(steps):
        grad = np.array([(cost(g + eps * e) - cost(g - eps * e)) / (2 * eps)
                         for e in np.eye(3)])
        g -= rate * grad
    return dict(A=A.T, B=B.T, G=g, cost=cost(g))


def pga3d_rotor_estimation(clock=time.monotonic, seed=None):
    solve = estimate_rotor(seed=seed)
    alg = Algebra(3, 0, 1)
    point = lambda x, y, z: alg.vector(e0=1, e1=x, e2=y, e3=z).dual()
    pA = [point(*p) for p in solve['A']]
    pB = [point(*p) for p in solve['B']]
    guess = alg.bivector(e12=solve['G'][0], e13=solve['G'][1], e23=solve['G'][2])

    def trail(p):
        done = {}                     # the trails don't change: sample them once

        def at(t):
            if t not in done:
                m = _rotor(alg, t * guess)
                done[t] = (m * p * ~m).grade(3)
            return done[t]
        at.dx = 24
        return at
    trails = [trail(p) for p in pA]

    def camera():
        a = math.sin(clock() / 5)
        return alg.multivector(e=math.cos(a), e13=math.sin(a))
    return alg, [0x000000, *pA, 0xFF0000, *pB, 0xAA0000FF, guess, *trails], dict(
        gl=1, camera=camera, animate=1)


# 3D CGA: delta robot (animated)
#
# Forward kinematics of a delta robot: from the three motor angles, the end plate
# is where three spheres meet.

def _xyz(v):
    """(x, y, z) of a Euclidean kingdon vector"""
    d = dict(v.items())
    return tuple(float(d.get(b, 0.0)) for b in (1, 2, 4))


def cga3d_delta_robot(clock=time.monotonic):
    alg, ni, no, up3 = _cga3d()
    up = lambda v: up3(*_xyz(v))
    e3 = alg.vector(e3=1)
    I3 = alg.blades.e123
    s = [alg.vector(e1=1.0), alg.vector(e1=-0.5, e2=math.sqrt(3) / 2),
         alg.vector(e1=-0.5, e2=-math.sqrt(3) / 2)]
    r_b, r_e, l, rho, speed = 0.3, 0.1, 0.5, 0.8, 0.5
    bases = [up(r_b * si) for si in s]
    # circles the elbows move on: sphere around the motor, plane of the arm
    circles = [((up(r_b * si) - 0.5 * l * l * ni) ^ (I3 * (e3 ^ si))).dual()
               for si in s]
    base_plate = bases[0] ^ bases[1] ^ bases[2]

    def scene():
        t = clock()
        theta = [math.cos(speed * t / k) ** 2 * 3.141592 / 2 for k in (1, 2, 1.5)]
        arm = lambda si, th, r: up((r + l * math.cos(th)) * si + l * math.sin(th) * e3)
        elb = [arm(si, th, r_b) for si, th in zip(s, theta)]
        # spheres around the elbows, moved in by the end plate's radius
        S = [arm(si, th, r_b - r_e) - 0.5 * rho * rho * ni for si, th in zip(s, theta)]
        T = unit(S[0] ^ S[1] ^ S[2]) * alg.blades.e12345      # point pair
        Y = ((1 + T) * T.ip(ni)).grade(1)                       # one of its points
        y = -(alg.vector(e1=Y.ip(alg.vector(e1=1)).e, e2=Y.ip(alg.vector(e2=1)).e,
                         e3=Y.ip(e3).e)) / Y.ip(ni).e
        X = [up(y + r_e * si) for si in s]
        out = [0x000000FF, *circles, 0x00000000]
        for b, th in zip(bases, theta):
            out += [b, f'{th:.2f}']
        out += [base_plate]
        for b, e in zip(bases, elb):
            out += [0x00000000, e, [b, e]]
        out += [0x00000000, *[[e, x] for e, x in zip(elb, X)], X,
                *X, 0x00FF0000, Y, 0xAAF0F0F0, *S]
        return out
    return alg, [scene], dict(conformal=True, gl=True, grid=True, animate=True,
                              useUnnaturalLineDisplayForPointPairs=True)


# 3D CGA: spherical parallel robot (animated)
#
# Inverse kinematics: from the orientation of the end plate, find the elbows as
# where two circles on a sphere around the centre of rotation meet.

def cga3d_spherical_robot(clock=time.monotonic):
    alg, ni, no, up3 = _cga3d()
    up = lambda v: up3(*_xyz(v))
    e3 = alg.vector(e3=1)
    s = [alg.vector(e1=1.0), alg.vector(e1=-0.5, e2=math.sqrt(3) / 2),
         alg.vector(e1=-0.5, e2=-math.sqrt(3) / 2)]
    r_b, r_e, speed = 0.5, 0.4, 1.2
    centre = -(1 / 3) * r_b * e3
    up_centre = up(centre)
    l = math.sqrt(((r_b * s[0] - centre) ** 2).e)
    d = math.sqrt(l ** 2 - r_e ** 2)          # end plate below the e12 plane
    S = (up_centre - 0.5 * l ** 2 * ni).dual()     # sphere around the centre
    bases = [up(r_b * si) for si in s]
    translator = lambda v, sign: 1 + sign * 0.5 * (v ^ ni)
    # fixed planes perpendicular to the motor axes, and their circles on S
    a = []
    for si in s:
        Tr = translator(-r_b * si + centre, -1)
        a.append((Tr * ((up(r_b * si).ip(S)) ^ ni) * ~Tr).grade(4))
    k = [ai & S for ai in a]
    path, last = [], [None]

    def scene():
        t = clock()
        theta = [math.cos(speed * t / k_) * 3.141592 / 8 for k_ in (1, 2, 1.5)]
        R = unit(_rotor(alg, alg.bivector(e13=theta[2] / 2)) *
                 _rotor(alg, alg.bivector(e23=theta[1] / 2)) *
                 _rotor(alg, alg.bivector(e12=theta[0] / 2)))
        x = [r_e * si - d * e3 for si in s]
        Rx = [(R * xi * ~R).grade(1) for xi in x]
        y = [up(v + centre) for v in Rx]
        # circles the end plate's joints move on
        p = [(translator(v, 1) * unit((S.ip(yi) ^ ni)) * ~translator(v, 1)).grade(4)
             for v, yi in zip(Rx, y)]
        c = [pi & S for pi in p]
        # where the two circles of each arm meet: the elbow
        T = [unit(((ai & pi) & S).grade(2)) for ai, pi in zip(a, p)]
        elb = [((1 + Ti * (1 / math.sqrt((Ti * Ti).e))) * Ti.ip(ni)).grade(1) for Ti in T]
        plane = y[0] ^ y[1] ^ y[2] ^ ni
        endpoint = (plane * up_centre * plane).grade(1)
        if t != last[0]:                     # one per frame, not per redraw
            last[0] = t
            path.append(endpoint)
            del path[:-100]
        out = [0x00000000, y[0], 'y0', y[1], 'y1', y[2], 'y2',
               0xAA000000, list(y), *[[up_centre, yi] for yi in y],
               0x00000000, bases[0] ^ bases[1] ^ bases[2],
               0x00FF0000, up_centre,
               0x000000FF, c[0], k[0], T[0],
               0x00000000, *bases,
               0x00FF0000,
               *[[e, b, up_centre] for e, b in zip(elb, bases)],
               *[[e, yi, up_centre] for e, yi in zip(elb, y)],
               0x00000000, up_centre ^ endpoint,
               0x55FF0000, *[[p0, p1] for p0, p1 in zip(path, path[1:])]]
        return out
    return alg, [scene], dict(conformal=True, gl=True, grid=True, animate=True,
                              useUnnaturalLineDisplayForPointPairs=True, scale=2)


# 3D CGA: reflections (animated)
#
# A cloud of points pulled towards its image under a versor. The original picks
# the versor with buttons: here scene.click() goes to the next one, which the
# graph's sphere does each time it resumes the paused graph (see show). Or pass
# reflection= one of REFLECTIONS to keep one, or period= seconds to go through
# them by themselves. ganja draws many thousands of
# fading particles as dots of some 8 pixels; here fewer, bigger see-through spheres
# (opacity 0.25), instances of one (a transform each per frame, see
# _Sections.clouds).

REFLECTIONS = ('identity', 'sphere', 'plane', 'circle', 'line', 'pair', 'point')
REFLECTIONS_2D = ('identity', 'circle', 'line', 'pair', 'point')
REFLECTIONS_1D = ('identity', 'pair', 'flat point', 'point')


def _reflection_versors():
    alg, ni, no, up = _cga3d()
    p1, p2, p3 = up(1.0), up(0.0, 1.0), up(0.0, 0.0, 1.0)
    sphere = (up() - 0.5 * ni).dual()
    plane = no ^ p1 ^ p2 ^ ni
    plane2 = no ^ p1 ^ p3 ^ ni
    circle = sphere & plane
    pair = circle & plane2
    line = alg.multivector(e=1.0, e12=1.0)
    return alg, dict(identity=alg.multivector(e=1.0), sphere=sphere, plane=plane,
                     circle=circle, line=unit(line), pair=pair, point=no.dual())


def _cga2d():
    alg = Algebra(3, 1)
    ni = alg.vector(e3=1, e4=1)
    no = alg.vector(e3=-0.5, e4=0.5)

    def up(x=0.0, y=0.0):
        return no + alg.vector(e1=x, e2=y) + 0.5 * (x*x + y*y) * ni
    return alg, ni, no, up


def _reflection_versors_2d():
    """The 3D ones a dimension down: the unit circle is the sphere, the x axis
    the plane, and the pair where the circle meets the y axis."""
    alg, ni, no, up = _cga2d()
    circle = (up() - 0.5 * ni).dual()
    line = no ^ up(1.0) ^ ni
    pair = circle & (no ^ up(0.0, 1.0) ^ ni)
    return alg, dict(identity=alg.multivector(e=1.0), circle=circle, line=line,
                     pair=pair, point=no.dual())


def _reflection_versors_1d():
    """1D CGA, Algebra(2, 1), as the x axis of 2D CGA: built from e1 e3 e4 only,
    dualized by their pseudoscalar. Its sphere is the pair +-1 and its plane the
    flat point no^ni at the origin."""
    alg, ni, no, up = _cga2d()
    I = alg.blades.e134
    dual = lambda x: (x * ~I / (I * ~I).e).grade(2)      # x is a vector
    return alg, {'identity': alg.multivector(e=1.0), 'pair': dual(up() - 0.5 * ni),
                 'flat point': no ^ ni, 'point': dual(no)}


def versor_cloud(versor, n=600, ranges=(2.0, 2.0, 2.0), seed=1):
    """(points, images): ganja's seeded sample of the box, and M x ~M of each,
    both (n, d) for d = len(ranges), the versor's CGA of dD. Images at infinity
    are nan. A range of 0 keeps that coordinate 0 (a lower dimensional cloud)."""
    seed = [seed]

    def random():                               # ganja's
        x = math.sin(seed[0]) * 10000
        seed[0] += 1
        return x - math.floor(x)
    pts = np.array([[random() * 2 * r - r for r in ranges] for _ in range(n)])
    alg = versor.algebra
    d = len(ranges)
    q = (pts * pts).sum(1) * 0.5
    X = alg.vector(np.vstack([pts.T, q - 0.5, q + 0.5]))   # e1 .. ed e+ e-
    Y = versor * X * ~versor
    items = dict(Y.grade(1).items())
    c = [np.broadcast_to(np.asarray(items.get(1 << i, 0.0), float), (n,))
         for i in range(d + 2)]
    w = c[d + 1] - c[d]
    with np.errstate(divide='ignore', invalid='ignore'):
        img = np.stack(c[:d], 1) / w[:, None]
    img[np.abs(w) < 1e-9] = np.nan
    return pts, img


def particle_frame(pts, img, t):
    """(positions, sizes) of a versor_cloud at time t. ganja: each particle goes
    from its place half way to its image, then starts again. It fades in and out,
    which hides the jump back (and is all the identity shows): here it grows and
    shrinks. Particles whose image is at infinity are left out."""
    n = len(pts)
    phase = np.array([((math.sin(i + 1) * 10000) % 1) for i in range(n)])
    age = (t + phase) % 1.0
    p = pts + (img - pts) * (age * 0.5)[:, None]
    keep = np.isfinite(p).all(1)
    return p[keep], np.sqrt(np.sin(np.pi * age[keep]))   # full size most of its life


def _reflections_scene(alg, versors, names, ranges, clock, reflection, period, n,
                       first, extra=()):
    """The animated cloud of cga3d_reflections, for the CGA *alg* of
    len(ranges)D; *first* is the index into *names* it starts with."""
    clouds = {}
    pick = [first]

    def click():
        pick[0] = (pick[0] + 1) % len(names)

    def scene():
        t = clock()
        if reflection:
            name = reflection
        elif period:
            name = names[int(t / period) % len(names)]
        else:
            name = names[pick[0]]
        if name not in clouds:
            clouds[name] = versor_cloud(versors[name], n, ranges)
        p, size = particle_frame(*clouds[name], t)
        q = (p * p).sum(1) * 0.5
        cloud = alg.vector(np.vstack([p.T, q - 0.5, q + 0.5]))
        return [0xFF0000, f'reflection in a {name}' if name != 'identity'
                else 'identity', *extra, 0xC0CC0000, Particles(cloud, size)]
    scene.click = click
    return scene


def cga3d_reflections(clock=time.monotonic, reflection=None, period=None, n=625):
    alg, versors = _reflection_versors()
    scene = _reflections_scene(alg, versors, REFLECTIONS, (2.0, 2.0, 2.0), clock,
                               reflection, period, n, first=0)
    return alg, [scene], dict(conformal=True, gl=True, animate=True, alpha=1,
                              pointRadius=3.0)


# 2D and 1D CGA: reflections (animated)
#
# cga3d_reflections a dimension or two down. All three start with the identity: a still
# cloud of points that grow and shrink. Click the sphere for the next versor, as
# there. The 1D one is drawn on the x axis of 2D CGA (the graph has no 1D
# renderer): its points and versors have no e2, so they stay on the axis.

def cga2d_reflections(clock=time.monotonic, reflection=None, period=None, n=300):
    alg, versors = _reflection_versors_2d()
    scene = _reflections_scene(alg, versors, REFLECTIONS_2D, (2.0, 2.0), clock,
                               reflection, period, n, first=0)
    return alg, [scene], dict(conformal=True, gl=True, animate=True, alpha=1,
                              pointRadius=3.0)


def cga1d_reflections(clock=time.monotonic, reflection=None, period=None, n=60):
    alg, versors = _reflection_versors_1d()
    end = lambda x: alg.vector(e1=x, e3=x * x / 2 - 0.5, e4=x * x / 2 + 0.5)
    axis = (0x888888, [end(-2.0), end(2.0)])            # the line it lives on
    scene = _reflections_scene(alg, versors, REFLECTIONS_1D, (2.0, 0.0), clock,
                               reflection, period, n, first=0, extra=axis)
    return alg, [scene], dict(conformal=True, gl=True, animate=True, alpha=1,
                              pointRadius=3.0)

# 3D PGA: circular spline (draggable)
#
# Circle arcs through the points, each tangent to the one before. The centre of
# arc i is where the line through the previous centre and p_i meets the
# perpendicular bisector of p_i p_i+1 (planes really, through the z = 0 drawing). The
# rotor about it, the product of those two, takes p_i to p_i+1 and exp(t log R) traces
# the arc. The seed point c0 gives the direction the spline leaves p0 in: drag it too.

def pga_log(R):
    """ganja's .Log of a normalized 3D PGA rotor or translator a + B, B one line."""
    a, B = R.grade(0).e, R.grade(2)
    s = -(B * B).e                       # sin² of half the angle; 0 for a translator
    if s < 1e-12:
        return B / a
    return (math.atan2(math.sqrt(s), a) / math.sqrt(s)) * B


def pga_exp(B):
    """e**B of a 3D PGA bivector that is one line (Euclidean or ideal)."""
    s = -(B * B).e
    if s < 1e-12:
        return 1 + B
    t = math.sqrt(s)
    return math.cos(t) + (math.sin(t) / t) * B


def pga3d_circular_spline(n=5, seed=None):
    alg = Algebra(3, 0, 1)
    rnd = random.Random(seed).random
    point = lambda x, y: alg.vector(e0=1, e1=x, e2=y).dual()
    p = [point(-1.5 + i * 3 / (n - 1), rnd() * 0.6) for i in range(n)]
    c0 = p[0] - alg.vector(e1=.25, e2=.25).dual()               # the seed point

    def orbit(R, x):
        """the arc from x to R x ~R, in 63 segments (ganja adds an empty 64th)"""
        B = pga_log(R)
        pts = [(M * x * ~M).grade(3) for M in (pga_exp(i / 63 * B) for i in range(64))]
        return [[a, b] for a, b in zip(pts, pts[1:])]

    def scene():
        R = []
        for i in range(n - 1):
            # line through the previous centre and p_i
            L1 = pga_log(R[i - 1] if i else p[0] * c0.conjugate()) & ~p[i]
            # perpendicular bisector of p_i p_i+1
            L2 = (p[i] + p[i + 1]) | (p[i] & p[i + 1])
            # kingdon's & and | differ in sign from ganja's: -R is the same rotation
            # but its log is the other arc, the one that goes on smoothly
            R.append(-(L2 * L1).normalized())
        out = [0xFF9900]
        for i, q in enumerate(p):
            out += [q, f'p{i}']
        out.append(0x0E94FB)
        for Ri, q in zip(R, p):
            out += orbit(Ri, q)
        return out + [c0]
    scene.points, scene.seed = p, c0
    return alg, [scene], dict(lineWidth=3, grid=1)


EXAMPLES = {f.__name__: f for f in (
    pga2d_triangle, cga3d_points_spheres_planes, cga3d_project_reject,
    pga3d_distances_and_angles, pga3d_points_and_lines, pga3d_rigid_body,
    pga3d_rotor_estimation, cga3d_delta_robot, cga3d_spherical_robot,
    cga3d_reflections, cga2d_reflections, cga1d_reflections,
    pga3d_circular_spline)}


def show(name, button=True, **options):
    """Draw example *name*. An animated one is still until the sphere at its lower
    left is clicked (UnrealGraph.click); button=False plays it at once."""
    fn = EXAMPLES[name]
    if button and 'clock' in inspect.signature(fn).parameters:
        clock = PlayClock()
        alg, subjects, opts = fn(clock=clock)
        opts = {**opts, 'button': True, 'clock': clock}
    else:
        alg, subjects, opts = fn()
    return graph(alg, *subjects, **{**opts, **options})


def show_all(location=None, spacing=600, **options):
    """Every example, side by side along +Y from *location*."""
    from unreal_engine import FVector
    o = location or FVector(0, 0, 250)
    return {name: show(name, location=FVector(o.x, o.y + i * spacing, o.z), **options)
            for i, name in enumerate(EXAMPLES)}
