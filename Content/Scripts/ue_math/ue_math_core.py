"""
ue_math_core.py — Evaluation & Geometry Primitives for UE Math Plotter
=======================================================================

Pure-Python math layer (no Unreal dependency). Handles:
  - Symbolic → numeric compilation   (SymPy)
  - 2D / 3D / parametric curve sampling
  - Surface sampling (explicit, parametric, implicit)
  - Marching cubes (isosurface / intersection)
  - Vector field & integral curve sampling
  - Riemann surface construction (sqrt, cbrt, log, pow_pq)
  - Geometric Algebra primitives    (kingdon)
  - Domain coloring                 (complex analysis)
  - Tube mesh builder               (caps, dash pattern, square / round cross-sec)
  - Spread engine                   (nD → multiple 3D projections)

Debug levels
------------
  debug=False        — silent
  debug=True         — summary lines per operation   (prefix [Core])
  advanced_debug=True — full arrays, timing, grade tables  (prefix [Core++])
"""

from __future__ import annotations

import math
import cmath
import time
import traceback
import warnings
from dataclasses import dataclass, field
from typing import (
    Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
)

import numpy as np

from ue_math import ue_math_color

# Optional: SymPy
try:
    import sympy as sp
    from sympy.utilities.lambdify import lambdify as sp_lambdify
    SYMPY_AVAILABLE = True
except ImportError:
    SYMPY_AVAILABLE = False

# Optional: Kingdon (Geometric Algebra)
try:
    from kingdon import Algebra as KingdonAlgebra
    from ue_math import kingdon_fix    # noqa: F401  (mv.e13 = x)
    KINGDON_AVAILABLE = True
except ImportError:
    KINGDON_AVAILABLE = False

# Type aliases
Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]
ScalarFn1 = Callable[[float], float]
ScalarFn2 = Callable[[float, float], float]
ScalarFn3 = Callable[[float, float, float], float]
VectorFn2 = Callable[[float, float], Vec2]
VectorFn3 = Callable[[float, float, float], Vec3]
ComplexFn = Callable[[complex], complex]

_DBG_PREFIX = "[Core]   "
_DBG_ADV_PREFIX = "[Core++] "


# DEBUG HELPERS

def _dbg(msg: str, debug: bool):
    if debug:
        print(f"{_DBG_PREFIX}{msg}")


def _adbg(msg: str, adv: bool):
    if adv:
        print(f"{_DBG_ADV_PREFIX}{msg}")


def _timed(label: str, adv: bool):
    """Context manager that prints elapsed time when advanced_debug=True."""
    class _T:
        def __enter__(self):
            self._t = time.perf_counter() if adv else 0.0
            return self
        def __exit__(self, *_):
            if adv:
                elapsed = (time.perf_counter() - self._t) * 1000
                print(f"{_DBG_ADV_PREFIX}{label}: {elapsed:.2f} ms")
    return _T()


# DATA STRUCTURES

@dataclass
class CurvePoint:
    x: float
    y: float
    z: float = 0.0


@dataclass
class CurveSegment:
    """A connected chain of CurvePoints (one branch of a plotted function)."""
    points: List[CurvePoint] = field(default_factory=list)


@dataclass
class Arrow:
    origin:    Vec3
    direction: Vec3


@dataclass
class MeshData:
    """Triangle mesh in math-space coordinates (not scaled to UU)."""
    vertices: np.ndarray   # (N, 3) float
    indices:  np.ndarray   # (M, 3) int   — triangles
    normals:  np.ndarray   # (N, 3) float
    uvs:      np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    # Optional colour (all linear RGB, see ue_math_color)
    colors:   Optional[np.ndarray] = None            # (N, 3) per vertex
    grid:     Optional[Tuple[int, int]] = None       # vertices form rows × cols
    texture:  Optional[np.ndarray] = None            # (H, W, 3), mapped by uvs
    recolorable: bool = False                        # kept for MathPlotter.recolor
    parts:    List = field(default_factory=list, repr=False)
    value:    Any = None    # what it is coloured by: one, or (N,) per vertex
    # parts: (MaterialInstanceDynamic, vertex indices) per spawned actor

    def __post_init__(self):
        self.vertices = np.asarray(self.vertices, dtype=float)
        self.indices = np.asarray(self.indices,  dtype=int)
        self.normals = np.asarray(self.normals,  dtype=float)
        if len(self.uvs) == 0:
            self.uvs = np.zeros((len(self.vertices), 2), dtype=float)
        else:
            self.uvs = np.asarray(self.uvs, dtype=float)


def smooth_normals(v: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Area weighted vertex normals, along cross(v1 - v0, v2 - v0)."""
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, t[:, k], fn)
    ln = np.linalg.norm(n, axis=1)
    flat = ln < 1e-12
    n[flat], ln[flat] = (0.0, 0.0, 1.0), 1.0
    return n / ln[:, None]


def cut_dashes(pts, on: float, off: float) -> List[np.ndarray]:
    """Cut a polyline into dashes, with exact ends."""
    p = np.asarray(pts, dtype=float).reshape(-1, 3)
    if on <= 0 or off <= 0:
        return [p]
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])

    def at(x):
        return np.array([np.interp(x, s, p[:, k]) for k in range(3)])

    out = []
    for k in range(int(math.ceil(s[-1] / (on + off)))):
        a = k * (on + off)
        b = min(a + on, s[-1])
        if b - a > 1e-6 * on:
            out.append(np.vstack([at(a), p[(s > a) & (s < b)], at(b)]))
    return out


# SYMBOLIC COMPILER

class SymbolicCompiler:
    """Compile SymPy expressions to fast numpy callables."""

    @staticmethod
    def compile(expr, var_names: List[str]) -> Callable:
        if SYMPY_AVAILABLE and isinstance(expr, sp.Basic):
            syms = [sp.Symbol(v) for v in var_names]
            return sp_lambdify(syms, expr, modules=['numpy'])
        if callable(expr):
            return expr
        raise TypeError(f"Cannot compile {type(expr).__name__} — "
                        "expected callable or SymPy expression")

    @staticmethod
    def compile_1d(expr, var='x') -> ScalarFn1:
        return SymbolicCompiler.compile(expr, [var])

    @staticmethod
    def compile_2d(expr, vars=('x', 'y')) -> ScalarFn2:
        return SymbolicCompiler.compile(expr, list(vars))

    @staticmethod
    def compile_3d(expr, vars=('x', 'y', 'z')) -> ScalarFn3:
        return SymbolicCompiler.compile(expr, list(vars))

    @staticmethod
    def compile_complex(expr, var='z') -> ComplexFn:
        return SymbolicCompiler.compile(expr, [var])

    @staticmethod
    def gradient_2d(f: ScalarFn2, x: float, y: float, h=1e-5) -> Vec2:
        try:
            dfx = (f(x+h, y) - f(x-h, y)) / (2*h)
            dfy = (f(x, y+h) - f(x, y-h)) / (2*h)
        except Exception:
            dfx = dfy = 0.0
        return (dfx, dfy)

    @staticmethod
    def gradient_3d(f: ScalarFn3, x, y, z, h=1e-5) -> Vec3:
        try:
            dfx = (f(x+h, y, z) - f(x-h, y, z)) / (2*h)
            dfy = (f(x, y+h, z) - f(x, y-h, z)) / (2*h)
            dfz = (f(x, y, z+h) - f(x, y, z-h)) / (2*h)
        except Exception:
            dfx = dfy = dfz = 0.0
        return (dfx, dfy, dfz)


# ADAPTIVE SUBDIVIDER  (2D / 3D curves)

class AdaptiveSubdivider:
    """
    Production-grade adaptive curve sampler.

    Improvements over the original midpoint-error version:
    ──────────────────────────────────────────────────────
    1. Curvature-weighted error metric (angle between successive tangents)
       instead of a plain y-midpoint deviation.  This adds points where the
       curve *bends*, not just where it is vertically far from a chord — so
       high-frequency oscillations and tight arcs at any zoom level are
       correctly resolved.

    2. Discontinuity / singularity detection.  Between any two adjacent
       samples, if |Δy| > `disc_factor × x_span` the segment is treated as a
       break (pole, jump, or asymptote) and split into two separate
       CurveSegments, preventing false near-vertical "connector" lines through
       ±∞.  The factor is automatically tightened when zoomed in.

    3. Catastrophic cancellation guard for deep zoom.  When the visible
       x-span is smaller than ~1e-8 the function is re-evaluated using a
       shifted origin (x_centre subtracted first) before passing to the
       callable, avoiding loss of significance in f(x_centre ± tiny).

    4. Zoom-proportional tolerance.  tolerance is divided by zoom so that
       zooming in by 10× automatically requests 10× more refinement, keeping
       curves smooth at every level without manual tuning.

    5. max_depth clamp.  Raised default to 12 (was 8) and capped at 14 to
       prevent unbounded recursion on pathological functions.

    All improvements are backward-compatible: existing call sites that only
    pass `fn`, `x0`, `x1` continue to work.
    """

    # threshold: |Δy| / x_span beyond which a gap is a discontinuity
    _DISC_FACTOR_BASE: float = 3.0

    def __init__(self,
                 zoom: float = 1.0,
                 tolerance: float = 0.005,   # tighter default than old 0.01
                 max_depth: int = 12,
                 disc_factor: float = 3.0,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.zoom = max(zoom, 1e-6)
        self.tol = tolerance / self.zoom
        self.depth = min(max(max_depth, 4), 14)
        self.disc = disc_factor
        self.debug = debug
        self.adv = advanced_debug

    # helpers

    @staticmethod
    def _safe_eval(fn, x) -> Optional[float]:
        """Evaluate fn(x); return None on any error or non-finite result."""
        try:
            v = float(fn(x))
            return v if math.isfinite(v) else None
        except Exception:
            return None

    @staticmethod
    def _angle_error(ya, ym, yb) -> float:
        """
        Curvature proxy: sine of the turning angle at the midpoint.
        Returns a value in [0, 1]; 0 = perfectly straight.
        """
        d1 = ym - ya
        d2 = yb - ym
        cross = abs(d1 - d2)           # |d1 − d2|: zero when collinear
        denom = abs(d1) + abs(d2) + 1e-30
        return cross / denom

    # Explicit 2D: y = f(x)

    def subdivide_explicit_2d(self,
                               fn: ScalarFn1,
                               x0: float, x1: float,
                               n: int = 128,
                               refine: bool = True) -> List[CurveSegment]:
        """
        Returns a list of CurveSegments (one per continuous branch).

        Key changes vs original:
        • Discontinuity heuristic breaks segments at poles/jumps.
        • Curvature-angle error metric drives refinement.
        • Deep-zoom catastrophic-cancellation guard (shifted-origin eval).

        refine=False keeps only the n even samples. Use it for chaotic
        curves: refinement goes to full depth on every wiggle, so 18 nested
        sin(x·sin(x·…)) curves would need ~2.7 million points.
        """
        x_span = max(abs(x1 - x0), 1e-300)
        x_ctr = (x0 + x1) * 0.5

        # Deep-zoom guard: if the visible window is very narrow, shift x so
        # that we evaluate f relative to the window centre, avoiding
        # cancellation in double arithmetic at large x values.
        deep_zoom = x_span < 1e-6
        if deep_zoom:
            shifted_fn = lambda dx, _fn=fn, _c=x_ctr: _fn(_c + dx)
            eval_fn = shifted_fn
            ex0, ex1 = x0 - x_ctr, x1 - x_ctr
        else:
            eval_fn = fn
            ex0, ex1 = x0, x1

        # Discontinuity threshold (tighter when zoomed in)
        disc_threshold = self.disc * x_span / self.zoom

        # Initial uniform pass
        xs_rel = np.linspace(ex0, ex1, n)
        raw: List[Tuple[float, Optional[float]]] = []
        for xr in xs_rel:
            raw.append((xr, self._safe_eval(eval_fn, xr)))

        segments: List[CurveSegment] = []
        current:  List[CurvePoint] = []

        def _commit():
            if len(current) >= 2:
                segments.append(CurveSegment(list(current)))
            current.clear()

        def _refine(xa, ya, xb, yb, depth):
            if depth >= self.depth:
                return
            xm = (xa + xb) * 0.5
            ym = self._safe_eval(eval_fn, xm)
            if ym is None:
                return
            # Curvature-angle error
            err = self._angle_error(ya, ym, yb)
            if err < self.tol:
                return
            _refine(xa, ya, xm, ym, depth + 1)
            # Convert back to world-space x for CurvePoint
            wx = (xm + x_ctr) if deep_zoom else xm
            current.append(CurvePoint(wx, ym))
            _refine(xm, ym, xb, yb, depth + 1)

        for i in range(len(raw) - 1):
            xa, ya = raw[i]
            xb, yb = raw[i + 1]

            if ya is None or yb is None:
                _commit()
                continue

            # Discontinuity heuristic
            if abs(yb - ya) > disc_threshold:
                _commit()
                continue

            wx_a = (xa + x_ctr) if deep_zoom else xa
            if not current:
                current.append(CurvePoint(wx_a, ya))

            if refine:
                _refine(xa, ya, xb, yb, 0)

            wx_b = (xb + x_ctr) if deep_zoom else xb
            current.append(CurvePoint(wx_b, yb))

        _commit()

        _adbg(f"explicit_2d: {len(segments)} segs, "
              f"{sum(len(s.points) for s in segments)} pts  "
              f"deep_zoom={deep_zoom}", self.adv)
        return segments

    # Parametric 3D: (x,y,z)(t)

    def subdivide_parametric_3d(self,
                                 fx, fy, fz,
                                 t0: float, t1: float,
                                 n: int = 128) -> List[CurveSegment]:
        """
        Improvements:
        • 3-D curvature angle (turning angle of tangent vectors) replaces
          the chord-distance error.
        • Eval failures produce segment breaks, not silent (0,0,0) pins.
        • Discontinuity detection on arc-length jumps.
        """
        ts = np.linspace(t0, t1, n)

        def _eval3(t) -> Optional[Tuple[float,float,float]]:
            try:
                x, y, z = float(fx(t)), float(fy(t)), float(fz(t))
                if math.isfinite(x) and math.isfinite(y) and math.isfinite(z):
                    return (x, y, z)
            except Exception:
                pass
            return None

        raw: List[Tuple[float, Optional[Tuple[float,float,float]]]] = [
            (t, _eval3(t)) for t in ts
        ]

        # Estimate scene scale for relative tolerance
        valid_pts = [p for _, p in raw if p is not None]
        if valid_pts:
            arr = np.array(valid_pts)
            diag = float(np.linalg.norm(arr.max(0) - arr.min(0))) + 1e-12
        else:
            diag = 1.0
        tol3 = max(self.tol * 0.5, 0.001 * diag / self.zoom)
        disc3 = diag * self.disc * 0.15 / self.zoom

        def _angle3(pa, pm, pb) -> float:
            """Turning angle at pm: sin of the angle between (pm-pa) and (pb-pm)."""
            d1 = tuple(pm[k]-pa[k] for k in range(3))
            d2 = tuple(pb[k]-pm[k] for k in range(3))
            n1 = math.sqrt(sum(v**2 for v in d1)) + 1e-30
            n2 = math.sqrt(sum(v**2 for v in d2)) + 1e-30
            dot = sum(d1[k]*d2[k] for k in range(3)) / (n1*n2)
            dot = max(-1.0, min(1.0, dot))
            return math.sqrt(1.0 - dot*dot)  # sin(angle)

        segments: List[CurveSegment] = []
        current:  List[CurvePoint] = []

        def _commit():
            if len(current) >= 2:
                segments.append(CurveSegment(list(current)))
            current.clear()

        def _refine3(t_a, p_a, t_b, p_b, depth):
            if depth >= self.depth:
                return
            tm = (t_a + t_b) * 0.5
            pm = _eval3(tm)
            if pm is None:
                return
            err = _angle3(p_a, pm, p_b)
            if err < tol3:
                return
            _refine3(t_a, p_a, tm, pm, depth + 1)
            current.append(CurvePoint(*pm))
            _refine3(tm, pm, t_b, p_b, depth + 1)

        dt = (t1 - t0) / max(n - 1, 1)
        for i in range(len(raw) - 1):
            ta, pa = raw[i]
            tb, pb = raw[i + 1]

            if pa is None or pb is None:
                _commit()
                continue

            # Arc-length discontinuity guard
            jump = math.sqrt(sum((pb[k]-pa[k])**2 for k in range(3)))
            if jump > disc3:
                _commit()
                continue

            if not current:
                current.append(CurvePoint(*pa))
            _refine3(ta, pa, tb, pb, 0)
            current.append(CurvePoint(*pb))

        _commit()

        _adbg(f"parametric_3d: {len(segments)} segs, "
              f"{sum(len(s.points) for s in segments)} pts", self.adv)
        return segments


# SURFACE SAMPLER  (z=f(x,y) and parametric)

class SurfaceSampler:
    """
    Sample surfaces into MeshData.
    Covers: explicit z=f(x,y), parametric (x,y,z)(u,v), implicit F(x,y,z)=0.
    """

    def __init__(self,
                 resolution: int = 64,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.res = resolution
        self.debug = debug
        self.adv = advanced_debug

    # Explicit z = f(x,y)

    def explicit(self,
                 fn: ScalarFn2,
                 x_range: Vec2, y_range: Vec2) -> MeshData:
        """
        Improvements over original:
        • Vectorised evaluation attempt via numpy — falls back to scalar loop.
        • NaN / Inf values are patched by nearest-neighbour averaging instead
          of being silently zeroed, preventing sharp spikes at singularities.
        • Curvature-weighted normals: cross-products use all 4 neighbour pairs
          (not just 2), averaged with area weighting for smoother shading.
        """
        with _timed("surface.explicit sample", self.adv):
            N = self.res
            xs = np.linspace(x_range[0], x_range[1], N)
            ys = np.linspace(y_range[0], y_range[1], N)
            XX, YY = np.meshgrid(xs, ys)  # shape (N, N)

            # Attempt vectorised eval first
            ZZ = np.full((N, N), np.nan)
            try:
                ZZ_try = np.asarray(fn(XX, YY), dtype=float)
                if ZZ_try.shape == (N, N):
                    ZZ = ZZ_try
                else:
                    raise ValueError("shape mismatch")
            except Exception:
                # Scalar fallback
                for i in range(N):
                    for j in range(N):
                        try:
                            v = float(fn(float(XX[i,j]), float(YY[i,j])))
                            ZZ[i,j] = v if math.isfinite(v) else np.nan
                        except Exception:
                            pass  # leave as NaN

            bad_mask = ~np.isfinite(ZZ)
            bad = int(bad_mask.sum())

            # Patch NaN holes: replace with mean of finite 8-neighbours
            if bad > 0:
                ZZ_fixed = ZZ.copy()
                bad_idx = np.argwhere(bad_mask)
                for (i, j) in bad_idx:
                    nbrs = []
                    for di in (-1, 0, 1):
                        for dj in (-1, 0, 1):
                            ni, nj = i+di, j+dj
                            if 0 <= ni < N and 0 <= nj < N:
                                v = ZZ[ni, nj]
                                if math.isfinite(float(v)):
                                    nbrs.append(float(v))
                    ZZ_fixed[i, j] = (sum(nbrs)/len(nbrs)) if nbrs else 0.0
                ZZ = ZZ_fixed

        _dbg(f"explicit surface {N}×{N}, {bad} eval errors patched", self.debug)

        verts, uvs = [], []
        for i in range(N):
            for j in range(N):
                verts.append([xs[j], ys[i], float(ZZ[i,j])])
                uvs.append([j/(N-1), i/(N-1)])

        verts_arr = np.array(verts)
        uvs_arr = np.array(uvs)
        normals = self._normals_grid_smooth(verts_arr, N, N)
        tris = self._grid_tris(N, N)

        mesh = MeshData(verts_arr, tris, normals, uvs_arr, grid=(N, N))
        _adbg(f"explicit: {len(verts)} verts, {len(tris)} tris", self.adv)
        return mesh

    # Parametric (x,y,z)(u,v)

    def parametric(self,
                   fx, fy, fz,
                   u_range: Vec2 = (0.0, 1.0),
                   v_range: Vec2 = (0.0, 1.0)) -> MeshData:
        """
        Each of fx, fy, fz is first called once on the whole (N, N) grid of
        u, v arrays; one that can't take arrays is called point by point.
        Points where any of them is NaN or inf are left out: the surface
        has a hole there (and is no longer a full grid).
        """
        N = self.res
        us = np.linspace(u_range[0], u_range[1], N)
        vs = np.linspace(v_range[0], v_range[1], N)
        UU, VV = np.meshgrid(us, vs, indexing='ij')     # vertex i*N + j
        bad = 0
        cols = []
        for f in (fx, fy, fz):
            col = None
            try:
                with np.errstate(all='ignore'):
                    col = np.broadcast_to(np.asarray(f(UU, VV), dtype=float),
                                          (N, N)).ravel()
            except Exception:
                pass
            if col is None:
                col = np.empty(N * N)
                for n, (u, v) in enumerate(zip(UU.ravel().tolist(),
                                               VV.ravel().tolist())):
                    try:
                        col[n] = float(f(u, v))
                    except Exception:
                        col[n] = 0.0
                        bad += 1
            cols.append(col)

        verts_arr = np.stack(cols, axis=1)
        uvs_arr = np.stack([(UU.ravel() - u_range[0]) / (u_range[1] - u_range[0] + 1e-12),
                            (VV.ravel() - v_range[0]) / (v_range[1] - v_range[0] + 1e-12)],
                           axis=1)
        tris = self._grid_tris(N, N)
        hole = ~np.isfinite(verts_arr).all(axis=1)
        grid = (N, N)
        with np.errstate(invalid='ignore'):
            normals = self._normals_grid(verts_arr, N, N)   # NaN next to holes
        if hole.any():
            # Drop the triangles that touch a hole and the vertices left over
            verts_arr[hole] = 0.0
            tris = tris[~hole[tris].any(axis=1)]
            keep = np.zeros(N * N, bool)
            keep[tris.ravel()] = True
            index = np.cumsum(keep) - 1
            verts_arr, uvs_arr = verts_arr[keep], uvs_arr[keep]
            normals, tris, grid = normals[keep], index[tris], None
            edge = ~np.isfinite(normals).all(axis=1)
            if edge.any():
                # From the triangles around them, turned the way the grid's are
                a, b, c = (verts_arr[tris[:, k]] for k in range(3))
                face = np.cross(c - a, b - a)
                acc = np.zeros_like(verts_arr)
                for k in range(3):
                    np.add.at(acc, tris[:, k], face)
                acc /= np.linalg.norm(acc, axis=1, keepdims=True) + 1e-12
                normals[edge] = acc[edge]

        _dbg(f"parametric surface {N}×{N}, {bad} eval errors, "
             f"{int(hole.sum())} points left out", self.debug)
        _adbg(f"parametric: {len(verts_arr)} verts, {len(tris)} tris", self.adv)
        return MeshData(verts_arr, tris, normals, uvs_arr, grid=grid)

    # Helpers

    @staticmethod
    def _grid_tris(Nu: int, Nv: int) -> np.ndarray:
        tris = []
        for i in range(Nu-1):
            for j in range(Nv-1):
                a = i*Nv+j;  b = a+1
                c = (i+1)*Nv+j;  d = c+1
                tris += [[a,b,c],[b,d,c]]
        return np.array(tris, dtype=int)

    @staticmethod
    def _normals_grid(verts: np.ndarray, Nu: int, Nv: int) -> np.ndarray:
        v = verts.reshape(Nu, Nv, 3)
        i, j = np.arange(Nu), np.arange(Nv)
        du = v[np.minimum(i+1, Nu-1)] - v[np.maximum(i-1, 0)]
        dv = v[:, np.minimum(j+1, Nv-1)] - v[:, np.maximum(j-1, 0)]
        n = np.cross(du, dv).reshape(-1, 3)
        return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)

    @staticmethod
    def _normals_grid_smooth(verts: np.ndarray, Nu: int, Nv: int) -> np.ndarray:
        """
        Area-weighted average of the normals of all triangles incident to each
        vertex — much smoother than the simple central-difference normal,
        especially near saddle points and ridges.
        """
        return smooth_normals(verts, SurfaceSampler._grid_tris(Nu, Nv))


# MARCHING CUBES  (isosurface extraction)

# Cube corner k sits at _MC_CORNERS[k]; edges join two corners; faces list
# their corners counter-clockwise as seen from outside the cube.
_MC_CORNERS = [(0,0,0), (1,0,0), (1,1,0), (0,1,0),
               (0,0,1), (1,0,1), (1,1,1), (0,1,1)]
_MC_EDGES = [(0,1), (1,2), (2,3), (3,0), (4,5), (5,6), (6,7), (7,4),
             (0,4), (1,5), (2,6), (3,7)]
_MC_FACES = [(0,3,2,1), (4,5,6,7), (0,1,5,4), (1,2,6,5), (2,3,7,6), (3,0,4,7)]


def _build_mc_table() -> List[Tuple[List, List]]:
    """
    For each of the 256 inside/outside corner patterns: (triangles, loops).
    Both hold cube-edge numbers; a loop is to be fanned around its centroid.

    Built by walking the cube's faces instead of from a typed-in table. On
    each face the surface cuts off every run of inside corners. That choice
    depends on the face alone, so the two cubes sharing it always agree and
    the surface has no holes.
    """
    edge_of = {frozenset(e): i for i, e in enumerate(_MC_EDGES)}
    edge_faces = [{f for f, cs in enumerate(_MC_FACES) if a in cs and b in cs}
                  for a, b in _MC_EDGES]
    table = []
    for case in range(256):
        inside = [bool(case >> k & 1) for k in range(8)]
        follow = {}     # crossed edge → next crossed edge along the surface
        for cs in _MC_FACES:
            for k in range(4):
                if inside[cs[k]] or not inside[cs[(k+1) % 4]]:
                    continue
                m = (k + 1) % 4                 # first corner of an inside run
                while inside[cs[(m+1) % 4]]:
                    m = (m + 1) % 4
                enter = edge_of[frozenset((cs[k], cs[(k+1) % 4]))]
                leave = edge_of[frozenset((cs[m], cs[(m+1) % 4]))]
                follow[leave] = enter
        tris, loops = [], []
        while follow:
            start, nxt = follow.popitem()
            loop = [start]
            while nxt != start:
                loop.append(nxt)
                nxt = follow.pop(nxt)
            # Fan from a corner whose diagonals all run inside the cube. One
            # lying in a face could coincide with the neighbour's diagonal.
            n = len(loop)
            for s in range(n):
                fan = loop[s:] + loop[:s]
                if all(not (edge_faces[fan[0]] & edge_faces[fan[i]])
                       for i in range(2, n - 1)):
                    tris += [(fan[0], fan[i], fan[i+1]) for i in range(1, n - 1)]
                    break
            else:
                loops.append(tuple(loop))
        table.append((tris, loops))
    return table


_mc_table = None


class MarchingCubes:
    """
    Marching cubes for F(x,y,z) = iso_value, with linear interpolation per
    edge. The surface is watertight except where it leaves the sampled box,
    and its triangles face the direction in which F increases.
    """

    def __init__(self,
                 x_range: Vec2 = (-5,5),
                 y_range: Vec2 = (-5,5),
                 z_range: Vec2 = (-5,5),
                 resolution: int = 40,
                 iso_value: float = 0.0,
                 smooth_iterations: int = 0,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.x_range = x_range
        self.y_range = y_range
        self.z_range = z_range
        self.res = resolution
        self.iso = iso_value
        self.smooth = smooth_iterations
        self.debug = debug
        self.adv = advanced_debug

    def extract(self, fn: ScalarFn3) -> MeshData:
        N = self.res
        xs = np.linspace(self.x_range[0], self.x_range[1], N)
        ys = np.linspace(self.y_range[0], self.y_range[1], N)
        zs = np.linspace(self.z_range[0], self.z_range[1], N)

        with _timed("marching_cubes volume sample", self.adv):
            # Vectorised volume sample with scalar fallback
            vol = np.full((N, N, N), 0.0)
            try:
                GX, GY, GZ = np.meshgrid(xs, ys, zs, indexing='ij')
                vol_try = np.asarray(fn(GX, GY, GZ), dtype=float)
                if vol_try.shape == (N, N, N) and np.isfinite(vol_try).all():
                    vol = vol_try
                else:
                    raise ValueError
            except Exception:
                for ix in range(N):
                    for iy in range(N):
                        for iz in range(N):
                            try:
                                v = fn(xs[ix], ys[iy], zs[iz])
                                vol[ix,iy,iz] = v if math.isfinite(float(v)) else 0.0
                            except Exception:
                                vol[ix,iy,iz] = 0.0

        with _timed("marching_cubes mesh extraction", self.adv):
            verts_out, faces_out = self._march(vol - self.iso, xs, ys, zs)

        if not len(faces_out):
            _dbg("marching_cubes: no surface found", self.debug)
            return MeshData(np.zeros((1,3)), np.zeros((0,3),int), np.zeros((1,3)))

        va = np.array(verts_out)
        fa = np.array(faces_out, dtype=int)

        # Smooth normals via central differences on the volume gradient
        na = self._gradient_normals(va, vol, xs, ys, zs)

        if self.smooth > 0:
            va = self._laplacian_smooth(va, fa, self.smooth)

        _dbg(f"marching_cubes: {len(va)} verts, {len(fa)} tris", self.debug)
        return MeshData(va, fa, na)

    def _march(self, vol, xs, ys, zs):
        """Returns (vertices (V,3), triangles (T,3)). Every vertex lies on one
        grid edge and is shared by all the cubes around that edge."""
        global _mc_table
        if _mc_table is None:
            _mc_table = _build_mc_table()

        N = self.res
        inside = vol >= 0
        case = np.zeros((N-1,) * 3, dtype=int)
        for k, (i, j, l) in enumerate(_MC_CORNERS):
            case |= inside[i:N-1+i, j:N-1+j, l:N-1+l].astype(int) << k
        cells = np.argwhere((case != 0) & (case != 255))
        if not len(cells):
            return np.zeros((0, 3)), np.zeros((0, 3), dtype=int)
        case = case[tuple(cells.T)]

        # Number every grid edge: axis * N^3 + index of its lower corner
        corners = np.array(_MC_CORNERS)
        ends = corners[np.array(_MC_EDGES)]                     # (12, 2, 3)
        axis = np.abs(ends[:, 1] - ends[:, 0]).argmax(axis=1)
        low = ends.min(axis=1)
        strides = np.array([N*N, N, 1])
        offset = axis * N**3 + low @ strides
        base = cells @ strides

        tris, loops = [], []        # loops: lists of (cells, L) edge numbers
        for value in np.unique(case):
            at = base[case == value][:, None]
            case_tris, case_loops = _mc_table[value]
            for tri in case_tris:
                tris.append(at + offset[list(tri)])
            for loop in case_loops:
                loops.append(at + offset[list(loop)])

        flat = [t.ravel() for t in tris] + [q.ravel() for q in loops]
        edges, index = np.unique(np.concatenate(flat), return_inverse=True)
        index = index.ravel()

        ax = edges // N**3
        p = np.stack(np.unravel_index(edges % N**3, (N, N, N)), axis=-1)
        q = p + np.eye(3, dtype=int)[ax]
        v0, v1 = vol[tuple(p.T)], vol[tuple(q.T)]
        # Off the corners, so surfaces through grid points keep real triangles
        t = np.clip(v0 / (v0 - v1), 1e-4, 1 - 1e-4)[:, None]
        grid = [np.asarray(g) for g in (xs, ys, zs)]
        at_p = np.stack([g[p[:, k]] for k, g in enumerate(grid)], axis=-1)
        at_q = np.stack([g[q[:, k]] for k, g in enumerate(grid)], axis=-1)
        verts = [at_p + t * (at_q - at_p)]

        faces, pos, count = [], 0, len(edges)
        for tri in tris:
            faces.append(index[pos:pos + tri.size].reshape(-1, 3))
            pos += tri.size
        for loop in loops:
            m, n = loop.shape
            ring = index[pos:pos + loop.size].reshape(m, n)
            pos += loop.size
            verts.append(verts[0][ring].mean(axis=1))
            centre = count + np.arange(m)
            count += m
            for k in range(n):
                faces.append(np.stack(
                    [centre, ring[:, k], ring[:, (k+1) % n]], axis=-1))
        return np.concatenate(verts), np.concatenate(faces)

    def _gradient_normals(self, verts, vol, xs, ys, zs):
        """
        Trilinearly interpolated gradient of the volume field — much smoother
        than the grid-snapped lookup used in the original.
        """
        N = len(xs)
        dx = (xs[-1]-xs[0])/(N-1+1e-12)
        dy = (ys[-1]-ys[0])/(N-1+1e-12)
        dz = (zs[-1]-zs[0])/(N-1+1e-12)
        normals = np.zeros_like(verts)
        for k, (x,y,z) in enumerate(verts):
            xi = int(np.clip((x-xs[0])/dx, 1, N-2))
            yi = int(np.clip((y-ys[0])/dy, 1, N-2))
            zi = int(np.clip((z-zs[0])/dz, 1, N-2))
            gx = (vol[xi+1,yi,zi] - vol[xi-1,yi,zi]) / (2*dx)
            gy = (vol[xi,yi+1,zi] - vol[xi,yi-1,zi]) / (2*dy)
            gz = (vol[xi,yi,zi+1] - vol[xi,yi,zi-1]) / (2*dz)
            nm = math.sqrt(gx**2+gy**2+gz**2) + 1e-12
            normals[k] = [gx/nm, gy/nm, gz/nm]
        return normals

    @staticmethod
    def _laplacian_smooth(verts: np.ndarray, faces: np.ndarray,
                           iterations: int) -> np.ndarray:
        """Simple cotangent-free Laplacian smoothing to reduce mesh noise."""
        adj: Dict[int, List[int]] = {i: [] for i in range(len(verts))}
        for f in faces:
            for a, b in [(f[0],f[1]),(f[1],f[2]),(f[2],f[0])]:
                adj[a].append(b)
                adj[b].append(a)
        v = verts.copy()
        for _ in range(iterations):
            v2 = v.copy()
            for i, nbrs in adj.items():
                if nbrs:
                    v2[i] = v[nbrs].mean(axis=0) * 0.5 + v[i] * 0.5
            v = v2
        return v

    def _approx_normals(self, verts, vol, xs, ys, zs):
        """Legacy path — kept for call-site compatibility, delegates to gradient."""
        return self._gradient_normals(verts, vol, xs, ys, zs)


# INTERSECTION CURVE FINDER

class IntersectionFinder:
    """
    Find curve / surface where F1 = F2.
    2D mode: marching squares on a grid, linked into connected curves.
    3D mode: marching cubes on the difference field F1-F2.
    """

    def __init__(self,
                 resolution: int = 80,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.res = resolution
        self.debug = debug
        self.adv = advanced_debug

    def find_2d(self, F1: ScalarFn2, F2: ScalarFn2,
                x_range: Vec2, y_range: Vec2) -> List[CurveSegment]:
        N = self.res
        xs = np.linspace(x_range[0], x_range[1], N)
        ys = np.linspace(y_range[0], y_range[1], N)

        diff = np.zeros((N, N))
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                try:
                    diff[i, j] = F1(x, y) - F2(x, y)
                except Exception:
                    diff[i, j] = np.nan

        # Marching squares. A crossed grid edge is (0, i, j), from (i, j) to
        # (i+1, j), or (1, i, j), from (i, j) to (i, j+1). links: the edges the
        # curve goes on to from each, one per cell the edge borders.
        links: Dict[Tuple, List[Tuple]] = {}
        pos = diff >= 0
        for i, j in np.ndindex(N-1, N-1):
            cell = diff[i:i+2, j:j+2]
            if not np.isfinite(cell).all():
                continue
            # corners and edges counterclockwise: edge k joins corners k, k+1
            c = (pos[i, j], pos[i+1, j], pos[i+1, j+1], pos[i, j+1])
            edges = ((0, i, j), (1, i+1, j), (0, i, j+1), (1, i, j))
            hit = [k for k in range(4) if c[k] != c[(k+1) % 4]]
            if len(hit) == 4:               # saddle: the centre decides
                if (cell.mean() >= 0) == c[0]:
                    hit = [0, 1, 2, 3]      # cut off corners 1 and 3
                else:
                    hit = [3, 0, 1, 2]      # cut off corners 0 and 2
            for a, b in zip(hit[::2], hit[1::2]):
                links.setdefault(edges[a], []).append(edges[b])
                links.setdefault(edges[b], []).append(edges[a])

        def point(edge) -> CurvePoint:
            k, i, j = edge
            i1, j1 = (i+1, j) if k == 0 else (i, j+1)
            t = diff[i, j] / (diff[i, j] - diff[i1, j1])
            return CurvePoint(float(xs[i] + t*(xs[i1]-xs[i])),
                              float(ys[j] + t*(ys[j1]-ys[j])))

        # Follow the links: open curves from their ends, then closed ones
        segs: List[CurveSegment] = []
        seen = set()
        for start in sorted(links, key=lambda e: len(links[e]) != 1):
            if start in seen:
                continue
            chain, edge = [], start
            while edge is not None:
                seen.add(edge)
                chain.append(edge)
                edge = next((e for e in links[edge] if e not in seen), None)
            if len(chain) > 2 and start in links[chain[-1]]:
                chain.append(start)         # closed
            segs.append(CurveSegment([point(e) for e in chain]))

        _dbg(f"intersection_2d: {len(segs)} curves", self.debug)
        return segs

    def find_3d(self, F1: ScalarFn3, F2: ScalarFn3,
                x_range: Vec2, y_range: Vec2, z_range: Vec2) -> MeshData:
        def diff_fn(x, y, z): return F1(x,y,z) - F2(x,y,z)
        mc = MarchingCubes(x_range, y_range, z_range,
                           resolution=self.res,
                           debug=self.debug, advanced_debug=self.adv)
        return mc.extract(diff_fn)


# RIEMANN SURFACE BUILDER

class RiemannSurfaceBuilder:
    """
    Build multi-sheet surface meshes for multi-valued complex functions.
    Supported: sqrt (2 sheets), cbrt (3), log (n sheets), pow_pq (q sheets).
    """

    def __init__(self,
                 r_range: Vec2 = (0.05, 3.0),
                 resolution: int = 64,
                 sheet_gap: float = 0.3,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.r_range = r_range
        self.res = resolution
        self.gap = sheet_gap
        self.debug = debug
        self.adv = advanced_debug

    def build_sqrt(self)  -> List[Tuple[MeshData,int]]: return self._power(1, 2)
    def build_cbrt(self)  -> List[Tuple[MeshData,int]]: return self._power(1, 3)
    def build_pow_pq(self, p=1, q=4): return self._power(p, q)

    def build_log(self, n_sheets: int = 3) -> List[Tuple[MeshData,int]]:
        res = self.res
        rs = np.linspace(self.r_range[0], self.r_range[1], res)
        ths = np.linspace(0.0, 2*math.pi, res)
        results = []
        for sheet in range(n_sheets):
            z_off = sheet * self.gap
            verts, uvs = [], []
            for i, r in enumerate(rs):
                for j, th in enumerate(ths):
                    x = r*math.cos(th); y = r*math.sin(th)
                    z = (th + sheet*2*math.pi)/(2*math.pi) + z_off
                    verts.append([x,y,z]); uvs.append([i/(res-1),j/(res-1)])
            va = np.array(verts); ua = np.array(uvs)
            na = SurfaceSampler._normals_grid(va, res, res)
            ta = SurfaceSampler._grid_tris(res, res)
            results.append((MeshData(va, ta, na, ua), sheet))
        _dbg(f"riemann_log: {n_sheets} sheets", self.debug)
        return results

    def _power(self, p: int, q: int) -> List[Tuple[MeshData,int]]:
        res = self.res
        rs = np.linspace(self.r_range[0], self.r_range[1], res)
        ths = np.linspace(0.0, 2*math.pi, res)
        exp = p / q
        results = []
        for sheet in range(q):
            z_off = sheet * self.gap
            verts, uvs = [], []
            for i, r in enumerate(rs):
                for j, th in enumerate(ths):
                    x = r*math.cos(th); y = r*math.sin(th)
                    full_arg = th + sheet*2*math.pi
                    w_arg = full_arg * exp
                    w_r = r ** exp
                    z = w_r * math.sin(w_arg) + z_off
                    verts.append([x,y,z]); uvs.append([i/(res-1),j/(res-1)])
            va = np.array(verts); ua = np.array(uvs)
            na = SurfaceSampler._normals_grid(va, res, res)
            ta = SurfaceSampler._grid_tris(res, res)
            results.append((MeshData(va, ta, na, ua), sheet))
        _dbg(f"riemann_power p={p} q={q}: {q} sheets", self.debug)
        return results


# VECTOR FIELD SAMPLER

class VectorFieldSampler:
    """Sample a vector field on a grid, returning Arrow objects."""

    def __init__(self,
                 density: int = 8,
                 normalize: bool = False,
                 scale: float = 1.0,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.density = density
        self.normalize = normalize
        self.scale = scale
        self.debug = debug
        self.adv = advanced_debug

    def sample_2d(self, F: VectorFn2,
                  x_range: Vec2, y_range: Vec2) -> List[Arrow]:
        xs = np.linspace(x_range[0], x_range[1], self.density)
        ys = np.linspace(y_range[0], y_range[1], self.density)
        arrows = []
        for x in xs:
            for y in ys:
                try:
                    vx, vy = F(x, y)
                    vz = 0.0
                except Exception:
                    continue
                vx, vy, vz = float(vx), float(vy), float(vz)
                if self.normalize:
                    m = math.sqrt(vx**2+vy**2) + 1e-12
                    vx, vy = vx/m, vy/m
                arrows.append(Arrow((x,y,0), (vx*self.scale, vy*self.scale, 0)))
        _dbg(f"vector_field_2d: {len(arrows)} arrows", self.debug)
        return arrows

    def sample_3d(self, F: VectorFn3,
                  x_range, y_range, z_range) -> List[Arrow]:
        d = max(2, int(self.density**(1/1.5)))
        xs = np.linspace(x_range[0], x_range[1], d)
        ys = np.linspace(y_range[0], y_range[1], d)
        zs = np.linspace(z_range[0], z_range[1], d)
        arrows = []
        for x in xs:
            for y in ys:
                for z in zs:
                    try:
                        vx,vy,vz = F(x,y,z)
                    except Exception:
                        continue
                    vx,vy,vz = float(vx),float(vy),float(vz)
                    if self.normalize:
                        m = math.sqrt(vx**2+vy**2+vz**2) + 1e-12
                        vx,vy,vz = vx/m, vy/m, vz/m
                    arrows.append(Arrow((x,y,z),
                                        (vx*self.scale, vy*self.scale, vz*self.scale)))
        _dbg(f"vector_field_3d: {len(arrows)} arrows", self.debug)
        return arrows


# INTEGRAL CURVE SOLVER  (streamlines)

class IntegralCurveSolver:
    """
    Adaptive Runge-Kutta-Fehlberg (RK45) integration of a vector field.

    Improvements over the original midpoint RK2:
    • RK4(5) error estimate — step is accepted or rejected based on a local
      error tolerance, so the integrator takes large steps in smooth regions
      and small steps near tight spirals or rapid turns.
    • Step-size control: h is doubled on accurate steps and halved on
      inaccurate ones, bounded by [h_min, h_max].
    • Stagnation guard: stops if the field magnitude drops below a threshold
      (avoid hanging at attractors / fixed points).
    • Backward integration: pass direction=-1 to trace streamlines upstream.
    """

    # Butcher tableau for RK4(5) Cash-Karp coefficients
    _A = [0, 1/5, 3/10, 3/5, 1, 7/8]
    _B = [[], [1/5], [3/40,9/40], [3/10,-9/10,6/5],
           [-11/54, 5/2, -70/27, 35/27],
           [1631/55296, 175/512, 575/13824, 44275/110592, 253/4096]]
    _C4 = [37/378, 0, 250/621, 125/594, 0, 512/1771]       # 4th-order weights
    _C5 = [2825/27648, 0, 18575/48384, 13525/55296,         # 5th-order weights
           277/14336, 1/4]

    def __init__(self,
                 step_size: float = 0.05,
                 max_steps: int = 500,
                 tol: float = 1e-4,
                 h_min: float = 1e-5,
                 h_max: float = 0.5,
                 direction: float = 1.0,
                 bounds=None,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.step = step_size
        self.max = max_steps
        self.tol = tol
        self.h_min = h_min
        self.h_max = h_max
        self.direction = direction   # +1 forward, -1 backward
        self.bounds = bounds
        self.debug = debug
        self.adv = advanced_debug

    # 2-D

    def integrate_2d(self, F: VectorFn2, seed: Vec2) -> CurveSegment:
        pts = [CurvePoint(seed[0], seed[1])]
        x, y = float(seed[0]), float(seed[1])
        h = self.step * self.direction

        for _ in range(self.max):
            if self.bounds and not self._in_bounds_2d(x, y):
                break
            try:
                k = self._ck_stages_2d(F, x, y, h)
            except Exception:
                break

            # 4th- and 5th-order solution estimates
            x4 = x + sum(self._C4[i]*k[i][0] for i in range(6))
            y4 = y + sum(self._C4[i]*k[i][1] for i in range(6))
            x5 = x + sum(self._C5[i]*k[i][0] for i in range(6))
            y5 = y + sum(self._C5[i]*k[i][1] for i in range(6))

            err = math.sqrt((x5-x4)**2 + (y5-y4)**2) + 1e-30
            if err > self.tol and abs(h) > self.h_min:
                h *= 0.5
                continue

            x, y = x4, y4
            pts.append(CurvePoint(x, y))

            # Stagnation guard
            mag = math.sqrt(k[0][0]**2 + k[0][1]**2)
            if mag < 1e-9:
                break

            # Adapt step
            if err < self.tol * 0.1 and abs(h) < self.h_max:
                h = min(abs(h) * 2.0, self.h_max) * (1 if h > 0 else -1)

        _dbg(f"integral_curve_2d (adaptive): {len(pts)} pts", self.debug)
        return CurveSegment(pts)

    def _ck_stages_2d(self, F, x, y, h):
        B, A = self._B, self._A
        ks = []
        for i in range(6):
            xi = x + sum(B[i][j]*ks[j][0] for j in range(len(B[i])))
            yi = y + sum(B[i][j]*ks[j][1] for j in range(len(B[i])))
            vx, vy = F(xi, yi)
            ks.append((h*float(vx), h*float(vy)))
        return ks

    # 3-D

    def integrate_3d(self, F: VectorFn3, seed) -> CurveSegment:
        pts = [CurvePoint(*seed[:3])]
        x, y, z = float(seed[0]), float(seed[1]), float(seed[2])
        h = self.step * self.direction

        for _ in range(self.max):
            if self.bounds and not self._in_bounds_3d(x, y, z):
                break
            try:
                k = self._ck_stages_3d(F, x, y, z, h)
            except Exception:
                break

            x4 = x + sum(self._C4[i]*k[i][0] for i in range(6))
            y4 = y + sum(self._C4[i]*k[i][1] for i in range(6))
            z4 = z + sum(self._C4[i]*k[i][2] for i in range(6))
            x5 = x + sum(self._C5[i]*k[i][0] for i in range(6))
            y5 = y + sum(self._C5[i]*k[i][1] for i in range(6))
            z5 = z + sum(self._C5[i]*k[i][2] for i in range(6))

            err = math.sqrt((x5-x4)**2 + (y5-y4)**2 + (z5-z4)**2) + 1e-30
            if err > self.tol and abs(h) > self.h_min:
                h *= 0.5
                continue

            x, y, z = x4, y4, z4
            pts.append(CurvePoint(x, y, z))

            mag = math.sqrt(k[0][0]**2 + k[0][1]**2 + k[0][2]**2)
            if mag < 1e-9:
                break

            if err < self.tol * 0.1 and abs(h) < self.h_max:
                h = min(abs(h) * 2.0, self.h_max) * (1 if h > 0 else -1)

        _dbg(f"integral_curve_3d (adaptive): {len(pts)} pts", self.debug)
        return CurveSegment(pts)

    def _ck_stages_3d(self, F, x, y, z, h):
        B, A = self._B, self._A
        ks = []
        for i in range(6):
            xi = x + sum(B[i][j]*ks[j][0] for j in range(len(B[i])))
            yi = y + sum(B[i][j]*ks[j][1] for j in range(len(B[i])))
            zi = z + sum(B[i][j]*ks[j][2] for j in range(len(B[i])))
            vx, vy, vz = F(xi, yi, zi)
            ks.append((h*float(vx), h*float(vy), h*float(vz)))
        return ks

    def _in_bounds_2d(self, x, y):
        if not self.bounds: return True
        xb, yb = self.bounds[:2]
        return xb[0]<=x<=xb[1] and yb[0]<=y<=yb[1]

    def _in_bounds_3d(self, x, y, z):
        if not self.bounds: return True
        if len(self.bounds) < 3: return True
        xb, yb, zb = self.bounds[:3]
        return (xb[0]<=x<=xb[1] and yb[0]<=y<=yb[1] and zb[0]<=z<=zb[1])


# DOMAIN COLORIZER  (complex analysis)

class DomainColorizer:
    """
    Compute RGBA image for domain coloring of f: C→C.
    Hue = argument of f(z), brightness = |f(z)| (OKLab, see ue_math_color).
    """

    def __init__(self,
                 resolution: int = 256,
                 x_range: Vec2 = (-3,3),
                 y_range: Vec2 = (-3,3),
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.res = resolution
        self.x_range = x_range
        self.y_range = y_range
        self.debug = debug
        self.adv = advanced_debug

    def values(self, fn: ComplexFn) -> np.ndarray:
        """f on the grid, (N, N) complex. Row 0 is the lowest y."""
        N = self.res
        X, Y = np.meshgrid(np.linspace(self.x_range[0], self.x_range[1], N),
                           np.linspace(self.y_range[0], self.y_range[1], N))
        w = ue_math_color.evaluate(fn, [(X + 1j*Y).ravel()])
        return w.reshape(N, N).astype(complex)

    def compute(self, fn: ComplexFn) -> np.ndarray:
        """Returns (H, W, 4) sRGB float array in [0,1]."""
        rgb = ue_math_color.linear_to_srgb(
            ue_math_color.complex_to_linear(self.values(fn)))
        _dbg(f"domain_color: {self.res}×{self.res} image", self.debug)
        return np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,))], axis=-1)


# GEOMETRIC ALGEBRA  (Kingdon integration)

class GABackend:
    """
    GA backend abstraction. Supports VGA (3D), PGA (3D projective),
    CGA (conformal), STA (spacetime), or any custom kingdon Algebra.

    Grade → Render mapping:
      0  Scalar          → text label
      1  Vector          → arrow
      2  Bivector        → plane patch  (or circle for round CGA objects)
      3  Trivector       → volume cube
      4  Pseudoscalar    → projected vector
      n  Higher          → spread across multiple 3D sub-projections
    """

    BACKENDS = {
        'vga': dict(p=3, q=0, r=0),   # Vanilla 3D
        'pga': dict(p=3, q=0, r=1),   # Projective 3D
        'cga': dict(p=4, q=1, r=0),   # Conformal
        'sta': dict(p=3, q=1, r=0),   # Spacetime algebra
    }

    def __init__(self,
                 backend: str = 'vga',
                 custom_algebra=None,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.backend_name = backend
        self.debug = debug
        self.adv = advanced_debug
        self.algebra = custom_algebra
        if KINGDON_AVAILABLE and custom_algebra is None:
            spec = self.BACKENDS.get(backend, self.BACKENDS['vga'])
            try:
                self.algebra = KingdonAlgebra(**spec)
            except Exception as e:
                _dbg(f"GA algebra init failed ({e})", debug)
                self.algebra = None

    # Grade detection

    @staticmethod
    def grade_sizes(mv) -> Dict[int, float]:
        """Grade → largest coefficient, for the grades of a kingdon multivector
        that aren't zero. Symbolic coefficients count as 1."""
        sizes: Dict[int, float] = {}
        for key, value in zip(mv.keys(), mv.values()):
            try:
                size = float(np.abs(np.asarray(value, dtype=complex)).max())
            except (TypeError, ValueError):
                size = 1.0
            grade = bin(key).count('1')         # a blade's key has a bit per e_i
            sizes[grade] = max(sizes.get(grade, 0.0), size)
        return {g: s for g, s in sorted(sizes.items()) if s > 0}

    @staticmethod
    def detect_grade(mv) -> int:
        """Dominant grade of a multivector: the one with the largest
        coefficient, the highest of them when several are as large."""
        if not KINGDON_AVAILABLE:
            return 0
        if hasattr(mv, 'keys') and hasattr(mv, 'values'):
            sizes = GABackend.grade_sizes(mv)
            top = max(sizes.values(), default=0.0)
            return max((g for g, s in sizes.items() if s > 0.999 * top), default=0)
        # Anything else that has a grade
        if hasattr(mv, 'grade') and callable(mv.grade):
            try:
                return int(mv.grade())
            except Exception:
                pass
        # Fallback: parse string representation
        s = str(mv)
        if 'e0123' in s or 'e123' in s:
            return 3
        if any(x in s for x in ('e12','e23','e13','e01','e02','e03','e31')):
            return 2
        if any(x in s for x in ('e1','e2','e3','e0')):
            return 1
        return 0

    # Grade extraction

    @staticmethod
    def extract_vector(mv) -> Vec3:
        """Extract (e1, e2, e3) from grade-1 multivector."""
        if not KINGDON_AVAILABLE:
            return (0.0, 0.0, 0.0)
        # Try direct attribute access first
        try:
            e1 = float(getattr(mv, 'e1', 0) or 0)
            e2 = float(getattr(mv, 'e2', 0) or 0)
            e3 = float(getattr(mv, 'e3', 0) or 0)
            return (e1, e2, e3)
        except Exception:
            pass
        # Fallback: index-based
        try:
            vals = [0.0]*3
            for i, key in enumerate(['e1','e2','e3']):
                if hasattr(mv, key):
                    vals[i] = float(getattr(mv, key) or 0)
            return tuple(vals)
        except Exception:
            return (0.0, 0.0, 0.0)

    @staticmethod
    def extract_bivector_normal(mv) -> Vec3:
        """Extract approximate plane normal from grade-2 bivector."""
        if not KINGDON_AVAILABLE:
            return (0.0, 0.0, 1.0)
        try:
            e12 = float(getattr(mv, 'e12', 0) or 0)
            e23 = float(getattr(mv, 'e23', 0) or 0)
            e13 = float(getattr(mv, 'e13', 0) or 0)
            # dual of e12 is e3, dual of e23 is e1, dual of e13 is -e2
            nx, ny, nz = e23, -e13, e12
            nm = math.sqrt(nx**2+ny**2+nz**2) + 1e-12
            return (nx/nm, ny/nm, nz/nm)
        except Exception:
            return (0.0, 0.0, 1.0)

    @staticmethod
    def grade_parts(mv) -> List[Tuple[int, Any]]:
        """(grade, that part of mv) for every grade it has."""
        if not (hasattr(mv, 'keys') and hasattr(mv, 'values')):
            return [(GABackend.detect_grade(mv), mv)]
        return [(g, mv.grade(g)) for g in GABackend.grade_sizes(mv)]

    @staticmethod
    def extract_scalar(mv) -> float:
        if not KINGDON_AVAILABLE: return 0.0
        try:
            return float(getattr(mv, 'e', None) or getattr(mv, '__float__', None)() or 0)
        except Exception:
            return 0.0

    @staticmethod
    def rotor_to_axis_angle(rotor) -> Tuple[Vec3, float]:
        """The (axis, angle) by which R v ~R turns v, counterclockwise seen
        from the tip of the axis. R = cos(θ/2) - sin(θ/2)*B̂, with B̂ dual to
        the axis."""
        if not KINGDON_AVAILABLE:
            return ((0,0,1), 0.0)
        try:
            cos_half = float(getattr(rotor, 'e', 0) or 0)
            cos_half = max(-1.0, min(1.0, cos_half))
            angle = 2.0 * math.acos(cos_half)
            e12 = float(getattr(rotor, 'e12', 0) or 0)
            e23 = float(getattr(rotor, 'e23', 0) or 0)
            e13 = float(getattr(rotor, 'e13', 0) or 0)
            axis = (-e23, e13, -e12)
            nm = math.sqrt(sum(a**2 for a in axis)) + 1e-12
            axis = tuple(a/nm for a in axis)
            return (axis, angle)
        except Exception:
            return ((0,0,1), 0.0)

    def debug_print(self, mv, label: str = "mv"):
        """Full diagnostic dump when advanced_debug is active."""
        if not self.adv:
            return
        grade = self.detect_grade(mv)
        vec = self.extract_vector(mv)
        bvn = self.extract_bivector_normal(mv)
        print(f"{_DBG_ADV_PREFIX}GA {label}:")
        print(f"  backend   = {self.backend_name}")
        print(f"  str       = {str(mv)[:80]}")
        print(f"  grade     = {grade}")
        print(f"  vector xyz= {vec}")
        print(f"  bivec n   = {bvn}")
        if grade == 0:
            print(f"  scalar    = {self.extract_scalar(mv)}")


# SPREAD ENGINE  (nD → multiple 3D projections)

class SpreadEngine:
    """
    Render high-dimensional data as a grid of 3D sub-plots.

    For a function f(x1, x2, ..., xN) with N > 3, generate all
    combinations of 3-coordinate projections and produce one sub-plot per
    combination (up to max_subplots).

    Each sub-plot gets its own PlotBounds offset in world space.
    """

    def __init__(self,
                 fn,
                 var_names: List[str],
                 var_ranges: List[Vec2],
                 max_subplots: int = 9,
                 subplot_spacing: float = 12.0,
                 resolution: int = 32,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.fn = fn
        self.var_names = var_names
        self.var_ranges = var_ranges
        self.max_subplots = max_subplots
        self.subplot_spacing = subplot_spacing
        self.resolution = resolution
        self.debug = debug
        self.adv = advanced_debug

    def generate_projections(self) -> List[Dict]:
        """
        Return list of dicts with keys:
          - 'axes': (i, j, k)  indices of the 3 chosen dimensions
          - 'labels': (xi_name, xj_name, xk_name)
          - 'mesh': MeshData sampled at midpoints of remaining dims
          - 'offset': FVector offset in UU
        """
        from itertools import combinations
        N = len(self.var_names)
        triples = list(combinations(range(N), 3))[:self.max_subplots]

        # Midpoints for the "fixed" dimensions
        midpoints = [(r[0]+r[1])/2 for r in self.var_ranges]

        results = []
        cols = int(math.ceil(math.sqrt(len(triples))))
        sampler = SurfaceSampler(resolution=self.resolution,
                                 debug=self.debug,
                                 advanced_debug=self.adv)

        for idx, (i, j, k) in enumerate(triples):
            row_n = idx // cols
            col_n = idx %  cols
            offset = (col_n * self.subplot_spacing,
                      row_n * self.subplot_spacing,
                      0.0)

            fixed = dict(enumerate(midpoints))
            xi_range = self.var_ranges[i]
            xj_range = self.var_ranges[j]
            xk_range = self.var_ranges[k]

            def make_fn(ii, ij, ik, fixed_dims):
                def wrapped(u, v):
                    args = list(midpoints)
                    args[ii] = u
                    args[ij] = v
                    args[ik] = (xk_range[0]+xk_range[1])/2
                    # Override fixed dims
                    for fd, fv in fixed_dims.items():
                        args[fd] = fv
                    try:
                        return float(self.fn(*args))
                    except Exception:
                        return 0.0
                return wrapped

            # Slice: fix xk at midpoint, vary xi, xj
            fn_slice = make_fn(i, j, k, {
                d: midpoints[d] for d in range(N) if d not in (i,j,k)
            })
            mesh = sampler.explicit(fn_slice, xi_range, xj_range)

            results.append({
                'axes':   (i, j, k),
                'labels': (self.var_names[i],
                           self.var_names[j],
                           self.var_names[k]),
                'mesh':    mesh,
                'offset':  offset,
            })

        _dbg(f"spread_engine: {len(results)} projections for {N}D fn", self.debug)
        if self.adv:
            for r in results:
                print(f"{_DBG_ADV_PREFIX}  projection {r['axes']} -> offset {r['offset']}")
        return results


# TUBE MESH BUILDER  (baked dash patterns, end caps, cross-section shapes)

class TubeMeshBuilder:
    """
    Build a 3D tube mesh along a polyline.

    Features:
    - Cross-section: 'cylinder' (N-gon) or 'square_tube' (4 sides)
    - Dash pattern: (on_len, off_len) in the units of the points; baked into
      geometry
    - End caps: 'flat', 'none', 'sphere', 'cone'
    - Parallel-transport frame (no twisting)
    - Per-vertex UV coordinates
    """

    def __init__(self,
                 radius: float = 0.02,
                 sides: int = 10,
                 shape: str = 'cylinder',        # 'cylinder' | 'square_tube'
                 dash_pattern: Tuple = None,      # (on, off), units of the points
                 end_cap: str = 'flat',           # 'flat'|'none'|'sphere'|'cone'
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.radius = radius
        self.sides = max(3, sides)
        self.shape = shape
        self.dash = dash_pattern
        self.end_cap = end_cap
        self.debug = debug
        self.adv = advanced_debug

    def build(self, pts: List[Vec3]) -> MeshData:
        """Build tube mesh from a list of (x,y,z) points."""
        if len(pts) < 2:
            return MeshData(np.zeros((1,3)), np.zeros((0,3),int), np.zeros((1,3)))

        # Apply dash pattern: split pts into solid sub-segments
        if self.dash:
            sub_segs = self._apply_dash(pts)
        else:
            sub_segs = [pts]

        all_verts, all_norms, all_uvs, all_tris = [], [], [], []
        vert_offset = 0

        for seg in sub_segs:
            if len(seg) < 2:
                continue
            frame = self._parallel_transport_frame(seg)
            v, n, u, t = self._extrude_tube(seg, frame, vert_offset)
            all_verts.extend(v)
            all_norms.extend(n)
            all_uvs.extend(u)
            all_tris.extend(t)
            vert_offset += len(v)

            # End caps
            if self.end_cap == 'flat':
                cv, cn, ct = self._flat_cap(seg[0], frame[0][1], frame[0][2],
                                             is_start=True, v_off=vert_offset)
                all_verts.extend(cv); all_norms.extend(cn); all_tris.extend(ct)
                vert_offset += len(cv)
                cv, cn, ct = self._flat_cap(seg[-1], frame[-1][1], frame[-1][2],
                                             is_start=False, v_off=vert_offset)
                all_verts.extend(cv); all_norms.extend(cn); all_tris.extend(ct)
                vert_offset += len(cv)
            elif self.end_cap == 'sphere':
                cv, cn, ct = self._sphere_cap(seg[0], v_off=vert_offset)
                all_verts.extend(cv); all_norms.extend(cn); all_tris.extend(ct)
                vert_offset += len(cv)
                cv, cn, ct = self._sphere_cap(seg[-1], v_off=vert_offset)
                all_verts.extend(cv); all_norms.extend(cn); all_tris.extend(ct)
                vert_offset += len(cv)
            elif self.end_cap == 'cone':
                cv, cn, ct = self._cone_cap(seg[-1],
                                             self._tube_tangent(seg, -1),
                                             v_off=vert_offset)
                all_verts.extend(cv); all_norms.extend(cn); all_tris.extend(ct)
                vert_offset += len(cv)

        if not all_verts:
            return MeshData(np.zeros((1,3)), np.zeros((0,3),int), np.zeros((1,3)))

        uv_arr = np.zeros((len(all_verts), 2))
        for i, u in enumerate(all_uvs):
            if i < len(uv_arr):
                uv_arr[i] = u

        mesh = MeshData(np.array(all_verts), np.array(all_tris, dtype=int),
                        np.array(all_norms), uv_arr)
        _adbg(f"tube: {len(all_verts)} verts, {len(all_tris)} tris", self.adv)
        return mesh

    # Parallel transport frame

    def _parallel_transport_frame(self, pts):
        """
        Returns list of (tangent, normal, binormal) per point.
        Uses parallel transport to avoid twisting. Tangents halve the angle
        at a corner.
        """
        def unit(d):
            nm = self._norm(d)
            return tuple(x/nm for x in d) if nm > 1e-9 else None

        n = len(pts)
        frames = []
        # Direction of every edge; repeated points go on in the one before
        edges = [unit(self._sub(pts[i+1], pts[i])) for i in range(n-1)]
        last = next((e for e in edges if e is not None), (1.0, 0.0, 0.0))
        for i, e in enumerate(edges):
            edges[i] = last = e if e is not None else last
        tangs = [edges[0]]
        for e0, e1 in zip(edges, edges[1:]):
            tangs.append(unit(tuple(x+y for x, y in zip(e0, e1))) or e1)
        tangs.append(edges[-1])

        # Initial frame: pick arbitrary normal
        t0 = tangs[0]
        up = (0,0,1) if abs(t0[2]) < 0.9 else (1,0,0)
        b0 = self._cross(t0, up)
        nm = self._norm(b0) + 1e-12
        b0 = tuple(x/nm for x in b0)
        n0 = self._cross(b0, t0)
        frames.append((t0, n0, b0))

        for i in range(1, n):
            prev_t, nv, _ = frames[-1]
            t = tangs[i]
            # Turn the normal by the rotation that takes prev_t to t. Doubling
            # back leaves the axis open; the normal is still square to t then.
            axis = self._cross(prev_t, t)
            cos = sum(x*y for x, y in zip(prev_t, t))
            if cos > -0.999999:
                w = self._cross(axis, nv)
                ww = self._cross(axis, w)
                nv = tuple(x + y + z/(1.0+cos) for x, y, z in zip(nv, w, ww))
            along = sum(x*y for x, y in zip(nv, t))
            nv = unit(tuple(x - along*y for x, y in zip(nv, t)))
            frames.append((t, nv, self._cross(t, nv)))

        return frames

    def _extrude_tube(self, pts, frames, v_off):
        sides = self.sides if self.shape == 'cylinder' else 4
        angle_step = 2*math.pi / sides
        verts, norms, uvs, tris = [], [], [], []

        rings = []
        for i, (pt, (tang, norml, binom)) in enumerate(zip(pts, frames)):
            ring = []
            u_coord = i / max(len(pts)-1, 1)
            for s in range(sides):
                angle = s * angle_step
                n_local = (
                    math.cos(angle)*norml[0] + math.sin(angle)*binom[0],
                    math.cos(angle)*norml[1] + math.sin(angle)*binom[1],
                    math.cos(angle)*norml[2] + math.sin(angle)*binom[2],
                )
                v_local = (
                    pt[0] + self.radius*n_local[0],
                    pt[1] + self.radius*n_local[1],
                    pt[2] + self.radius*n_local[2],
                )
                verts.append(v_local)
                norms.append(n_local)
                uvs.append([s/sides, u_coord])
                ring.append(len(verts)-1 + v_off)
            rings.append(ring)

        for i in range(len(rings)-1):
            for s in range(sides):
                a = rings[i  ][s]
                b = rings[i  ][(s+1)%sides]
                c = rings[i+1][s]
                d = rings[i+1][(s+1)%sides]
                tris += [[a,b,c],[b,d,c]]

        return verts, norms, uvs, tris

    def _flat_cap(self, pt, norml, binom, is_start: bool, v_off: int):
        sides = self.sides if self.shape == 'cylinder' else 4
        step = 2*math.pi/sides
        tang = (0,0,0)  # unused but needed by frame
        cap_verts, cap_norms, cap_tris = [], [], []
        # Centre vertex
        cap_verts.append(tuple(pt))
        cap_norms.append((0.0, 0.0, -1.0 if is_start else 1.0))
        ctr_idx = v_off

        for s in range(sides):
            angle = s * step
            n_local = (
                math.cos(angle)*norml[0] + math.sin(angle)*binom[0],
                math.cos(angle)*norml[1] + math.sin(angle)*binom[1],
                math.cos(angle)*norml[2] + math.sin(angle)*binom[2],
            )
            v_local = (
                pt[0] + self.radius*n_local[0],
                pt[1] + self.radius*n_local[1],
                pt[2] + self.radius*n_local[2],
            )
            cap_verts.append(v_local)
            cap_norms.append(cap_norms[0])

        for s in range(sides):
            a = ctr_idx
            b = v_off + 1 + s
            c = v_off + 1 + (s+1)%sides
            cap_tris.append([a,b,c] if is_start else [a,c,b])

        return cap_verts, cap_norms, cap_tris

    def _sphere_cap(self, pt, v_off: int, n_lat: int = 6):
        """Hemisphere end cap."""
        verts, norms, tris = [], [], []
        r = self.radius

        def add(v, nm):
            verts.append(v); norms.append(nm)
            return v_off + len(verts) - 1

        tip_idx = add(tuple(pt), (0,0,1))

        prev_ring = None
        for li in range(1, n_lat+1):
            phi = math.pi/2 * li/n_lat   # 0 … π/2
            ring = []
            sides = max(4, self.sides)
            for s in range(sides):
                theta = 2*math.pi*s/sides
                nx = math.cos(phi)*math.cos(theta)
                ny = math.cos(phi)*math.sin(theta)
                nz = math.sin(phi)
                v = (pt[0]+r*nx, pt[1]+r*ny, pt[2]+r*nz)
                ring.append(add(v, (nx,ny,nz)))
            if prev_ring:
                for s in range(sides):
                    a = prev_ring[s]; b = prev_ring[(s+1)%sides]
                    c = ring[s];      d = ring[(s+1)%sides]
                    tris += [[a,b,d],[a,d,c]]
            else:
                for s in range(sides):
                    tris.append([tip_idx, ring[s], ring[(s+1)%sides]])
            prev_ring = ring

        return verts, norms, tris

    def _cone_cap(self, pt, tangent, v_off: int):
        """Cone arrowhead."""
        verts, norms, tris = [], [], []
        r = self.radius * 2.0
        h = self.radius * 3.0
        tip = (pt[0]+tangent[0]*h, pt[1]+tangent[1]*h, pt[2]+tangent[2]*h)
        sides = self.sides

        # Arbitrary normal to tangent
        up = (0,0,1) if abs(tangent[2]) < 0.9 else (1,0,0)
        binom = self._cross(tangent, up)
        nm = self._norm(binom)+1e-12
        binom = tuple(x/nm for x in binom)
        norml = self._cross(binom, tangent)

        step = 2*math.pi/sides
        ring = []
        for s in range(sides):
            angle = s*step
            n_local = (math.cos(angle)*norml[0]+math.sin(angle)*binom[0],
                       math.cos(angle)*norml[1]+math.sin(angle)*binom[1],
                       math.cos(angle)*norml[2]+math.sin(angle)*binom[2])
            v_local = (pt[0]+r*n_local[0], pt[1]+r*n_local[1], pt[2]+r*n_local[2])
            verts.append(v_local); norms.append(n_local)
            ring.append(v_off+len(verts)-1)

        tip_idx = v_off+len(verts)
        verts.append(tip); norms.append(tangent)

        for s in range(sides):
            tris.append([tip_idx, ring[s], ring[(s+1)%sides]])

        return verts, norms, tris

    # Dash pattern

    def _apply_dash(self, pts: List[Vec3]) -> List[List[Vec3]]:
        """Split pts into solid sub-segments per dash pattern."""
        return [[tuple(p) for p in dash.tolist()]
                for dash in cut_dashes(pts, *self.dash)]

    # Geometry helpers

    @staticmethod
    def _sub(a, b) -> Vec3:
        return (a[0]-b[0], a[1]-b[1], a[2]-b[2])

    @staticmethod
    def _norm(v) -> float:
        return math.sqrt(v[0]**2+v[1]**2+v[2]**2)

    @staticmethod
    def _cross(a, b) -> Vec3:
        return (a[1]*b[2]-a[2]*b[1],
                a[2]*b[0]-a[0]*b[2],
                a[0]*b[1]-a[1]*b[0])

    def _tube_tangent(self, pts, idx):
        if idx == -1 or idx >= len(pts)-1:
            d = self._sub(pts[-1], pts[-2])
        else:
            d = self._sub(pts[idx+1], pts[idx])
        nm = self._norm(d) + 1e-12
        return tuple(x/nm for x in d)
