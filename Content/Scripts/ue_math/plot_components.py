"""
plot_components.py - the Unreal components MathPlotter draws with

    SectionMesh     mesh_mode 'mesh_section': a plot's surfaces (and tubes) as
                    sections of one ProceduralMeshComponent, made with
                    CreateMeshSection_LinearColor
    spawn_splines   curve_mode 'spline': each curve as a SplineComponent with
                    SplineMeshComponents along it
    ShapeInstances  cylinders, spheres and planes as instances of one actor's
                    InstancedStaticMeshComponents, one per mesh and colour

The first two use M_PlotColor (see build_plot_materials), ShapeInstances
M_Color. The geometry in here is plain
numpy; Unreal is only imported where something is spawned.
"""

from __future__ import annotations

import math

import numpy as np

from ue_math.ue_math_core import smooth_normals

MATERIAL = '/Game/Materials/M_PlotColor.M_PlotColor'
MATERIAL_TRANSLUCENT = (
    '/Game/Materials/M_PlotColor_Translucent.M_PlotColor_Translucent')
# Used when the above haven't been built: one solid colour, no spline meshes
# outside the editor
_FALLBACK = {MATERIAL: '/Game/Materials/M_Color.M_Color',
             MATERIAL_TRANSLUCENT:
                 '/Game/Materials/M_Color_Translucent.M_Color_Translucent'}

# shape -> (static mesh, Z is its length, 100 UU; pieces it bends in; scale of
# its cross section for a radius of 1 UU)
SPLINE_MESHES = {
    'cylinder':    ('/Engine/BasicShapes/Cylinder.Cylinder', 5, 1 / 50.0),
    'square_tube': ('/Engine/BasicShapes/Cube.Cube', 2, 1 / (50.0 * math.sqrt(2))),
}

_MAX_TURN = 5.0         # degrees between two straight pieces
_TOLERANCE = 0.1        # of the radius, how far a spline may stray

_LOCAL = 0              # ESplineCoordinateSpace
_AXIS_Z = 2             # ESplineMeshAxis
_KEEP_RELATIVE = 0      # EAttachmentRule
_WHITE = (1.0, 1.0, 1.0)


# MATERIAL

def _load_material(path):
    import unreal_engine as ue
    from unreal_engine.classes import Material
    try:
        mat = ue.load_object(Material, path)
    except Exception:
        mat = None
    if mat is None:
        ue.log_warning(f'plot_components: {path} is missing, run '
                       'materials.build_plot_materials.build() in the editor')
        mat = ue.load_object(Material, _FALLBACK[path])
    return mat


def set_mid_color(mid, color):
    from unreal_engine import FVector
    mid.set_material_vector_parameter(
        'Color', FVector(float(color[0]), float(color[1]), float(color[2])))


def make_mid(comp, slot, color, opacity=1.0, hide_caps=False):
    """Give *comp* a material instance in *slot*. opacity * color[3] below 1
    makes it translucent. hide_caps: for spline meshes, see
    build_plot_materials."""
    alpha = float(opacity) * (float(color[3]) if len(color) > 3 else 1.0)
    if alpha < 1.0:
        mid = comp.create_material_instance_dynamic(
            _load_material(MATERIAL_TRANSLUCENT))
        mid.set_material_scalar_parameter('Opacity', max(0.0, alpha))
        mid.set_material_scalar_parameter('HideCaps', float(hide_caps))
    else:
        mid = comp.create_material_instance_dynamic(_load_material(MATERIAL))
    set_mid_color(mid, color)
    comp.set_material(slot, mid)
    return mid


# MESH SECTIONS

def section_arrays(mesh):
    """
    (used, vertices, triangles, normals, uvs) of a MeshData for a mesh section,
    or None when there is nothing to draw. used: indices of the mesh's vertices
    that are kept; triangles with a NaN or infinite corner are dropped.

    Unreal's front faces wind against cross(v1 - v0, v2 - v0), so triangles are
    reversed to face the way the normals point. Otherwise two-sided lighting
    turns the normals inside out.
    """
    v = np.asarray(mesh.vertices, dtype=float).reshape(-1, 3)
    t = np.asarray(mesh.indices, dtype=np.int64).reshape(-1, 3)
    if not len(v) or not len(t):
        return None
    t = t[np.isfinite(v).all(axis=1)[t].all(axis=1)]
    if not len(t):
        return None
    used, inv = np.unique(t, return_inverse=True)
    t = inv.reshape(-1, 3)
    uv = (np.asarray(mesh.uvs, dtype=float)[used]
          if len(mesh.uvs) == len(v) else np.zeros((len(used), 2)))
    v = v[used]
    return used, v, t[:, ::-1], smooth_normals(v, t), uv


def merge_meshes(meshes):
    """(vertices, indices, normals) of several meshes as one."""
    offs = np.cumsum([0] + [len(m.vertices) for m in meshes[:-1]])
    return (np.concatenate([m.vertices for m in meshes]),
            np.concatenate([m.indices.reshape(-1, 3) + o
                            for m, o in zip(meshes, offs)]),
            np.concatenate([m.normals for m in meshes]))


class SectionMesh:
    """One actor whose ProceduralMeshComponent holds meshes, a section each.
    Colours are vertex colours, so they vary smoothly across a section and
    refresh() can change them without rebuilding anything else."""

    def __init__(self, factory):
        self.factory = factory
        self.actor = self.comp = None
        self.entries = []       # (mesh, (used, v, n, uv), mid) per section

    def _spawn(self):
        from unreal_engine.classes import Actor, ProceduralMeshComponent
        from unreal_engine.enums import EComponentMobility
        self.actor = self.factory.world.actor_spawn(Actor)
        self.factory._spawned.append(self.actor)
        self.comp = self.actor.add_actor_root_component(
            ProceduralMeshComponent, 'Sections')
        self.comp.Mobility = EComponentMobility.Movable
        self.actor.set_actor_location(self.factory.origin)

    @staticmethod
    def _vectors(v, n, uv):
        from unreal_engine import FVector, FVector2D
        return ([FVector(*p) for p in v.tolist()],
                [FVector(*p) for p in n.tolist()],
                [FVector2D(*p) for p in uv.tolist()])

    def add(self, mesh, color, opacity=1.0, collision=True):
        """Returns the actor, or None when the mesh is empty."""
        arrays = section_arrays(mesh)
        if arrays is None:
            return None
        if self.actor is None:
            self._spawn()
        from unreal_engine import FLinearColor
        used, v, t, n, uv = arrays
        fv, fn, fuv = self._vectors(v, n, uv)
        fc = ([] if mesh.colors is None else
              [FLinearColor(*c, 1.0) for c in mesh.colors[used].tolist()])
        i = len(self.entries)
        self.comp.CreateMeshSection_LinearColor(
            i, fv, t.reshape(-1).tolist(), fn, fuv, [], [], [], fc, [],
            bool(collision))
        alpha = float(color[3]) if len(color) > 3 else 1.0
        mid = make_mid(self.comp, i,
                       color if mesh.colors is None else _WHITE + (alpha,), opacity)
        keep = (used, v, n, uv) if mesh.recolorable else None
        self.entries.append((mesh if mesh.recolorable else None, keep, mid))
        return self.actor

    def refresh(self, meshes, fallback):
        """Show changed mesh.colors. fallback: each mesh's solid colour, used
        where colors is None.

        Not with UpdateMeshSection_LinearColor: unlike Create it converts to
        sRGB, so the same colours would come out paler.
        """
        from unreal_engine import FColor
        solid = {id(m): c for m, c in zip(meshes, fallback)}
        for i, (mesh, arrays, mid) in enumerate(self.entries):
            if mesh is None or id(mesh) not in solid:
                continue
            used, v, n, uv = arrays
            if mesh.colors is None:
                fc = [FColor(255, 255, 255, 255)] * len(used)
            else:
                c = np.floor(np.clip(mesh.colors[used], 0, 1) * 255.999)
                fc = [FColor(*q, 255) for q in c.astype(int).tolist()]
            self.comp.UpdateMeshSection(i, *self._vectors(v, n, uv), fc, [])
            set_mid_color(mid, solid[id(mesh)] if mesh.colors is None else _WHITE)


# SPLINES

def hermite(p0, m0, p1, m1, a):
    """Points at alphas *a* of the curve a spline (mesh) draws from p0 to p1
    with tangents m0 and m1."""
    a = np.asarray(a, dtype=float)[:, None]
    a2, a3 = a * a, a * a * a
    return ((2 * a3 - 3 * a2 + 1) * p0 + (a3 - 2 * a2 + a) * m0
            + (3 * a2 - 2 * a3) * p1 + (a3 - a2) * m1)


def _unit(v):
    return v / np.linalg.norm(v)


def _distance_to_polyline(p, line):
    """Distance of each point p to the polyline."""
    a, ab = line[:-1], np.diff(line, axis=0)
    ap = p[:, None] - a[None]
    k = np.clip((ap * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-18), 0, 1)
    return np.linalg.norm(ap - k[..., None] * ab, axis=-1).min(axis=1)


def fit_spline(pts, tol, pieces=5, up=(0.0, 0.0, 1.0)):
    """
    The spline through a polyline with as few points as keep it within *tol*
    and looking smooth when every span is bent in *pieces* straight pieces.

    Returns (points, directions, lengths, ups), or None for a single point.
    Span i runs from points[i] to points[i + 1] with the tangents directions[i]
    and directions[i + 1], both times lengths[i]. ups[i] is the span's up
    vector: never along the curve, and not twisting between spans.
    """
    p = np.asarray(pts, dtype=float).reshape(-1, 3)
    p = p[np.isfinite(p).all(axis=1)]
    keep = [0] if len(p) else []
    for i in range(1, len(p)):
        if np.linalg.norm(p[i] - p[keep[-1]]) > 1e-3:
            keep.append(i)
    if len(keep) < 2:
        return None
    p = p[keep]
    n = len(p)

    e = np.diff(p, axis=0)
    ln = np.linalg.norm(e, axis=1)
    e /= ln[:, None]
    s = np.concatenate([[0.0], np.cumsum(ln)])
    d = np.empty_like(p)
    d[0], d[-1] = e[0], e[-1]
    d[1:-1] = e[:-1] + e[1:]
    if n > 3 and np.linalg.norm(p[0] - p[-1]) < 1e-2 * s[-1] / n:    # closed
        d[0] = d[-1] = e[0] + e[-1]
    short = np.linalg.norm(d, axis=1) < 1e-6                # doubling back
    d[short] = np.concatenate([e, e[-1:]])[short]
    d /= np.linalg.norm(d, axis=1)[:, None]

    alphas = np.linspace(0.0, 1.0, pieces + 1)
    turn = math.cos(math.radians(_MAX_TURN * pieces))

    def fits(i, j):
        if j == i + 1:
            return True
        if (d[i + 1:j + 1] @ d[i]).min() < turn:
            return False
        m = s[j] - s[i]
        line = hermite(p[i], d[i] * m, p[j], d[j] * m, alphas)
        return _distance_to_polyline(p[i + 1:j], line).max() <= tol

    knots = [0]
    while knots[-1] < n - 1:
        i = knots[-1]
        good, step = 1, 2
        while i + step <= n - 1 and fits(i, i + step):      # gallop ...
            good, step = step, step * 2
        bad = min(step, n - i)
        while bad - good > 1:                               # ... then bisect
            mid = (good + bad) // 2
            if fits(i, i + mid):
                good = mid
            else:
                bad = mid
        knots.append(i + good)

    dirs = d[knots]
    ups = []
    u = np.asarray(up, dtype=float)
    for t in dirs[:-1]:
        u = u - (u @ t) * t
        if np.linalg.norm(u) < 1e-3:
            u = np.eye(3)[np.argmin(np.abs(t))]
            u = u - (u @ t) * t
        u = _unit(u)
        ups.append(u)
    return p[knots], dirs, np.diff(s[knots]), np.array(ups)


def spawn_splines(factory, curves, radius, color, opacity=1.0,
                  shape='cylinder', end_cap='flat', up=(0.0, 0.0, 1.0)):
    """
    One actor with a SplineComponent per curve (polylines in UU relative to the
    factory's origin) and SplineMeshComponents along each. Returns it, or None
    when there is nothing to draw.

    up: preferred up vector of the cross section, the plane's normal for flat
    curves. Translucent curves are open at their ends.
    """
    import unreal_engine as ue
    from unreal_engine import FVector, FVector2D
    from unreal_engine.classes import (
        Actor, SplineComponent, SplineMeshComponent, StaticMesh)
    from unreal_engine.enums import EComponentMobility

    path, pieces, scale = SPLINE_MESHES.get(shape, SPLINE_MESHES['cylinder'])
    fits = [f for f in (fit_spline(c, radius * _TOLERANCE, pieces, up)
                        for c in curves)
            if f is not None]
    if not fits:
        return None
    static_mesh = ue.load_object(StaticMesh, path)
    actor = factory.world.actor_spawn(Actor)
    factory._spawned.append(actor)
    root, mid = None, None
    count = 0

    def attach(comp, parent):
        # Components start out Static, which can't be attached to a Movable
        # one, so this can't be left to add_actor_component
        comp.Mobility = EComponentMobility.Movable
        comp.K2_AttachToComponent(parent, '', _KEEP_RELATIVE, _KEEP_RELATIVE,
                                  _KEEP_RELATIVE, False)

    def span(parent, p0, m0, r0, p1, m1, r1, up_dir):
        nonlocal mid, count
        comp = actor.add_actor_component(SplineMeshComponent, f'Mesh{count}')
        count += 1
        attach(comp, parent)
        comp.SetCollisionEnabled(0)     # or each would cook a collision mesh
        comp.SetStaticMesh(static_mesh)
        comp.SetForwardAxis(_AXIS_Z, False)
        comp.SetSplineUpDir(FVector(*up_dir), False)
        comp.SetStartScale(FVector2D(r0 * scale, r0 * scale), False)
        comp.SetEndScale(FVector2D(r1 * scale, r1 * scale), False)
        comp.SetStartAndEnd(FVector(*p0), FVector(*m0),
                            FVector(*p1), FVector(*m1), True)
        if mid is None:
            mid = make_mid(comp, 0, color, opacity, hide_caps=True)
        else:
            comp.set_material(0, mid)

    for k, (p, d, lens, ups) in enumerate(fits):
        if root is None:
            spline = root = actor.add_actor_root_component(SplineComponent, 'Spline0')
            root.Mobility = EComponentMobility.Movable
            actor.set_actor_location(factory.origin)
        else:
            spline = actor.add_actor_component(SplineComponent, f'Spline{k}')
            attach(spline, root)

        spline.SetSplinePoints([FVector(*q) for q in p.tolist()], _LOCAL, False)
        arrive = np.concatenate([lens[:1], lens])
        leave = np.concatenate([lens, lens[-1:]])
        for i in range(len(p)):
            spline.SetTangentsAtSplinePoint(
                i, FVector(*(d[i] * arrive[i]).tolist()),
                FVector(*(d[i] * leave[i]).tolist()), _LOCAL, False)
        spline.UpdateSpline()

        for i, m in enumerate(lens):
            span(spline, p[i].tolist(), (d[i] * m).tolist(), radius,
                 p[i + 1].tolist(), (d[i + 1] * m).tolist(), radius, ups[i].tolist())

        if end_cap == 'cone':           # same size as TubeMeshBuilder's
            h = d[-1] * radius * 3.0
            span(spline, p[-1].tolist(), h.tolist(), radius * 2.0,
                 (p[-1] + h).tolist(), h.tolist(), 0.0, ups[-1].tolist())
        elif end_cap == 'sphere':
            for q in (p[0], p[-1]):
                factory.spawn_sphere(FVector(*q.tolist()), radius, color, opacity)
    return actor


# SHAPE INSTANCES

class Instance:
    """One shape of a ShapeInstances, as refresh_colors needs it."""
    __slots__ = ('batch', 'path', 'transform', 'color', 'opacity', 'key')


class ShapeInstances:
    """
    A plot's cylinders, spheres and planes (gridlines, axes, arrows, points,
    and the 'triangles' / 'spheres' / 'sphere_lines' mesh modes) as instances
    in one actor: an InstancedStaticMeshComponent per static mesh and colour,
    instead of a StaticMeshActor per shape.

    Colours that look the same (STEPS levels per sRGB channel) share a
    component. Transforms are relative to the actor, which is spawned at
    factory.origin unturned and unscaled, so shapes can still be added after
    plot_interact has attached it to a pivot and turned or zoomed that.

    The materials (M_Color, M_Color_Translucent) need "Used with Instanced
    Static Meshes", which they have. factory.seal() starts a new
    ShapeInstances, so that the chrome and the content never share an actor.
    """

    STEPS = 64

    def __init__(self, factory):
        self.factory = factory
        self.actor = self.root = None
        self.groups = {}        # key -> [component, [Instance]]
        self._meshes = {}       # path -> StaticMesh

    def __len__(self):
        return sum(len(g[1]) for g in self.groups.values())

    @classmethod
    def key(cls, path, color, opacity):
        """(path, colour, alpha): the shapes that can share a component."""
        alpha = float(opacity) * (float(color[3]) if len(color) > 3 else 1.0)
        rgb = np.clip(np.asarray(color[:3], dtype=float), 0.0, 1.0)
        rgb = np.where(np.isfinite(rgb), rgb, 0.0)
        level = tuple(int(v) for v in np.rint(rgb ** (1 / 2.2) * cls.STEPS))
        return path, level, min(round(alpha, 2), 1.0)

    def add(self, path, transform, color, opacity=1.0):
        """Add a shape: static mesh *path* at *transform* (an FTransform
        relative to the actor). Returns its Instance."""
        inst = Instance()
        inst.batch, inst.path, inst.transform = self, path, transform
        inst.color, inst.opacity = tuple(color), float(opacity)
        inst.key = self.key(path, color, opacity)
        comp, members = self._group(inst.key, color)
        comp.AddInstance(transform)
        members.append(inst)
        return inst

    def recolor(self, changes):
        """Give each Instance of [(Instance, colour)] its new colour, moving
        it to the component of that colour."""
        moved = {}
        for inst, color in changes:
            inst.color = tuple(color)
            key = self.key(inst.path, color, inst.opacity)
            if key != inst.key:
                moved[inst.key] = None
                moved.setdefault(key, inst.color)
                inst.key = key
        if not moved:
            return
        everyone = [i for g in self.groups.values() for i in g[1]]
        for key, color in moved.items():
            group = self._group(key, color)
            group[1] = [i for i in everyone if i.key == key]
            try:
                group[0].ClearInstances()
                for i in group[1]:
                    group[0].AddInstance(i.transform)
            except Exception:
                pass                    # destroyed with the plot

    def _group(self, key, color):
        group = self.groups.get(key)
        if group is None:
            group = self.groups[key] = [self._component(key, color), []]
        return group

    def _component(self, key, color):
        import unreal_engine as ue
        from unreal_engine.classes import (
            Actor, InstancedStaticMeshComponent, SceneComponent, StaticMesh)
        from unreal_engine.enums import EComponentMobility
        f = self.factory
        if self.actor is None:
            self.actor = f.world.actor_spawn(Actor)
            f._spawned.append(self.actor)
            self.root = self.actor.add_actor_root_component(SceneComponent, 'Shapes')
            self.root.Mobility = EComponentMobility.Movable
            # after add_actor_root_component, which resets the transform
            self.actor.set_actor_location(f.origin)
        path, _, alpha = key
        mesh = self._meshes.get(path)
        if mesh is None:
            mesh = self._meshes[path] = ue.load_object(StaticMesh, path)
        comp = self.actor.add_actor_component(
            InstancedStaticMeshComponent, f'Shapes{len(self.groups)}')
        # Components start out Static, which can't be attached to a Movable one
        comp.Mobility = EComponentMobility.Movable
        comp.K2_AttachToComponent(self.root, '', _KEEP_RELATIVE, _KEEP_RELATIVE,
                                  _KEEP_RELATIVE, False)
        comp.SetStaticMesh(mesh)
        f._apply_color(comp, tuple(color[:3]) + (1.0,), alpha)
        return comp
