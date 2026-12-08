"""
ue_math_examples.py — Comprehensive Test Suite for UE Math Plotter
==================================================================

Tests EVERY combination of:
  - 2D plot types (explicit, implicit, contour, heatmap, scatter, band)
  - 3D surfaces (explicit, parametric, wireframe, colormap, isosurface)
  - 3D curves (parametric, streamlines)
  - Intersection & Riemann surfaces
  - Domain coloring
  - Vector fields
  - Geometric Algebra (VGA, PGA, CGA, rotors, meet, join, spread)
  - nD spread engine
  - All three APIs: matplotlib, seaborn/plotly style, ggplot style
  - All LineStyle options: shapes, dash patterns, end caps, opacity
  - Grid modes: 2D and 3D
  - Advanced debug and basic debug modes
  - Examples ported from swaptube (fractals, double pendulum, surfaces)

Run standalone (offline, no Unreal required):
    python ue_math/ue_math_examples.py

Spawn a swaptube example (PIE console):
    from ue_math.ue_math_examples import spawn_swaptube
    spawn_swaptube('mandelbulb', location=FVector(0, 0, 300))

All output is to stdout. No Unreal actors are spawned in offline mode —
you will see [Plotter] and [Plotter++] log lines confirming every code path.
"""

from __future__ import annotations

import math
import sys
import traceback
from typing import List

# Try to import dependencies
try:
    import numpy as np
    NUMPY_OK = True
except ImportError:
    print("ERROR: numpy is required.  pip install numpy")
    sys.exit(1)

# Adjust import path if running directly
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from ue_math.ue_math_core import (
        GABackend, KINGDON_AVAILABLE, SYMPY_AVAILABLE,
        CurvePoint, CurveSegment, MeshData,
        SurfaceSampler, AdaptiveSubdivider, TubeMeshBuilder,
    )
    from ue_math.ue_math_plotter import (
        MathPlotter, PlotBounds, LineStyle, create_plotter,
    )
    import ue_math.ue_math_color as umc
    IMPORTS_OK = True
except ImportError as e:
    print(f"ERROR importing modules: {e}")
    traceback.print_exc()
    sys.exit(1)

# Optional kingdon for GA tests
try:
    from kingdon import Algebra
    KINGDON_OK = True
except ImportError:
    KINGDON_OK = False
    print("[examples] kingdon not installed — GA tests will use mock multivectors")

# Optional sympy for symbolic tests
try:
    import sympy as sp
    SYMPY_OK = True
except ImportError:
    SYMPY_OK = False
    print("[examples] sympy not installed — symbolic tests will be skipped")


# TEST RUNNER

_PASS = 0
_FAIL = 0
_TIMINGS = []   # (label, seconds, ok) in run order

def _run(label: str, fn):
    global _PASS, _FAIL
    import time
    print(f"\n{'='*60}")
    print(f"  TEST: {label}")
    print(f"{'='*60}")
    t0 = time.perf_counter()
    try:
        fn()
        secs = time.perf_counter() - t0
        print(f"  [OK] {label}  ({secs:.2f}s)")
        _PASS += 1
        _TIMINGS.append((label, secs, True))
    except Exception as e:
        secs = time.perf_counter() - t0
        print(f"  [FAIL] {label}: {e}  ({secs:.2f}s)")
        traceback.print_exc()
        _FAIL += 1
        _TIMINGS.append((label, secs, False))


def _print_timings(top=None):
    """Print the tests run so far, slowest first, with their share of the total."""
    total = sum(s for _, s, _ in _TIMINGS) or 1e-9
    rows = sorted(_TIMINGS, key=lambda r: -r[1])[:top]
    print(f"\n  Slowest tests (total {total:.2f}s):")
    print(f"  {'elapsed':>8}  {'share':>6}  test")
    for label, secs, ok in rows:
        flag = '' if ok else '  [FAIL]'
        print(f"  {secs:7.2f}s  {100 * secs / total:5.1f}%  {label}{flag}")


def _make(mode='2d',
          debug=True,
          advanced_debug=True,
          x=(-5,5), y=(-5,5), z=(-5,5),
          orientation='default') -> MathPlotter:
    """Create a test plotter (offline mode)."""
    p = create_plotter(
        world = None,   # offline — no UE
        x_range = x,
        y_range = y,
        z_range = z,
        debug = debug,
        advanced_debug = advanced_debug,
        orientation = orientation,
    )
    return p


# SECTION 1 — 2D PLOTS

def test_explicit_2d():
    """y = f(x) with various styles."""
    p = _make()
    p.grid(True, spacing=1.0, mode='2d')
    p.xlabel('x').ylabel('f(x)').title('2D Explicit Curves')

    # Matplotlib style
    p.plot(lambda x: math.sin(x),
           color=(0.2,0.8,0.4,1.0), label='sin(x)')
    p.plot(lambda x: math.cos(x),
           color=(0.9,0.3,0.2,1.0), dash_pattern=(0.3,0.15))
    p.plot(lambda x: x**2 / 5,
           color=(0.2,0.5,1.0,1.0), end_cap='sphere')
    p.plot(lambda x: math.tan(x),
           color=(0.9,0.7,0.2,1.0))   # discontinuities handled by adaptive
    p.show()


def test_explicit_2d_ggplot():
    """Same plots via ggplot API."""
    p = _make()
    p.labs(title='2D ggplot style', x='x', y='y')
    p.aes(color=(0.7,0.2,0.9,1.0), shape='square_tube').geom_line(lambda x: math.sin(2*x))
    p.aes(color=(0.2,0.9,0.5,1.0), end_cap='cone').geom_line(lambda x: x/3)
    p.show()


def test_implicit_contour_heatmap():
    """Implicit curves, contours, and heatmaps."""
    p = _make()

    # Implicit F(x,y)=0
    p.implicit(lambda x,y: x**2+y**2-9,   # circle r=3
               color=(1.0,0.4,0.1,1.0))
    p.implicit(lambda x,y: x**2/4+y**2-1, # ellipse
               color=(0.3,0.8,0.9,1.0))

    # Contour lines of z=f(x,y) at multiple levels
    p.contour(lambda x,y: math.sin(x)*math.cos(y),
              levels=[-0.8,-0.4,0.0,0.4,0.8],
              color=(0.9,0.9,0.2,1.0))

    # Heatmap
    p.heatmap(lambda x,y: math.exp(-(x**2+y**2)/4),
              resolution=32)

    p.show()


def test_scatter():
    """Scatter plot of 2D and 3D points."""
    import random; random.seed(42)
    p = _make()

    pts_2d = [(random.uniform(-4,4), random.uniform(-4,4)) for _ in range(30)]
    pts_3d = [(random.uniform(-4,4), random.uniform(-4,4),
               random.uniform(-4,4)) for _ in range(20)]

    p.scatter(pts_2d, color=(0.3,0.8,1.0,1.0))
    p.scatter(pts_3d, color=(1.0,0.5,0.2,1.0))
    p.show()


def test_band():
    """Band / ribbon between two curves."""
    p = _make()
    p.band(lambda x: math.sin(x)-0.5,
           lambda x: math.sin(x)+0.5,
           color=(0.4,0.7,1.0,1.0), opacity=0.6)
    p.band(lambda x: -abs(x)/5,
           lambda x:  abs(x)/5,
           color=(1.0,0.4,0.2,1.0), opacity=0.5)
    p.show()


def test_line_and_vector_2d():
    """Straight lines and 2D vectors."""
    p = _make()
    p.line((-4,-4), (4,4),  color=(0.9,0.2,0.2,1.0))
    p.line((-4, 4), (4,-4), color=(0.2,0.9,0.2,1.0))
    p.vector((2,3), origin=(0,0), color=(1.0,0.8,0.2,1.0))
    p.vector((-3,2), origin=(1,-1), color=(0.2,0.6,1.0,1.0))
    p.show()


# Orange, dim to bright: the bifurcation -> Mandelbrot video's colours
_ORANGES = ['#a53e02', '#e96f09', '#fcc7b1']
_SET_ORANGE = '#e96f09'


def nested_sine(depth: int):
    """sin(x sin(x sin(... sin(x)))) with *depth* sines."""
    def f(x):
        y = math.sin(x)
        for _ in range(depth - 1):
            y = math.sin(x * y)
        return y
    return f


def _orange(k: int, depth: int) -> tuple:
    """Linear RGBA of curve k of *depth*: the deeper, the brighter, so
    what the curves settle on (the bifurcation diagram) glows most."""
    rgb = umc.colormap(_ORANGES)((k - 1) / max(depth - 1, 1))
    return tuple(float(c) for c in rgb) + (1.0,)


class SineFamily:
    """
    Orbits y_k of y -> sin(lam*y) from y_0 = 1, for complex lam (arrays).

    With w = lam*y this is w -> lam*sin(w) started at lam, its critical
    value: the sine family's counterpart of z -> z^2 + c from 0. So lam's
    orbit stays bounded exactly when lam is in the family's "Mandelbrot
    set", and on the real axis y_k(x) is the curve nested_sine(k)(x). An
    orbit has escaped once |Im(lam*y)| > *escape*: sin grows like
    e^|Im| / 2 from there.
    """

    def __init__(self, steps: int = 200, escape: float = 20.0):
        self.steps, self.escape = steps, escape
        self._cache = {}

    def orbit(self, re, im, keep: int):
        """(y_1..y_keep, escaped_at) for lam = re + i*im. y_k is NaN once
        escaped; escaped_at is the step it escaped at (steps + 1: never)."""
        re, im = np.broadcast_arrays(np.asarray(re, float), np.asarray(im, float))
        # The same grid comes back for every surface and each redraw
        key = (keep, re.size, re.min(), re.max(), im.min(), im.max())
        if key not in self._cache:
            lam = (re + 1j * im).ravel()
            y = np.ones_like(lam)
            at = np.full(lam.shape, self.steps + 1)
            ys = []
            with np.errstate(all='ignore'):
                for k in range(1, self.steps + 1):
                    w = lam * y
                    at[(np.abs(w.imag) > self.escape) & (at > self.steps)] = k
                    alive = at > self.steps
                    y = np.where(alive, np.sin(np.where(alive, w, 0)), np.nan)
                    if k <= keep:
                        ys.append(y)
            if len(self._cache) >= 4:
                self._cache.clear()
            self._cache[key] = (ys, at)
        ys, at = self._cache[key]
        return [y.reshape(re.shape) for y in ys], at.reshape(re.shape)


def test_nested_sine_bifurcation(depth: int = 18, interval: float = 0.5,
                                 continuation: bool = True):
    """
    An animation on a wall facing you, played by clicking the sphere at
    its lower left (in the world; offline it all runs at once):

    sin(x), then sin(x sin(x)) on top, ... up to *depth* sines in orange,
    dim to bright, *interval* seconds apart. Curve k is the k-th step of
    y -> sin(x*y) from y = 1, so together they draw that map's bifurcation
    diagram: one value for 1 < x < 2.26, two from 2.26, four from 2.62,
    chaos from about 2.7 to 4.6 (with a gap near 3.6). Even sampling, as
    adaptive sampling would need ~2.7 million points for the chaotic part.

    Then (continuation) the bifurcation diagram -> Mandelbrot set story of
    the video, for complex x (see SineFamily), in the plot's third axis:
      1. the plane of complex x appears below the curves: orange where x's
         orbit never escapes (the set), black where it does, glowing
         faintly the later it escapes
      2. a turn shows it, standing behind the diagram. The set's bulbs sit
         where the curves bifurcate (1, 2.26, 2.62, 4.6) and its needle
         runs through the chaotic band, as the Mandelbrot set's do under
         the logistic map's.
      3. a second turn flattens it: the set faces you, the diagram is edge
         on, a line along its real axis
      4. each curve rises out of it into the surface Re y_k(x + i t) over
         the set, one at a time in the curve's colour; its edge at t = 0
         is the curve
      5. a slow turn round shows the 3D shape, like the video's orbits
    """
    span = (-1.5, 1.5)
    # x right, y up, Im x away from you (seen along +X, as manim's scenes)
    p = _make(x=(-1.5, 5.5), y=span, z=span, orientation='wall_graph')
    p.grid(True, spacing=0.5, mode='2d')
    p.labs(title='sin(x sin(x sin(... sin(x))))', x='x', y='y',
           z='Im x' if continuation else '')
    # sin(x) first, then one more sine each step
    for k in range(1, depth + 1):
        p.plot(nested_sine(k), n=1500, adaptive=False,
               color=_orange(k, depth), linewidth=0.005, circle_res=6)
    steps = [('reveal', depth)]

    if continuation:
        family = SineFamily()
        orange = np.array(umc.hex_to_linear(_SET_ORANGE))
        first = 3       # the earliest any orbit in this plane escapes

        def set_color(u, v):
            """Linear RGB: orange on the set; outside black, with a glow
            that is brighter the longer the orbit took to escape."""
            _, at = family.orbit(u, v, 0)
            late = np.log(np.clip(at, first, family.steps) / first) \
                / math.log(family.steps / first)
            k = np.where(at > family.steps, 1.0, 0.35 * late ** 2)
            rgb = k[..., None] * orange
            return rgb[..., 0], rgb[..., 1], rgb[..., 2]

        # Odd sizes: a row of samples on the real axis, where the curves are
        p.parametric_surface(lambda u, v: u, lambda u, v: span[0], lambda u, v: v,
                             u_range=p.bounds.x_range, v_range=span,
                             resolution=257, color_fn=set_color)

        def surface(k):
            def re_y(u, v):
                ys, at = family.orbit(u, v, depth)
                y = ys[k - 1].real
                return np.where((at > family.steps) & (np.abs(y) <= span[1]), y, np.nan)
            return re_y

        for k in range(1, depth + 1):
            p.parametric_surface(lambda u, v: u, surface(k), lambda u, v: v,
                                 u_range=p.bounds.x_range, v_range=span,
                                 resolution=161, color=_orange(k, depth),
                                 opacity=0.35)
        # About x, negative: the top of the diagram tips towards you and the
        # plane below it swings up behind it, ending as a backdrop
        steps += [('pause', 1.0), ('reveal', 1),              # 1
                  ('turn', 'x', -55, 3.0), ('pause', 1.5),    # 2
                  ('turn', 'x', -35, 2.0), ('pause', 1.5),    # 3
                  ('reveal', depth),                          # 4
                  ('turn', 'y', 360, 24.0)]                   # 5
    p.animate(interval, steps, button=True)
    return p


# SECTION 2 — 3D SURFACES (focus area)

def test_explicit_surface_3d():
    """z = f(x,y) — multiple surfaces."""
    p = _make(x=(-4,4), y=(-4,4), z=(-3,3))
    p.grid(True, mode='3d')
    p.xlabel('x').ylabel('y').zlabel('z').title('3D Explicit Surfaces')

    # Primary surface
    p.plot3d(lambda x,y: math.sin(math.sqrt(x**2+y**2)+1e-9) /
                          (math.sqrt(x**2+y**2)+1e-9),
             resolution=48, color=(0.2,0.6,1.0,1.0), opacity=0.9)

    # Second surface (Monkey saddle)
    p.plot3d(lambda x,y: (x**3 - 3*x*y**2) / 20,
             resolution=40, color=(1.0,0.4,0.2,1.0), opacity=0.8)

    p.show()


def test_parametric_surface():
    """Parametric (u,v) → (x,y,z) surfaces."""
    p = _make()

    # Torus
    R, r = 3.0, 1.0
    p.parametric_surface(
        lambda u,v: (R+r*math.cos(v))*math.cos(u),
        lambda u,v: (R+r*math.cos(v))*math.sin(u),
        lambda u,v: r*math.sin(v),
        u_range=(0, 2*math.pi),
        v_range=(0, 2*math.pi),
        resolution=40,
        color=(0.8,0.3,0.9,1.0), opacity=0.85)

    # Möbius strip
    p.parametric_surface(
        lambda u,v: (2+v/2*math.cos(u/2))*math.cos(u),
        lambda u,v: (2+v/2*math.cos(u/2))*math.sin(u),
        lambda u,v: v/2*math.sin(u/2),
        u_range=(0, 2*math.pi),
        v_range=(-1, 1),
        resolution=40,
        color=(0.2,0.9,0.6,1.0), opacity=0.8)

    p.show()


def test_parametric_curve3d():
    """3D parametric curves with various styles."""
    p = _make()

    # Helix
    p.plot_curve3d(
        lambda t: 3*math.cos(t),
        lambda t: 3*math.sin(t),
        lambda t: t/2,
        t_range=(0, 4*math.pi),
        color=(0.2,0.8,0.4,1.0), end_cap='sphere')

    # Trefoil knot
    p.plot_curve3d(
        lambda t: math.sin(t)+2*math.sin(2*t),
        lambda t: math.cos(t)-2*math.cos(2*t),
        lambda t: -math.sin(3*t),
        t_range=(0, 2*math.pi),
        color=(1.0,0.4,0.2,1.0), dash_pattern=(0.2,0.1))

    # Lissajous 3D
    p.plot_curve3d(
        lambda t: 3*math.sin(3*t+0.3),
        lambda t: 3*math.sin(2*t),
        lambda t: 3*math.cos(5*t),
        t_range=(0, 2*math.pi),
        color=(0.7,0.2,0.9,1.0), shape='square_tube')

    # Viviani curve
    p.plot_curve3d(
        lambda t: 1+math.cos(t),
        lambda t: math.sin(t),
        lambda t: 2*math.sin(t/2),
        t_range=(0, 4*math.pi),
        color=(0.9,0.8,0.2,1.0), end_cap='cone')

    p.show()


def test_wireframe():
    """Wireframe surfaces."""
    p = _make()

    p.wireframe(lambda x,y: math.cos(x)*math.sin(y),
                resolution=20,
                color=(0.5,0.9,0.9,1.0))

    p.wireframe(lambda x,y: (x**2-y**2)/5,
                resolution=16,
                color=(0.9,0.5,0.2,1.0), shape='square_tube')

    p.show()


def test_isosurface():
    """Marching cubes isosurface extraction."""
    p = _make(x=(-3,3), y=(-3,3), z=(-3,3))

    # Sphere
    p.isosurface(lambda x,y,z: x**2+y**2+z**2,
                 iso_value=4.0,
                 resolution=24,
                 color=(0.2,0.5,1.0,1.0), opacity=0.7)

    # Gyroid (minimal surface)
    p.isosurface(
        lambda x,y,z: (math.sin(x)*math.cos(y) +
                        math.sin(y)*math.cos(z) +
                        math.sin(z)*math.cos(x)),
        iso_value=0.0,
        resolution=20,
        color=(0.9,0.3,0.6,1.0), opacity=0.75)

    p.show()


def test_isosurface_watertight():
    """Every edge of a closed isosurface joins exactly two triangles, in
    opposite directions, and the triangles face outwards."""
    from ue_math.ue_math_core import MarchingCubes
    shapes = {
        'sphere': lambda x,y,z: x*x + y*y + z*z - 1.5**2,
        'torus':  lambda x,y,z: (np.sqrt(x*x + y*y) - 1.2)**2 + z*z - 0.25,
        # touching blobs: hits the ambiguous cube configurations
        'blobs':  lambda x,y,z: 0.6 - (np.sin(5*x)*np.sin(5*y)*np.sin(5*z)
                                       - 0.1*(x*x + y*y + z*z)**2 + 0.5),
    }
    for name, fn in shapes.items():
        p = _make(x=(-2,2), y=(-2,2), z=(-2,2))
        p.isosurface(fn, resolution=30)
        p.show()

        mesh = MarchingCubes(x_range=(-2,2), y_range=(-2,2), z_range=(-2,2),
                             resolution=30).extract(fn)
        t = mesh.indices
        directed = np.concatenate([t[:, [0,1]], t[:, [1,2]], t[:, [2,0]]])
        seen = {tuple(d) for d in directed.tolist()}
        assert len(seen) == len(directed), f'{name}: edge used twice'
        holes = sum((b, a) not in seen for a, b in seen)
        assert holes == 0, f'{name}: {holes} open edges'
        v = mesh.vertices
        volume = np.einsum('ij,ij->i', v[t[:, 0]],
                           np.cross(v[t[:, 1]], v[t[:, 2]])).sum() / 6
        assert volume > 0, f'{name}: inside out'


def test_colormap_surface():
    """Colourmap surface (z value → colour)."""
    p = _make()
    p.colormap_surface(lambda x,y: math.sin(x)*math.cos(y),
                       resolution=48, colormap='viridis')
    p.show()


def test_color_functions():
    """Colour independent of shape: scalar, cyclic and complex color_fn."""
    p = _make()
    p.plot3d(lambda x,y: math.sin(x)*math.cos(y), resolution=48,
             color_fn='atan2(y,x)', colormap='phase')
    p.parametric_surface(
        lambda u,v: 1.5*math.cos(u)*math.sin(v),
        lambda u,v: 1.5*math.sin(u)*math.sin(v),
        lambda u,v: 1.5*math.cos(v) + 3.5,
        u_range=(0, 2*math.pi), v_range=(0, math.pi), resolution=32,
        color_fn='sin(4*u)*sin(4*v)', colormap='coolwarm')
    p.show()
    # |f| as height, f itself (a complex number) as colour
    p2 = _make(x=(-2,2), y=(-2,2))
    f = lambda x,y: ((x+1j*y)**2 - 1) / ((x+1j*y)**2 + 1.2)
    p2.plot3d(lambda x,y: min(3.0, abs(f(x,y))), resolution=64, color_fn=f)
    p2.show()


def test_recolor():
    """Change colours after show() without re-plotting."""
    p = _make()
    p.colormap_surface(lambda x,y: math.sin(x)+math.cos(y), resolution=32)
    p.show()
    p.recolor('sin(3*x)*sin(3*y)', 'plasma')
    p.recolor(reset=True)


def test_riemann_surfaces():
    """All four Riemann surface types."""
    p = _make(x=(-4,4), y=(-4,4), z=(-4,4))

    # Each at a different x-offset via explicit origin manipulation
    # (In Unreal use multiple plotters at different origins)
    p.riemann_surface('sqrt', r_range=(0.05,2.5), resolution=48,
                      sheet_gap=0.4)
    p.show()

    p2 = _make()
    p2.riemann_surface('log', n_sheets=4, r_range=(0.1,2.5), resolution=40)
    p2.show()

    p3 = _make()
    p3.riemann_surface('cbrt', r_range=(0.05,2.5), resolution=48)
    p3.show()

    p4 = _make()
    p4.riemann_surface('pow', p=2, q=3, r_range=(0.1,2.5), resolution=40)
    p4.show()


def test_intersection():
    """Intersection curves / surfaces."""
    p = _make()

    # 2D: circle ∩ ellipse
    p.intersection(lambda x,y: x**2+y**2-9,
                   lambda x,y: x**2/4+y**2-1,
                   mode='2d',
                   color=(1.0,0.8,0.2,1.0))
    p.show()

    # 3D: sphere ∩ plane (intersection surface mesh)
    p2 = _make(x=(-3,3), y=(-3,3), z=(-3,3))
    p2.intersection(lambda x,y,z: x**2+y**2+z**2,
                    lambda x,y,z: 4.0 + z*0,   # constant sphere = 4
                    mode='3d',
                    resolution=20,
                    color=(0.3,0.8,0.9,1.0), opacity=0.7)
    p2.show()


def test_domain_color():
    """Domain coloring of complex functions."""
    p = _make()

    p.domain_color(lambda z: z**2,        resolution=64)
    p.show()

    p2 = _make()    # its own plot: both images would share one plane
    p2.domain_color(lambda z: (z**2-1)/(z**2+1), resolution=64)
    p2.show()


# SECTION 3 — VECTOR FIELDS & STREAMLINES

def test_vector_field_2d():
    p = _make()
    p.vector_field(lambda x,y: (-y, x),
                   density=10, normalize=True, mode='2d',
                   color=(0.9,0.5,0.2,1.0))
    p.show()


def test_vector_field_3d():
    p = _make(x=(-3,3), y=(-3,3), z=(-3,3))
    p.vector_field(lambda x,y,z: (-y, x, math.sin(z)),
                   density=6, normalize=True, mode='3d',
                   color=(0.3,0.8,0.5,1.0))
    p.show()


def test_streamlines():
    p = _make()
    F = lambda x,y: (-y+x*(1-x**2-y**2), x+y*(1-x**2-y**2))

    seeds = [(1.5, 0), (0, 1.5), (-1.5, 0), (0, -1.5),
             (0.5, 0), (2.5, 0)]
    for seed in seeds:
        p.streamline(F, seed=seed, step=0.02, max_steps=300,
                     mode='2d', color=(0.2,0.7,1.0,1.0))
    p.show()


def test_streamlines_3d():
    p = _make(x=(-3,3), y=(-3,3), z=(-3,3))
    F3 = lambda x,y,z: (y-x, -x-y, math.cos(z))
    p.streamline(F3, seed=(1,0,0), step=0.04, max_steps=200,
                 mode='3d', color=(1.0,0.5,0.2,1.0))
    p.show()


# SECTION 4 — LINESTYLE COMBINATIONS

def test_all_linestyles():
    """Test every linewidth_mode, end_cap, shape, dash combination."""
    p = _make()

    f = lambda x: math.sin(x)

    # End caps
    for i, cap in enumerate(['flat','none','sphere','cone']):
        p.plot(f, x_range=(-math.pi, math.pi),
               color=_PALETTE[i], end_cap=cap,
               linewidth=0.03, label=f'end={cap}')

    p.show()

    # Shapes
    p2 = _make()
    for i, shape in enumerate(['cylinder','square_tube']):
        p2.plot(lambda x: math.cos(x),
                shape=shape, color=_PALETTE[i+2], linewidth=0.04)
    p2.show()

    # Dash patterns
    p3 = _make()
    dashes = [None, (0.3,0.1), (0.1,0.1), (0.5,0.2)]
    for i, dp in enumerate(dashes):
        p3.plot(lambda x: math.sin(x+i*0.5),
                dash_pattern=dp, color=_PALETTE[i], linewidth=0.025)
    p3.show()

    # Opacity gradient
    p4 = _make()
    for i in range(5):
        op = 0.2 + i*0.2
        p4.plot3d(lambda x,y,op=op: math.sin(x)*math.cos(y)*op,
                  opacity=op, color=_PALETTE[i])
    p4.show()


_PALETTE = [
    (0.2,0.6,1.0,1.0),(1.0,0.4,0.1,1.0),(0.2,0.8,0.3,1.0),
    (0.9,0.2,0.3,1.0),(0.7,0.4,0.9,1.0),(0.9,0.8,0.2,1.0),
    (0.3,0.9,0.9,1.0),(0.9,0.5,0.7,1.0),
]


# SECTION 5 — SYMBOLIC (SymPy)

def test_sympy_expressions():
    if not SYMPY_OK:
        print("  [SKIP] sympy not installed")
        return

    import sympy as sp
    x, y, z_sym = sp.Symbol('x'), sp.Symbol('y'), sp.Symbol('z')

    p = _make()

    # 2D
    p.plot(sp.sin(x) + sp.cos(2*x))
    p.implicit(x**2 + y**2 - sp.Integer(9))

    # 3D surface from SymPy expr
    p.plot3d(sp.sin(x) * sp.cos(y), resolution=32)

    p.show()
    print("  sympy: compiled and queued OK")


# SECTION 6 — GEOMETRIC ALGEBRA

def _make_mock_mv(grade: int):
    """Create a minimal mock multivector when kingdon is unavailable."""
    class MockMV:
        def __init__(self, g): self._grade = g
        def grade(self): return self._grade
        def __str__(self):
            labels = {0:'1', 1:'e1+2*e2+1*e3',
                      2:'3*e12+1*e23', 3:'2*e123', 4:'e0123'}
            return labels.get(self._grade, '0')
        # Grade-1 coefficients
        e1 = 1.0; e2 = 2.0; e3 = 1.0
        # Grade-2
        e12 = 3.0; e23 = 1.0; e13 = 0.5
        e = 1.0  # scalar part
        def vee(self, other):  return MockMV(1)
        def __xor__(self, o):  return MockMV(2)
    return MockMV(grade)


def test_ga_scalar():
    p = _make()
    mv = _make_mock_mv(0)
    p.ga_primitive(mv, origin=(0,0,0), scale=1.0, color=(0.9,0.9,0.9,1.0))
    p.show()


def test_ga_vector():
    p = _make()
    mv = _make_mock_mv(1)
    p.ga_primitive(mv, origin=(0,0,0), scale=1.5, color=(0.2,0.8,0.4,1.0))
    p.show()


def test_ga_bivector():
    p = _make()
    mv = _make_mock_mv(2)
    p.ga_primitive(mv, origin=(0,0,0), scale=2.0, color=(0.7,0.3,1.0,1.0), opacity=0.7)
    p.show()


def test_ga_trivector():
    p = _make()
    mv = _make_mock_mv(3)
    p.ga_primitive(mv, origin=(0,0,0), scale=1.5, color=(1.0,0.6,0.2,1.0))
    p.show()


def test_ga_higher_grade():
    p = _make()
    mv = _make_mock_mv(4)
    p.ga_primitive(mv, origin=(0,0,0), scale=1.0, color=(0.5,0.9,0.9,1.0))
    p.show()


def test_ga_rotor():
    p = _make()
    mv = _make_mock_mv(1)  # the vector to rotate

    class MockRotor:
        """R = cos(π/4) + sin(π/4)*e12  (90° rotation in xy plane)"""
        e = math.cos(math.pi/4)    # scalar part
        e12 = math.sin(math.pi/4)  # e12 bivector
        e23 = 0.0; e13 = 0.0
        def grade(self): return 2
        def __str__(self): return f"{self.e} + {self.e12}*e12"

    R = MockRotor()
    p.ga_rotor(R, mv, origin=(0,0,0), scale=2.0,
               color=(0.9,0.5,0.2,1.0), steps=16)
    p.show()


def test_ga_meet_join():
    p = _make()
    mv1 = _make_mock_mv(1)
    mv2 = _make_mock_mv(2)
    p.ga_meet(mv1, mv2, origin=(-2,0,0), scale=1.5)
    p.ga_join(mv1, mv2, origin=( 2,0,0), scale=1.5)
    p.show()


def test_ga_spread():
    """Higher-grade GA multivector spread into sub-views."""
    p = _make()
    mv = _make_mock_mv(4)
    p.ga_spread(mv, origin=(0,0,0), scale=1.5, max_subviews=4)
    p.show()


def test_ga_backends():
    """Test all GA backends (VGA, PGA, CGA, STA)."""
    for backend in ['vga', 'pga', 'cga', 'sta']:
        p = create_plotter(ga_backend=backend, debug=True, advanced_debug=True)
        mv = _make_mock_mv(1)
        p.ga_primitive(mv, color=(0.2,0.8,0.6,1.0))
        p.show()
        print(f"  backend={backend} OK")


def test_ga_with_kingdon():
    """Test with real kingdon if available."""
    if not KINGDON_OK:
        print("  [SKIP] kingdon not installed")
        return

    from kingdon import Algebra
    alg = Algebra(3, 0, 0)   # VGA

    # Create grade-1 vector
    e1, e2, e3 = alg.multivector(e1=1), alg.multivector(e2=1), alg.multivector(e3=1)
    mv_vec = 2*e1 + 3*e2 + e3

    # Create grade-2 bivector
    e12 = alg.multivector(e12=1)
    mv_bv = 2*e12

    # Create rotor (rotation by 45° in xy plane)
    angle = math.pi / 4
    # R = cos(angle/2) + sin(angle/2)*e12  (using kingdon scalar)
    scalar = alg.multivector(e=math.cos(angle/2))
    bv_rot = math.sin(angle/2) * e12
    R = scalar + bv_rot

    p = create_plotter(ga_backend='vga', debug=True, advanced_debug=True)
    p.ga_primitive(mv_vec, origin=(0,0,0), scale=1.5, color=(0.2,0.8,0.4,1.0))
    p.ga_primitive(mv_bv, origin=(2,0,0), scale=1.5, color=(0.8,0.3,0.9,1.0), opacity=0.7)
    p.ga_rotor(R, mv_vec, origin=(0,0,2), scale=1.5, steps=12)
    p.show()
    print("  kingdon real algebra: OK")


# SECTION 7 — N-DIMENSIONAL SPREAD

def test_spread_4d():
    """4D function rendered as grid of 3D projections."""
    p = _make()

    def f4d(x1, x2, x3, x4):
        return math.sin(x1)*math.cos(x2) + math.sin(x3)*x4/5

    p.spread(fn = f4d,
             var_names= ['x1','x2','x3','x4'],
             var_ranges= [(-math.pi,math.pi)]*4,
             max_subplots= 6,
             resolution = 20)
    p.show()


def test_spread_5d():
    """5D function."""
    p = _make()

    def f5d(a,b,c,d,e):
        return math.sin(a+b) * math.cos(c) * (d**2+e**2) / 20

    p.spread(fn = f5d,
             var_names= list('abcde'),
             var_ranges= [(-2,2)]*5,
             max_subplots= 9,
             resolution = 16)
    p.show()


# SECTION 8 — GRID MODES

def test_grid_2d():
    p = _make()
    p.grid(True, spacing=1.0, mode='2d')
    p.plot(lambda x: math.sin(x))
    p.show()


def test_grid_3d():
    p = _make(x=(-4,4), y=(-4,4), z=(-4,4))
    p.grid(True, spacing=2.0, mode='3d')
    p.plot3d(lambda x,y: math.sin(math.sqrt(x**2+y**2+1e-9)) /
                          (math.sqrt(x**2+y**2)+1e-9),
             resolution=40)
    p.show()


# SECTION 9 — COMBINED COMPLEX SCENES

def test_combined_2d_scene():
    """Multiple 2D primitives in one scene."""
    p = _make()
    p.grid(True, spacing=1.0, mode='2d')
    p.labs(title='2D Scene', x='x', y='y')

    # Seaborn-style sequential colours
    p.plot(lambda x: math.sin(x),       color=(0.12,0.47,0.71,1.0))
    p.plot(lambda x: math.cos(x),       color=(1.0, 0.50,0.05,1.0))
    p.plot(lambda x: math.sin(2*x)/2,   color=(0.17,0.63,0.17,1.0), dash_pattern=(0.2,0.08))
    p.implicit(lambda x,y: x**2+y**2-16, color=(0.84,0.15,0.16,1.0))
    p.scatter([(3*math.cos(t),3*math.sin(t)) for t in np.linspace(0,2*math.pi,12)],
              color=(0.58,0.40,0.74,1.0))
    p.vector((0,3), color=(0.55,0.34,0.29,1.0))
    p.vector_field(lambda x,y: (math.sin(y),math.cos(x)), density=8,
                   normalize=True, color=(0.5,0.5,0.5,0.5))

    p.show()


def test_combined_3d_scene():
    """Multiple 3D primitives in one scene."""
    p = _make(x=(-4,4), y=(-4,4), z=(-4,4))
    p.grid(True, spacing=2.0, mode='3d')
    p.labs(title='3D Scene', x='x', y='y', z='z')

    # Surface
    p.plot3d(lambda x,y: math.sin(x)*math.cos(y),
             resolution=40, color=(0.2,0.6,1.0,1.0), opacity=0.8)

    # Curve on the surface
    p.plot_curve3d(
        lambda t: 3*math.cos(t),
        lambda t: 3*math.sin(t),
        lambda t: math.sin(3*math.cos(t))*math.cos(3*math.sin(t)),
        t_range=(0,2*math.pi),
        color=(1.0,0.4,0.2,1.0), end_cap='sphere')

    # Isosurface
    p.isosurface(lambda x,y,z: x**2+y**2+z**2,
                 iso_value=9, resolution=20,
                 color=(0.8,0.2,0.8,1.0), opacity=0.3)

    # Streamlines
    p.streamline(lambda x,y,z: (-y,x,math.cos(z)),
                 seed=(2,0,0), step=0.05, max_steps=200,
                 mode='3d', color=(0.9,0.8,0.2,1.0))

    # GA vector
    mv = _make_mock_mv(1)
    p.ga_primitive(mv, origin=(0,0,3), scale=1.0)

    p.show()


def test_ga_full_scene():
    """GA primitives of all grades in one scene."""
    p = _make()
    p.labs(title='Geometric Algebra — All Grades')

    offsets = [(-4,0,0), (-2,0,0), (0,0,0), (2,0,0), (4,0,0)]
    for grade, offset in enumerate(offsets):
        mv = _make_mock_mv(grade)
        p.ga_primitive(mv, origin=offset, scale=1.2,
             color=_PALETTE[grade % len(_PALETTE)])

    # Rotor
    class MockRotor:
        e=math.cos(math.pi/6); e12=math.sin(math.pi/6); e23=0.0; e13=0.0
        def grade(self): return 2
    p.ga_rotor(MockRotor(), _make_mock_mv(1),
               origin=(0,3,0), scale=1.5, steps=8)

    # Meet and join
    p.ga_meet(_make_mock_mv(1), _make_mock_mv(2), origin=(-2,3,0), scale=1.0)
    p.ga_join(_make_mock_mv(1), _make_mock_mv(2), origin=( 2,3,0), scale=1.0)

    p.show()


# SECTION 10 — DEBUG LEVEL COMPARISON

def test_debug_off():
    """No debug output."""
    p = create_plotter(debug=False, advanced_debug=False)
    p.plot(lambda x: x**2)
    p.plot3d(lambda x,y: math.sin(x+y))
    p.show()


def test_debug_basic():
    """Basic debug output only."""
    p = create_plotter(debug=True, advanced_debug=False)
    p.plot(lambda x: math.sin(x))
    p.plot3d(lambda x,y: math.cos(x)*math.sin(y))
    p.show()


def test_advanced_debug():
    """Full advanced_debug output (timing + arrays)."""
    p = create_plotter(debug=True, advanced_debug=True)
    p.plot(lambda x: math.sin(x))
    p.plot3d(lambda x,y: math.cos(x)*math.sin(y), resolution=16)
    p.plot_curve3d(
        lambda t: math.cos(t), lambda t: math.sin(t), lambda t: t/6,
        t_range=(0, 2*math.pi))
    p.isosurface(lambda x,y,z: x**2+y**2+z**2, iso_value=4,
                 resolution=12)
    p.show()


# TUBE MESH BUILDER — unit tests

def test_tube_mesh_builder():
    """Test TubeMeshBuilder directly for all cap / shape / dash combinations."""
    from ue_math.ue_math_core import TubeMeshBuilder

    p = _make()

    # Simple helix points, turned a little further for each config
    def helix(phase):
        return [(math.cos(t*0.5 + phase)*2, math.sin(t*0.5 + phase)*2, t*0.2)
                for t in np.linspace(0, 4*math.pi, 50)]

    configs = [
        dict(shape='cylinder', end_cap='flat',   dash_pattern=None),
        dict(shape='cylinder', end_cap='none',   dash_pattern=None),
        dict(shape='cylinder', end_cap='sphere', dash_pattern=None),
        dict(shape='cylinder', end_cap='cone',   dash_pattern=None),
        dict(shape='square_tube', end_cap='flat',dash_pattern=None),
        dict(shape='cylinder', end_cap='flat',   dash_pattern=(0.3,0.1)),
        dict(shape='square_tube', end_cap='sphere', dash_pattern=(0.5,0.2)),
    ]

    for i, cfg in enumerate(configs):
        builder = TubeMeshBuilder(radius=0.1, sides=8,
                                   debug=True, advanced_debug=True, **cfg)
        mesh = builder.build(helix(2*math.pi*i/len(configs)))
        assert len(mesh.vertices) > 0,   f"No verts for {cfg}"
        assert len(mesh.indices)  > 0,   f"No tris for {cfg}"
        print(f"  TubeMesh {cfg}: {len(mesh.vertices)}v {len(mesh.indices)}t OK")
        mesh.vertices *= p.bounds.units_per_uu
        p.factory.spawn_proc_mesh(mesh, _PALETTE[i % len(_PALETTE)])

    p.show()


# SECTION 11 — SWAPTUBE EXAMPLES
#
# Ported from swaptube (2swap's video renderer, public domain). Each function
# names its source file. The rendering is our own: swaptube draws pixels with
# CUDA, these build plots.
#
#     SWAPTUBE_EXAMPLES       list of (name, function)
#     function(make) -> MathPlotter, where make(x=, y=, z=, orientation=)
#                             returns an empty MathPlotter
#
# They are not in ALL_TESTS: test_spawn.test_swaptube spawns them in a row of
# their own.

PI = math.pi


# Swaptube: fractal images

# mandelbrot.cu get_mandelbrot_color: 4 colours in a loop, 15 iterations each
_MANDELBROT_STOPS = ['#ffffff', '#000088', '#000000', '#000088', '#ffffff']


def escape_time(z, c, max_iterations=200, bailout=256.0):
    """
    mandelbrot.cu: smoothed iterations of z -> z^2 + c until |z| > bailout.
    NaN where it never escapes. z and c are complex arrays of one shape.
    """
    z = np.array(z, dtype=complex).ravel()
    c = np.array(c, dtype=complex).ravel()
    out = np.full(z.shape, np.nan)
    live = np.arange(len(z))            # shrinks as points escape
    for i in range(max_iterations):
        z = z * z + c
        r = np.abs(z)
        gone = r > bailout
        out[live[gone]] = i + 1 - np.log2(np.log2(r[gone]))
        z, c, live = z[~gone], c[~gone], live[~gone]
        if not len(live):
            break
    return out


def _iterations(x, width):
    """Iterations for samples *x* of a plot that is *width* wide at first: more
    the further it is zoomed in, or there would be no detail left."""
    span = max(float(np.max(x) - np.min(x)), 1e-18)
    return int(200 + 60 * max(0.0, math.log2(width / span)))


def _palette_position(iterations):
    """Where escape_time falls in the palette loop; the set itself is black."""
    return np.where(np.isnan(iterations), 0.5, (iterations + 100.0) / 60.0 % 1.0)


def mandelbrot(make):
    """MandelbrotDemo: c varies over the plane, z starts at 0."""
    p = make(x=(-2.2, 0.8), y=(-1.5, 1.5), orientation='wall_graph')

    def f(x, y):
        return _palette_position(escape_time(
            np.zeros_like(x), x + 1j*y, _iterations(x, 3.0)))
    p.heatmap(f, resolution=400, colormap=_MANDELBROT_STOPS, vmin=0, vmax=1)
    return p.show()


def julia(make):
    """MandelbrotDemo's end state: z varies, c = 0.4 + 0.1i."""
    p = make(x=(-1.5, 1.5), y=(-1.5, 1.5), orientation='wall_graph')

    def f(x, y):
        return _palette_position(
            escape_time(x + 1j*y, np.full_like(x, 0.4 + 0.1j, dtype=complex),
                        _iterations(x, 3.0)))
    p.heatmap(f, resolution=400, colormap=_MANDELBROT_STOPS, vmin=0, vmax=1)
    return p.show()


def polynomial_roots(degree=11):
    """
    root_fractal.cu: the roots of every polynomial of *degree* whose
    coefficients are all +1 or -1. (swaptube uses Durand-Kerner; here they are
    companion-matrix eigenvalues.)
    """
    n = degree + 1
    bits = (np.arange(2 ** n)[:, None] >> np.arange(n)) & 1
    coeffs = np.where(bits, 1.0, -1.0)
    companion = np.zeros((len(coeffs), degree, degree))
    companion[:, np.arange(1, degree), np.arange(degree - 1)] = 1.0
    companion[:, :, -1] = -coeffs[:, :degree] / coeffs[:, degree:]
    return np.linalg.eigvals(companion).ravel()


def root_fractal(make):
    """RootFractalDemo: where those roots are dense."""
    half, n = 1.8, 400
    p = make(x=(-half, half), y=(-half, half), orientation='wall_graph')
    roots = polynomial_roots()
    counts = np.histogram2d(roots.imag, roots.real, bins=n,
                            range=[[-half, half], [-half, half]])[0]
    # Spread each root over its neighbours, as swaptube's soft dots do
    padded = np.pad(counts, 1)
    soft = sum(padded[1+i:n+1+i, 1+j:n+1+j] / (1 + 2*(i*i + j*j))
               for i in (-1, 0, 1) for j in (-1, 0, 1))
    density = np.log1p(soft)

    def f(x, y):
        col = np.clip(((x + half) / (2*half) * n).astype(int), 0, n - 1)
        row = np.clip(((y + half) / (2*half) * n).astype(int), 0, n - 1)
        return density[row, col]
    p.heatmap(f, resolution=n, colormap='inferno')
    return p.show()


# Swaptube: double pendulum

_G = 9.8        # arms of length 1 m and mass 1 kg


def pendulum_derivatives(s):
    """PendulumHelpers.h computeDerivatives; s = [theta1, theta2, p1, p2]."""
    th1, th2, p1, p2 = s
    cos_d, sin_d = np.cos(th1 - th2), np.sin(th1 - th2)
    k = 6.0 / (16.0 - 9.0 * cos_d * cos_d)
    d1 = k * (2.0 * p1 - 3.0 * cos_d * p2)
    d2 = k * (8.0 * p2 - 3.0 * cos_d * p1)
    coupling = d1 * d2 * sin_d
    return np.stack([d1, d2,
                     -0.5 * (3.0 * _G * np.sin(th1) + coupling),
                     -0.5 * (_G * np.sin(th2) - coupling)])


def simulate_pendulums(theta1, theta2, seconds=2.0, dt=0.01):
    """PendulumHelpers.h rk4Step from rest, for arrays of starting angles."""
    s = np.stack([theta1, theta2, np.zeros_like(theta1), np.zeros_like(theta1)])
    for _ in range(int(round(seconds / dt))):
        k1 = pendulum_derivatives(s)
        k2 = pendulum_derivatives(s + 0.5 * dt * k1)
        k3 = pendulum_derivatives(s + 0.5 * dt * k2)
        k4 = pendulum_derivatives(s + dt * k3)
        s = s + dt / 6.0 * (k1 + 2.0*k2 + 2.0*k3 + k4)
    return s


def double_pendulum(make, resolution=128):
    """
    PendulumGridScene: each point is a pendulum started at angles (x, y).
    Colour = where it is 2 s later: hue atan2(sin th2, sin th1), as
    Color.h pendulum_color.
    """
    p = make(x=(-PI, PI), y=(-PI, PI), orientation='wall_graph')

    def f(x, y):
        th1, th2, _, _ = simulate_pendulums(x, y)
        return np.sin(th1) + 1j * np.sin(th2)
    p.heatmap(f, resolution=resolution)
    return p.show()


# Swaptube: surfaces

def mandelbulb_distance(x, y, z, power=8, max_iterations=10):
    """fractal_sdf.cuh sdf::mandelbulb: estimated distance to the fractal."""
    pos = np.stack(np.broadcast_arrays(x, y, z)).astype(float)
    w, shape = pos.copy(), pos.shape[1:]
    dz, m = np.ones(shape), (w * w).sum(axis=0)
    live = np.ones(shape, dtype=bool)
    with np.errstate(all='ignore'):
        for _ in range(max_iterations):
            r = np.sqrt(m)
            b = power * np.arcsin(np.clip(w[1] / r, -1.0, 1.0))
            a = power * np.arctan2(w[2], w[0])
            new_dz = power * r ** (power - 1) * dz + 1.0
            new_w = pos + r ** power * np.stack(
                [np.cos(b) * np.cos(a), -np.sin(b), np.cos(b) * np.sin(a)])
            w = np.where(live, new_w, w)
            dz = np.where(live, new_dz, dz)
            m = np.where(live, (new_w * new_w).sum(axis=0), m)
            live = live & (m <= 256.0)
        d = 0.25 * np.log(m) * np.sqrt(m) / dz
    return np.where(np.isfinite(d), d, -0.01)   # the origin is inside


def mandelbulb(make):
    """MandelbulbDemo, as an isosurface just outside the fractal."""
    box = (-1.25, 1.25)
    p = make(x=box, y=box, z=box)
    p.isosurface(mandelbulb_distance, iso_value=0.012, resolution=56,
                 color_fn='sqrt(x*x + y*y + z*z)', colormap='magma')
    return p.show()


_GLOBE_AB = dict(u_range=(-PI, PI), v_range=(0.0, PI), resolution=64)


def globe(make):
    """Space.cpp globe(): the unit sphere, coloured as a checkered map."""
    p = make(x=(-1.2, 1.2), y=(-1.2, 1.2), z=(-1.2, 1.2))
    p.parametric_surface(lambda a, b: math.cos(a) * math.sin(b),
                         lambda a, b: math.sin(a) * math.sin(b),
                         lambda a, b: math.cos(b),
                         color_fn='sin(6*u)*sin(6*v)', colormap='coolwarm',
                         **_GLOBE_AB)
    return p.show()


def warpy_plane(make):
    """Space.cpp globe() 'warpy_plane', with its y as our height."""
    p = make(x=(-1.6, 1.6), y=(-1.2, 1.2), z=(-1.0, 1.0))
    p.parametric_surface(
        lambda a, b: a * 0.5,
        lambda a, b: b * -0.5 + PI * 0.25,
        lambda a, b: math.sin(4*a) * math.sin(4*b) * 0.2 - b * 0.2 + PI * 0.1,
        color_fn='sin(4*u)*sin(4*v)', colormap='viridis', **_GLOBE_AB)
    return p.show()


def black_hole(make, bh=0.25):
    """Space.cpp: w = 1 / (a^2 + b^2 + c^2 + bh), the c = 0 slice as a well."""
    p = make(x=(-2, 2), y=(-2, 2), z=(-4, 0))
    p.plot3d(lambda x, y: -1.0 / (x*x + y*y + bh), resolution=64,
             colormap='inferno')
    return p.show()


# Swaptube: lines and points

def pentagram(make):
    """GeometryDemo: a pentagon, its diagonals and the construction of P."""
    p = make(x=(-2.2, 2.2), y=(-2.2, 2.2), orientation='wall_graph')
    phi = (1.0 + math.sqrt(5.0)) / 2.0

    def vertex(radius, degrees):
        a = math.radians(degrees)
        return (radius * math.cos(a), radius * math.sin(a))

    def meet(p1, q1, p2, q2):
        """Where the lines p1-q1 and p2-q2 cross."""
        d1 = (q1[0] - p1[0], q1[1] - p1[1])
        d2 = (q2[0] - p2[0], q2[1] - p2[1])
        t = (((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0])
             / (d1[0] * d2[1] - d1[1] * d2[0]))
        return (p1[0] + d1[0] * t, p1[1] + d1[1] * t)

    A, B, C, D, E = (vertex(2.0, d) for d in (90, 18, -54, -126, 162))
    a, b, c, d, e = (vertex(2.0 / phi**2, t) for t in (-90, -162, 126, 54, -18))
    y, z = meet(c, e, B, C), meet(c, a, C, D)
    w = meet(y, z, C, E)
    P = meet(a, y, w, e)

    def lines(pairs, color):
        for s, t in pairs:
            p.line(s, t, color=color, linewidth=0.012)

    lines([(A, B), (B, C), (C, D), (D, E), (E, A)], '#e8e8e8')
    lines([(A, C), (C, E), (E, B), (B, D), (D, A)], '#4aa3ff')
    lines([(c, y), (c, z), (y, z), (a, y), (w, e)], '#ffb347')
    p.scatter([A, B, C, D, E], color='#e8e8e8', linewidth=0.02)
    p.scatter([a, b, c, d, e, y, z, w],
              color='#4aa3ff', linewidth=0.014)
    p.scatter([P], color='#ff4d4d', linewidth=0.03)
    return p.show()


SWAPTUBE_EXAMPLES = [
    ('mandelbrot',      mandelbrot),
    ('julia',           julia),
    ('root_fractal',    root_fractal),
    ('double_pendulum', double_pendulum),
    ('mandelbulb',      mandelbulb),
    ('globe',           globe),
    ('warpy_plane',     warpy_plane),
    ('black_hole',      black_hole),
    ('pentagram',       pentagram),
]


def plotter_factory(world=None, origin=None, size=400.0):
    """make() for the examples: the x range is always *size* UU wide, and
    the surfaces are batched into one actor ('glb' mode)."""
    def make(x=(-2, 2), y=(-2, 2), z=(-2, 2), orientation='default'):
        p = create_plotter(world=world, origin=origin,
                           x_range=x, y_range=y, z_range=z,
                           units_per_uu=size / (x[1] - x[0]),
                           orientation=orientation)
        p.mesh_mode = 'glb'
        return p
    return make


def spawn_swaptube(name, location=None, size=400.0):
    """Spawn one swaptube example by name at *location*; returns its MathPlotter."""
    from unreal_engine_tools import get_world
    return dict(SWAPTUBE_EXAMPLES)[name](plotter_factory(get_world(), location, size))


def _run_swaptube(fn):
    """Run one swaptube example offline; render errors count as failures."""
    p = fn(plotter_factory())
    if p.render_errors:
        raise RuntimeError('; '.join(p.render_errors))


# MAIN

ALL_TESTS = [
    # 2D
    ("2D Explicit Curves (matplotlib)",      test_explicit_2d),
    ("2D Explicit Curves (ggplot)",           test_explicit_2d_ggplot),
    ("Implicit / Contour / Heatmap",         test_implicit_contour_heatmap),
    ("Scatter (2D + 3D points)",             test_scatter),
    ("Band / Ribbon",                        test_band),
    ("Line + Vector 2D",                     test_line_and_vector_2d),
    ("Nested sin(x sin(...)) -> Sine Set",   test_nested_sine_bifurcation),
    # 3D surfaces
    ("Explicit 3D Surface",                  test_explicit_surface_3d),
    ("Parametric Surface (Torus, Möbius)",   test_parametric_surface),
    ("Parametric Curve 3D",                  test_parametric_curve3d),
    ("Wireframe Surface",                    test_wireframe),
    ("Isosurface (marching cubes)",          test_isosurface),
    ("Isosurface Watertight",                test_isosurface_watertight),
    ("Colourmap Surface",                    test_colormap_surface),
    ("Colour Functions",                     test_color_functions),
    ("Recolor After Show",                   test_recolor),
    ("Riemann Surfaces (all 4 types)",       test_riemann_surfaces),
    ("Intersection (2D + 3D)",              test_intersection),
    ("Domain Coloring",                      test_domain_color),
    # Vectors
    ("Vector Field 2D",                      test_vector_field_2d),
    ("Vector Field 3D",                      test_vector_field_3d),
    ("Streamlines 2D",                       test_streamlines),
    ("Streamlines 3D",                       test_streamlines_3d),
    # LineStyles
    ("All LineStyle Combinations",           test_all_linestyles),
    # Symbolic
    ("SymPy Expressions",                    test_sympy_expressions),
    # GA
    ("GA Scalar (grade 0)",                  test_ga_scalar),
    ("GA Vector (grade 1)",                  test_ga_vector),
    ("GA Bivector (grade 2)",                test_ga_bivector),
    ("GA Trivector (grade 3)",               test_ga_trivector),
    ("GA Higher Grade (grade 4)",            test_ga_higher_grade),
    ("GA Rotor Visualization",               test_ga_rotor),
    ("GA Meet + Join",                       test_ga_meet_join),
    ("GA Spread (multi sub-view)",           test_ga_spread),
    ("GA All Backends (VGA/PGA/CGA/STA)",    test_ga_backends),
    ("GA with real kingdon",                 test_ga_with_kingdon),
    # nD
    ("4D Spread Engine",                     test_spread_4d),
    ("5D Spread Engine",                     test_spread_5d),
    # Grid
    ("Grid 2D",                              test_grid_2d),
    ("Grid 3D",                              test_grid_3d),
    # Combined
    ("Combined 2D Scene",                    test_combined_2d_scene),
    ("Combined 3D Scene",                    test_combined_3d_scene),
    ("GA Full Scene (all grades)",           test_ga_full_scene),
    # Debug
    ("Debug OFF",                            test_debug_off),
    ("Debug Basic",                          test_debug_basic),
    ("Advanced Debug",                       test_advanced_debug),
    # Low-level
    ("TubeMeshBuilder (all cap/dash/shape)", test_tube_mesh_builder),
]


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description="UE Math Plotter test suite")
    parser.add_argument('--only', default=None,
                        help='Run only tests whose name contains this string (case-insensitive)')
    parser.add_argument('--list', action='store_true',
                        help='List all test names and exit')
    args = parser.parse_args()

    tests = ALL_TESTS + [(f"Swaptube: {name}", lambda fn=fn: _run_swaptube(fn))
                         for name, fn in SWAPTUBE_EXAMPLES]

    if args.list:
        for name, _ in tests:
            print(f"  {name}")
        sys.exit(0)

    filter_str = args.only.lower() if args.only else None

    print("\n" + "="*60)
    print("  UE Math Plotter — Comprehensive Test Suite")
    print(f"  numpy={NUMPY_OK}  sympy={SYMPY_OK}  kingdon={KINGDON_OK}")
    print("="*60)

    for name, fn in tests:
        if filter_str and filter_str not in name.lower():
            continue
        _run(name, fn)

    _print_timings()

    print(f"\n{'='*60}")
    print(f"  Results: {_PASS} passed  {_FAIL} failed  "
          f"({_PASS+_FAIL} total)")
    print(f"{'='*60}\n")

    sys.exit(0 if _FAIL == 0 else 1)
