"""Spheres that set which way the blocks of a 4D+ table are spread.

A 4D+ table is drawn as a grid of 3D blocks (UnrealTableRenderer
._layout_blocks). Each grid direction that has more than one block gets a
sphere beside the first block, in that direction: red for the first, green
for the second, blue for the third. Drag a sphere around the block to turn
its direction; the blocks follow. Hold Ctrl while dragging to snap to every
45 degrees: the 26 directions made of up / down, left / right and far / near.

Hold Shift while dragging to slide the sphere along its stem instead: the
blocks move further apart or closer together (never closer than touching),
the second block moving with the sphere. Ctrl+Shift snaps the extra distance
to whole cells. Shift can be pressed or let go in the middle of a drag.

Dragging maps the mouse onto a sphere around the first block: the part of
it facing you follows the mouse, and pushing past its edge wraps around to
the back, so every direction can be reached (a sphere that starts behind
the block works the same way from the back).

The resize_controller ticker serves the spheres too, so they and the
gridlines never fight over a click.
"""
import itertools
import math

import numpy as np

import unreal_engine as ue
from unreal_engine import FVector
from unreal_engine.enums import ECollisionChannel, EMouseCursor

COLORS = ('/Game/Materials/M_ShinyRed.M_ShinyRed',
          '/Game/Materials/M_ShinyGreen.M_ShinyGreen',
          '/Game/Materials/M_ShinyBlue.M_ShinyBlue')
NAMES = ('first', 'second', 'third')
SIZE = 30.0                 # sphere diameter
HOVER_SCALE = 1.4
PICK_MARGIN = 1.5           # picked this many radii from its center
STEM_THICKNESS = 0.03
CTRL_KEYS = ('LeftControl', 'RightControl')
SHIFT_KEYS = ('LeftShift', 'RightShift')
HEAD_ON = 0.95              # |view . stem| from which Shift-drags go up / down

# Where the blocks go when nobody turned them: across (+X), sideways (+Y)
# and downwards (-Z), as _layout_blocks always did.
DEFAULT_DIRECTIONS = (np.array([1.0, 0.0, 0.0]),
                      np.array([0.0, 1.0, 0.0]),
                      np.array([0.0, 0.0, -1.0]))

# Every 45 degrees: the 26 neighbours of a cube's center
SNAP_DIRECTIONS = np.array([v for v in itertools.product((-1, 0, 1), repeat=3)
                            if any(v)], float)
SNAP_DIRECTIONS /= np.linalg.norm(SNAP_DIRECTIONS, axis=1)[:, None]


def _arr(v):
    return np.array([v.x, v.y, v.z], float)


def _vec(a):
    return FVector(float(a[0]), float(a[1]), float(a[2]))


def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else None


def _is_valid(actor):
    try:
        return actor.is_valid()
    except Exception:
        return False


# Math (no Unreal), tested offline

def snap(direction):
    """The 45-degree direction closest to *direction*."""
    return SNAP_DIRECTIONS[int((SNAP_DIRECTIONS @ direction).argmax())].copy()


def step(direction, spacing):
    """How far apart blocks go along *direction* (a unit vector) so they
    don't overlap: *spacing* is how far apart they must be along X, Y, Z."""
    d = np.abs(direction)
    return float(min(s / c for s, c in zip(spacing, d) if c > 1e-6))


def wrap(offset, radius, pole, perpendicular_hint):
    """Direction for a mouse at *offset* from the center, in the plane that
    faces the camera. Inside *radius* it is on the half of the sphere around
    *pole*; past it, it wraps round to the other half (2 * radius: -pole)."""
    r = np.linalg.norm(offset)
    u = offset / r if r > 1e-9 else perpendicular_hint
    r /= radius
    theta = math.asin(r) if r <= 1.0 else math.pi / 2 * min(r, 2.0)
    return math.cos(theta) * pole + math.sin(theta) * u


# Spheres

class SpreadHandles:
    """The spheres of one renderer, and their mouse handling (it has the
    interface resize_controller.step expects of a controller)."""

    def __init__(self, renderer):
        self.renderer = renderer
        self.handles = []           # dicts: actor, stem, axis, direction
        self.dragging = False
        self._hover = None
        self._drag = None

    # shown by _layout_blocks

    def layout(self, center, axes, spacing):
        """Put a sphere beside the first block (centered at *center*) for
        each grid direction in *axes*; *spacing* as for step()."""
        r = self.renderer
        if r.sphere_mesh is None:
            return
        if [h['axis'] for h in self.handles] != list(axes) or not self._valid():
            self.clear()
            for axis in axes:
                self.handles.append(self._spawn(axis))
        for h in self.handles:
            d = r.spread_direction(h['axis'])
            # Halfway between touching blocks, plus the gap: the sphere
            # moves with the second block when the gap changes
            half = step(d, spacing) / 2
            radius = half + r.spread_gaps[h['axis']]
            g = self._drag
            if g is not None and g['handle'] is h and g['mode'] == 'turn':
                radius = g['radius']
            h['center'], h['direction'], h['radius'], h['half'] = center, d, radius, half
            h['actor'].set_actor_location(_vec(center + d * radius))
            self._place_stem(h['stem'], center, center + d * (radius - SIZE / 2))
        from .resize_controller import watch
        watch(self)

    def _valid(self):
        return all(_is_valid(h['actor']) for h in self.handles)

    def _spawn(self, axis):
        from unreal_engine.classes import StaticMeshActor, Material
        from unreal_engine.enums import (
            EComponentMobility, ECollisionEnabled, ECollisionResponse)
        r = self.renderer
        try:
            material = ue.load_object(Material, COLORS[axis])
        except Exception as e:
            ue.log_warning(f"Spread handle material: {e}")
            material = None

        def mesh_actor(mesh_asset, clickable):
            actor = r.world.actor_spawn(StaticMeshActor)
            mesh = actor.StaticMeshComponent
            mesh.Mobility = EComponentMobility.Movable
            mesh.SetStaticMesh(mesh_asset)
            mesh.SetCastShadow(False)
            if clickable:
                mesh.SetCollisionEnabled(ECollisionEnabled.QueryOnly)
                mesh.SetCollisionResponseToAllChannels(ECollisionResponse.ECR_Ignore)
                mesh.SetCollisionResponseToChannel(
                    ECollisionChannel.ECC_Visibility, ECollisionResponse.ECR_Block)
            else:
                mesh.SetCollisionEnabled(ECollisionEnabled.NoCollision)
            if material is not None:
                mesh.set_material(0, material)
            return actor

        actor = mesh_actor(r.sphere_mesh, True)
        s = SIZE / 100.0
        actor.set_actor_scale(FVector(s, s, s))
        stem = mesh_actor(r.cylinder_mesh, False) if r.cylinder_mesh else None
        return dict(actor=actor, stem=stem, axis=axis)

    def _place_stem(self, stem, start, end):
        if stem is None:
            return
        from unreal_engine import FTransform
        from unreal_engine.classes import KismetMathLibrary
        a, b = _vec(start), _vec(end)
        rotation = KismetMathLibrary.FindLookAtRotation(a, b)
        rotation.pitch += 90
        length = float(np.linalg.norm(end - start))
        t = STEM_THICKNESS
        stem.set_actor_transform(FTransform(_vec((start + end) / 2), rotation,
                                            FVector(t, t, length / 100.0)))

    def clear(self):
        self.cancel()
        for h in self.handles:
            for actor in (h['actor'], h['stem']):
                if actor is not None:
                    try:
                        actor.actor_destroy()
                    except Exception:
                        pass
        self.handles = []

    # controller interface (resize_controller)

    def alive(self):
        return bool(self.handles) and self._valid()

    def any_actor(self):
        return self.handles[0]['actor']

    def pick(self, origin, direction):
        """(rank, handle index, (angle, distance)) of the sphere at a ray."""
        best = None
        for i, h in enumerate(self.handles):
            to = _arr(h['actor'].get_actor_location()) - origin
            t = to @ direction
            if t <= 1.0:
                continue
            gap = np.linalg.norm(to - t * direction)
            if gap > SIZE / 2 * PICK_MARGIN:
                continue
            if best is None or t < best[1][1]:
                best = (i, (float(gap / t), float(t)))
        if best is None:
            return None
        # Before any gridline (ranked from 0 up): looking down a stem, the
        # first block's lines are in front of its sphere
        return best[1][1] - 1e12, best[0], best[1]

    def reachable(self, pc, ray, index, pick):
        """False when something solid is in front of the sphere."""
        origin, direction = ray
        actor = self.handles[index]['actor']
        hit = actor.line_trace_single_by_channel(
            _vec(origin), _vec(origin + direction * pick[1]),
            ECollisionChannel.ECC_Visibility)
        other = hit.actor if hit is not None else None
        return other is None or other == actor or other == pc.get_controlled_pawn()

    def cursor(self, index):
        return EMouseCursor.GrabHand

    def hover(self, index):
        if self._hover != index:
            self._scale(1.0)
            self._hover = index
            self._scale(HOVER_SCALE)

    def _scale(self, factor):
        if self._hover is None or self._hover >= len(self.handles):
            return
        actor = self.handles[self._hover]['actor']
        if _is_valid(actor):
            s = SIZE / 100.0 * factor
            actor.set_actor_scale(FVector(s, s, s))

    def cancel(self):
        self.dragging = False
        self._drag = None
        self._scale(1.0)
        self._hover = None

    def start(self, index, ray, distance, camera):
        from .resize_controller import _layout_ray, _layout_camera
        ray = _layout_ray(self.renderer, *ray)
        camera = _layout_camera(self.renderer, camera)
        self.renderer.begin_resize()
        self._begin(self.handles[index], ray, camera)
        self.dragging = True

    def _begin(self, h, ray, camera, mode=None):
        """Start turning the sphere around the block ('turn') or sliding it
        along its stem ('gap', Shift), from where it is now."""
        if mode is None:
            mode = 'gap' if self._keys_down(SHIFT_KEYS) else 'turn'
        _, forward, up = camera
        forward = _unit(forward)
        # The center as it is now (UE may have rebased the world)
        from .resize_controller import _to_layout
        center = (_to_layout(self.renderer, h['actor'].get_actor_location())
                  - h['direction'] * h['radius'])
        g = dict(handle=h, mode=mode, camera=camera, center=center,
                 forward=forward, radius=h['radius'])
        if mode == 'gap':
            g.update(gap=self.renderer.spread_gaps[h['axis']], up=_unit(up))
            g['at'] = self._along_stem(g, *ray)
        else:
            toward = -forward
            pole = toward if h['direction'] @ toward >= 0 else -toward
            hint = _unit(np.cross(forward, [0.0, 0.0, 1.0]))
            if hint is None:
                hint = _unit(np.cross(forward, [0.0, 1.0, 0.0]))
            grabbed = self._on_view_plane(center, forward, *ray)
            seen = h['direction'] - (h['direction'] @ forward) * forward
            offset = (seen * h['radius'] - (grabbed - center)
                      if grabbed is not None else np.zeros(3))
            g.update(pole=pole, hint=hint, offset=offset)
        self._drag = g

    def _along_stem(self, g, origin, direction):
        """How far along the stem the mouse ray points, or None. Looking down
        the stem, moving the mouse up goes further."""
        d = g['handle']['direction']
        b = direction @ d
        if abs(b) > HEAD_ON:
            sphere = g['center'] + d * g['radius']
            point = self._on_view_plane(sphere, g['forward'], origin, direction)
            if point is None:
                return None
            return g['radius'] + (point - sphere) @ g['up']
        # Closest point of the stem's line to the ray
        w = origin - g['center']
        return float(((w @ d) - b * (w @ direction)) / (1.0 - b * b))

    @staticmethod
    def _on_view_plane(center, forward, origin, direction):
        denom = direction @ forward
        if abs(denom) < 1e-6:
            return None
        t = ((center - origin) @ forward) / denom
        return origin + direction * t if t > 0 else None

    def drag(self, origin, direction):
        from .resize_controller import _layout_ray
        origin, direction = _layout_ray(self.renderer, origin, direction)
        g = self._drag
        h = g['handle']
        mode = 'gap' if self._keys_down(SHIFT_KEYS) else 'turn'
        if mode != g['mode']:       # Shift pressed or let go: carry on from here
            self.renderer.set_spread_direction(h['axis'], h['direction'])
            self._begin(h, (origin, direction), g['camera'], mode)
            return
        if mode == 'gap':
            self._drag_gap(origin, direction)
            return
        point = self._on_view_plane(g['center'], g['forward'], origin, direction)
        if point is None:
            return
        offset = point - g['center'] + g['offset']
        offset -= (offset @ g['forward']) * g['forward']
        d = wrap(offset, g['radius'], g['pole'], g['hint'])
        if self._keys_down(CTRL_KEYS):
            d = snap(d)
        if np.allclose(d, h['direction'], atol=1e-4):
            return
        self.renderer.set_spread_direction(h['axis'], d)
        self._scale(HOVER_SCALE)

    def _drag_gap(self, origin, direction):
        g = self._drag
        at = self._along_stem(g, origin, direction)
        if at is None or g['at'] is None:
            if g['at'] is None:
                g['at'] = at
            return
        gap = max(0.0, g['gap'] + at - g['at'])
        if self._keys_down(CTRL_KEYS):
            cell = self.renderer.base_cell_spacing
            gap = round(gap / cell) * cell
        axis = g['handle']['axis']
        if abs(gap - self.renderer.spread_gaps[axis]) < 0.1:
            return
        self.renderer.set_spread_gap(axis, gap)
        self._scale(HOVER_SCALE)

    def _keys_down(self, keys):
        try:
            pc = self.any_actor().get_player_controller()
            return any(pc.is_input_key_down(k) for k in keys)
        except Exception:
            return False

    def finish(self):
        h = self._drag['handle'] if self._drag else None
        self.dragging = False
        self._drag = None
        if h is not None:
            d = h['direction']
            ue.log(f"Table spread: {NAMES[h['axis']]} direction "
                   f"({d[0]:.2f}, {d[1]:.2f}, {d[2]:.2f}), "
                   f"gap {self.renderer.spread_gaps[h['axis']]:.0f}")
            # Back to the radius that fits the new direction
            self.renderer.set_spread_direction(h['axis'], d)
