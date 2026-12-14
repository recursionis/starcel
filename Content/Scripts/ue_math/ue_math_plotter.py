"""
ue_math_plotter.py — Unified Math Plotter for Unreal Engine 4.27
================================================================

Single file covering 2D → 3D → nD plots with full Geometric Algebra support.

APIs (all equivalent, all work side by side):
─────────────────────────────────────────────
Matplotlib / Seaborn style:
    p.plot(f)                       # y=f(x) curve
    p.plot3d(f)                     # z=f(x,y) surface
    p.parametric_surface(fx,fy,fz)  # (u,v) → (x,y,z) surface
    p.plot_curve3d(fx,fy,fz)        # (t) → (x,y,z) curve
    p.scatter(points)               # 2D points lie in the XY plane, like
    p.line(p1, p2)                  #   plot(f); the same for line, vector,
    p.vector(v, origin)             #   vector_field and band
    p.vector_field(F)
    p.streamline(F, seed)           # integral curve
    p.implicit(F)                   # F(x,y)=0 contour
    p.isosurface(F, iso=0)          # F(x,y,z)=iso mesh
    p.intersection(F1, F2)          # where F1=F2
    p.riemann_surface(kind)         # multi-sheet complex surface
    p.domain_color(f)               # complex domain coloring
    p.colormap_surface(f)           # surface coloured by f value
    p.band(f_lo, f_hi)              # ribbon between two curves
    p.wireframe(f)                  # wireframe surface
    p.heatmap(f)                    # 2D scalar field as coloured mesh
    p.contour(f, levels)            # contour lines
    p.spread(fn, var_names, ranges) # nD function as grid of 3D projections

ggplot / Grammar of Graphics style:
    p.geom_line(f)          → p.plot(f)
    p.geom_surface(f)       → p.plot3d(f)
    p.geom_path3d(fx,fy,fz) → p.plot_curve3d(fx,fy,fz)
    p.geom_point(pts)       → p.scatter(pts)
    p.geom_ribbon(flo,fhi)  → p.band(flo, fhi)
    p.geom_abline(p1,p2)    → p.line(p1, p2)
    p.geom_vector(v,o)      → p.vector(v, o)
    p.geom_contour(f)       → p.contour(f)
    p.geom_isosurface(f)    → p.isosurface(f)
    p.aes(**kw)             → set next-primitive style
    p.labs(title,x,y,z)    → set all axis labels

Geometric Algebra (kingdon):
    p.plot_ga(mv)                   # auto-detect grade, render accordingly
    p.ga_rotor(R, target_mv)        # visualise rotor action on multivector
    p.ga_meet(mv1, mv2)             # meet (intersection)
    p.ga_join(mv1, mv2)             # join (span)
    p.ga_spread(mv)                 # one sub-view per grade

Axes / decoration:
    p.grid(True, spacing, mode='2d'|'3d')
    p.title(t) / p.xlabel(x) / p.ylabel(y) / p.zlabel(z)
    p.xlim(lo,hi) / p.ylim(lo,hi) / p.zlim(lo,hi)

Orientation presets (pass to create_plotter as orientation=...):
    'default'            identity — math axes → UE axes 1-to-1
    'wall_graph'         vertical surface, graph-style  (alias: 'wall')
    'wall_table'         vertical surface, table/screen (alias: 'screen')
    'ground_table'       horizontal surface, Z-up depth (alias: 'floor','table','ground')
    'ground_table_zdown' horizontal surface, Z-down (sunken look)

Surface render modes (set p.mesh_mode before show()):
    'mesh_section'  — one ProceduralMeshComponent per plot, a section per
                      surface, made with CreateMeshSection (default). Smooth
                      per-vertex colours; see plot_components
    'triangles'     — per-triangle tilted Plane actors
    'spheres'       — sphere at each unique vertex
    'sphere_lines'  — spheres at vertices + cylinder edges
    'curvable_plane'— single BP_CurvablePlane actor driven by the grid's
                      control points (requires BP_CurvablePlane with a
                      ProceduralMeshComponent + a Blueprint function
                      `SetSurface(Vertices, Indices)` callable from Python)
    'glb'           — every surface and tube of the plot batched into ONE
                      glTFRuntime actor when show() finishes (a second one
                      holds the surfaces recolor() can change). Use this for
                      heavy plots; 'triangles', 'spheres' and 'sphere_lines'
                      spawn (and colour) an actor per triangle / vertex / edge.

Curve render modes (p.curve_mode before show(), or curve_mode= on one call),
for plot, implicit, contour, intersection, streamline, plot_curve3d, wireframe:
    'tube'          — a tube mesh, drawn the way mesh_mode says (default)
    'spline'        — an actor per call with a SplineComponent per curve and
                      SplineMeshComponents bent along it

Colour (see ue_math_color):
    p.plot3d(f, colormap='viridis')             # colour by height
    p.plot3d(f, color_fn='atan2(y,x)', colormap='phase')
    p.plot3d(f, color_fn=lambda x,y: x + 1j*y)  # complex → domain colour
    p.parametric_surface(..., color_fn='sin(u)')    # f(u,v)
    p.isosurface(F, color_fn='z')                   # f(x,y,z)
    p.heatmap(f, colormap='magma', color_scale='log', vmin=.1, vmax=10)
    p.contour(f, levels=[...])                  # one colour per level
    p.vector_field(F)                           # coloured by |F|
    p.recolor('sin(x)*y', 'plasma')             # change colours after show()
    p.recolor(reset=True)
    color_fn returns a number (→ colormap), a complex number or (r,g,b).
    Colormaps: viridis plasma inferno magma coolwarm gray phase
    heatmap and domain_color are one textured quad through glTFRuntime in
    every mesh_mode. color=(r,g,b,a) is linear; color='#rrggbb' is sRGB.

LineStyle kwargs (pass to any draw method):
    color=(r,g,b,a)
    linewidth=0.02              # fraction of x-domain width (default)
    linewidth_mode='domain'     # 'domain' | 'absolute'
    opacity=0.9                 # < 1.0 → translucent material
    shape='cylinder'            # 'cylinder' | 'square_tube'
    dash_pattern=(on, off)      # e.g. (0.3,0.15) in math units; None=solid
    end_cap='flat'              # 'flat'|'none'|'sphere'|'cone'
    circle_res=10               # sides for cylinder cross-section
    curve_mode=None             # 'tube' | 'spline'; None = the plotter's
    label=''

Debug:
    debug=True                  # [Plotter] summary per operation
    advanced_debug=True         # [Plotter++] full arrays, timing, GA tables

Performance:
    Cylinders, spheres and planes (gridlines, axes, arrows, points, and the
    'triangles' / 'spheres' / 'sphere_lines' mesh modes) are instances in one
    actor per plot, an InstancedStaticMeshComponent per mesh and colour
    (plot_components.ShapeInstances), not an actor each.
    UnrealActorFactory(..., instanced=False) spawns an actor per shape, for
    callers that glow, move or click single shapes.
"""

from __future__ import annotations

import math
import traceback
import time
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np

import ue_math.plot_components as pc
from ue_math import plot_clip, quat
from ue_math.plot_interact import IMAGE_BUDGET, PlotInteraction
import ue_math.ue_math_color as umc
from ue_math.ue_math_core import (
    # Data structures
    CurvePoint, CurveSegment, MeshData, Arrow, Vec2, Vec3,
    # Math layers
    SymbolicCompiler, AdaptiveSubdivider, SurfaceSampler,
    MarchingCubes, IntersectionFinder, RiemannSurfaceBuilder,
    VectorFieldSampler, IntegralCurveSolver, DomainColorizer,
    # GA
    GABackend, KINGDON_AVAILABLE,
    # High-dimensional
    SpreadEngine,
    # Tube mesh
    TubeMeshBuilder,
    # Debug helpers (re-used)
    _dbg, _adbg, _timed,
    cut_dashes, smooth_normals,
)

# Optional SymPy
try:
    import sympy as _sp
    SYMPY_AVAILABLE = True
except ImportError:
    SYMPY_AVAILABLE = False

# Unreal Engine imports (guarded so the file works offline)
try:
    import unreal_engine as ue
    from unreal_engine import FVector, FRotator, FLinearColor, FTransform
    from unreal_engine.classes import (
        Actor, StaticMeshActor, StaticMesh, Material,
        ProceduralMeshComponent, TextRenderComponent,
        KismetMathLibrary,
    )
    from unreal_engine.enums import EComponentMobility
    UE_AVAILABLE = True
except ImportError:
    UE_AVAILABLE = False
    class FVector:
        def __init__(self, x=0, y=0, z=0): self.x,self.y,self.z = x,y,z
        def __repr__(self): return f"FVector({self.x:.2f},{self.y:.2f},{self.z:.2f})"
    class FRotator:
        def __init__(self, p=0, y=0, r=0): pass
    class FTransform:
        def __init__(self, *a): pass
    class FLinearColor:
        def __init__(self, r=0, g=0, b=0, a=1): pass
    class Material: pass
    class Actor: pass
    class StaticMeshActor: pass
    class StaticMesh: pass
    class ProceduralMeshComponent: pass
    class TextRenderComponent: pass

_P = "[Plotter]  "
_PA = "[Plotter++]"

_PALETTE = [
    (0.2, 0.6, 1.0, 1.0),   # blue
    (1.0, 0.4, 0.1, 1.0),   # orange
    (0.2, 0.8, 0.3, 1.0),   # green
    (0.9, 0.2, 0.3, 1.0),   # red
    (0.7, 0.4, 0.9, 1.0),   # purple
    (0.9, 0.8, 0.2, 1.0),   # yellow
    (0.3, 0.9, 0.9, 1.0),   # cyan
    (0.9, 0.5, 0.7, 1.0),   # pink
]
# Written as sRGB above; materials take linear.
_PALETTE = [tuple(float(v) for v in umc.srgb_to_linear(c[:3])) + (c[3],)
            for c in _PALETTE]


# LINE STYLE

@dataclass
class LineStyle:
    color:          Tuple[float,float,float,float] = (1.0, 0.4, 0.1, 1.0)
    linewidth:      float = 0.02
    linewidth_mode: str = 'domain'   # 'domain' | 'absolute'
    opacity:        float = 1.0
    shape:          str = 'cylinder' # 'cylinder' | 'square_tube'
    dash_pattern:   Optional[Tuple[float,float]] = None
    end_cap:        str = 'flat'     # 'flat'|'none'|'sphere'|'cone'
    circle_res:     int = 10
    curve_mode:     Optional[str] = None  # 'tube'|'spline', None = plotter's
    label:          str = ''
    translucent_material: str = '/Game/Materials/M_Color_Translucent.M_Color_Translucent'

    @staticmethod
    def from_palette(index: int, **overrides) -> 'LineStyle':
        s = LineStyle(color=_PALETTE[index % len(_PALETTE)])
        for k, v in overrides.items():
            setattr(s, k, v)
        return s

    def resolved_radius(self, x_span: float) -> float:
        if self.linewidth_mode == 'domain':
            return self.linewidth * x_span * 0.5
        return self.linewidth


CURVE_MODES = ('tube', 'spline')

# Queued items that always lie in the plot's XY plane
_FLAT_TYPES = ('plot', 'implicit', 'contour', 'heatmap', 'band', 'domain_color')


def _check_curve_mode(mode: str) -> str:
    if mode not in CURVE_MODES:
        raise ValueError(f"unknown curve_mode '{mode}'. "
                         f"Use one of: {', '.join(CURVE_MODES)}")
    return mode


def _xyz(p) -> Tuple[float, float, float]:
    """A 2D point lies in the plot's XY plane, like the curves of plot()."""
    return (*p[:3], 0.0, 0.0)[:3]


# AXIS SCALES (xscale / yscale / zscale, as in matplotlib)
#
# A 'log' axis is drawn in log10 of the data: the plot's ranges, sampling,
# grid, clipping and zoom all work in that space, and data (functions,
# points) is moved into it when drawn. Values <= 0 have no place on a log
# axis: they become gaps (NaN), as matplotlib masks them.

AXIS_SCALES = ('linear', 'log')


def check_scale(scale: str) -> str:
    if scale not in AXIS_SCALES:
        raise ValueError(f"unknown axis scale {scale!r}. "
                         f"Use one of: {', '.join(AXIS_SCALES)}")
    return scale


def _scalar_or_array(out):
    return float(out) if np.ndim(out) == 0 else out


def to_scale(v, scale: str):
    """Data value(s) *v* to where they are drawn on a *scale* axis."""
    if scale != 'log':
        return v
    a = np.asarray(v, dtype=float)
    with np.errstate(divide='ignore', invalid='ignore'):
        out = np.where(a > 0, np.log10(np.where(a > 0, a, 1.0)), np.nan)
    return _scalar_or_array(out)


def from_scale(v, scale: str):
    """Where values are drawn on a *scale* axis back to data value(s)."""
    if scale != 'log':
        return v
    with np.errstate(over='ignore'):
        return _scalar_or_array(np.power(10.0, np.asarray(v, dtype=float)))


def log_tick_text(v: float) -> str:
    """Label of a tick at log10 position *v*: the data value 10**v."""
    if abs(v - round(v)) < 1e-9:
        k = int(round(v))
        if -3 <= k <= 3:
            return f'{10.0 ** k:g}'
        return f'1e{k}'
    return f'{10.0 ** v:.3g}'


# PLOT BOUNDS

# Axis orientation presets
#
# UE default world axes:  X = forward (away from camera)
#                         Y = right
#                         Z = up
#
# Each preset is three (dx, dy, dz) unit-vector tuples that map math-space
# (plot_x, plot_y, plot_z) into UE world-space.  Negative entries flip an axis.
#
#   wall_table   — vertical surface (monitor / whiteboard).
#                  Plot X → UE Y (right), Plot Y → UE -Z (down the screen),
#                  Plot Z → UE X (depth into wall).
#                  Best for 2-D and 3-D tables / heat-maps on screens.
#
#   wall_graph   — vertical surface, graph orientation.
#                  Plot X → UE Y (right), Plot Y → UE Z (up),
#                  Plot Z → UE X (depth into wall).
#                  Standard for 2-D Cartesian graphs hung on a wall.
#
#   ground_table — horizontal surface (floor / desk), Z-up spread.
#                  Plot X → UE Y (right), Plot Y → UE -X (forward),
#                  Plot Z → UE Z (up, so 3-D surfaces rise from the floor).
#
#   ground_table_zdown — same but depth goes downward (sunken / inset look).
#
#   default      — identity: math axes map directly to UE axes (X→X, Y→Y, Z→Z).

_ORIENTATION_PRESETS: Dict[str, List[Tuple[float,float,float]]] = {
    # (plot_x basis, plot_y basis, plot_z basis)  in UE world-space
    'wall_table':        [(0, 1, 0),  (0, 0, -1), (1, 0, 0)],
    'wall_graph':        [(0, 1, 0),  (0, 0,  1), (1, 0, 0)],
    'ground_table':      [(0, 1, 0),  (-1, 0, 0), (0, 0,  1)],
    'ground_table_zdown':[(0, 1, 0),  (-1, 0, 0), (0, 0, -1)],
    'default':           [(1, 0, 0),  (0, 1, 0),  (0, 0,  1)],
}

_ORIENTATION_ALIASES: Dict[str, str] = {
    'wall':   'wall_graph',
    'screen': 'wall_table',
    'floor':  'ground_table',
    'ground': 'ground_table',
    'table':  'ground_table',
    'none':   'default',
}


@dataclass
class PlotBounds:
    x_range:      Vec2 = (-5.0, 5.0)
    y_range:      Vec2 = (-5.0, 5.0)
    z_range:      Vec2 = (-5.0, 5.0)
    units_per_uu: float = 100.0
    # Orientation preset name — see _ORIENTATION_PRESETS above.
    # Pass e.g. 'wall_graph', 'ground_table', 'wall_table', or 'default'.
    orientation:  str = 'default'

    # resolved basis vectors (set by __post_init__)
    _ox: Tuple[float,float,float] = field(init=False, repr=False)
    _oy: Tuple[float,float,float] = field(init=False, repr=False)
    _oz: Tuple[float,float,float] = field(init=False, repr=False)

    # What set_view changes: the ranges shown, units_per_uu, and these
    home:         Tuple = field(init=False, repr=False)     # ranges and units
    offset:       Tuple[float,float,float] = field(init=False, default=(0., 0., 0.))
    zoom:         float = field(init=False, default=1.0)
    # 'linear' or 'log' per axis (x, y, z); the ranges above are in drawn
    # space, log10 of the data on a log axis. See MathPlotter.xscale.
    scales:       Tuple[str,str,str] = field(init=False,
                                             default=('linear', 'linear', 'linear'))

    def __post_init__(self):
        self._apply_orientation(self.orientation)
        self.home = (tuple(self.x_range), tuple(self.y_range),
                     tuple(self.z_range), self.units_per_uu)

    def set_view(self, zoom: float, offset, ranges=None):
        """Show the plot scaled by *zoom* and shifted by *offset* (UU); *ranges*
        (x, y, z) are then what is shown, None = the original ones."""
        self.zoom = float(zoom)
        self.offset = tuple(float(c) for c in offset)
        self.x_range, self.y_range, self.z_range = (
            self.home[:3] if ranges is None else ranges)
        self.units_per_uu = self.home[3] * self.zoom

    def to_drawn(self, axis: int, v):
        """Data value(s) along *axis* to where they are drawn."""
        return to_scale(v, self.scales[axis])

    def to_data(self, axis: int, v):
        """Drawn position(s) along *axis* back to data value(s)."""
        return from_scale(v, self.scales[axis])

    def drawn_range(self, axis: int, rng: Vec2) -> Vec2:
        """A data range along *axis* in drawn space."""
        lo, hi = (self.to_drawn(axis, float(r)) for r in rng)
        if not (math.isfinite(lo) and math.isfinite(hi)):
            raise ValueError(f"range {tuple(rng)} must be > 0 on a log axis")
        return (lo, hi)

    def shown(self, axis: int, rng: Vec2) -> Optional[Vec2]:
        """The part of a queued item's range along *axis* (0, 1, 2) to sample:
        all that is shown if it was the plot's own range. None = nothing."""
        now = (self.x_range, self.y_range, self.z_range)[axis]
        if self.zoom == 1.0 and not any(self.offset):
            return rng
        if tuple(rng) == tuple(self.home[axis]):
            return now
        lo, hi = max(min(rng), now[0]), min(max(rng), now[1])
        return (lo, hi) if lo < hi else None

    def line_radius(self, style) -> float:
        """Radius in UU of a line of *style*; the same in every view."""
        x = self.home[0]
        return style.resolved_radius(x[1] - x[0]) * self.home[3]

    def _apply_orientation(self, name: str):
        """Resolve preset name (including aliases) and store basis vectors."""
        key = _ORIENTATION_ALIASES.get(name, name)
        if key not in _ORIENTATION_PRESETS:
            import warnings
            warnings.warn(
                f"PlotBounds: unknown orientation '{name}', falling back to 'default'.",
                stacklevel=3,
            )
            key = 'default'
        self.orientation = key
        ox, oy, oz = _ORIENTATION_PRESETS[key]
        self._ox = ox
        self._oy = oy
        self._oz = oz

    @staticmethod
    def get_orientation_vector(preset: str, axis_index: int) -> FVector:
        """
        Return the UE FVector basis for a given preset and plot-axis index.
        axis_index: 0 = plot-X, 1 = plot-Y, 2 = plot-Z, 3+ = extra spread axes.
        Extra axes (4-D and beyond) alternate between the first two basis vectors.
        """
        key = _ORIENTATION_ALIASES.get(preset, preset)
        vectors = _ORIENTATION_PRESETS.get(key, _ORIENTATION_PRESETS['default'])
        if axis_index < len(vectors):
            v = vectors[axis_index]
        else:
            # Higher-dimensional spread: alternate between ox and oy
            v = vectors[0] if axis_index % 2 == 0 else vectors[1]
        return FVector(*v)

    def to_uu(self, x: float, y: float, z: float = 0.0) -> FVector:
        """
        Map math-space (x, y, z) → UE world-space FVector via the active
        orientation basis, then scale by units_per_uu.
        """
        s = self.units_per_uu
        ox, oy, oz = self._ox, self._oy, self._oz
        d = self.offset
        ux = (x*ox[0] + y*oy[0] + z*oz[0]) * s + d[0]
        uy = (x*ox[1] + y*oy[1] + z*oz[1]) * s + d[1]
        uz = (x*ox[2] + y*oy[2] + z*oz[2]) * s + d[2]
        return FVector(ux, uy, uz)

    def array_to_uu(self, v: np.ndarray) -> np.ndarray:
        """to_uu for an (N, 3) array."""
        basis = np.array([self._ox, self._oy, self._oz], dtype=float)
        return np.asarray(v, dtype=float).reshape(-1, 3) @ basis * self.units_per_uu \
            + np.array(self.offset)

    def place(self, mesh: MeshData) -> MeshData:
        """Move a mesh from math space to UU, in place."""
        mesh.vertices = self.array_to_uu(mesh.vertices)
        mesh.normals = (self.array_to_uu(mesh.normals)
                        - np.array(self.offset)) / self.units_per_uu
        return mesh

    @property
    def x_span(self) -> float:
        return self.x_range[1] - self.x_range[0]

    @property
    def y_span(self) -> float:
        return self.y_range[1] - self.y_range[0]

    @property
    def z_span(self) -> float:
        return self.z_range[1] - self.z_range[0]

    def in_bounds_3d(self, x, y, z) -> bool:
        return (self.x_range[0]<=x<=self.x_range[1] and
                self.y_range[0]<=y<=self.y_range[1] and
                self.z_range[0]<=z<=self.z_range[1])


class Drawn(tuple):
    """(points, radius) of a line or (point, radius) of a point in a plot, with
    its colour, and its value if it stands for one; plain = part of the grid."""
    color = value = None
    plain = False


LIVE_IMAGE_MATERIAL = '/Game/Materials/M_PlotImage.M_PlotImage'


def clip_mesh(mesh: MeshData, box, extra: np.ndarray = None):
    """Cut *mesh* off at *box*, in place. Returns *extra* (values per vertex)
    for the new vertices."""
    n = len(mesh.vertices)
    normals = mesh.normals if len(mesh.normals) == n else np.zeros((n, 3))
    uvs = mesh.uvs if len(mesh.uvs) == n else np.zeros((n, 2))
    cols = [normals, uvs] + ([] if extra is None else [extra])
    cut = plot_clip.clip_triangles(mesh.vertices, mesh.indices, box,
                                   np.concatenate(cols, axis=1))
    if cut is None:
        return extra
    mesh.vertices, mesh.indices, rest = cut
    mesh.normals, mesh.uvs, mesh.grid = rest[:, :3], rest[:, 3:5], None
    return rest[:, 5:] if extra is not None else None


# GLB BATCHING ('glb' mesh mode)

def _thin_points(pts: List[Tuple], min_dist: float) -> List[Tuple]:
    """Drop points closer than *min_dist* to the last kept one (keeps ends)."""
    if len(pts) < 3 or min_dist <= 0:
        return pts
    out = [pts[0]]
    for p in pts[1:-1]:
        if math.dist(p, out[-1]) >= min_dist:
            out.append(p)
    out.append(pts[-1])
    return out


def _png(img: np.ndarray) -> bytes:
    """(H, W, 3) linear RGB → sRGB PNG bytes."""
    import io
    from PIL import Image
    data = np.rint(umc.linear_to_srgb(img) * 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(data, 'RGB').save(buf, 'PNG')
    return buf.getvalue()


def _texture_mesh(mesh: MeshData, v, n, t) -> Tuple:
    """
    Turn a mesh's colours into a texture. Returns (v, n, uv, t, image); the
    image is (H, W, 3) linear, row 0 at uv v=0 (glTF's top-left origin).

    texture set    uvs as given
    grid vertices  one texel per vertex, interpolated smoothly
    otherwise      triangles are split and each gets one flat texel
    """
    if mesh.texture is not None:
        return v, n, mesh.uvs, t, mesh.texture
    if mesh.grid is not None:
        rows, cols = mesh.grid
        r, c = np.divmod(np.arange(len(v)), cols)
        uv = np.stack([(c + 0.5) / cols, (r + 0.5) / rows], axis=-1)
        return v, n, uv, t, mesh.colors.reshape(rows, cols, 3)
    side = int(math.ceil(math.sqrt(len(t))))
    img = np.zeros((side * side, 3))
    img[:len(t)] = mesh.colors[t].mean(axis=1)
    r, c = np.divmod(np.arange(len(t)), side)
    uv = np.repeat(np.stack([(c + 0.5) / side, (r + 0.5) / side], -1), 3, axis=0)
    corners = t.reshape(-1)
    return (v[corners], n[corners], uv,
            np.arange(len(corners)).reshape(-1, 3), img.reshape(side, side, 3))


def build_glb(batch: List[Tuple]) -> Optional[bytes]:
    """
    Pack [(MeshData, color, opacity), ...] into a binary glTF: one node, one
    mesh, one two-sided material/primitive per (color, opacity), plus one
    textured material/primitive per mesh that has colors or a texture.

    Vertices are in UU relative to the plot origin. glTFRuntime's default
    import maps glTF (x, y, z) metres → UE (-z, x, y) * 100, so the inverse
    is applied here. Returns None when there is nothing to draw.
    """
    import json
    import struct

    groups: Dict[Tuple, List[Tuple]] = {}
    images: Dict[Tuple, np.ndarray] = {}
    unlit = set()
    for mesh, color, opacity in batch:
        v = np.asarray(mesh.vertices, dtype=np.float64).reshape(-1, 3)
        t = np.asarray(mesh.indices, dtype=np.int64).reshape(-1, 3)
        if not len(v) or not len(t):
            continue
        t = t[np.isfinite(v).all(axis=1)[t].all(axis=1)]   # drop NaN/inf tris
        if not len(t):
            continue
        textured = mesh.colors is not None or mesh.texture is not None
        if not textured:
            used, inv = np.unique(t, return_inverse=True)   # drop unused verts
            v, t = v[used], inv.reshape(-1, 3)

        n = smooth_normals(v, t)
        alpha = max(0.0, min(1.0, float(opacity)))
        if textured:
            v, n, uv, t, img = _texture_mesh(mesh, v, n, t)
            used, inv = np.unique(t, return_inverse=True)
            key = (1.0, 1.0, 1.0, alpha, len(images))       # never shared
            images[key] = img
            if mesh.texture is not None:    # flat images show exact colours
                unlit.add(key)
            groups[key] = [(v[used], n[used], inv.reshape(-1, 3), uv[used])]
        else:
            key = tuple(float(c) for c in color[:3]) + (alpha,)
            groups.setdefault(key, []).append((v, n, t, None))
    if not groups:
        return None

    blob = bytearray()
    views, accessors, prims, materials = [], [], [], []
    gltf_images, textures = [], []

    def add(arr, target, ctype, kind, bounds=False):
        views.append({'buffer': 0, 'byteOffset': len(blob),
                      'byteLength': arr.nbytes, 'target': target})
        acc = {'bufferView': len(views) - 1, 'componentType': ctype,
               'count': len(arr), 'type': kind}
        if bounds:
            acc['min'] = arr.min(axis=0).tolist()
            acc['max'] = arr.max(axis=0).tolist()
        accessors.append(acc)
        blob.extend(arr.tobytes())
        return len(accessors) - 1

    def to_gltf(a, scale=1.0):
        return np.ascontiguousarray(
            np.stack([a[:, 1], a[:, 2], -a[:, 0]], axis=1) * scale, dtype='<f4')

    # to_gltf mirrors, so the triangles are reversed to keep facing the way the
    # normals point. Otherwise two-sided lighting turns the normals inside out.
    for key, parts in groups.items():
        parts = [(v, n, t[:, ::-1], uv) for v, n, t, uv in parts]
        offs = np.cumsum([0] + [len(part[0]) for part in parts[:-1]])
        v = np.concatenate([part[0] for part in parts])
        n = np.concatenate([part[1] for part in parts])
        t = np.concatenate([part[2] + o for part, o in zip(parts, offs)])
        attributes = {
            'POSITION': add(to_gltf(v, 0.01), 34962, 5126, 'VEC3', True),
            'NORMAL': add(to_gltf(n), 34962, 5126, 'VEC3')}
        mat = {'doubleSided': True,
               'pbrMetallicRoughness': {'baseColorFactor': list(key[:4]),
                                        'metallicFactor': 0.0,
                                        'roughnessFactor': 0.8}}
        if key in images:
            uv = np.ascontiguousarray(parts[0][3], dtype='<f4')
            attributes['TEXCOORD_0'] = add(uv, 34962, 5126, 'VEC2')
            mat['pbrMetallicRoughness']['baseColorTexture'] = {
                'index': len(textures)}
            if key in unlit:
                mat['extensions'] = {'KHR_materials_unlit': {}}
            png = _png(images[key])
            views.append({'buffer': 0, 'byteOffset': len(blob),
                          'byteLength': len(png)})
            blob.extend(png)
            blob.extend(b'\0' * (-len(png) % 4))       # keep views 4-aligned
            gltf_images.append({'bufferView': len(views) - 1,
                                'mimeType': 'image/png'})
            textures.append({'source': len(gltf_images) - 1, 'sampler': 0})
        prims.append({
            'attributes': attributes,
            'indices': add(t.reshape(-1).astype('<u4'), 34963, 5125, 'SCALAR'),
            'material': len(materials)})
        if key[3] < 1.0:
            mat['alphaMode'] = 'BLEND'
        materials.append(mat)

    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'name': 'plot', 'mesh': 0}],
           'meshes': [{'name': 'plot', 'primitives': prims}],
           'materials': materials, 'accessors': accessors,
           'bufferViews': views, 'buffers': [{'byteLength': len(blob)}]}
    if textures:
        doc.update(images=gltf_images, textures=textures,
                   samplers=[{'magFilter': 9729, 'minFilter': 9729,
                              'wrapS': 33071, 'wrapT': 33071}])
    if unlit:
        doc['extensionsUsed'] = ['KHR_materials_unlit']
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    return (struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(blob))
            + struct.pack('<I4s', len(js), b'JSON') + js
            + struct.pack('<I4s', len(blob), b'BIN\0') + bytes(blob))


# UNREAL ACTOR FACTORY

class UnrealActorFactory:
    """
    Low-level Unreal spawning. All UE API calls live here.
    Every method is a no-op (with a print) when UE is not available.

    Cylinders, spheres and triangle planes are instances: one actor per
    plot (plot_components.ShapeInstances) with an InstancedStaticMeshComponent
    per static mesh and colour, so a 32-res surface in 'sphere_lines' mode is
    one actor (a component per colour) instead of 2000+ StaticMeshActors.
    spawn_cylinder / spawn_sphere then return an Instance, not an actor.

    instanced=False spawns a StaticMeshActor per shape instead (and sets
    _last_mid), for callers that glow, move or click single shapes.

    seal() starts a new instance actor: plot_interact keeps the chrome
    (frame, labels) and the content (redrawn for each view) in different
    actors, which it moves apart.
    """

    TRANSLUCENT_MATERIAL = '/Game/Materials/M_Color_Translucent.M_Color_Translucent'
    CYLINDER = '/Engine/BasicShapes/Cylinder.Cylinder'
    PLANE = '/Engine/BasicShapes/Plane.Plane'

    def __init__(self,
                 world,
                 origin: FVector = None,
                 debug: bool = False,
                 advanced_debug: bool = False,
                 instanced: bool = True):
        self.world = world
        self.origin = origin or FVector(0,0,0)
        self._spawned: List[Any] = []
        # cylinders, spheres and planes as instances (see the docstring)
        self.instanced = instanced
        self._shapes = pc.ShapeInstances(self)
        # what the latest spawn_* made, for _track_part: an Instance, or a MID
        self._last_part = None
        # (polyline, radius) of every line drawn, relative to origin: what
        # plot_grab can grab the plot by
        self.lines: List[Tuple[np.ndarray, float]] = []
        # (vertices, triangles, MeshData, solid colour) of every mesh drawn, to
        # point at; points: Drawn. note: value, plain of what is being drawn.
        self.meshes: List[Tuple] = []
        self.points: List['Drawn'] = []
        self.note: Dict[str, Any] = {}
        # (lo, hi) of everything drawn so far, relative to origin
        self.extent: Optional[Tuple[np.ndarray, np.ndarray]] = None
        # (lo, hi): draw only what is in this box (plot_clip)
        self.clip: Optional[Tuple[np.ndarray, np.ndarray]] = None
        # [mesh, actor, texture] of images spawn_live_image() made, and the
        # textures to use again
        self._live_images: List[List] = []
        self._live_textures: List[Tuple] = []
        self.debug = debug
        self.adv = advanced_debug
        # Surface render mode: 'mesh_section' | 'triangles' | 'spheres' |
        # 'sphere_lines' | 'curvable_plane' | 'glb'
        self.mesh_mode = 'mesh_section'
        # Curve render mode, see CURVE_MODES
        self.curve_mode = 'tube'
        # 'mesh_section' mode: the actor with all sections
        self._sections = pc.SectionMesh(self)
        # 'glb' mode: meshes queued as (mesh, color, opacity) until flush_glb()
        self._glb_batch: List[Tuple] = []
        # [actor, batch] for spawned glbs that refresh_colors() may rebuild
        self._glb_recolorable: List[List] = []
        # Mesh used for point vertices in spheres / sphere_lines modes
        self.point_mesh = '/Engine/BasicShapes/Sphere.Sphere'
        # Cached color materials
        self._m_color = None
        self._m_translucent = None
        self._last_mid = None   # MID made by the latest _apply_color

    def _apply_color(self, smc, color: Tuple, opacity: float = 1.0):
        """Apply M_Color (or M_Color_Translucent when opacity * alpha < 1)
        with its Color param set. Returns the material instance."""
        self._last_mid = None
        alpha = float(opacity) * (float(color[3]) if len(color) > 3 else 1.0)
        try:
            if alpha < 1.0:
                if self._m_translucent is None:
                    self._m_translucent = ue.load_object(
                        Material, self.TRANSLUCENT_MATERIAL)
                mid = smc.create_material_instance_dynamic(self._m_translucent)
                mid.set_material_scalar_parameter('Opacity', max(0.0, alpha))
            else:
                if self._m_color is None:
                    self._m_color = ue.load_object(Material,
                        '/Game/Materials/M_Color.M_Color')
                mid = smc.create_material_instance_dynamic(self._m_color)
            mid.set_material_vector_parameter('Color',
                FVector(float(color[0]), float(color[1]), float(color[2])))
            smc.set_material(0, mid)
            self._last_mid = mid
            return mid
        except Exception as e:
            if self.debug: print(f"{_P}apply_color error: {e}")
            return None

    def _drawn(self, where, radius, color):
        d = Drawn((where, float(radius)))
        d.color = None if color is None else tuple(float(c) for c in color[:3])
        d.value, d.plain = self.note.get('value'), self.note.get('plain', False)
        return d

    def note_line(self, points, radius: float, color=None):
        """Remember that a line was drawn, see self.lines."""
        p = np.asarray(points, dtype=float).reshape(-1, 3)
        p = p[np.isfinite(p).all(axis=1)]
        if len(p) > 1:
            self.lines.append(self._drawn(p, radius, color))
            self.note_extent(p)

    def note_extent(self, points):
        p = np.asarray(points, dtype=float).reshape(-1, 3)
        p = p[np.isfinite(p).all(axis=1)]
        if not len(p):
            return
        lo, hi = p.min(axis=0), p.max(axis=0)
        if self.extent is not None:
            lo, hi = np.minimum(lo, self.extent[0]), np.maximum(hi, self.extent[1])
        self.extent = (lo, hi)

    def seal(self):
        """Put further shapes in a new instance actor."""
        if self._shapes.actor is not None:
            self._shapes = pc.ShapeInstances(self)

    def reset_batches(self):
        """Forget what further drawing would be added to. The caller destroys
        the actors."""
        self._sections = pc.SectionMesh(self)
        self._shapes = pc.ShapeInstances(self)
        self._glb_batch.clear()
        self._glb_recolorable.clear()
        self.meshes.clear()
        self.points.clear()
        self._live_textures += [(i[0].texture.shape, i[2]) for i in self._live_images]
        self._live_images.clear()

    # Cylinder segment (primitive line)

    def spawn_cylinder(self,
                       p0: FVector, p1: FVector,
                       radius: float,
                       color: Tuple,
                       opacity: float = 1.0) -> Optional[Any]:
        """
        Spawn a cylinder connecting world points *p0* and *p1*
        (both already relative to self.origin).

        Rotation uses the same pattern as main.test_cylinder:
            rot = KismetMathLibrary.FindLookAtRotation(p0, p1)
            rot.pitch += 90    # default Cylinder.Cylinder is Z-up
        Cylinder.Cylinder is 100 UU tall / 50 UU radius, so length scales
        by dist/100 and radius by r/50.
        """
        if not UE_AVAILABLE or not self.world:
            _adbg(f"spawn_cylinder {p0} → {p1} r={radius:.2f}", self.adv)
            return None
        if self.clip is not None:
            cut = plot_clip.clip_segment((p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z),
                                         self.clip)
            if cut is None:
                return None
            p0, p1 = (FVector(*q.tolist()) for q in cut)

        # World-space endpoints (include plotter origin)
        wp0 = FVector(p0.x + self.origin.x,
                      p0.y + self.origin.y,
                      p0.z + self.origin.z)
        wp1 = FVector(p1.x + self.origin.x,
                      p1.y + self.origin.y,
                      p1.z + self.origin.z)

        midpoint = (wp0 + wp1) / 2
        distance = KismetMathLibrary.Vector_Distance(wp0, wp1)
        if distance < 1e-3:
            return None
        self.note_line([(p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z)], radius, color)

        rot = KismetMathLibrary.FindLookAtRotation(wp0, wp1)
        rot.pitch += 90   # Cylinder.Cylinder points up the Z axis by default
        size = FVector(radius / 50.0, radius / 50.0, distance / 100.0)
        if self.instanced:
            return self._add_shape(
                self.CYLINDER,
                FTransform(FVector((p0.x + p1.x) / 2, (p0.y + p1.y) / 2,
                                   (p0.z + p1.z) / 2), rot, size),
                color, opacity, 'cylinder')

        try:
            actor = self.world.actor_spawn(StaticMeshActor)
            smc = actor.StaticMeshComponent
            mesh = ue.load_object(StaticMesh, self.CYLINDER)
            smc.Mobility = EComponentMobility.Movable  # before SetStaticMesh
            smc.SetStaticMesh(mesh)
            actor.set_actor_transform(FTransform(midpoint, rot, size))
            self._last_part = self._apply_color(smc, color, opacity)
            self._spawned.append(actor)
            return actor
        except Exception as e:
            if self.debug: print(f"{_P}cylinder error: {e}")
            return None

    # Sphere

    def spawn_sphere(self, pos: FVector, radius: float, color: Tuple,
                     opacity: float = 1.0) -> Optional[Any]:
        """Spawn a point mesh (default: Sphere) at *pos* with given *radius*."""
        if not UE_AVAILABLE or not self.world:
            _adbg(f"spawn_sphere @ {pos} r={radius:.2f}", self.adv)
            return None
        at = (pos.x, pos.y, pos.z)
        if self.clip is not None and not plot_clip.inside(at, self.clip):
            return None
        self.note_extent(at)
        self.points.append(self._drawn(np.array(at, dtype=float), radius, color))
        s = radius/50.0
        if self.instanced:
            return self._add_shape(
                self.point_mesh,
                FTransform(FVector(*at), FRotator(0,0,0), FVector(s,s,s)),
                color, opacity, 'point_mesh')
        p = FVector(pos.x+self.origin.x, pos.y+self.origin.y, pos.z+self.origin.z)
        try:
            actor = self.world.actor_spawn(StaticMeshActor)
            smc = actor.StaticMeshComponent
            mesh = ue.load_object(StaticMesh, self.point_mesh)
            smc.Mobility = EComponentMobility.Movable  # before SetStaticMesh
            smc.SetStaticMesh(mesh)
            actor.set_actor_transform(FTransform(p, FRotator(0,0,0), FVector(s,s,s)))
            self._last_part = self._apply_color(smc, color, opacity)
            self._spawned.append(actor)
            return actor
        except Exception as e:
            if self.debug: print(f"{_P}point_mesh error: {e}")
            return None

    def _add_shape(self, path, transform, color, opacity, what):
        """Add an instance of *path* (transform relative to self.origin)."""
        self._last_mid = self._last_part = None
        try:
            self._last_part = self._shapes.add(path, transform, color, opacity)
            return self._last_part
        except Exception as e:
            if self.debug: print(f"{_P}{what} error: {e}")
            return None

    # Arrow

    def spawn_arrow(self, origin: FVector, tip: FVector,
                    shaft_r: float, color: Tuple,
                    opacity: float = 1.0) -> List[Any]:
        actors = []
        s = self.spawn_cylinder(origin, tip, shaft_r, color, opacity)
        if s: actors.append(s)
        h = self.spawn_sphere(tip, shaft_r*2, color, opacity)
        if h: actors.append(h)
        return actors

    # Surface mesh

    def spawn_proc_mesh(self, mesh: MeshData,
                        color: Tuple,
                        opacity: float = 1.0,
                        mode: str = None,
                        collision: bool = True) -> Optional[Any]:
        """Render a triangle mesh. mode overrides self.mesh_mode if given.
        collision only applies to 'mesh_section'.

        Modes
        -----
        'mesh_section'  — section of one ProceduralMeshComponent (default)
        'triangles'     — per-triangle tilted Plane actors
        'spheres'       — sphere at each unique vertex
        'sphere_lines'  — spheres at vertices + cylinder edges
        'curvable_plane'— single BP_CurvablePlane with ProceduralMesh section
        'glb'           — queued; flush_glb() spawns one actor for all meshes
        """
        m = (mode or self.mesh_mode).lower()
        if not UE_AVAILABLE or not self.world:
            print(f"{_P}proc_mesh[{m}] {len(mesh.vertices)}v {len(mesh.indices)}t "
                  f"color={color[:3]} opacity={opacity:.2f}")
            return None
        if self.clip is not None and mesh.texture is None and mesh.colors is None:
            clip_mesh(mesh, self.clip)          # coloured ones already are
        if not len(mesh.indices):
            return None
        if mesh.indices.max() < len(mesh.vertices):
            self.note_extent(mesh.vertices[np.unique(mesh.indices)])
            if mesh.texture is None and collision:
                self.meshes.append((mesh.vertices, mesh.indices, mesh, color))
        if m == 'glb':
            self._glb_batch.append((mesh, color, opacity))
            return True
        if m == 'mesh_section':
            return self._sections.add(mesh, color, opacity, collision)
        if m in ('spheres', 'sphere_lines'):
            note, self.note = self.note, {'plain': True}    # parts of the mesh
            try:
                return (self._proc_mesh_spheres if m == 'spheres' else
                        self._proc_mesh_sphere_lines)(mesh, color, opacity)
            finally:
                self.note = note
        if m in ('curvable_plane', 'bezier', 'bezier_plane', 'pmc'):
            return self._proc_mesh_curvable_plane(mesh, color, opacity)
        return self._proc_mesh_triangles(mesh, color, opacity)

    @staticmethod
    def _part_color(mesh: MeshData, ids: Tuple, color: Tuple) -> Tuple:
        """Colour of the actor covering vertices *ids*: their mean, or the
        solid *color* when the mesh has no per-vertex colours."""
        if mesh.colors is None:
            return color
        return tuple(float(c) for c in mesh.colors[list(ids)].mean(axis=0))

    def _track_part(self, mesh: MeshData, ids: Tuple):
        if mesh.recolorable and self._last_part is not None:
            mesh.parts.append((self._last_part, ids))

    def _proc_mesh_triangles(self, mesh: MeshData, color: Tuple,
                             opacity: float = 1.0) -> Optional[Any]:
        """Per-triangle tilted Planes: instances, or actors when
        self.instanced is False."""
        verts = mesh.vertices
        faces = mesh.indices
        plane_mesh = (None if self.instanced else
                      ue.load_object(StaticMesh, self.PLANE))
        actors_ok = 0

        for face in faces:
            try:
                i0, i1, i2 = int(face[0]), int(face[1]), int(face[2])
                v0 = verts[i0];  v1 = verts[i1];  v2 = verts[i2]

                cx = (v0[0]+v1[0]+v2[0])/3
                cy = (v0[1]+v1[1]+v2[1])/3
                cz = (v0[2]+v1[2]+v2[2])/3

                e1 = (v1[0]-v0[0], v1[1]-v0[1], v1[2]-v0[2])
                e2 = (v2[0]-v0[0], v2[1]-v0[1], v2[2]-v0[2])
                nx = e1[1]*e2[2] - e1[2]*e2[1]
                ny = e1[2]*e2[0] - e1[0]*e2[2]
                nz = e1[0]*e2[1] - e1[1]*e2[0]
                nm = math.sqrt(nx*nx + ny*ny + nz*nz)
                if nm < 1e-9:
                    continue
                nx /= nm;  ny /= nm;  nz /= nm

                area = nm / 2.0
                scale = math.sqrt(area) / 50.0

                pitch = math.degrees(math.atan2(
                    math.sqrt(nx*nx + ny*ny), nz)) - 90
                yaw = math.degrees(math.atan2(ny, nx))
                ids = (i0, i1, i2)
                part_color = self._part_color(mesh, ids, color)

                if self.instanced:
                    if self._add_shape(self.PLANE, FTransform(
                            FVector(cx, cy, cz), FRotator(pitch, yaw, 0),
                            FVector(scale, scale, scale)),
                            part_color, opacity, 'quad') is not None:
                        self._track_part(mesh, ids)
                        actors_ok += 1
                    continue

                actor = self.world.actor_spawn(StaticMeshActor)
                smc = actor.StaticMeshComponent
                smc.Mobility = EComponentMobility.Movable  # before SetStaticMesh
                smc.SetStaticMesh(plane_mesh)
                actor.set_actor_transform(FTransform(
                    FVector(cx + self.origin.x, cy + self.origin.y,
                            cz + self.origin.z),
                    FRotator(pitch, yaw, 0),
                    FVector(scale, scale, scale)))
                self._last_part = self._apply_color(smc, part_color, opacity)
                self._track_part(mesh, ids)
                self._spawned.append(actor)
                actors_ok += 1
            except Exception as e:
                if self.debug: print(f"{_P}quad error: {e}")

        if self.debug:
            print(f"{_P}proc_mesh[triangles]: {actors_ok}/{len(faces)} quads rendered")
        return actors_ok > 0 or None

    def _proc_mesh_spheres(self, mesh: MeshData, color: Tuple,
                           opacity: float = 1.0) -> Optional[Any]:
        """Sphere at each unique vertex."""
        verts = mesh.vertices
        faces = mesh.indices

        # Estimate radius from a sample edge length (halved for tighter fit)
        r = 4.0
        if len(faces) > 0:
            f = faces[0]
            i0, i1 = int(f[0]), int(f[1])
            dx = verts[i0][0]-verts[i1][0]
            dy = verts[i0][1]-verts[i1][1]
            dz = verts[i0][2]-verts[i1][2]
            r = max(2.0, math.sqrt(dx*dx+dy*dy+dz*dz) * 0.075)

        # Collect unique vertex indices that appear in faces
        used = set()
        for f in faces:
            used.add(int(f[0])); used.add(int(f[1])); used.add(int(f[2]))
        if not used:
            used = set(range(len(verts)))

        # Note: spawn_sphere adds self.origin internally, so pass raw mesh coords
        for vi in used:
            v = verts[vi]
            if self.spawn_sphere(FVector(v[0], v[1], v[2]), r,
                                 self._part_color(mesh, (vi,), color), opacity):
                self._track_part(mesh, (vi,))

        if self.debug:
            print(f"{_P}proc_mesh[spheres]: {len(used)} spheres  r={r:.1f}")
        return len(used) > 0 or None

    def _proc_mesh_sphere_lines(self, mesh: MeshData, color: Tuple,
                                opacity: float = 1.0) -> Optional[Any]:
        """Spheres at vertices + cylinders along every unique edge."""
        verts = mesh.vertices
        faces = mesh.indices

        # Collect unique edges as sorted (lo, hi) index pairs
        edges: set = set()
        for f in faces:
            i0, i1, i2 = int(f[0]), int(f[1]), int(f[2])
            edges.add((min(i0,i1), max(i0,i1)))
            edges.add((min(i1,i2), max(i1,i2)))
            edges.add((min(i0,i2), max(i0,i2)))

        # Estimate radii from a sample edge (spheres 50% smaller, lines 70% thinner)
        cyl_r, sph_r = 0.6, 3.0
        if edges:
            ia, ib = next(iter(edges))
            dx = verts[ia][0]-verts[ib][0]
            dy = verts[ia][1]-verts[ib][1]
            dz = verts[ia][2]-verts[ib][2]
            elen = math.sqrt(dx*dx+dy*dy+dz*dz)
            cyl_r = max(0.45, elen * 0.012)
            sph_r = max(2.0, elen * 0.05)

        # Note: spawn_sphere/spawn_cylinder add self.origin internally
        vert_ids = set()
        for ia, ib in edges:
            vert_ids.add(ia); vert_ids.add(ib)
        for vi in vert_ids:
            v = verts[vi]
            if self.spawn_sphere(FVector(v[0], v[1], v[2]), sph_r,
                                 self._part_color(mesh, (vi,), color), opacity):
                self._track_part(mesh, (vi,))

        # Cylinder per edge (spawn_cylinder adds self.origin internally)
        for ia, ib in edges:
            va, vb = verts[ia], verts[ib]
            p0 = FVector(va[0], va[1], va[2])
            p1 = FVector(vb[0], vb[1], vb[2])
            if self.spawn_cylinder(p0, p1, cyl_r,
                                   self._part_color(mesh, (ia, ib), color), opacity):
                self._track_part(mesh, (ia, ib))

        if self.debug:
            print(f"{_P}proc_mesh[sphere_lines]: "
                  f"{len(vert_ids)} spheres  {len(edges)} edges  "
                  f"sph_r={sph_r:.1f}  cyl_r={cyl_r:.1f}")
        return len(edges) > 0 or None

    # Batched GLB (glTFRuntime)

    def flush_glb(self) -> Optional[Any]:
        """Spawn every mesh queued in 'glb' mode as one glTFRuntime actor,
        plus a second one for the recolorable meshes so that changing their
        colours doesn't rebuild (or keep in memory) everything else.

        Raises RuntimeError if an actor can't be spawned. There is no
        fallback to 'triangles': that could mean millions of actors.
        """
        batch, self._glb_batch = self._glb_batch, []
        fixed = [b for b in batch if not b[0].recolorable]
        live = [b for b in batch if b[0].recolorable]
        actor = self._spawn_glb(fixed)
        if live:
            live_actor = self._spawn_glb(live)
            if live_actor is not None:
                self._glb_recolorable.append([live_actor, live])
            actor = actor or live_actor
        return actor

    def spawn_image(self, corners: List[FVector], mesh: MeshData,
                    opacity: float = 1.0) -> Optional[Any]:
        """
        Queue an image as one flat unlit quad (drawn by flush_glb in every
        mesh_mode). *mesh* carries .texture; its geometry is filled in here.

        corners: (x0,y0) (x1,y0) (x1,y1) (x0,y1) relative to the origin.
        Texture row 0 / column 0 holds the sample at (x0, y0), and texels sit
        on the samples, so the quad edge is the centre of the outer texels.
        """
        h, w = mesh.texture.shape[:2]
        u0, u1, v0, v1 = 0.5 / w, 1 - 0.5 / w, 0.5 / h, 1 - 0.5 / h
        mesh.vertices = np.array([(c.x, c.y, c.z) for c in corners], dtype=float)
        mesh.indices = np.array([[0, 1, 2], [0, 2, 3]])
        mesh.uvs = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]])
        return self.spawn_proc_mesh(mesh, (1.0, 1.0, 1.0, 1.0), opacity, mode='glb')

    def spawn_live_image(self, corners: List[FVector], mesh: MeshData):
        """Show an image like spawn_image, but as a plane with a texture, which
        is made quickly and used again for the next one of its size."""
        from PIL import Image
        from unreal_engine import FLinearColor
        mat = ue.load_object(Material, LIVE_IMAGE_MATERIAL)
        c = [np.array([q.x, q.y, q.z]) for q in corners]
        ex, ey = c[1] - c[0], c[3] - c[0]
        w, h = np.linalg.norm(ex), np.linalg.norm(ey)
        if min(w, h) < 1e-6:
            return None
        actor = self.world.actor_spawn(StaticMeshActor)
        smc = actor.StaticMeshComponent
        smc.Mobility = EComponentMobility.Movable
        smc.SetStaticMesh(ue.load_object(StaticMesh, '/Engine/BasicShapes/Plane.Plane'))
        o = self.origin
        mid_ = (c[0] + c[2]) / 2 + (o.x, o.y, o.z)
        rot = KismetMathLibrary.MakeRotFromXY(FVector(*(ex / w).tolist()),
                                              FVector(*(ey / h).tolist()))
        actor.set_actor_transform(FTransform(FVector(*mid_.tolist()), rot,
                                             FVector(w / 100.0, h / 100.0, 1.0)))
        mid = smc.create_material_instance_dynamic(mat)
        tex = self._image_texture(mesh.texture)
        rows, cols = mesh.texture.shape[:2]
        mid.set_material_texture_parameter('Texture', tex)
        mid.set_material_vector_parameter(
            'Size', FLinearColor(float(cols), float(rows), 0.0, 0.0))
        smc.set_material(0, mid)
        self._spawned.append(actor)
        self._live_images.append([mesh, actor, tex])
        self.note_extent(c)
        return actor

    def _image_texture(self, img: np.ndarray, tex=None):
        rows, cols = img.shape[:2]
        if tex is None:
            for i, (shape, old) in enumerate(self._live_textures):
                if shape == img.shape and old.is_valid():
                    tex = self._live_textures.pop(i)[1]
                    break
        if tex is None:
            tex = ue.create_transient_texture(cols, rows, 2)    # PF_B8G8R8A8
        data = np.full((rows, cols, 4), 255, np.uint8)
        data[:, :, :3] = np.rint(umc.linear_to_srgb(img) * 255)[:, :, ::-1]
        tex.texture_set_data(data.tobytes())
        return tex

    def refresh_colors(self, meshes: List[MeshData], fallback: List[Tuple]):
        """Push changed mesh.colors / mesh.texture to the spawned actors.
        fallback: each mesh's solid colour, used where colors is None."""
        shapes = {}         # id(ShapeInstances) -> (it, [(Instance, colour)])
        for mesh, color in zip(meshes, fallback):
            for part, ids in mesh.parts:
                c = self._part_color(mesh, ids, color)
                if isinstance(part, pc.Instance):
                    shapes.setdefault(id(part.batch), (part.batch, []))[1].append(
                        (part, c))
                    continue
                part.set_material_vector_parameter(
                    'Color', FVector(float(c[0]), float(c[1]), float(c[2])))
        for batch, changes in shapes.values():
            batch.recolor(changes)
        self._sections.refresh(meshes, fallback)
        changed = {id(m) for m in meshes}
        for mesh, _, tex in self._live_images:
            if id(mesh) in changed:
                self._image_texture(mesh.texture, tex)
        for entry in self._glb_recolorable:
            old, batch = entry
            if not any(id(b[0]) in changed for b in batch):
                continue
            new = self._spawn_glb(batch)        # raises → the old one stays
            if new is None:
                continue
            entry[0] = new
            self._spawned = [a for a in self._spawned if a is not old]
            try: old.actor_destroy()
            except Exception: pass

    def _spawn_glb(self, batch: List[Tuple]) -> Optional[Any]:
        data = build_glb(batch)
        if data is None:
            return None
        import os
        import tempfile
        from ue_spawn import spawn_gltf_runtime
        fd, path = tempfile.mkstemp(suffix='.glb', prefix='plot_')
        try:
            with os.fdopen(fd, 'wb') as fh:
                fh.write(data)
            actor = spawn_gltf_runtime(path, location=self.origin)
        finally:
            try: os.remove(path)
            except OSError: pass
        if actor is None:
            raise RuntimeError('glTFRuntime could not spawn the plot mesh')
        self._spawned.append(actor)
        return actor

    # Bezier / curvable plane (BP_CurvablePlane + PMC)

    def _proc_mesh_curvable_plane(self,
                                  mesh: MeshData,
                                  color: Tuple,
                                  opacity: float = 1.0) -> Optional[Any]:
        """
        Drive a single BP_CurvablePlane actor with the sampled surface mesh.

        Instead of spawning thousands of per-triangle plane actors, this mode
        spawns ONE BP_CurvablePlane Blueprint whose ProceduralMeshComponent
        is updated by calling a Blueprint-exposed function with the mesh
        vertices + indices.

        Expected Blueprint functions on BP_CurvablePlane (try in this order):
            1. SetSurface(Vertices: TArray<FVector>, Indices: TArray<int>)
            2. UpdateMesh  (Vertices: TArray<FVector>, Indices: TArray<int>)
            3. SetMeshData (Vertices: TArray<FVector>, Triangles: TArray<int>)

        If none of those are callable, the method logs a warning listing
        the exact signatures it tried and falls back to the triangles mode
        so the plot still shows.

        Control-point mode (also tried first): if the Blueprint exposes
            SetControlPoints(Points2D: TArray<FVector>, Rows: int, Cols: int)
        the factory sends only the sampled grid control points and lets
        the blueprint interpolate a bezier patch itself.  This is the
        cleanest path when BP_CurvablePlane is authored as a bezier patch.
        """
        try:
            from unreal_engine_tools import load_blueprint_class
        except Exception as e:
            if self.debug: print(f"{_P}curvable_plane: Blueprint class missing: {e}")
            return self._proc_mesh_triangles(mesh, color)

        bp_path = '/Game/Blueprints/Assets/BP_CurvablePlane.BP_CurvablePlane'
        try:
            bp = load_blueprint_class(bp_path)
        except Exception as e:
            ue.log_warning(
                f'{_P}curvable_plane: could not load "{bp_path}": {e}. '
                'Falling back to triangles mode.')
            return self._proc_mesh_triangles(mesh, color)
        if bp is None:
            ue.log_warning(
                f'{_P}curvable_plane: "{bp_path}" not found. '
                'Falling back to triangles mode.')
            return self._proc_mesh_triangles(mesh, color)

        # Spawn the actor at the plotter origin
        try:
            actor = self.world.actor_spawn(bp)
            actor.set_actor_location(self.origin)
        except Exception as e:
            ue.log_warning(
                f'{_P}curvable_plane: actor_spawn failed: {e}. '
                'Falling back to triangles mode.')
            return self._proc_mesh_triangles(mesh, color)

        # Build the FVector arrays UE expects
        verts_fv = []
        for v in mesh.vertices:
            verts_fv.append(FVector(float(v[0]), float(v[1]), float(v[2])))
        tris = []
        for f in mesh.indices:
            tris.append(int(f[0])); tris.append(int(f[1])); tris.append(int(f[2]))

        # Detect a grid structure for the control-point / bezier route.
        # Plotter grids are built as N×M sampled points → assume square-ish.
        n = len(verts_fv)
        rows = cols = 0
        if n > 0:
            s = int(round(math.sqrt(n)))
            if s * s == n:
                rows = cols = s
            else:
                # Try a non-square factorisation
                for r in range(2, n):
                    if n % r == 0:
                        rows, cols = r, n // r
                        if abs(rows - cols) < max(rows, cols) // 2:
                            break

        # Try each blueprint function signature in order
        attempted = []

        # 1. Bezier control-point API (preferred if available)
        if rows > 0 and cols > 0:
            attempted.append(f'SetControlPoints(verts, {rows}, {cols})')
            try:
                ok = actor.call_function('SetControlPoints',
                                         verts_fv, rows, cols)
                if ok is not False:
                    self._apply_color_on_actor(actor, color, opacity)
                    self._spawned.append(actor)
                    if self.debug:
                        print(f"{_P}curvable_plane: SetControlPoints "
                              f"({rows}x{cols}) on {actor.get_name()}")
                    return actor
            except Exception:
                pass

        # 2. Vertex + index explicit mesh API
        for fname in ('SetSurface', 'UpdateMesh', 'SetMeshData'):
            attempted.append(f'{fname}(verts, tris)')
            try:
                ok = actor.call_function(fname, verts_fv, tris)
                if ok is not False:
                    self._apply_color_on_actor(actor, color, opacity)
                    self._spawned.append(actor)
                    if self.debug:
                        print(f"{_P}curvable_plane: {fname}  "
                              f"{len(verts_fv)}v {len(tris)//3}t "
                              f"on {actor.get_name()}")
                    return actor
            except Exception:
                continue

        # 3. Nothing worked — log the tried signatures and fall back
        try:
            actor.actor_destroy()
        except Exception:
            pass
        ue.log_warning(
            f'{_P}curvable_plane: BP_CurvablePlane has no callable Python '
            'bridge.  Add ONE of the following Blueprint functions '
            '(marked "Call in Editor" / "BlueprintCallable") to '
            'BP_CurvablePlane:\n'
            '  • SetControlPoints(Points: TArray<FVector>, Rows: int, Cols: int)\n'
            '  • SetSurface    (Vertices: TArray<FVector>, Indices: TArray<int>)\n'
            '  • UpdateMesh    (Vertices: TArray<FVector>, Indices: TArray<int>)\n'
            '  • SetMeshData   (Vertices: TArray<FVector>, Triangles: TArray<int>)\n'
            f'Tried: {attempted}. '
            'Falling back to triangles mode for this call.')
        return self._proc_mesh_triangles(mesh, color)

    def _apply_color_on_actor(self, actor, color: Tuple, opacity: float):
        """
        Apply M_Color MID to every mesh/procedural component on *actor*.
        Used by curvable_plane mode where the color material lives on a
        single PMC instead of per-triangle plane components.
        """
        try:
            comps = actor.get_components()
        except Exception:
            return
        for c in comps:
            try:
                cls_name = c.get_class().get_name()
            except Exception:
                continue
            if 'MeshComponent' in cls_name or 'ProceduralMesh' in cls_name:
                try:
                    self._apply_color(c, color)
                except Exception:
                    pass

    # Text label

    def spawn_text(self, pos: FVector, text: str,
                   size: float = 10.0, color: Tuple = (1,1,1,1),
                   rotation: FRotator = None) -> Optional[Any]:
        """Spawn a Text3D label via BP_Cell.

        *rotation* orients the text.  Default (None) keeps the Blueprint's
        default orientation.  For ground_table grids, FRotator(0,0,0) faces
        +X; for wall_table, FRotator(-90,0,0) faces +Y.
        """
        if not UE_AVAILABLE or not self.world:
            print(f"{_P}text3d '{text}' @ ({pos.x:.0f},{pos.y:.0f},{pos.z:.0f})")
            return None
        if self.clip is not None:               # tick labels are just outside
            size_ = min(400.0, float(np.max((self.clip[1] - self.clip[0])[
                np.isfinite(self.clip[1] - self.clip[0])])))
            if not plot_clip.inside((pos.x, pos.y, pos.z), self.clip, 0.5 * size_):
                return None
        p = FVector(pos.x+self.origin.x, pos.y+self.origin.y, pos.z+self.origin.z)

        # Try BP_Cell (Text3D Blueprint)
        try:
            from unreal_engine_tools import load_blueprint_class
            bp = load_blueprint_class('/Game/Blueprints/Assets/BP_Cell.BP_Cell')
            if bp:
                actor = self.world.actor_spawn(bp, p)
                t3d = actor.get_actor_component('Text3DComponent')
                if t3d:
                    import display_settings
                    display_settings.paint_text(t3d)
                    t3d.Text = text
                    try:
                        sz = max(1.0, size) * 0.25
                        actor.set_actor_scale(FVector(sz/10, sz/10, sz/10))
                    except Exception:
                        pass
                if rotation is not None:
                    try:
                        actor.set_actor_rotation(rotation)
                    except Exception:
                        pass
                self._spawned.append(actor)
                return actor
        except Exception:
            pass

        # Fallback: small sphere as position marker
        try:
            r = max(5.0, size * 2)
            return self.spawn_sphere(pos, r, color)
        except Exception as e:
            if self.debug: print(f"{_P}text fallback error: {e}")
            return None

    # Tube mesh from CurveSegments

    def spawn_segments_as_tube(self,
                                segments: List[CurveSegment],
                                bounds: PlotBounds,
                                style: LineStyle,
                                mode: str = '3d') -> List[Any]:
        """Convert CurveSegments → tube meshes via TubeMeshBuilder, or splines
        in curve_mode 'spline'."""
        radius = bounds.line_radius(style)
        if (style.curve_mode or self.curve_mode) == 'spline':
            return self._spawn_segments_as_splines(
                segments, bounds, style, radius, mode)
        dash = style.dash_pattern
        if dash:
            dash = tuple(d * bounds.home[3] for d in dash)
        builder = TubeMeshBuilder(
            radius = radius,
            sides = style.circle_res,
            shape = style.shape,
            dash_pattern = dash,
            end_cap = style.end_cap,
            debug = self.debug,
            advanced_debug = self.adv,
        )
        actors, meshes = [], []
        batched = self.mesh_mode in ('glb', 'mesh_section')
        for seg in segments:
            if len(seg.points) < 2:
                continue
            if mode == '2d':
                pts = [bounds.to_uu(p.x, p.y, 0.0) for p in seg.points]
                pts = [(v.x, v.y, v.z) for v in pts]
            else:
                pts = [bounds.to_uu(p.x, p.y, p.z) for p in seg.points]
                pts = [(v.x, v.y, v.z) for v in pts]
            if batched:
                # Adaptive sampling emits thousands of points closer together
                # than the tube is thick; drop those that can't be seen.
                pts = _thin_points(pts, radius * 0.5)
                if len(pts) < 2:
                    continue
            parts = [pts] if self.clip is None else [
                [tuple(q) for q in part]
                for part in plot_clip.clip_polyline(pts, self.clip)]
            for part in parts:
                self.note_line(part, radius, style.color)
                meshes.append(builder.build(part))
        if self.mesh_mode == 'mesh_section' and len(meshes) > 1:
            meshes = [MeshData(*pc.merge_meshes(meshes))]   # one section
        for mesh in meshes:
            a = self.spawn_proc_mesh(mesh, style.color, style.opacity,
                                     collision=False)
            if a: actors.append(a)
        return actors

    def _spawn_segments_as_splines(self, segments: List[CurveSegment],
                                   bounds: PlotBounds, style: LineStyle,
                                   radius: float, mode: str) -> List[Any]:
        curves, lines = [], []
        for seg in segments:
            pts = [bounds.to_uu(p.x, p.y, 0.0 if mode == '2d' else p.z)
                   for p in seg.points]
            pts = _thin_points([(v.x, v.y, v.z) for v in pts], radius * 0.25)
            if len(pts) < 2:
                continue
            lines += ([pts] if self.clip is None
                      else plot_clip.clip_polyline(pts, self.clip))
        for pts in lines:
            if style.dash_pattern:
                on, off = style.dash_pattern
                curves += cut_dashes(pts, on * bounds.home[3],
                                     off * bounds.home[3])
            else:
                curves.append(pts)
        for c in curves:
            self.note_line(c, radius, style.color)
        if not UE_AVAILABLE or not self.world:
            print(f"{_P}splines: {len(curves)} curves color={style.color[:3]}")
            return []
        actor = pc.spawn_splines(self, curves, radius, style.color, style.opacity,
                                 style.shape, style.end_cap, up=bounds._oz)
        return [actor] if actor is not None else []

    # Cleanup

    def destroy_all(self):
        for a in self._spawned:
            try: a.actor_destroy()
            except Exception: pass
        self._spawned.clear()
        self.lines.clear()
        self.reset_batches()
        self._live_textures.clear()
        self.extent = None


# GRID & AXES RENDERER

class GridRenderer:
    """Render configurable axis grid lines, tick marks, and axis labels."""

    def __init__(self, factory: UnrealActorFactory,
                 bounds: PlotBounds,
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.factory = factory
        self.bounds = bounds
        self.actors: List[Any] = []
        self.debug = debug
        self.adv = advanced_debug

    def _ticks(self, axis: int, spacing: float) -> np.ndarray:
        """Drawn positions of the grid lines along *axis*. A log axis has
        them on powers of ten (every few when it spans many), or between
        them when it spans less than one."""
        b = self.bounds
        lo, hi = (b.x_range, b.y_range, b.z_range)[axis]
        if b.scales[axis] == 'log':
            raw = (hi - lo) / 8.0
            if raw >= 1.0:
                spacing = float(math.ceil(raw))
            else:
                e = 10.0 ** math.floor(math.log10(max(raw, 1e-12)))
                spacing = next(m * e for m in (1, 2, 5, 10) if raw <= m * e)
        return np.arange(math.ceil(lo / spacing) * spacing,
                         hi + spacing / 2, spacing)

    def _tick_label(self, axis: int, v: float, spacing: float) -> str:
        if self.bounds.scales[axis] == 'log':
            return log_tick_text(v)
        return plot_clip.tick_text(v, spacing)

    def _cross(self, axis: int) -> float:
        """Where the other axes cross *axis*: 0, or the low end of a log
        axis (whose 0 is the data value 1)."""
        b = self.bounds
        if b.scales[axis] == 'log':
            return (b.x_range, b.y_range, b.z_range)[axis][0]
        return 0.0

    def render_grid_2d(self, spacing: float = 1.0,
                       color: Tuple = (0.85,0.85,0.85,1.0),
                       radius: float = 1.0):
        """2D grid in the XY plane (Z=0).  Correct for all orientations."""
        b = self.bounds
        import numpy as np
        # Vertical lines (one per x tick, spanning y_range)
        for x in self._ticks(0, spacing):
            p0 = b.to_uu(x, b.y_range[0], 0)
            p1 = b.to_uu(x, b.y_range[1], 0)
            self.factory.spawn_cylinder(p0, p1, radius, color)
        # Horizontal lines (one per y tick, spanning x_range)
        for y in self._ticks(1, spacing):
            p0 = b.to_uu(b.x_range[0], y, 0)
            p1 = b.to_uu(b.x_range[1], y, 0)
            self.factory.spawn_cylinder(p0, p1, radius, color)
        _dbg("grid_2d rendered", self.debug)

    def render_grid_3d(self, spacing: float = 1.0,
                       color: Tuple = (0.85,0.85,0.85,1.0),
                       radius: float = 0.8):
        """Full 3D box grid: all three axis families."""
        b = self.bounds
        import numpy as np
        xs = self._ticks(0, spacing)
        ys = self._ticks(1, spacing)
        zs = self._ticks(2, spacing)
        # X-axis lines along Y
        for z in zs:
            for x in xs:
                p0 = b.to_uu(x, b.y_range[0], z)
                p1 = b.to_uu(x, b.y_range[1], z)
                self.factory.spawn_cylinder(p0, p1, radius, color)
        # Y-axis lines along X
        for z in zs:
            for y in ys:
                p0 = b.to_uu(b.x_range[0], y, z)
                p1 = b.to_uu(b.x_range[1], y, z)
                self.factory.spawn_cylinder(p0, p1, radius, color)
        # Z-axis lines
        for x in xs:
            for y in ys:
                p0 = b.to_uu(x, y, b.z_range[0])
                p1 = b.to_uu(x, y, b.z_range[1])
                self.factory.spawn_cylinder(p0, p1, radius, color)
        _dbg("grid_3d rendered", self.debug)

    def render_axes_2d(self, color: Tuple = (1.0,1.0,1.0,1.0), radius: float = 2.0):
        b = self.bounds
        cx, cy = self._cross(0), self._cross(1)
        # X axis (horizontal)
        self.factory.spawn_cylinder(b.to_uu(b.x_range[0],cy,0),
                                     b.to_uu(b.x_range[1],cy,0), radius, color)
        # Y axis (vertical, in XY plane, Z=0)
        self.factory.spawn_cylinder(b.to_uu(cx,b.y_range[0],0),
                                     b.to_uu(cx,b.y_range[1],0), radius, color)

    def render_axes_3d(self, color: Tuple = (1.0,1.0,1.0,1.0), radius: float = 2.0):
        b = self.bounds
        cx, cy, cz = self._cross(0), self._cross(1), self._cross(2)
        self.factory.spawn_cylinder(b.to_uu(b.x_range[0],cy,cz),
                                     b.to_uu(b.x_range[1],cy,cz), radius, color)
        self.factory.spawn_cylinder(b.to_uu(cx,b.y_range[0],cz),
                                     b.to_uu(cx,b.y_range[1],cz), radius, color)
        self.factory.spawn_cylinder(b.to_uu(cx,cy,b.z_range[0]),
                                     b.to_uu(cx,cy,b.z_range[1]), radius, color)

    def render_tick_labels(self, spacing: float = 1.0,
                           color: Tuple = (0.8,0.8,0.8,1.0)):
        """Spawn Text3D labels at each gridline in the XY plane (Z=0)."""
        b = self.bounds
        import numpy as np
        # X-axis tick labels (below the grid)
        for x in self._ticks(0, spacing):
            pos = b.to_uu(x, b.y_range[0] - 0.3 / b.zoom, 0)
            self.factory.spawn_text(pos, self._tick_label(0, x, spacing), size=5.0, color=color)
        # Y-axis tick labels (left of the grid)
        for y in self._ticks(1, spacing):
            pos = b.to_uu(b.x_range[0] - 0.4 / b.zoom, y, 0)
            self.factory.spawn_text(pos, self._tick_label(1, y, spacing), size=5.0, color=color)

    def render_tick_labels_3d(self, spacing: float = 1.0,
                              color: Tuple = (0.8,0.8,0.8,1.0)):
        """Spawn Text3D tick labels on all three axes of a 3D grid."""
        b = self.bounds
        import numpy as np

        # X-axis labels along the front-bottom edge
        for x in self._ticks(0, spacing):
            pos = b.to_uu(x, b.y_range[0] - 0.3 / b.zoom, b.z_range[0])
            self.factory.spawn_text(pos, self._tick_label(0, x, spacing), size=5.0, color=color,
                                    rotation=FRotator(0, 0, 0))

        # Y-axis labels along the left-bottom edge
        for y in self._ticks(1, spacing):
            pos = b.to_uu(b.x_range[0] - 0.3 / b.zoom, y, b.z_range[0])
            self.factory.spawn_text(pos, self._tick_label(1, y, spacing), size=5.0, color=color,
                                    rotation=FRotator(0, 0, 90))

        # Z-axis labels along the left-front edge
        for z in self._ticks(2, spacing):
            pos = b.to_uu(b.x_range[0] - 0.3 / b.zoom, b.y_range[0] - 0.3 / b.zoom, z)
            self.factory.spawn_text(pos, self._tick_label(2, z, spacing), size=5.0, color=color,
                                    rotation=FRotator(0, 0, 0))

    def render_axis_labels(self, xlabel='', ylabel='', zlabel=''):
        b = self.bounds
        if xlabel:
            pos = b.to_uu((b.x_range[0]+b.x_range[1])/2, b.y_range[0]-0.7, 0)
            self.factory.spawn_text(pos, xlabel, size=8.0)
        if ylabel:
            pos = b.to_uu(b.x_range[0]-0.9, (b.y_range[0]+b.y_range[1])/2, 0)
            self.factory.spawn_text(pos, ylabel, size=8.0)
        if zlabel:
            pos = b.to_uu(b.x_range[0]-0.9, 0,
                           (b.z_range[0]+b.z_range[1])/2)
            self.factory.spawn_text(pos, zlabel, size=8.0)


# RECOLORABLE SURFACE

@dataclass
class _Paint:
    """One shown mesh or image and how to colour it."""
    mesh:      MeshData
    xyz:       np.ndarray          # (N, 3) math-space positions
    base:      Callable            # base(colormap or None) -> (N,3) or None
    solid:     Tuple
    image:     bool = False        # colours go to mesh.texture
    fn:        Optional[Callable] = None
    colormap:  Any = None
    suggested: Any = None          # colormap that suits fn

    def apply(self):
        if self.fn is not None:
            c = umc.colors_from_values(
                umc.evaluate(self.fn, list(self.xyz.T)),
                self.colormap or self.suggested or 'viridis')
        else:
            c = self.base(self.colormap)
        if self.image:
            self.mesh.texture = c.reshape(self.mesh.grid + (3,))
        else:
            self.mesh.colors = c


# MATH PLOTTER  — main API class

class MathPlotter(PlotInteraction):
    """
    Unified math plotter for Unreal Engine 4.27.

    Supports matplotlib, seaborn, ggplot/Grammar-of-Graphics APIs.
    All APIs use the same internal queue → same renderer.

    Args:
        world:          UE world object (None = offline / test mode)
        origin:         FVector world-space origin for this plot
        bounds:         PlotBounds (x/y/z range + units_per_uu)
        zoom:           camera zoom factor (adjusts adaptive tolerance)
        ga_backend:     'vga' | 'pga' | 'cga' | 'sta' | 'custom'
        debug:          print per-operation summaries
        advanced_debug: print full arrays, timing, GA grade tables
    """

    def __init__(self,
                 world=None,
                 origin: FVector = None,
                 bounds: PlotBounds = None,
                 zoom: float = 1.0,
                 ga_backend: str = 'vga',
                 debug: bool = False,
                 advanced_debug: bool = False):
        self.world = world
        self.bounds = bounds or PlotBounds()
        self.zoom = zoom
        self.debug = debug
        self.adv = advanced_debug

        # GA backend
        self.ga = GABackend(backend=ga_backend,
                            debug=debug,
                            advanced_debug=advanced_debug)

        # Unreal factory
        self.factory = UnrealActorFactory(
            world, origin or FVector(0,0,0),
            debug=debug, advanced_debug=advanced_debug)

        # Grid renderer
        self.grid_renderer = GridRenderer(
            self.factory, self.bounds,
            debug=debug, advanced_debug=advanced_debug)

        # State
        self._queue:        List[Dict] = []
        self.render_errors: List[str] = []   # filled by show()
        self._style_index:  int = 0
        self._pending_style: Dict[str, Any] = {}
        self._paints:       List['_Paint'] = []      # surfaces recolor() can change
        self._show_grid:    bool = False
        self._grid_mode:    str = '2d'
        self._warned_scale: Dict[str, bool] = {}
        self._grid_spacing: float = 1.0
        self._title:        str = ''
        self._xlabel:       str = ''
        self._ylabel:       str = ''
        self._zlabel:       str = ''
        self._quick = False         # drawing while the view moves
        self._repaint = None        # colours set by recolor(), when drawn again
        self._images: List[Tuple] = []
        self._pixel_cost: Dict[int, float] = {}     # seconds, by item
        self._reveal: Optional[int] = None  # animate(): items drawn; None = all
        self._script = None                 # animate()'s running steps
        self._anim = None                   # (steps, interval), to play again
        self._anim_ticker = None
        self._play_state = 'ready'          # or 'playing', 'paused'
        self._button = None                 # animate()'s play sphere
        self._init_interaction()

        if self.debug:
            print(f"{_P}MathPlotter init  bounds={self.bounds}  "
                  f"ga_backend={ga_backend}  debug={debug}  adv={advanced_debug}")

    # Surface render mode

    @property
    def mesh_mode(self) -> str:
        """Surface render mode: 'mesh_section' | 'triangles' | 'spheres' |
        'sphere_lines' | 'curvable_plane' | 'glb'."""
        return self.factory.mesh_mode

    @mesh_mode.setter
    def mesh_mode(self, value: str):
        self.factory.mesh_mode = value

    @property
    def curve_mode(self) -> str:
        """Curve render mode: 'tube' | 'spline'."""
        return self.factory.curve_mode

    @curve_mode.setter
    def curve_mode(self, value: str):
        self.factory.curve_mode = _check_curve_mode(value)

    @property
    def point_mesh(self) -> str:
        """Mesh path for point vertices in spheres/sphere_lines modes.
        Default: '/Engine/BasicShapes/Sphere.Sphere'."""
        return self.factory.point_mesh

    @point_mesh.setter
    def point_mesh(self, value: str):
        self.factory.point_mesh = value

    # Style helpers

    def _next_style(self, **kw) -> LineStyle:
        """Return the next auto-cycle style, overridden by kw and pending aes."""
        base = LineStyle.from_palette(self._style_index)
        self._style_index += 1
        if self._pending_style:
            # Merge only what aes() was given; the rest keeps its defaults
            for k, v in self._pending_style.items():
                setattr(base, k, v)
            self._pending_style = {}
        for k, v in kw.items():
            if hasattr(base, k):
                setattr(base, k, v)
        if isinstance(base.color, str):
            base.color = umc.hex_to_linear(base.color) + (1.0,)
        if base.curve_mode is not None:
            _check_curve_mode(base.curve_mode)
        return base

    def _explicit_color(self, kw: Dict) -> bool:
        """Did the caller pick a colour? (call before _next_style)"""
        return 'color' in kw or 'color' in self._pending_style

    def _color_spec(self, color_fn, variables, colormap, vmin, vmax, scale) -> Dict:
        """Validate colour arguments now, so mistakes raise at the call."""
        if colormap is not None:
            umc.check_colormap(colormap)
        if scale not in umc.SCALES:
            raise ValueError(f"unknown color_scale '{scale}'. "
                             f"Use one of: {', '.join(umc.SCALES)}")
        if color_fn is not None:
            if SYMPY_AVAILABLE and isinstance(color_fn, _sp.Basic):
                color_fn = SymbolicCompiler.compile(color_fn, list(variables))
            else:
                color_fn = umc.to_color_fn(color_fn, variables)
        return dict(fn=color_fn, colormap=colormap,
                    vmin=vmin, vmax=vmax, scale=scale)

    def _resolve_fn(self, f, vars=('x',)) -> Callable:
        """Compile SymPy expression or pass-through callable."""
        if SYMPY_AVAILABLE and isinstance(f, _sp.Basic):
            return SymbolicCompiler.compile(f, list(vars))
        if callable(f):
            return f
        raise TypeError(f"Expected callable or SymPy expression, got {type(f)}")

    def _safe_call(self, fn, *args):
        try:
            return float(fn(*args))
        except Exception:
            return None

    # ══ 2D PLOTS ══

    def plot(self, f, x_range: Vec2 = None, n: int = 128,
             show_inflections: bool = False, adaptive: bool = True,
             **kw) -> 'MathPlotter':
        """y = f(x) explicit curve.

        adaptive=False samples exactly n even points instead of refining
        where the curve bends; use it for chaotic curves, which would
        otherwise refine to full depth everywhere.
        """
        fn = self._resolve_fn(f, ('x',))
        x_range = self._range(0, x_range)
        style = self._next_style(**kw)
        self._queue.append(dict(type='plot', fn=fn, x_range=x_range,
                                n=n, style=style, adaptive=adaptive,
                                show_inflections=show_inflections))
        if self.debug: print(f"{_P}queued plot x={x_range}")
        return self

    def implicit(self, F, resolution: int = 80, **kw) -> 'MathPlotter':
        """F(x,y)=0 implicit contour."""
        fn = self._resolve_fn(F, ('x','y'))
        style = self._next_style(**kw)
        self._queue.append(dict(type='implicit', fn=fn,
                                resolution=resolution, style=style))
        if self.debug: print(f"{_P}queued implicit res={resolution}")
        return self

    def contour(self, F, levels: List[float] = None,
                resolution: int = 60, colormap=None, **kw) -> 'MathPlotter':
        """Contour lines of F(x,y) at given level values. Several levels are
        coloured by value ('viridis') unless color= is given."""
        fn = self._resolve_fn(F, ('x','y'))
        levels = list(levels) if levels is not None and len(levels) else [0.0]
        if colormap is not None:
            umc.check_colormap(colormap)
        elif len(levels) > 1 and not self._explicit_color(kw):
            colormap = 'viridis'
        style = self._next_style(**kw)
        self._queue.append(dict(type='contour', fn=fn, colormap=colormap,
                                levels=levels, resolution=resolution,
                                style=style))
        if self.debug: print(f"{_P}queued contour levels={levels}")
        return self

    def heatmap(self, F, resolution: int = 64, colormap='viridis',
                vmin=None, vmax=None, color_scale: str = 'linear',
                **kw) -> 'MathPlotter':
        """F(x,y) as a flat image in the plot's XY plane. A complex-valued F
        is domain coloured."""
        fn = self._resolve_fn(F, ('x','y'))
        spec = self._color_spec(None, ('x','y'), colormap, vmin, vmax, color_scale)
        style = self._next_style(**kw)
        self._queue.append(dict(type='heatmap', fn=fn, color_spec=spec,
                                resolution=resolution, style=style))
        if self.debug: print(f"{_P}queued heatmap res={resolution}")
        return self

    def scatter(self, points, **kw) -> 'MathPlotter':
        """Scatter plot of 2D or 3D points."""
        style = self._next_style(**kw)
        self._queue.append(dict(type='scatter', points=list(points), style=style))
        if self.debug: print(f"{_P}queued scatter {len(points)} pts")
        return self

    def line(self, p1, p2, **kw) -> 'MathPlotter':
        """Straight line between two points."""
        style = self._next_style(**kw)
        self._queue.append(dict(type='line', p1=p1, p2=p2, style=style))
        return self

    def band(self, f_lo, f_hi, x_range: Vec2 = None,
             n: int = 64, **kw) -> 'MathPlotter':
        """Ribbon / band between f_lo(x) and f_hi(x)."""
        fn_lo = self._resolve_fn(f_lo, ('x',))
        fn_hi = self._resolve_fn(f_hi, ('x',))
        x_range = self._range(0, x_range)
        style = self._next_style(**kw)
        self._queue.append(dict(type='band', fn_lo=fn_lo, fn_hi=fn_hi,
                                x_range=x_range, n=n, style=style))
        if self.debug: print(f"{_P}queued band")
        return self

    # ══ 3D SURFACES ══

    def plot3d(self, f,
               x_range: Vec2 = None,
               y_range: Vec2 = None,
               resolution: int = 64,
               color_fn=None, colormap=None, vmin=None, vmax=None,
               color_scale: str = 'linear', **kw) -> 'MathPlotter':
        """z = f(x,y) explicit surface — primary 3D plot method.
        color_fn(x,y) colours it independently of its height; colormap alone
        colours by height; neither gives one solid colour."""
        fn = self._resolve_fn(f, ('x','y'))
        x_range = self._range(0, x_range)
        y_range = self._range(1, y_range)
        spec = self._color_spec(color_fn, ('x','y'), colormap,
                                vmin, vmax, color_scale)
        style = self._next_style(**kw)
        self._queue.append(dict(type='plot3d', fn=fn, color_spec=spec,
                                x_range=x_range, y_range=y_range,
                                resolution=resolution, style=style))
        if self.debug: print(f"{_P}queued plot3d res={resolution}")
        return self

    def parametric_surface(self, fx, fy, fz,
                            u_range: Vec2 = (0.0, 1.0),
                            v_range: Vec2 = (0.0, 1.0),
                            resolution: int = 48,
                            color_fn=None, colormap=None, vmin=None, vmax=None,
                            color_scale: str = 'linear', **kw) -> 'MathPlotter':
        """Parametric surface (u,v) → (x,y,z), optionally coloured by
        color_fn(u,v)."""
        spec = self._color_spec(color_fn, ('u','v'), colormap,
                                vmin, vmax, color_scale)
        _fx = self._resolve_fn(fx, ('u','v'))
        _fy = self._resolve_fn(fy, ('u','v'))
        _fz = self._resolve_fn(fz, ('u','v'))
        style = self._next_style(**kw)
        self._queue.append(dict(type='parametric_surface',
                                fx=_fx, fy=_fy, fz=_fz, color_spec=spec,
                                u_range=u_range, v_range=v_range,
                                resolution=resolution, style=style))
        if self.debug: print(f"{_P}queued parametric_surface res={resolution}")
        return self

    def plot_curve3d(self, fx, fy, fz,
                     t_range: Vec2 = (0.0, 1.0),
                     n: int = 128, **kw) -> 'MathPlotter':
        """Parametric 3D curve (t) → (x,y,z)."""
        _fx = self._resolve_fn(fx, ('t',))
        _fy = self._resolve_fn(fy, ('t',))
        _fz = self._resolve_fn(fz, ('t',))
        style = self._next_style(**kw)
        self._queue.append(dict(type='plot_curve3d',
                                fx=_fx, fy=_fy, fz=_fz,
                                t_range=t_range, n=n, style=style))
        if self.debug: print(f"{_P}queued plot_curve3d t={t_range}")
        return self

    def wireframe(self, f,
                  x_range: Vec2 = None,
                  y_range: Vec2 = None,
                  resolution: int = 20, **kw) -> 'MathPlotter':
        """Wireframe of z=f(x,y) — surfaces lines along u/v isoparametric curves."""
        fn = self._resolve_fn(f, ('x','y'))
        x_range = self._range(0, x_range)
        y_range = self._range(1, y_range)
        style = self._next_style(**kw)
        self._queue.append(dict(type='wireframe', fn=fn,
                                x_range=x_range, y_range=y_range,
                                resolution=resolution, style=style))
        if self.debug: print(f"{_P}queued wireframe res={resolution}")
        return self

    def colormap_surface(self, f,
                          x_range: Vec2 = None,
                          y_range: Vec2 = None,
                          resolution: int = 64,
                          colormap: str = 'viridis',
                          color_fn=None, vmin=None, vmax=None,
                          color_scale: str = 'linear', **kw) -> 'MathPlotter':
        """z=f(x,y) surface coloured by z, or by color_fn(x,y) if given."""
        spec = self._color_spec(color_fn, ('x','y'), colormap,
                                vmin, vmax, color_scale)
        fn = self._resolve_fn(f, ('x','y'))
        x_range = self._range(0, x_range)
        y_range = self._range(1, y_range)
        style = self._next_style(**kw)
        self._queue.append(dict(type='colormap_surface', fn=fn,
                                x_range=x_range, y_range=y_range,
                                resolution=resolution,
                                color_spec=spec, style=style))
        if self.debug: print(f"{_P}queued colormap_surface cmap={colormap}")
        return self

    def isosurface(self, F, iso_value: float = 0.0,
                   x_range=None, y_range=None, z_range=None,
                   resolution: int = 40, smooth: int = 0,
                   color_fn=None, colormap=None, vmin=None, vmax=None,
                   color_scale: str = 'linear', **kw) -> 'MathPlotter':
        """F(x,y,z)=iso_value mesh via marching cubes, optionally coloured by
        color_fn(x,y,z)."""
        fn = self._resolve_fn(F, ('x','y','z'))
        spec = self._color_spec(color_fn, ('x','y','z'), colormap,
                                vmin, vmax, color_scale)
        style = self._next_style(**kw)
        self._queue.append(dict(type='isosurface', fn=fn, color_spec=spec,
                                iso_value=iso_value,
                                x_range=self._range(0, x_range),
                                y_range=self._range(1, y_range),
                                z_range=self._range(2, z_range),
                                resolution=resolution, smooth=smooth, style=style))
        if self.debug: print(f"{_P}queued isosurface iso={iso_value}")
        return self

    def intersection(self, F1, F2, mode: str = '2d',
                     resolution: int = 80, **kw) -> 'MathPlotter':
        """Highlight curve/surface where F1 = F2."""
        fn1 = self._resolve_fn(F1, ('x','y') if mode=='2d' else ('x','y','z'))
        fn2 = self._resolve_fn(F2, ('x','y') if mode=='2d' else ('x','y','z'))
        style = self._next_style(**kw)
        self._queue.append(dict(type='intersection', F1=fn1, F2=fn2,
                                mode=mode, resolution=resolution, style=style))
        if self.debug: print(f"{_P}queued intersection mode={mode}")
        return self

    def riemann_surface(self, kind: str = 'sqrt',
                        r_range: Vec2 = (0.05, 3.0),
                        resolution: int = 64,
                        sheet_gap: float = 0.3,
                        n_sheets: int = 3,
                        p: int = 1, q: int = 4, **kw) -> 'MathPlotter':
        """Multi-sheet Riemann surface. kind: 'sqrt'|'cbrt'|'log'|'pow'."""
        self._queue.append(dict(type='riemann_surface', kind=kind,
                                r_range=r_range, resolution=resolution,
                                sheet_gap=sheet_gap, n_sheets=n_sheets,
                                p=p, q=q, kw=kw))
        if self.debug: print(f"{_P}queued riemann_surface kind={kind}")
        return self

    def domain_color(self, f, resolution: int = 128,
                     x_range=None, y_range=None) -> 'MathPlotter':
        """Domain coloring for f(z): C→C."""
        fn = self._resolve_fn(f, ('z',))
        x_range = self._range(0, x_range)
        y_range = self._range(1, y_range)
        self._queue.append(dict(type='domain_color', fn=fn,
                                resolution=resolution,
                                x_range=x_range, y_range=y_range))
        if self.debug: print(f"{_P}queued domain_color res={resolution}")
        return self

    # ══ VECTOR FIELDS ══

    def vector(self, v, origin=(0,0,0), **kw) -> 'MathPlotter':
        """Single vector arrow."""
        style = self._next_style(**kw)
        self._queue.append(dict(type='vector', v=v, origin=origin, style=style))
        return self

    def vector_field(self, F, density: int = 8, normalize: bool = True,
                     scale: float = 0.4, mode: str = '2d',
                     colormap=None, **kw) -> 'MathPlotter':
        """Vector field arrows on a grid, coloured by |F| ('viridis') unless
        color= is given."""
        fn = self._resolve_fn(F, ('x','y') if mode=='2d' else ('x','y','z'))
        if colormap is not None:
            umc.check_colormap(colormap)
        elif not self._explicit_color(kw):
            colormap = 'viridis'
        style = self._next_style(**kw)
        self._queue.append(dict(type='vector_field', fn=fn, colormap=colormap,
                                density=density, normalize=normalize,
                                scale=scale, mode=mode, style=style))
        if self.debug: print(f"{_P}queued vector_field density={density} mode={mode}")
        return self

    def streamline(self, F, seed,
                   step: float = 0.05, max_steps: int = 400,
                   mode: str = '2d', **kw) -> 'MathPlotter':
        """Integral curve (streamline) of a vector field."""
        fn = self._resolve_fn(F, ('x','y') if mode=='2d' else ('x','y','z'))
        style = self._next_style(**kw)
        self._queue.append(dict(type='streamline', fn=fn, seed=seed,
                                step=step, max_steps=max_steps,
                                mode=mode, style=style))
        if self.debug: print(f"{_P}queued streamline seed={seed}")
        return self

    # ══ GEOMETRIC ALGEBRA ══

    def ga_primitive(self, mv, origin: Vec3 = (0,0,0),
                     scale: float = 1.0, **kw) -> 'MathPlotter':
        """
        Render a kingdon multivector. Grade auto-detected:
          0 → scalar label
          1 → arrow (vector)
          2 → plane patch (bivector)
          3 → cube outline (trivector)
          4+ → projected vector representation
        Alias: plot_ga()
        """
        style = self._next_style(**kw)
        if self.adv:
            self.ga.debug_print(mv, label='ga_primitive()')
        self._queue.append(dict(type='ga', mv=mv, origin=origin,
                                scale=scale, style=style))
        if self.debug:
            grade = GABackend.detect_grade(mv)
            print(f"{_P}queued ga_primitive grade={grade} origin={origin}")
        return self

    def plot_ga(self, mv, origin: Vec3 = (0,0,0),
                scale: float = 1.0, **kw) -> 'MathPlotter':
        """Alias for ga_primitive()."""
        return self.ga_primitive(mv, origin, scale, **kw)

    def ga_rotor(self, R, target_mv,
                 origin: Vec3 = (0,0,0), scale: float = 1.0,
                 steps: int = 12, **kw) -> 'MathPlotter':
        """
        Visualise a rotor R acting on target_mv.
        Shows the original multivector, the rotated result, and
        arc arrows indicating the rotation path.
        """
        style = self._next_style(**kw)
        if self.adv:
            axis, angle = GABackend.rotor_to_axis_angle(R)
            print(f"{_PA} ga_rotor axis={axis} angle={math.degrees(angle):.2f}°")
        self._queue.append(dict(type='ga_rotor', R=R, target_mv=target_mv,
                                origin=origin, scale=scale, steps=steps,
                                style=style))
        if self.debug: print(f"{_P}queued ga_rotor")
        return self

    def ga_meet(self, mv1, mv2,
                origin: Vec3 = (0,0,0), scale: float = 1.0, **kw) -> 'MathPlotter':
        """Render meet (intersection) of two multivectors."""
        style = self._next_style(**kw)
        self._queue.append(dict(type='ga_meet', mv1=mv1, mv2=mv2,
                                origin=origin, scale=scale, style=style))
        if self.debug: print(f"{_P}queued ga_meet")
        return self

    def ga_join(self, mv1, mv2,
                origin: Vec3 = (0,0,0), scale: float = 1.0, **kw) -> 'MathPlotter':
        """Render join (span) of two multivectors."""
        style = self._next_style(**kw)
        self._queue.append(dict(type='ga_join', mv1=mv1, mv2=mv2,
                                origin=origin, scale=scale, style=style))
        if self.debug: print(f"{_P}queued ga_join")
        return self

    def ga_spread(self, mv,
                  origin: Vec3 = (0,0,0),
                  scale: float = 1.0,
                  max_subviews: int = 4, **kw) -> 'MathPlotter':
        """
        Decompose a multivector into sub-views in a row, each showing the part
        of one grade.
        """
        style = self._next_style(**kw)
        self._queue.append(dict(type='ga_spread', mv=mv, origin=origin,
                                scale=scale, max_subviews=max_subviews,
                                style=style))
        if self.debug: print(f"{_P}queued ga_spread max={max_subviews}")
        return self

    # ══ N-DIMENSIONAL ══

    def spread(self, fn, var_names: List[str], var_ranges: List[Vec2],
               max_subplots: int = 9, resolution: int = 32,
               subplot_spacing: float = 12.0) -> 'MathPlotter':
        """
        Render an nD function as a grid of 3D surface projections.
        Each sub-plot shows f varying over two chosen dimensions
        with remaining dimensions fixed at midpoints.
        """
        self._queue.append(dict(type='spread', fn=fn,
                                var_names=var_names,
                                var_ranges=var_ranges,
                                max_subplots=max_subplots,
                                resolution=resolution,
                                subplot_spacing=subplot_spacing))
        if self.debug:
            print(f"{_P}queued spread {len(var_names)}D -> {max_subplots} projections")
        return self

    # ══ AXES & DECORATION ══

    def grid(self, show: bool = True, spacing: float = 1.0,
             mode: str = '2d', **kw) -> 'MathPlotter':
        self._show_grid = show
        self._grid_spacing = spacing
        self._grid_mode = mode
        return self

    def title(self, t: str) -> 'MathPlotter':
        self._title = t; return self

    def xlabel(self, x: str) -> 'MathPlotter':
        self._xlabel = x; return self

    def ylabel(self, y: str) -> 'MathPlotter':
        self._ylabel = y; return self

    def zlabel(self, z: str) -> 'MathPlotter':
        self._zlabel = z; return self

    def xlim(self, lo, hi) -> 'MathPlotter':
        self.bounds.x_range = self.bounds.drawn_range(0, (lo, hi)); return self

    def ylim(self, lo, hi) -> 'MathPlotter':
        self.bounds.y_range = self.bounds.drawn_range(1, (lo, hi)); return self

    def zlim(self, lo, hi) -> 'MathPlotter':
        self.bounds.z_range = self.bounds.drawn_range(2, (lo, hi)); return self

    # ── axis scales (matplotlib's xscale / yscale) ──

    def xscale(self, scale: str = 'linear') -> 'MathPlotter':
        """'log' draws x in powers of ten, as plt.xscale('log'); 'linear'
        (the default) as usual. Call it before or after plotting."""
        return self._set_scale(0, scale)

    def yscale(self, scale: str = 'linear') -> 'MathPlotter':
        """'log' or 'linear' y axis; see xscale."""
        return self._set_scale(1, scale)

    def zscale(self, scale: str = 'linear') -> 'MathPlotter':
        """'log' or 'linear' z axis; see xscale."""
        return self._set_scale(2, scale)

    def loglog(self) -> 'MathPlotter':
        """Log x and y axes."""
        return self.xscale('log').yscale('log')

    def semilogx(self) -> 'MathPlotter':
        """Log x axis, linear y."""
        return self.xscale('log').yscale('linear')

    def semilogy(self) -> 'MathPlotter':
        """Linear x axis, log y."""
        return self.xscale('linear').yscale('log')

    def get_xscale(self) -> str: return self.bounds.scales[0]
    def get_yscale(self) -> str: return self.bounds.scales[1]
    def get_zscale(self) -> str: return self.bounds.scales[2]

    def _set_scale(self, axis: int, scale: str) -> 'MathPlotter':
        b = self.bounds
        old = b.scales[axis]
        if check_scale(scale) == old:
            return self
        key = ('x_range', 'y_range', 'z_range')[axis]

        def moved(rng):
            lo, hi = (from_scale(float(r), old) for r in rng)
            if scale == 'log' and (lo <= 0 or hi <= 0):
                # Keep the positive part, as matplotlib's autoscale would
                hi = hi if hi > 0 else 10.0
                lo = lo if lo > 0 else min(hi / 1000.0, 0.1)
            return tuple(float(to_scale(v, scale)) for v in (lo, hi))

        home = list(b.home)
        home[axis] = moved(home[axis])
        b.home = tuple(home)
        setattr(b, key, moved(getattr(b, key)))
        scales = list(b.scales)
        scales[axis] = scale
        b.scales = tuple(scales)
        for item in self._queue:            # their ranges are in drawn space
            if item.get(key) is not None:
                item[key] = moved(item[key])
        if self.debug: print(f"{_P}{'xyz'[axis]}scale {scale}")
        return self

    def _range(self, axis: int, rng) -> Vec2:
        """A plot method's data range along *axis* (None: the plot's own)
        in drawn space."""
        if rng is None or not len(rng):
            return (self.bounds.x_range, self.bounds.y_range,
                    self.bounds.z_range)[axis]
        return self.bounds.drawn_range(axis, rng)

    # What of each queued item is data along an axis. A function's entry is
    # (axis of each argument or None, axis of its result or None).
    _SCALED_FNS = {
        'plot':      {'fn': ((0,), 1)},
        'band':      {'fn_lo': ((0,), 1), 'fn_hi': ((0,), 1)},
        'implicit':  {'fn': ((0, 1), None)},
        'contour':   {'fn': ((0, 1), None)},
        'heatmap':   {'fn': ((0, 1), None)},
        'plot3d':    {'fn': ((0, 1), 2)},
        'wireframe': {'fn': ((0, 1), 2)},
        'colormap_surface': {'fn': ((0, 1), 2)},
        'isosurface': {'fn': ((0, 1, 2), None)},
        'plot_curve3d': {'fx': ((None,), 0), 'fy': ((None,), 1),
                         'fz': ((None,), 2)},
        'parametric_surface': {'fx': ((None, None), 0),
                               'fy': ((None, None), 1),
                               'fz': ((None, None), 2)},
    }
    _SCALED_POINTS = {'scatter': ('points',), 'line': ('p1', 'p2')}

    def _scaled(self, item: Dict) -> Dict:
        """*item* (a copy, changed in place) with its data moved to drawn
        space on log axes."""
        scales = self.bounds.scales
        if all(sc == 'linear' for sc in scales):
            return item
        t = item.get('type')
        for key, (ins, out) in self._SCALED_FNS.get(t, {}).items():
            item[key] = self._scaled_fn(item[key], ins, out)
        spec = item.get('color_spec')
        if spec and spec.get('fn') is not None and t in self._SCALED_FNS \
                and 'fn' in self._SCALED_FNS[t]:
            ins = self._SCALED_FNS[t]['fn'][0]
            item['color_spec'] = {**spec,
                                  'fn': self._scaled_fn(spec['fn'], ins, None)}
        if t == 'scatter':
            pts = [self._scaled_point(p) for p in item['points']]
            item['points'] = [p for p in pts if p is not None]
        elif t == 'line':
            p1, p2 = self._scaled_point(item['p1']), self._scaled_point(item['p2'])
            if p1 is None or p2 is None:
                return None
            item['p1'], item['p2'] = p1, p2
        elif t not in self._SCALED_FNS and not self._warned_scale.get(t):
            self._warned_scale[t] = True
            print(f"{_P}WARNING: {t} is drawn on linear axes only; "
                  f"log axes leave it as it is")
        return item

    def _scaled_fn(self, fn, ins, out):
        scales = self.bounds.scales
        if not any(a is not None and scales[a] == 'log' for a in ins) and \
                (out is None or scales[out] == 'linear'):
            return fn

        def drawn(*args):
            args = [v if a is None else from_scale(v, scales[a])
                    for v, a in zip(args, ins)] + list(args[len(ins):])
            r = fn(*args)
            return r if out is None else to_scale(r, scales[out])
        return drawn

    def _scaled_point(self, p):
        q = tuple(float(to_scale(float(c), self.bounds.scales[i]))
                  for i, c in enumerate(p[:3]))
        return None if any(math.isnan(c) for c in q) else q

    # ══ GGPLOT / GRAMMAR-OF-GRAPHICS ALIASES ══

    def aes(self, **kw) -> 'MathPlotter':
        """Stage aesthetic overrides for the next primitive."""
        names = LineStyle.__dataclass_fields__
        self._pending_style = {k: v for k, v in kw.items() if k in names}
        return self

    def labs(self, title: str = '', x: str = '', y: str = '',
             z: str = '') -> 'MathPlotter':
        if title: self.title(title)
        if x:     self.xlabel(x)
        if y:     self.ylabel(y)
        if z:     self.zlabel(z)
        return self

    def geom_line(self, f, **kw)              -> 'MathPlotter': return self.plot(f, **kw)
    def geom_surface(self, f, **kw)           -> 'MathPlotter': return self.plot3d(f, **kw)
    def geom_path3d(self, fx, fy, fz, **kw)  -> 'MathPlotter': return self.plot_curve3d(fx, fy, fz, **kw)
    def geom_point(self, pts, **kw)           -> 'MathPlotter': return self.scatter(pts, **kw)
    def geom_ribbon(self, flo, fhi, **kw)     -> 'MathPlotter': return self.band(flo, fhi, **kw)
    def geom_abline(self, p1, p2, **kw)       -> 'MathPlotter': return self.line(p1, p2, **kw)
    def geom_vector(self, v, o=(0,0,0), **kw) -> 'MathPlotter': return self.vector(v, o, **kw)
    def geom_contour(self, f, **kw)           -> 'MathPlotter': return self.contour(f, **kw)
    def geom_isosurface(self, f, **kw)        -> 'MathPlotter': return self.isosurface(f, **kw)
    def geom_wireframe(self, f, **kw)         -> 'MathPlotter': return self.wireframe(f, **kw)

    # ══ EXECUTION ══

    def show(self) -> 'MathPlotter':
        """Execute all queued drawing commands."""
        t_start = time.perf_counter()
        self.render_errors = []
        self._paints = []

        if self.debug:
            print(f"{_P}show() — {len(self._queue)} items queued")

        try:
            self.factory.flush_glb()        # drawn by hand before
        except Exception as e:
            print(f"{_P}ERROR spawning glb: {e}")
        self.factory.seal()                 # shapes drawn by hand stay apart
        first = len(self.factory._spawned)
        self._draw_content()
        if UE_AVAILABLE and self.world:
            try:
                self._setup_interaction(first)
            except Exception as e:
                print(f"{_P}ERROR making the plot interactive: {e}")
                if self.adv:
                    traceback.print_exc()
        else:
            self._draw_chrome()

        elapsed = (time.perf_counter() - t_start) * 1000
        if self.debug:
            print(f"{_P}Done. actors={len(self.factory._spawned)}  "
                  f"elapsed={elapsed:.1f}ms")
        return self

    def _draw_chrome(self):
        """Title and axis labels: what stays put in every view."""
        if self._show_grid:
            self.grid_renderer.render_axis_labels(
                self._xlabel, self._ylabel, self._zlabel)
        if self._title:
            self.factory.spawn_text(self.bounds.to_uu(*self._title_pos()),
                                    self._title, size=12.0)

    def _draw_content(self, labels: bool = True):
        """Grid and queued items, for the current view."""
        self.render_errors = []
        self._paints = []
        self._images = []           # (mesh, values, x_range, y_range)
        self.factory.note = {'plain': True}
        if self._show_grid:
            sp = plot_clip.nice_spacing(self._grid_spacing, self.bounds.zoom)
            if self._grid_mode == '3d':
                self.grid_renderer.render_grid_3d(spacing=sp)
                self.grid_renderer.render_axes_3d()
                if labels:
                    self.grid_renderer.render_tick_labels_3d(spacing=sp)
            else:
                self.grid_renderer.render_grid_2d(spacing=sp)
                self.grid_renderer.render_axes_2d()
                if labels:
                    self.grid_renderer.render_tick_labels(spacing=sp)
        self.factory.note = {}

        queue = self._queue if self._reveal is None else self._queue[:self._reveal]
        for item in queue:
            item = self._shown_part(item)
            if item is not None:
                item = self._scaled(item)
            if item is None:
                continue
            try:
                self._render(item)
            except Exception as e:
                self.render_errors.append(f"{item.get('type','?')}: {e}")
                print(f"{_P}ERROR rendering {item.get('type','?')}: {e}")
                if self.adv:
                    traceback.print_exc()

        # 'glb' mode: spawn everything queued above as one actor
        try:
            self.factory.flush_glb()
        except Exception as e:
            self.render_errors.append(f"glb: {e}")
            print(f"{_P}ERROR spawning glb: {e}")

    def _shown_part(self, item: Dict) -> Optional[Dict]:
        """*item* with its ranges cut to what the view shows; None = nothing."""
        ranges = {}
        for axis, key in enumerate(('x_range', 'y_range', 'z_range')):
            if item.get(key) is not None:
                ranges[key] = self.bounds.shown(axis, item[key])
                if ranges[key] is None:
                    return None
        return {**item, **ranges, 'id': id(item)} if ranges else {**item, 'id': id(item)}

    def _image_size(self, item: Dict) -> int:
        """Samples per side; fewer while the view moves."""
        n = item['resolution']
        cost = self._pixel_cost.get(item['id'])
        if not self._quick or not cost:
            return n
        return int(min(n, max(48, math.sqrt(IMAGE_BUDGET / cost))))

    def _is_flat(self) -> bool:
        """Is everything queued in the plot's XY plane?"""
        if self._show_grid and self._grid_mode == '3d':
            return False
        points = {'scatter': lambda i: i['points'],
                  'line':    lambda i: (i['p1'], i['p2']),
                  'vector':  lambda i: (i['origin'], i['v'])}
        for item in self._queue:
            t = item['type']
            if t in points:
                if any(_xyz(p)[2] != 0 for p in points[t](item)):
                    return False
            elif t not in _FLAT_TYPES and item.get('mode') != '2d':
                return False
        return True

    def _title_pos(self) -> Vec3:
        """
        Math-space position above the plot, as seen by whoever can read the
        text: looking along UE +X. That is past the end of the axis that points
        up (Z); for a plot lying on the ground, of the one that points away (X).
        A 3D plot on the ground is looked down on, so there it is also at the
        back, or the title would be in front of the plot's own back edge.
        """
        b = self.bounds
        ranges = (b.x_range, b.y_range, b.z_range)
        axes = [0, 1] if self._is_flat() else [0, 1, 2]
        basis = (b._ox, b._oy, b._oz)
        up = 2 if any(basis[k][2] for k in axes) else 0
        k = next(k for k in axes if basis[k][up])

        def end(a, positive, gap):
            if positive:
                return ranges[a][1] + gap
            # The low end, where x and y have their tick and axis labels
            return ranges[a][0] - (gap if a == 2 else 1.4)

        pos = [0.0, 0.0, 0.0]
        for a in axes:
            pos[a] = (ranges[a][0] + ranges[a][1]) / 2
            if k == 2 and basis[a][0]:
                pos[a] = end(a, basis[a][0] > 0, 0.0)
        pos[k] = end(k, basis[k][up] > 0, 0.6)
        return tuple(pos)

    # ══ ANIMATION ══

    _STEPS = ('reveal', 'pause', 'turn')

    def animate(self, interval: float = 0.5, steps=None,
                button: bool = False) -> 'MathPlotter':
        """
        Like show(), but what is queued appears bit by bit. The grid, title
        and labels are there from the start. *steps* run in order:

            ('reveal', n)        the next n queued items, in the order they
                                 were queued, *interval* seconds apart
            ('pause', seconds)
            ('turn', axis, degrees, seconds)
                                 turn the whole plot about the axis 'x', 'y'
                                 or 'z' had when it was drawn, easing in and
                                 out; +90 about 'x' turns +y to where +z was

        The default reveals everything. Items no step reveals appear at the
        end. Offline all the steps run at once.

        button: in the world, wait for a click on a sphere at the plot's
        lower left, coloured as manim's scenes' are (green ready, amber
        playing, blue paused). A click plays, pauses and resumes; once it is
        over, the next plays it again from the start.
        """
        steps = [('reveal', len(self._queue))] if steps is None else list(steps)
        for step in steps:
            if step[0] not in self._STEPS or (step[0] == 'turn'
                                              and step[1] not in ('x', 'y', 'z')):
                raise ValueError(f"unknown animate step {step!r}; steps are "
                                 "('reveal', n), ('pause', s), "
                                 "('turn', 'x'|'y'|'z', degrees, s)")
        self._stop_animation()
        self._anim = (steps, interval)
        self._reveal = 0
        self.show()
        if not (UE_AVAILABLE and self.world):
            self._script = self._play(steps, interval)
            if self._advance(None):
                while self._advance(math.inf):
                    pass
            return self
        if button:
            self._make_button()
            self._set_play_state('ready')
        else:
            self._script = self._play(steps, interval)
            if not self._advance(None):
                return self
            self._play_state = 'playing'
        from unreal_engine_tools import tickers     # removed by Main.end_play
        self._anim_ticker = ue.add_ticker(self._animate_tick, 0.0)
        tickers.append(self._anim_ticker)
        return self

    def click(self):
        """animate()'s sphere: play from the start, pause, resume."""
        if self._play_state == 'playing':
            state = 'paused'
        elif self._play_state == 'paused':
            state = 'playing'
        else:
            self._rewind()
            self._script = self._play(*self._anim)
            state = 'playing' if self._advance(None) else 'ready'
        self._set_play_state(state)

    def _rewind(self):
        """As animate() left it: nothing revealed, not turned."""
        self.rotation = quat.IDENTITY
        if self._reveal != 0:
            self._reveal = 0
            self.redraw()                   # the grid, and nothing else

    def _set_play_state(self, state: str):
        self._play_state = state
        if self._button is not None:
            self._button.show_state(state)

    def _make_button(self):
        """A play sphere at the plot's lower left, as a manim scene has. It is
        not one of the plot's actors, so it stays put when the plot turns."""
        from system_tools.sphere_buttons import COLORS, SphereButton
        b = self.bounds
        f = UnrealActorFactory(self.world, self.factory.origin, instanced=False)
        at = b.to_uu(b.x_range[0] - 0.5, b.y_range[0] + 0.3, 0.0)
        sphere = f.spawn_sphere(at, max(0.3 * b.home[3], 10.0), COLORS['ready'])
        if sphere is None:
            raise RuntimeError('could not spawn the play sphere')
        self._button = SphereButton(sphere, 'plot', self.click, f._last_mid)

    def reveal_next(self) -> bool:
        """animate(): draw the next queued item. False once all are drawn."""
        if self._reveal is None:
            return False
        if self._reveal >= len(self._queue):
            self._reveal = None
            return False
        kind = self._queue[self._reveal].get('type', '?')
        item = self._shown_part(self._queue[self._reveal])    # None: out of view
        self._reveal += 1
        f = self.factory
        mode = f.mesh_mode
        zoom, shift = self._drawn
        if mode == 'glb' and (zoom != 1.0 or shift.any()):
            f.mesh_mode = 'mesh_section'    # as redraw() draws the zoomed view
        try:
            if item is not None:
                self._render(item)
            f.flush_glb()
        except Exception as e:
            self.render_errors.append(f"{kind}: {e}")
            print(f"{_P}ERROR revealing {kind}: {e}")
            if self.adv:
                traceback.print_exc()
        finally:
            f.mesh_mode = mode
        self._grab_cache = self._tip_cache = None
        if self._pivots is not None:
            self._sync()            # turn and zoom it with the rest
        if self._reveal >= len(self._queue):
            self._reveal = None
        return self._reveal is not None

    def _play(self, steps, interval):
        """animate()'s steps. Each yield waits for a frame and gets its dt."""
        def wait(seconds):
            t = 0.0
            while t < seconds:
                t += yield
        for step in steps:
            if step[0] == 'reveal':
                for _ in range(step[1]):
                    if self._reveal is None:
                        break
                    self.reveal_next()
                    yield from wait(interval)
            elif step[0] == 'pause':
                yield from wait(step[1])
            else:
                yield from self._turn(*step[1:])
        while self._reveal is not None:
            self.reveal_next()

    def _turn(self, axis, degrees, seconds):
        q0 = self.rotation
        about = getattr(self.bounds, '_o' + axis)       # as first drawn
        angle = math.radians(degrees)
        t = 0.0
        while True:
            s = min(t / seconds, 1.0) if seconds > 0 else 1.0
            s = s * s * (3 - 2 * s)                     # ease in and out
            self.rotation = quat.mul(quat.axis_angle(about, angle * s), q0)
            if s >= 1.0:
                return
            t += yield

    def _advance(self, dt) -> bool:
        """Run animate() *dt* seconds on (None: start). False once over."""
        if self._script is None:
            return False
        try:
            if dt is None:
                next(self._script)
            else:
                self._script.send(dt)
            return True
        except StopIteration:
            self._script = None
            return False

    def _animate_tick(self, dt) -> bool:
        try:
            if self._anim_ticker is not None:
                if self._button is not None:
                    self._button.tick(dt)
                # At most 0.1 s a frame, so a slow reveal doesn't make turns jump
                if self._play_state != 'playing' or self._advance(min(dt, 0.1)):
                    return True
                if self._button is not None:        # over: a click replays it
                    self._set_play_state('ready')
                    return True
        except Exception:
            # Typically the level went away under us
            print(_P + 'animate stopped:\n' + traceback.format_exc())
        self._stop_animation()
        return False

    def _stop_animation(self):
        """Stop animate(). Its ticker is removed once, here or by end_play."""
        self._reveal = None
        self._script = None
        self._play_state = 'ready'
        ticker, self._anim_ticker = self._anim_ticker, None
        if ticker is not None:
            from unreal_engine_tools import tickers
            if ticker in tickers:           # else end_play removed it already
                tickers.remove(ticker)
                ue.remove_ticker(ticker)
        button, self._button = self._button, None
        if button is not None:
            button.destroy()

    def clear(self) -> 'MathPlotter':
        """Destroy all spawned actors and reset queue."""
        self._stop_animation()
        self._teardown_interaction()
        self.factory.destroy_all()
        self._queue.clear()
        self._paints.clear()
        self._style_index = 0
        if self.debug: print(f"{_P}cleared")
        return self

    # ══ INTERACTIVE COLOUR ══

    def recolor(self, color_fn=None, colormap=None,
                reset: bool = False) -> 'MathPlotter':
        """
        Change the colours of everything already shown by plot3d,
        parametric_surface, colormap_surface, isosurface, heatmap and
        domain_color, without resampling it. Call after show().

        color_fn: f(x,y,z) on math-space positions — a callable, an expression
                  like 'sin(x)*y', or a name from ue_math_color.COLOR_FUNCTIONS.
                  None keeps the current one. (For images z is the value.)
        colormap: None keeps the current one.
        reset:    drop earlier recolor() changes first.
        """
        fn = umc.to_color_fn(color_fn) if color_fn is not None else None
        if colormap is not None:
            umc.check_colormap(colormap)
        suggested = None
        if isinstance(color_fn, str) and color_fn in umc.COLOR_FUNCTIONS:
            suggested = umc.COLOR_FUNCTIONS[color_fn][1]
        for paint in self._paints:
            if reset:
                paint.fn = paint.colormap = paint.suggested = None
            if fn is not None:
                paint.fn, paint.suggested = fn, suggested
            if colormap is not None:
                paint.colormap = colormap
            paint.apply()
        self.factory.refresh_colors([p.mesh for p in self._paints],
                                    [p.solid for p in self._paints])
        return self

    def _paint(self, mesh: MeshData, xyz, base: Callable,
               solid: Tuple = (1.0, 1.0, 1.0, 1.0), image: bool = False) -> None:
        """Colour *mesh* and register it for recolor()."""
        mesh.recolorable = True
        paint = _Paint(mesh, np.asarray(xyz, dtype=float), base, solid, image)
        if self._repaint and len(self._paints) < len(self._repaint):
            paint.fn, paint.colormap, paint.suggested = self._repaint[len(self._paints)]
        paint.apply()
        self._paints.append(paint)

    def _paint_surface(self, mesh: MeshData, item: Dict, args: List) -> None:
        """Colour a sampled surface (math-space vertices) from its color_spec;
        *args* are the arrays its color_fn takes."""
        spec = item['color_spec']
        if self.factory.clip is not None:
            args = list(clip_mesh(mesh, self._math_clip(),
                                  np.stack([np.asarray(a, dtype=float)
                                            for a in args], axis=1)).T)
        xyz = mesh.vertices.copy()
        mesh.value = item.get('iso_value')
        if spec['fn'] is not None:
            mesh.value = umc.evaluate(spec['fn'], args)

        def base(cmap):
            if spec['fn'] is None and spec['colormap'] is None and cmap is None:
                return None                     # solid colour
            values = (umc.evaluate(spec['fn'], args) if spec['fn'] is not None
                      else xyz[:, 2])
            return umc.colors_from_values(
                values, cmap or spec['colormap'] or 'viridis',
                spec['vmin'], spec['vmax'], spec['scale'])

        self._paint(mesh, xyz, base, item['style'].color)

    def _math_clip(self):
        """The factory's clip box in math space."""
        b = self.bounds
        basis = np.array([b._ox, b._oy, b._oz], dtype=float)
        lo, hi = self.factory.clip
        # axis by axis: the basis is a signed permutation, and inf * 0 = nan
        out_lo, out_hi = np.empty(3), np.empty(3)
        for k in range(3):
            j = int(np.argmax(np.abs(basis[k])))
            ends = sorted((e - b.offset[j]) * basis[k][j] / b.units_per_uu
                          for e in (lo[j], hi[j]))
            out_lo[k], out_hi[k] = ends
        return out_lo, out_hi

    def _draw_image(self, values: np.ndarray, x_range: Vec2, y_range: Vec2,
                    base: Callable, opacity: float = 1.0) -> None:
        """Show an (H, W) grid of values (row 0 = lowest y) as a flat image."""
        b = self.bounds
        rows, cols = values.shape
        X, Y = np.meshgrid(np.linspace(*x_range, cols), np.linspace(*y_range, rows))
        z = np.abs(values) if np.iscomplexobj(values) else values
        mesh = MeshData(np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros((0, 3)))
        mesh.grid = (rows, cols)
        self._images.append((mesh, values, tuple(x_range), tuple(y_range)))
        self._paint(mesh, np.stack([X, Y, z], -1).reshape(-1, 3), base, image=True)
        (x0, x1), (y0, y1) = x_range, y_range
        corners = [b.to_uu(x0, y0), b.to_uu(x1, y0), b.to_uu(x1, y1), b.to_uu(x0, y1)]
        if self.factory.clip is not None and opacity >= 1.0:
            self.factory.spawn_live_image(corners, mesh)
        else:
            self.factory.spawn_image(corners, mesh, opacity)

    # ══ INTERNAL RENDER DISPATCH ══

    def _render(self, item: Dict):
        t = item['type']
        dispatch = {
            # 2D
            'plot':              self._r_plot,
            'implicit':          self._r_implicit,
            'contour':           self._r_contour,
            'heatmap':           self._r_heatmap,
            'scatter':           self._r_scatter,
            'line':              self._r_line,
            'band':              self._r_band,
            # 3D surfaces
            'plot3d':            self._r_plot3d,
            'parametric_surface':self._r_parametric_surface,
            'plot_curve3d':      self._r_plot_curve3d,
            'wireframe':         self._r_wireframe,
            'colormap_surface':  self._r_colormap_surface,
            'isosurface':        self._r_isosurface,
            'intersection':      self._r_intersection,
            'riemann_surface':   self._r_riemann_surface,
            'domain_color':      self._r_domain_color,
            # Vectors
            'vector':            self._r_vector,
            'vector_field':      self._r_vector_field,
            'streamline':        self._r_streamline,
            # GA
            'ga':                self._r_ga,
            'ga_rotor':          self._r_ga_rotor,
            'ga_meet':           self._r_ga_meet,
            'ga_join':           self._r_ga_join,
            'ga_spread':         self._r_ga_spread,
            # nD
            'spread':            self._r_spread,
        }
        fn = dispatch.get(t)
        if fn:
            fn(item)
        else:
            print(f"{_P}Unknown item type: '{t}'")

    # 2D render methods

    def _r_plot(self, item):
        fn = item['fn']
        x_range = item['x_range']
        style = item['style']
        n = item['n']

        sub = AdaptiveSubdivider(zoom=self.zoom,
                                  tolerance=style.linewidth*0.05 / self.bounds.zoom,
                                  debug=self.debug,
                                  advanced_debug=self.adv)
        segs = sub.subdivide_explicit_2d(fn, x_range[0], x_range[1], n,
                                         refine=item.get('adaptive', True))

        if self.debug:
            total = sum(len(s.points) for s in segs)
            print(f"{_P}  plot: {len(segs)} segs, {total} pts")

        self.factory.spawn_segments_as_tube(segs, self.bounds, style, mode='2d')

    def _r_implicit(self, item):
        fn = item['fn']
        res = item['resolution']
        style = item['style']
        b = self.bounds

        # Use intersection with zero
        finder = IntersectionFinder(resolution=res,
                                     debug=self.debug, advanced_debug=self.adv)
        segs = finder.find_2d(fn, lambda x,y: 0.0, b.x_range, b.y_range)
        if self.debug: print(f"{_P}  implicit: {len(segs)} segs")
        self.factory.spawn_segments_as_tube(segs, b, style, mode='2d')

    def _r_contour(self, item):
        fn = item['fn']
        levels = item['levels']
        res = item['resolution']
        style = item['style']
        b = self.bounds

        colors = [style.color] * len(levels)
        if item['colormap'] is not None:
            colors = [tuple(c) + (1.0,) for c in
                      umc.map_scalars(levels, item['colormap']).tolist()]

        for level, color in zip(levels, colors):
            finder = IntersectionFinder(resolution=res,
                                         debug=self.debug,
                                         advanced_debug=self.adv)
            segs = finder.find_2d(fn, lambda x,y,lv=level: lv, b.x_range, b.y_range)
            self.factory.note = {'value': float(level)}
            self.factory.spawn_segments_as_tube(
                segs, b, replace(style, color=color), mode='2d')
        self.factory.note = {}

        if self.debug: print(f"{_P}  contour: {len(levels)} levels")

    def _r_heatmap(self, item):
        b = self.bounds
        N = self._image_size(item)
        spec = item['color_spec']
        X, Y = np.meshgrid(np.linspace(*b.x_range, N), np.linspace(*b.y_range, N))
        t = time.perf_counter()
        values = umc.evaluate(item['fn'], [X.ravel(), Y.ravel()])
        self._pixel_cost[item['id']] = (time.perf_counter() - t) / N ** 2

        def base(cmap):
            return umc.colors_from_values(
                values, cmap or spec['colormap'],
                spec['vmin'], spec['vmax'], spec['scale'])

        self._draw_image(values.reshape(N, N), b.x_range, b.y_range, base,
                         item['style'].opacity)
        if self.debug: print(f"{_P}  heatmap: {N}×{N} image")

    def _r_scatter(self, item):
        pts = item['points']
        style = item['style']
        b = self.bounds
        r = b.line_radius(style) * 3
        for p in pts:
            self.factory.spawn_sphere(b.to_uu(*_xyz(p)), r, style.color, style.opacity)
        if self.debug: print(f"{_P}  scatter: {len(pts)} pts")

    def _r_line(self, item):
        p1, p2 = item['p1'], item['p2']
        style = item['style']
        b = self.bounds
        v0, v1 = b.to_uu(*_xyz(p1)), b.to_uu(*_xyz(p2))
        r = b.line_radius(style)
        self.factory.spawn_cylinder(v0, v1, r, style.color, style.opacity)

    def _r_band(self, item):
        fn_lo = item['fn_lo']
        fn_hi = item['fn_hi']
        x_range = item['x_range']
        n = item['n']
        style = item['style']
        b = self.bounds

        xs = np.linspace(x_range[0], x_range[1], n)
        verts, norms, tris = [], [], []
        for i, x in enumerate(xs):
            try:
                ylo = float(fn_lo(x)); yhi = float(fn_hi(x))
            except Exception:
                continue
            verts += [[x, ylo, 0],[x, yhi, 0]]
            norms += [[0,0,1],[0,0,1]]
        # quad strip
        n_q = len(verts) // 2
        for i in range(n_q - 1):
            a,b2,c,d = 2*i, 2*i+1, 2*i+2, 2*i+3
            tris += [[a,b2,c],[b2,d,c]]

        if verts:
            mesh = b.place(MeshData(np.array(verts), np.array(tris, dtype=int),
                                    np.array(norms)))
            self.factory.spawn_proc_mesh(mesh, style.color, style.opacity)
        if self.debug: print(f"{_P}  band: {len(verts)//2} quads")

    # 3D surface render methods

    def _r_plot3d(self, item):
        fn = item['fn']
        x_range = item['x_range']
        y_range = item['y_range']
        res = item['resolution']
        style = item['style']
        b = self.bounds

        with _timed("plot3d sample", self.adv):
            sampler = SurfaceSampler(resolution=res,
                                      debug=self.debug, advanced_debug=self.adv)
            mesh = sampler.explicit(fn, x_range, y_range)

        self._paint_surface(mesh, item, [mesh.vertices[:, 0].copy(),
                                         mesh.vertices[:, 1].copy()])
        b.place(mesh)
        self.factory.spawn_proc_mesh(mesh, style.color, style.opacity)
        if self.debug:
            print(f"{_P}  plot3d: {len(mesh.vertices)}v {len(mesh.indices)}t")

    def _r_parametric_surface(self, item):
        fx, fy, fz = item['fx'], item['fy'], item['fz']
        u_range = item['u_range']
        v_range = item['v_range']
        res = item['resolution']
        style = item['style']
        b = self.bounds

        sampler = SurfaceSampler(resolution=res,
                                  debug=self.debug, advanced_debug=self.adv)
        mesh = sampler.parametric(fx, fy, fz, u_range, v_range)
        self._paint_surface(mesh, item, [
            u_range[0] + mesh.uvs[:, 0] * (u_range[1] - u_range[0]),
            v_range[0] + mesh.uvs[:, 1] * (v_range[1] - v_range[0])])
        b.place(mesh)
        self.factory.spawn_proc_mesh(mesh, style.color, style.opacity)
        if self.debug:
            print(f"{_P}  parametric_surface: {len(mesh.vertices)}v {len(mesh.indices)}t")

    def _r_plot_curve3d(self, item):
        fx, fy, fz = item['fx'], item['fy'], item['fz']
        t_range = item['t_range']
        n = item['n']
        style = item['style']

        sub = AdaptiveSubdivider(zoom=self.zoom,
                                  tolerance=style.linewidth*0.05 / self.bounds.zoom,
                                  debug=self.debug, advanced_debug=self.adv)
        segs = sub.subdivide_parametric_3d(fx, fy, fz,
                                            t_range[0], t_range[1], n)

        if self.debug:
            total = sum(len(s.points) for s in segs)
            print(f"{_P}  plot_curve3d: {len(segs)} segs, {total} pts")

        self.factory.spawn_segments_as_tube(segs, self.bounds, style, mode='3d')

    def _r_wireframe(self, item):
        fn = item['fn']
        x_range = item['x_range']
        y_range = item['y_range']
        res = item['resolution']
        style = item['style']
        b = self.bounds

        xs = np.linspace(x_range[0], x_range[1], res)
        ys = np.linspace(y_range[0], y_range[1], res)

        # X iso-lines (vary y for each x)
        for x in xs[::max(1, res//10)]:
            pts = []
            for y in ys:
                try: pts.append(CurvePoint(x, y, float(fn(x,y))))
                except Exception: pts.append(CurvePoint(x, y, 0.0))
            segs = [CurveSegment(pts)]
            self.factory.spawn_segments_as_tube(segs, b, style, mode='3d')

        # Y iso-lines
        for y in ys[::max(1, res//10)]:
            pts = []
            for x in xs:
                try: pts.append(CurvePoint(x, y, float(fn(x,y))))
                except Exception: pts.append(CurvePoint(x, y, 0.0))
            segs = [CurveSegment(pts)]
            self.factory.spawn_segments_as_tube(segs, b, style, mode='3d')

        if self.debug: print(f"{_P}  wireframe: {res//max(1,res//10)*2} curves")

    def _r_colormap_surface(self, item):
        # plot3d with a colormap set
        self._r_plot3d({**item, 'type': 'plot3d'})

    def _r_isosurface(self, item):
        fn = item['fn']
        style = item['style']
        b = self.bounds

        mc = MarchingCubes(
            x_range=item['x_range'], y_range=item['y_range'],
            z_range=item['z_range'], resolution=item['resolution'],
            iso_value=item['iso_value'], smooth_iterations=item['smooth'],
            debug=self.debug, advanced_debug=self.adv)
        mesh = mc.extract(fn)
        if len(mesh.vertices):
            self._paint_surface(mesh, item, list(mesh.vertices.copy().T))
        b.place(mesh)
        self.factory.spawn_proc_mesh(mesh, style.color, style.opacity)
        if self.debug:
            print(f"{_P}  isosurface: {len(mesh.vertices)}v {len(mesh.indices)}t")

    def _r_intersection(self, item):
        F1, F2 = item['F1'], item['F2']
        style = item['style']
        b = self.bounds
        finder = IntersectionFinder(resolution=item['resolution'],
                                     debug=self.debug, advanced_debug=self.adv)

        if item['mode'] == '2d':
            segs = finder.find_2d(F1, F2, b.x_range, b.y_range)
            if self.debug: print(f"{_P}  intersection 2d: {len(segs)} segs")
            self.factory.spawn_segments_as_tube(segs, b, style, mode='2d')
        else:
            mesh = finder.find_3d(F1, F2, b.x_range, b.y_range, b.z_range)
            b.place(mesh)
            self.factory.spawn_proc_mesh(mesh, style.color, style.opacity)

    def _r_riemann_surface(self, item):
        b = self.bounds
        bld = RiemannSurfaceBuilder(
            r_range=item['r_range'], resolution=item['resolution'],
            sheet_gap=item['sheet_gap'],
            debug=self.debug, advanced_debug=self.adv)

        kind = item['kind']
        if kind == 'sqrt':      sheets = bld.build_sqrt()
        elif kind == 'cbrt':    sheets = bld.build_cbrt()
        elif kind == 'log':     sheets = bld.build_log(n_sheets=item['n_sheets'])
        elif kind == 'pow':     sheets = bld.build_pow_pq(p=item['p'], q=item['q'])
        else:
            print(f"{_P}Unknown Riemann kind: {kind}"); return

        for mesh, sheet_idx in sheets:
            b.place(mesh)
            color = _PALETTE[sheet_idx % len(_PALETTE)]
            kw = item.get('kw', {})
            if 'color' in kw: color = kw['color']
            opacity = kw.get('opacity', 0.85)
            self.factory.spawn_proc_mesh(mesh, color, opacity)

        if self.debug:
            print(f"{_P}  riemann_surface kind={kind}: {len(sheets)} sheets")

    def _r_domain_color(self, item):
        x_range, y_range = item['x_range'], item['y_range']
        N = self._image_size(item)
        t = time.perf_counter()
        values = DomainColorizer(resolution=N,
                                 x_range=x_range, y_range=y_range,
                                 debug=self.debug,
                                 advanced_debug=self.adv).values(item['fn'])
        self._pixel_cost[item['id']] = (time.perf_counter() - t) / N ** 2

        def base(cmap):         # arg(f) through the colormap, if one is set
            if cmap is not None:
                return umc.map_scalars(np.angle(values.ravel()), cmap)
            return umc.complex_to_linear(values.ravel())

        self._draw_image(values, x_range, y_range, base)
        if self.debug: print(f"{_P}  domain_color {values.shape}")

    # Vector field render methods

    def _r_vector(self, item):
        style = item['style']
        o, v = _xyz(item['origin']), _xyz(item['v'])
        b = self.bounds
        o3 = b.to_uu(*o)
        tip = b.to_uu(o[0]+v[0], o[1]+v[1], o[2]+v[2])
        r = b.line_radius(style)
        self.factory.spawn_arrow(o3, tip, r, style.color, style.opacity)

    def _r_vector_field(self, item):
        fn = item['fn']
        style = item['style']
        b = self.bounds

        sampler = VectorFieldSampler(
            density=item['density'], normalize=item['normalize'],
            scale=item['scale'] * b.home[3],
            debug=self.debug, advanced_debug=self.adv)

        if item['mode'] == '2d':
            arrows = sampler.sample_2d(fn, b.x_range, b.y_range)
        else:
            arrows = sampler.sample_3d(fn, b.x_range, b.y_range, b.z_range)

        r = b.line_radius(style)
        colors = [style.color] * len(arrows)
        dims = 2 if item['mode'] == '2d' else 3         # arrows may be normalised
        mags = [math.sqrt(sum(float(c)**2 for c in fn(*a.origin[:dims])))
                for a in arrows]
        if item['colormap'] is not None and arrows:
            colors = [tuple(c) + (1.0,) for c in
                      umc.map_scalars(mags, item['colormap']).tolist()]
        for arrow, color, mag in zip(arrows, colors, mags):
            self.factory.note = {'value': mag}
            ox,oy,oz = arrow.origin; dx,dy,dz = arrow.direction
            o3 = b.to_uu(ox, oy, oz)
            tip = b.to_uu(ox+dx/b.units_per_uu,
                           oy+dy/b.units_per_uu,
                           oz+dz/b.units_per_uu)
            self.factory.spawn_arrow(o3, tip, r, color, style.opacity)
        self.factory.note = {}

        if self.debug: print(f"{_P}  vector_field: {len(arrows)} arrows")

    def _r_streamline(self, item):
        fn = item['fn']
        seed = item['seed']
        style = item['style']
        b = self.bounds

        solver = IntegralCurveSolver(
            step_size=item['step'], max_steps=item['max_steps'],
            bounds=tuple((min(r[0], h[0]), max(r[1], h[1]))     # the seed may be
                         for r, h in zip((b.x_range, b.y_range, b.z_range),
                                         b.home[:3])),          # out of view
            debug=self.debug, advanced_debug=self.adv)

        if item['mode'] == '2d':
            seg = solver.integrate_2d(fn, seed)
        else:
            seg = solver.integrate_3d(fn, seed)

        self.factory.spawn_segments_as_tube(
            [seg], b, style, mode=item['mode'])
        if self.debug: print(f"{_P}  streamline: {len(seg.points)} pts")

    # GA render methods

    def _r_ga(self, item):
        mv = item['mv']
        origin = item['origin']
        scale = item['scale']
        style = item['style']
        b = self.bounds

        grade = GABackend.detect_grade(mv)

        if self.adv:
            print(f"{_PA} _r_ga: grade={grade}  origin={origin}  scale={scale}")

        if grade == 0:
            # Scalar: text label
            val = GABackend.extract_scalar(mv)
            pos = b.to_uu(*origin)
            self.factory.spawn_text(pos, f"{val:.4g}", size=8.0,
                                     color=style.color)

        elif grade == 1:
            # Vector: arrow
            vx, vy, vz = GABackend.extract_vector(mv)
            o3 = b.to_uu(*origin)
            tip = b.to_uu(origin[0]+vx*scale,
                           origin[1]+vy*scale,
                           origin[2]+vz*scale)
            r = b.line_radius(style)
            self.factory.spawn_arrow(o3, tip, r, style.color, style.opacity)

        elif grade == 2:
            # Bivector: plane patch (oriented by dual normal)
            normal = GABackend.extract_bivector_normal(mv)
            half = scale * 0.5
            # Build quad in the plane perpendicular to normal
            up = (0,0,1) if abs(normal[2]) < 0.9 else (1,0,0)
            ex_raw = (normal[1]*up[2]-normal[2]*up[1],
                      normal[2]*up[0]-normal[0]*up[2],
                      normal[0]*up[1]-normal[1]*up[0])
            e_nm = math.sqrt(sum(x**2 for x in ex_raw)) + 1e-12
            ex = tuple(x/e_nm for x in ex_raw)
            ey_raw = (normal[1]*ex[2]-normal[2]*ex[1],
                      normal[2]*ex[0]-normal[0]*ex[2],
                      normal[0]*ex[1]-normal[1]*ex[0])
            ey = tuple(x/(math.sqrt(sum(y**2 for y in ey_raw))+1e-12)
                       for x in ey_raw)
            corners = [
                [origin[i]+(ex[i]-ey[i])*half for i in range(3)],
                [origin[i]+(ex[i]+ey[i])*half for i in range(3)],
                [origin[i]+(-ex[i]+ey[i])*half for i in range(3)],
                [origin[i]+(-ex[i]-ey[i])*half for i in range(3)],
            ]
            ta = np.array([[0,1,2],[0,2,3]], dtype=int)
            na = np.tile(normal, (4,1))
            mesh = b.place(MeshData(np.array(corners), ta, na))
            self.factory.spawn_proc_mesh(mesh, style.color, style.opacity)

        elif grade == 3:
            # Trivector: cube outline
            half = scale * 0.5
            ox,oy,oz = origin
            r = b.line_radius(style)
            edges = [
                ((ox-half,oy-half,oz-half),(ox+half,oy-half,oz-half)),
                ((ox-half,oy+half,oz-half),(ox+half,oy+half,oz-half)),
                ((ox-half,oy-half,oz+half),(ox+half,oy-half,oz+half)),
                ((ox-half,oy+half,oz+half),(ox+half,oy+half,oz+half)),
                ((ox-half,oy-half,oz-half),(ox-half,oy+half,oz-half)),
                ((ox+half,oy-half,oz-half),(ox+half,oy+half,oz-half)),
                ((ox-half,oy-half,oz+half),(ox-half,oy+half,oz+half)),
                ((ox+half,oy-half,oz+half),(ox+half,oy+half,oz+half)),
                ((ox-half,oy-half,oz-half),(ox-half,oy-half,oz+half)),
                ((ox+half,oy-half,oz-half),(ox+half,oy-half,oz+half)),
                ((ox-half,oy+half,oz-half),(ox-half,oy+half,oz+half)),
                ((ox+half,oy+half,oz-half),(ox+half,oy+half,oz+half)),
            ]
            for (p0, p1) in edges:
                self.factory.spawn_cylinder(
                    b.to_uu(*p0), b.to_uu(*p1), r, style.color)

        else:
            # Higher grade: projected grade-1 representation + label
            vx, vy, vz = GABackend.extract_vector(mv)
            o3 = b.to_uu(*origin)
            tip = b.to_uu(origin[0]+vx*scale,
                           origin[1]+vy*scale,
                           origin[2]+vz*scale)
            r = b.line_radius(style)
            self.factory.spawn_arrow(o3, tip, r, style.color, style.opacity)
            # Grade label
            pos_label = b.to_uu(origin[0], origin[1], origin[2]+scale*0.6)
            self.factory.spawn_text(pos_label, f"G{grade}", size=5.0,
                                     color=style.color)

        if self.debug:
            print(f"{_P}  ga: grade={grade}")

    def _r_ga_rotor(self, item):
        """Visualise rotor action: draw original, arc path, rotated result."""
        R = item['R']
        target_mv = item['target_mv']
        origin = item['origin']
        scale = item['scale']
        steps = item['steps']
        style = item['style']
        b = self.bounds

        axis, angle = GABackend.rotor_to_axis_angle(R)

        # Draw axis line
        r_ax = b.line_radius(style) * 0.4
        ax_start = b.to_uu(*origin)
        ax_end = b.to_uu(origin[0]+axis[0]*scale*2,
                            origin[1]+axis[1]*scale*2,
                            origin[2]+axis[2]*scale*2)
        self.factory.spawn_cylinder(ax_start, ax_end, r_ax,
                                     (0.9,0.9,0.9,0.5))

        # Draw original vector (grade-1 only for now)
        grade = GABackend.detect_grade(target_mv)
        if grade == 1:
            vx,vy,vz = GABackend.extract_vector(target_mv)
            o3 = b.to_uu(*origin)
            tip = b.to_uu(origin[0]+vx*scale,
                           origin[1]+vy*scale,
                           origin[2]+vz*scale)
            r = b.line_radius(style)
            self.factory.spawn_arrow(o3, tip, r, _PALETTE[0])

            # Arc path
            if KINGDON_AVAILABLE and hasattr(R, '__mul__') and hasattr(R, 'reverse'):
                try:
                    arc_pts = []
                    for step_i in range(steps+1):
                        frac = step_i / steps
                        # Interpolated rotor (slerp approximation)
                        half_angle = frac * angle / 2
                        ax_bv_str = None
                        # Construct intermediate rotor using cos/sin
                        # (simplified — just sample the final rotation arc)
                        cos_h = math.cos(half_angle)
                        sin_h = math.sin(half_angle)
                        # Rotate vx,vy,vz around axis by frac*angle (Rodrigues)
                        c = math.cos(frac * angle)
                        s = math.sin(frac * angle)
                        dot = axis[0]*vx+axis[1]*vy+axis[2]*vz
                        rx = (c*vx + s*(axis[1]*vz-axis[2]*vy) +
                               (1-c)*dot*axis[0])
                        ry = (c*vy + s*(axis[2]*vx-axis[0]*vz) +
                               (1-c)*dot*axis[1])
                        rz = (c*vz + s*(axis[0]*vy-axis[1]*vx) +
                               (1-c)*dot*axis[2])
                        arc_pts.append(CurvePoint(
                            origin[0]+rx*scale,
                            origin[1]+ry*scale,
                            origin[2]+rz*scale))
                    arc_style = LineStyle(color=_PALETTE[2],
                                          dash_pattern=(0.15,0.08),
                                          end_cap='cone')
                    self.factory.spawn_segments_as_tube(
                        [CurveSegment(arc_pts)], b, arc_style, mode='3d')
                except Exception as e:
                    if self.debug: print(f"{_P}  ga_rotor arc error: {e}")

            # Final rotated vector
            c = math.cos(angle); s = math.sin(angle)
            dot = axis[0]*vx+axis[1]*vy+axis[2]*vz
            rx = c*vx+s*(axis[1]*vz-axis[2]*vy)+(1-c)*dot*axis[0]
            ry = c*vy+s*(axis[2]*vx-axis[0]*vz)+(1-c)*dot*axis[1]
            rz = c*vz+s*(axis[0]*vy-axis[1]*vx)+(1-c)*dot*axis[2]
            tip_r = b.to_uu(origin[0]+rx*scale,
                              origin[1]+ry*scale,
                              origin[2]+rz*scale)
            self.factory.spawn_arrow(o3, tip_r, r, _PALETTE[1])

        if self.debug:
            print(f"{_P}  ga_rotor: axis={axis} angle={math.degrees(angle):.2f}°")

    def _r_ga_meet(self, item):
        """Render meet (intersection); both arguments where there is no meet."""
        mv1 = item['mv1']
        mv2 = item['mv2']
        origin = item['origin']
        scale = item['scale']
        style = item['style']
        b = self.bounds

        # kingdon's regressive product is &
        result_mv = None
        if KINGDON_AVAILABLE:
            try:
                result_mv = mv1.vee(mv2) if hasattr(mv1, 'vee') else mv1 & mv2
            except Exception as e:
                if self.debug: print(f"{_P}  ga_meet failed: {e}")

        if result_mv is not None:
            self._r_ga({**item, 'type':'ga', 'mv': result_mv,
                        'origin': origin, 'scale': scale, 'style': style})
        else:
            # Fallback: render both and indicate meet with a text marker
            self._r_ga({**item, 'type':'ga', 'mv': mv1, 'origin': origin,
                        'scale': scale, 'style': style})
            sty2 = LineStyle.from_palette(self._style_index)
            self._r_ga({**item, 'type':'ga', 'mv': mv2, 'origin': origin,
                        'scale': scale, 'style': sty2})
            pos = b.to_uu(*origin)
            self.factory.spawn_text(pos, "∩", size=10.0, color=style.color)

        if self.debug: print(f"{_P}  ga_meet rendered")

    def _r_ga_join(self, item):
        """Render join (span/outer product)."""
        mv1 = item['mv1']
        mv2 = item['mv2']
        origin = item['origin']
        scale = item['scale']
        style = item['style']

        result_mv = None
        if KINGDON_AVAILABLE and hasattr(mv1, 'outer'):
            try:
                result_mv = mv1.outer(mv2)
            except Exception as e:
                if self.debug: print(f"{_P}  ga_join outer failed: {e}")
        elif KINGDON_AVAILABLE and hasattr(mv1, '__xor__'):
            try:
                result_mv = mv1 ^ mv2
            except Exception:
                pass

        if result_mv is not None:
            self._r_ga({**item, 'type':'ga', 'mv': result_mv,
                        'origin': origin, 'scale': scale, 'style': style})
        else:
            self._r_ga({**item, 'type':'ga', 'mv': mv1, 'origin': origin,
                        'scale': scale, 'style': style})
            sty2 = LineStyle.from_palette(self._style_index)
            self._r_ga({**item, 'type':'ga', 'mv': mv2, 'origin': origin,
                        'scale': scale, 'style': sty2})
            b = self.bounds
            pos = b.to_uu(*origin)
            self.factory.spawn_text(pos, "∪", size=10.0, color=style.color)

        if self.debug: print(f"{_P}  ga_join rendered")

    def _r_ga_spread(self, item):
        """Render each grade of a multivector on its own, in a row."""
        mv = item['mv']
        origin = item['origin']
        scale = item['scale']
        max_subviews = item['max_subviews']
        style = item['style']
        b = self.bounds

        parts = GABackend.grade_parts(mv)[:max_subviews]
        spacing = scale * 3.0
        for i, (g, part) in enumerate(parts):
            off = (origin[0] + i*spacing, origin[1], origin[2])
            sub_style = LineStyle.from_palette(g)
            self._r_ga({'type':'ga', 'mv': part, 'origin': off,
                        'scale': scale, 'style': sub_style})
            pos = b.to_uu(off[0], off[1], off[2] + scale*0.8)
            self.factory.spawn_text(pos, f"Grade {g}", size=6.0,
                                     color=sub_style.color)

        if self.debug:
            print(f"{_P}  ga_spread: grades {[g for g, _ in parts]}")

    # nD spread render

    def _r_spread(self, item):
        fn = item['fn']
        var_names = item['var_names']
        var_ranges = item['var_ranges']
        max_subplots = item['max_subplots']
        resolution = item['resolution']
        subplot_spacing = item['subplot_spacing']
        b = self.bounds

        engine = SpreadEngine(
            fn=fn, var_names=var_names, var_ranges=var_ranges,
            max_subplots=max_subplots, subplot_spacing=subplot_spacing,
            resolution=resolution, debug=self.debug, advanced_debug=self.adv)

        projections = engine.generate_projections()

        for proj in projections:
            mesh = proj['mesh']
            offset = proj['offset']
            labels = proj['labels']

            # Shift by sub-plot offset
            mesh.vertices[:, :2] += offset[:2]
            b.place(mesh)

            color = _PALETTE[projections.index(proj) % len(_PALETTE)]
            self.factory.spawn_proc_mesh(mesh, color, 0.85)

            # Labels for this sub-view
            ox = offset[0] + b.x_range[0]
            oz = offset[1] + b.z_range[1] + 50 / b.home[3] / b.zoom
            self.factory.spawn_text(b.to_uu(ox, 0, oz),
                                     f"{labels[0]} × {labels[1]}",
                                     size=7.0, color=(0.9,0.9,0.9,1.0))

        if self.debug:
            print(f"{_P}  spread: {len(projections)} projections rendered")


# CONVENIENCE FACTORY

def create_plotter(world=None,
                   origin: FVector = None,
                   x_range: Vec2 = (-5, 5),
                   y_range: Vec2 = (-5, 5),
                   z_range: Vec2 = (-5, 5),
                   units_per_uu: float = 100.0,
                   zoom: float = 1.0,
                   orientation: str = 'default',
                   ga_backend: str = 'vga',
                   debug: bool = False,
                   advanced_debug: bool = False,
                   xscale: str = 'linear',
                   yscale: str = 'linear',
                   zscale: str = 'linear') -> MathPlotter:
    """
    Convenience constructor.

    xscale / yscale / zscale — 'linear' or 'log' (powers of ten, as in
        matplotlib); the ranges are data values, > 0 on a log axis.

    orientation — controls how math-space axes map to UE world-space axes.
        'default'           identity (math X→UE X, Y→UE Y, Z→UE Z)
        'wall_graph'        vertical surface, graph-style (X right, Y up)     alias: 'wall'
        'wall_table'        vertical surface, table/screen-style (X right, Y down) alias: 'screen'
        'ground_table'      horizontal surface, Z-up depth                    alias: 'floor', 'table', 'ground'
        'ground_table_zdown' horizontal surface, Z-down (sunken/inset look)

    Example (offline test):
        p = create_plotter(debug=True, advanced_debug=True)
        p.grid(True, mode='3d')
        p.plot(lambda x: math.sin(x), color=(0.2,0.8,0.4,1.0))
        p.plot3d(lambda x,y: math.sin(x)*math.cos(y))
        p.show()

    Example (wall-mounted monitor in Unreal):
        p = create_plotter(world=get_world(),
                           origin=FVector(0, 0, 150),
                           orientation='wall_graph',
                           debug=True)
        p.grid(True)
        p.plot(lambda x: x**2)
        p.show()

    Example (floor/table projection):
        p = create_plotter(world=get_world(),
                           origin=FVector(0, 0, 0),
                           orientation='ground_table')
        p.plot3d(lambda x, y: math.sin(x) * math.cos(y))
        p.show()
    """
    bounds = PlotBounds(x_range, y_range, z_range, units_per_uu, orientation)
    p = MathPlotter(world=world, origin=origin,
                    bounds=bounds, zoom=zoom,
                    ga_backend=ga_backend,
                    debug=debug, advanced_debug=advanced_debug)
    return p.xscale(xscale).yscale(yscale).zscale(zscale)
