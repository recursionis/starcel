"""
plot_grab.py - drag plots with the mouse

    left drag on a line (grid, axis, curve, frame)  rotates the plot
    left drag elsewhere on a plot                   moves around in it
    right drag on a plot                            moves the plot itself

While the cursor is hidden, what the camera looks at is grabbed. Zooming is in
plot_scroll, and what is pointed at is shown by plot_tooltip.

    register(target) / unregister(target)      plots do this themselves

A target has
    grab_valid() -> bool                False once it is gone
    grab_lines() -> (a, b, radius)      (n, 3), (n, 3), (n,) world space, or None
    grab_center() -> (3,)               what it turns about
    rotation, a quaternion (x, y, z, w) to read and set (see ue_math.quat)
    grab_body(origin, direction) -> distance or None
    pan_start(origin, direction, forward) -> bool, pan_to(origin, direction)
    move_by(d), origin_shifted(d), and optionally grab_tick()
(see ue_math.plot_interact). Orientations are kept as quaternions and handed to
Unreal as FQuat; they never become rotators, so there is no gimbal lock and
nothing adds up over many drags.
"""

from __future__ import annotations

import traceback

import numpy as np

from ue_math import plot_tooltip, quat
from ue_math.plot_tooltip import TOOLTIP

TOLERANCE = 0.006           # radians around the pointer, some 5 pixels
_KEEP_WORLD = 1             # EAttachmentRule

_targets = []
_host_actor = None


def _fquat(q):
    from unreal_engine import FQuat
    return FQuat(*[float(c) for c in q])


def _array(v):
    return np.array([v.x, v.y, v.z], dtype=float)


def actor_quat(actor) -> np.ndarray:
    q = actor.get_actor_transform().quaternion
    return quat.normalized([q.x, q.y, q.z, q.w])


def set_actor_quat(actor, q) -> None:
    actor.set_actor_rotation(_fquat(q))


# GRABBING

class Grab:
    """Follows the mouse. Knows rays, not Unreal."""

    def __init__(self):
        self.held = None            # target
        self.mode = None            # 'turn' | 'pan' | 'move'
        self.was_down = self.was_right = False

    def release(self):
        self.held = self.mode = None

    def update(self, targets, origin, direction, forward, down,
               may_grab=lambda target, point: True, right=False):
        """*may_grab*: asked before something is grabbed at a point."""
        pressed, self.was_down = down and not self.was_down, down
        pressed_right, self.was_right = right and not self.was_right, right
        if self.held is not None:
            button = right if self.mode == 'move' else down
            if not button or self.held not in targets:
                self.release()
            else:
                self._drag(origin, direction)
        elif pressed or pressed_right:
            self._press(targets, origin, direction, forward, may_grab,
                        pressed_right and not pressed)

    def _press(self, targets, origin, direction, forward, may_grab, move):
        found = []                  # (distance, target, point, is a line)
        for t in targets:
            lines = t.grab_lines()
            if lines is not None and len(lines[0]):
                hit = quat.pick_segment(*lines, origin, direction, TOLERANCE)
                if hit is not None:
                    found.append((hit[2], t, hit[1], True))
            body = getattr(t, 'grab_body', lambda o, d: None)(origin, direction)
            if body is not None:
                found.append((body, t, origin + body * direction, False))
        # A plot's lines before its body: they may be on or behind its front
        first = {}
        for f in found:
            first[id(f[1])] = min(first.get(id(f[1]), np.inf), f[0])
        for _, t, point, line in sorted(
                found, key=lambda f: (first[id(f[1])], not f[3])):
            if not may_grab(t, point):
                continue
            if move:
                self._start_move(t, point, forward)
            elif line:
                self._start_turn(t, point, origin, direction, forward)
            elif t.pan_start(origin, direction, forward):
                self.held, self.mode = t, 'pan'
            if self.held is not None:
                return

    def _start_turn(self, target, point, origin, direction, forward):
        a, b, _ = target.grab_lines()
        center = target.grab_center()
        radius = max(np.linalg.norm(a - center, axis=1).max(),
                     np.linalg.norm(b - center, axis=1).max(), 1.0)
        behind = (point - center) @ forward > 0.1 * radius
        ball = quat.Trackball(center, radius, forward, origin, direction, behind)
        if ball.valid:
            self.held, self.mode, self.ball = target, 'turn', ball
            self.q0 = np.array(target.rotation)

    def _start_move(self, target, point, forward):
        self.held, self.mode = target, 'move'
        self.normal, self.last = forward, point

    def _drag(self, origin, direction):
        if self.mode == 'turn':
            dq = self.ball.rotation(origin, direction)
            if dq is not None:
                self.held.rotation = quat.mul(dq, self.q0)
        elif self.mode == 'pan':
            self.held.pan_to(origin, direction)
        else:
            facing = direction @ self.normal
            if facing < 1e-3:
                return
            t = (self.last - origin) @ self.normal / facing
            if t > 0:
                p = origin + t * direction
                self.held.move_by(p - self.last)
                self.last = p


GRAB = Grab()


# IN THE WORLD

def register(target) -> bool:
    """False if the target's world can't be interacted with (the editor's)."""
    if not _host(target.grab_world()):
        return False
    if target not in _targets:
        _targets.append(target)
    return True


def unregister(target) -> None:
    if target in _targets:
        _targets.remove(target)
    if GRAB.held is target:
        GRAB.release()


def _host(world) -> bool:
    """Make sure *world* has a PyActorPlotGrab. False if it can't tick one."""
    global _host_actor
    if world is None:
        return False
    from unreal_engine_tools import EWorldType
    if world.get_world_type() not in (EWorldType.Game, EWorldType.PIE):
        return False
    try:
        if _host_actor is not None and _host_actor.is_valid():
            return True
    except Exception:                   # of a play session that has ended
        pass
    _targets.clear()
    from ue_spawn import spawn_pyactor
    _host_actor = spawn_pyactor('actors.pyactor_plot_grab', 'PyActorPlotGrab')
    return _host_actor is not None


_failed = False
_marker = _marker_at = None


def world_tick(uobject, dt) -> None:
    global _failed
    try:
        _follow_origin(uobject)
        for t in list(_targets):
            if not t.grab_valid():
                unregister(t)
            elif hasattr(t, 'grab_tick'):
                t.grab_tick()
        pc = uobject.get_player_controller() if _targets else None
        if pc is None:
            TOOLTIP.hide()
            return
        down, right = _buttons(pc)
        if not (down or right) and GRAB.held is None:   # just pointing
            GRAB.was_down = GRAB.was_right = False
            _hover(uobject, pc, dt)
            return
        TOOLTIP.hide()
        ray = _ray(pc)
        if ray is None:
            if not (down or right):
                GRAB.release()
            return
        GRAB.update(_targets, *ray, down, lambda t, point: (
            not _busy() and _visible(uobject, pc, ray[0], point, t)), right)
    except Exception:
        if not _failed:                         # once, not once per frame
            _failed = True
            print('plot_grab:\n' + traceback.format_exc())


def _hover(uobject, pc, dt):
    """Show what is pointed at (ue_math.plot_tooltip)."""
    if not TOOLTIP.enabled or _busy(hovering=True):
        TOOLTIP.hide()
        return
    due = TOOLTIP.due(dt)
    if not due and TOOLTIP.shown is None:
        return
    ray = _ray(pc)
    if ray is None:
        TOOLTIP.hide()
        return
    origin, direction, _ = ray
    found = None
    if due:
        found = plot_tooltip.find(
            _targets, origin, direction, lambda tip, t: _visible(
                uobject, pc, origin, np.asarray(tip.at), t, own=True))
        if found is None:
            TOOLTIP.hide()
            return
        target, tip = found
        step = getattr(target, 'tooltip_step', lambda uu: 1e-3)(tip.distance * 1.5e-3)
        TOOLTIP.step = step
    else:
        tip = TOOLTIP.shown                     # in between, follow the camera
    from unreal_engine.classes import KismetMathLibrary as km
    rot = pc.PlayerCameraManager.GetCameraRotation()
    axes = [_array(f(rot)) for f in (km.GetForwardVector, km.GetRightVector,
                                     km.GetUpVector)]
    TOOLTIP.show(uobject.get_world(), tip, TOOLTIP.step, origin, rot, axes)


def _buttons(pc):
    from click_helpers import is_mouse_down
    try:
        right = bool(pc.is_input_key_down('RightMouseButton'))
    except Exception:
        right = False
    return is_mouse_down(pc), right


def _follow_origin(uobject):
    """Cesium recentres the world: every actor moves at once. Noticed by an actor
    nobody moves. (Not GameplayStatics.GetWorldOriginLocation: structs returned to
    Python point to memory that is gone, so now and then it is garbage.)"""
    global _marker, _marker_at
    if _marker is None:
        from unreal_engine.classes import Actor, SceneComponent
        from unreal_engine.enums import EComponentMobility
        _marker = uobject.get_world().actor_spawn(Actor)
        root = _marker.add_actor_root_component(SceneComponent, 'Origin')
        root.Mobility = EComponentMobility.Movable
        _marker_at = _array(_marker.get_actor_location())
        return
    now = _array(_marker.get_actor_location())
    d, _marker_at = _marker_at - now, now
    if d.any():
        for t in _targets:
            t.origin_shifted(d)


def world_end(uobject) -> None:
    global _host_actor, _marker
    _host_actor = _marker = None
    _targets.clear()
    GRAB.release()
    TOOLTIP.destroy()


def _ray(pc):
    import plot_scroll
    from unreal_engine.classes import KismetMathLibrary
    ray = plot_scroll.pointer_ray(pc)
    if ray is None:
        return None
    forward = KismetMathLibrary.GetForwardVector(
        pc.PlayerCameraManager.GetCameraRotation())
    return _array(ray[0]), _array(ray[1]), _array(forward)


def _busy(hovering=False) -> bool:
    """Is the mouse used by something else: the gizmo, or a ga_graph point?
    *hovering*: being over such a point doesn't count."""
    import sys
    gizmo = sys.modules.get('gizmo_edit_mode')
    if gizmo is not None and getattr(gizmo.GizmoEditMode, 'active', None):
        return True
    ga = sys.modules.get('ue_math.ga_graph')
    mouse = getattr(ga, 'MOUSE', None)
    return mouse is not None and any(
        getattr(mouse, k, None) is not None
        for k in ('held', 'turning') + (() if hovering else ('hover',)))


def _visible(uobject, pc, origin, point, target, own=False) -> bool:
    """Is nothing between the viewer and a point of *target*?"""
    from unreal_engine import FVector
    from unreal_engine.enums import ECollisionChannel
    v = point - origin
    dist = np.linalg.norm(v)
    end = origin + v * max(0.0, 1.0 - (3.0 + 0.01 * dist) / dist)
    hit = uobject.line_trace_single_by_channel(
        FVector(*origin.tolist()), FVector(*end.tolist()),
        ECollisionChannel.ECC_Visibility)
    return (hit is None or hit.actor is None
            or hit.actor == pc.get_controlled_pawn()
            or (own and target.owns(hit.actor)))
