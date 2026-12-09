"""Hover / drag gridlines to resize the rows, columns and layers of a table.

UnrealTableRenderer creates a GridlineResizeController when enable_resize is
on and calls watch() once its gridlines are drawn. A single ticker then serves
every table, whether or not it is hosted on a PyActor, and the spread
direction spheres of 4D+ tables (spread_handles.SpreadHandles) as well.

Lines are picked by how close the mouse ray passes to them instead of by a
collision trace (they are only a few units thick). With the mouse cursor
hidden, the ray goes through the middle of the screen.
"""
import sys

import numpy as np

import unreal_engine as ue
from unreal_engine import FVector
from unreal_engine.enums import ECollisionChannel, EMouseCursor

from click_helpers import is_mouse_down

MIN_CELL_SIZE = 10.0
TOLERANCE = 0.012           # radians between the ray and a line, ~10 pixels
TOLERANCE_ON_TEXT = 0.004   # the same while pointing at a cell's text
HOVER_THICKNESS = 2.5       # how much thicker the hovered line is drawn
HEAD_ON = 0.9               # |view . axis| from which drags go up / down

_controllers = []
_ticker = None
_active = None              # controller whose line is hovered or dragged
_was_down = False


def _arr(v):
    return np.array([v.x, v.y, v.z], float)


def _in_world(actor):
    """Valid and still in a world (not left over from an ended PIE / map)."""
    try:
        return actor.is_valid() and actor.get_world() is not None
    except Exception:
        return False        # "unable to retrieve UWorld from uobject"


_logged = set()


def _warn_once(e):
    """Log each distinct error once instead of every frame."""
    key = repr(e)
    if key not in _logged:
        _logged.add(key)
        ue.log_warning(f'table resize: {key}')


def _vec(a):
    return FVector(float(a[0]), float(a[1]), float(a[2]))


def mouse_on_gridline():
    """Is a gridline hovered or dragged? Its clicks aren't for the text."""
    return _active is not None


def watch(controller):
    """Serve *controller* from now on. Safe to call repeatedly."""
    global _ticker
    from unreal_engine_tools import tickers
    if controller not in _controllers:
        _controllers.append(controller)
    if _ticker is None or _ticker not in tickers:   # Main.end_play removes it
        _ticker = ue.add_ticker(_tick, 0.0)
        tickers.append(_ticker)


def _tick(dt):
    try:
        _update()
    except Exception as e:
        _reset()
        _warn_once(e)
    return True


def _reset():
    global _active
    controller, _active = _active, None
    if controller is not None:
        try:
            controller.cancel()
        except Exception as e:
            _warn_once(e)


def _update():
    global _was_down
    _controllers[:] = [c for c in _controllers if c.alive()]
    if _active is not None and _active not in _controllers:
        _reset()
    if not _controllers:
        return
    pc = _controllers[0].any_actor().get_player_controller()
    if pc is None:
        return
    down = is_mouse_down(pc)
    pressed, _was_down = down and not _was_down, down
    step(pc, _mouse_ray(pc), down, pressed)


def step(pc, ray, down, pressed):
    """One frame: hover, start, continue or finish a drag."""
    global _active
    if _active is not None and _active.dragging:
        if not down:
            _active.finish()
        elif ray is not None:
            _active.drag(*ray)
        return
    if down and not pressed:
        return          # the button went down somewhere else
    if _mouse_taken():
        ray = None

    best = None
    if ray is not None:
        for c in _controllers:
            hit = c.pick(*ray)
            if hit is not None and (best is None or hit[0] < best[0]):
                best = (hit[0], c, hit[1], hit[2])
        if best is not None and not best[1].reachable(pc, ray, *best[2:]):
            best = None

    if best is None:
        if _active is not None:
            _reset()
            _set_cursor(pc, EMouseCursor.Default)
        return
    _, controller, line, (_, distance) = best
    if _active is not controller:
        _reset()
    _active = controller
    controller.hover(line)
    _set_cursor(pc, controller.cursor(line))
    if pressed:
        controller.start(line, ray, distance, _camera_axes(pc))


def _mouse_taken():
    """Is the gizmo in use, or a plot or graph point held?"""
    gizmo = sys.modules.get('gizmo_edit_mode')
    if gizmo is not None and getattr(gizmo.GizmoEditMode, 'active', None):
        return True
    plots = getattr(sys.modules.get('ue_math.plot_grab'), 'GRAB', None)
    points = getattr(sys.modules.get('ue_math.ga_graph'), 'MOUSE', None)
    return (getattr(plots, 'held', None) is not None
            or getattr(points, 'held', None) is not None)


def _mouse_ray(pc):
    """(origin, direction) as arrays, or None outside the window."""
    if pc.bShowMouseCursor:
        ok, origin, direction = pc.DeprojectMousePositionToWorld()
        return (_arr(origin), _arr(direction)) if ok else None
    origin, forward, _ = _camera_axes(pc)
    return origin, forward


def _camera_axes(pc):
    """(location, forward, up) of the view."""
    from unreal_engine.classes import KismetMathLibrary
    camera = pc.PlayerCameraManager
    rotation = camera.GetCameraRotation()
    return (_arr(camera.GetCameraLocation()),
            _arr(KismetMathLibrary.GetForwardVector(rotation)),
            _arr(KismetMathLibrary.GetUpVector(rotation)))


# A table's layout space and the world differ once its root is moved or
# turned (see unreal_integration). Renderers without one: the identity.

def _layout_ray(r, origin, direction):
    if hasattr(r, 'ray_to_layout'):
        return r.ray_to_layout(origin, direction)
    return _arr(origin), _arr(direction)


def _layout_camera(r, camera):
    if camera is None or not hasattr(r, 'to_layout'):
        return camera
    loc, forward, up = camera
    return (r.to_layout(loc, real=True), r.dir_to_layout(forward),
            r.dir_to_layout(up))


def _to_layout(r, point):
    return r.to_layout(point) if hasattr(r, 'to_layout') else _arr(point)


def _dir_to_world(r, d):
    return r.dir_to_world(d) if hasattr(r, 'dir_to_world') else _arr(d)


def _set_cursor(pc, cursor):
    try:
        pc.set_property('CurrentMouseCursor', cursor)
    except Exception:
        pass


def _on_plane(point, normal, origin, direction):
    """Where a ray meets a plane, or None."""
    denom = direction @ normal
    if abs(denom) < 1e-6:
        return None
    t = ((point - origin) @ normal) / denom
    return origin + direction * t if t > 0 else None


def _options(meta):
    """The resizings a gridline offers: a 3D table's lines each separate
    cells along two axes (a list), other lines one (a dict)."""
    return meta if isinstance(meta, list) else [meta]


def _facing(meta, view):
    """Of a line's resizings, the one whose drag direction is the most
    across the view, i.e. the one whose change shows the most."""
    return min(_options(meta), key=lambda m: abs(_arr(m['direction']) @ view))


class GridlineResizeController:
    """Resizing of one renderer's table."""

    def __init__(self, renderer):
        self.renderer = renderer
        self.dragging = False
        self._hover = None          # highlighted line
        self._arrays = None
        self._drag = None
        self._choice = None         # (line, meta) of the last pick

    def alive(self):
        lines = self.renderer.gridline_actors
        return bool(lines) and _in_world(lines[0])

    def any_actor(self):
        return self.renderer.gridline_actors[0]

    def gridlines_changed(self):
        """The lines were drawn again (moved, or replaced by new instances)."""
        self._arrays = None

    def gridlines_removed(self):
        self._arrays = None
        self._hover = None
        self._choice = None

    # picking

    def pick(self, origin, direction):
        """(rank, line index, (angle, distance)) of the line at a ray, or None."""
        r = self.renderer
        # The lines are in layout space (the table may be moved / turned)
        origin, direction = _layout_ray(r, origin, direction)
        if self._arrays is None:
            index = [i for i, s in enumerate(r.gridline_segments) if s['meta']]
            starts = np.array([_arr(r.gridline_segments[i]['start'])
                               for i in index]).reshape(-1, 3)
            ends = np.array([_arr(r.gridline_segments[i]['end'])
                             for i in index]).reshape(-1, 3)
            self._arrays = index, starts, ends - starts
        index, starts, spans = self._arrays
        if not index:
            return None

        # What UE's origin rebasing moved the actor by since they were drawn
        starts = starts + (_to_layout(r, r.gridline_actors[0].get_actor_location())
                           - _arr(r._gridline_drawn_at))

        # Closest points of the ray (origin + t d) and of each line (start + s u)
        w = starts - origin
        b = spans @ direction
        c = np.einsum('ij,ij->i', spans, spans)
        e = np.einsum('ij,ij->i', spans, w)
        f = w @ direction
        denom = c - b * b
        parallel = denom < 1e-6 * c
        s = np.where(parallel, 0.0, (b * f - e) / np.where(parallel, 1.0, denom))
        points = w + np.clip(s, 0.0, 1.0)[:, None] * spans
        t = points @ direction
        gap = np.linalg.norm(points - t[:, None] * direction, axis=1)
        angle = np.where(t > 1.0, gap / np.maximum(t, 1.0), np.inf)
        if angle.min() > TOLERANCE:
            return None
        # Of lines about equally close to the ray, the one in front
        rank = np.round(angle / (TOLERANCE / 3)) * 1e9 + t
        rank[angle > TOLERANCE] = np.inf
        k = int(rank.argmin())
        self._choice = (index[k], _facing(
            r.gridline_segments[index[k]]['meta'], direction))
        return float(rank[k]), index[k], (float(angle[k]), float(t[k]))

    def _meta(self, line):
        """What dragging *line* resizes, as seen in the last pick."""
        if self._choice is not None and self._choice[0] == line:
            return self._choice[1]
        return _options(self.renderer.gridline_segments[line]['meta'])[0]

    def reachable(self, pc, ray, line, pick):
        """False when something solid is in front of the line, or when the
        mouse is on a cell's text and not close to the line."""
        angle, distance = pick
        origin, direction = ray
        r = self.renderer
        hit = r.gridline_actors[0].line_trace_single_by_channel(
            _vec(origin), _vec(origin + direction * (distance + 10.0)),
            ECollisionChannel.ECC_Visibility)
        actor = hit.actor if hit is not None else None
        if actor is None or actor in r.gridline_actors:
            return True
        if actor in r.cell_actors.values() or actor in r.empty_cubes.values():
            return angle < TOLERANCE_ON_TEXT
        return actor == pc.get_controlled_pawn()

    def cursor(self, line):
        d = _dir_to_world(self.renderer, self._meta(line)['direction'])
        if abs(d[2]) > 0.5:
            return EMouseCursor.ResizeUpDown
        if abs(d[1]) > 0.5:
            return EMouseCursor.ResizeLeftRight
        return EMouseCursor.CardinalCross

    # highlight

    def hover(self, line):
        if self._hover != line:
            self._thicken(1.0)
            self._hover = line
            self._thicken(HOVER_THICKNESS)

    def _thicken(self, factor):
        if self._hover is not None:
            self.renderer.set_gridline_thickness(self._hover, factor)

    def cancel(self):
        self.dragging = False
        self._drag = None
        self._thicken(1.0)
        self._hover = None

    # dragging

    def start(self, line, ray, distance, camera):
        r = self.renderer
        ray = _layout_ray(r, *ray)
        camera = _layout_camera(r, camera)
        meta = self._meta(line)
        axis, index = meta['axis'], meta['resize_target_index']
        direction = _arr(meta['direction'])
        _, forward, up = camera
        along = forward @ direction
        if abs(along) > HEAD_ON:
            # Looking along the axis: up / down makes it longer / shorter
            measure, normal = up, forward
        else:
            measure, normal = direction, forward - direction * along
        normal = normal / np.linalg.norm(normal)

        origin, d = ray
        hit = origin + d * distance     # where the line was grabbed
        r.begin_resize()
        self._drag = dict(axis=axis, index=index, normal=normal,
                          measure=measure, hit=hit, direction=direction,
                          leading=bool(meta.get('leading')),
                          size=r.get_effective_size(axis, index),
                          location=_arr(r._last_world_location))
        self.dragging = True

    def drag(self, origin, direction):
        g = self._drag
        origin, direction = _layout_ray(self.renderer, origin, direction)
        hit = _on_plane(g['hit'], g['normal'], origin, direction)
        if hit is None:
            return
        size = max(MIN_CELL_SIZE, g['size'] + (hit - g['hit']) @ g['measure'])
        if abs(size - self.renderer.get_effective_size(g['axis'], g['index'])) < 0.1:
            return
        location = None
        if g['leading']:        # the far side stays where it is
            location = _vec(g['location'] + g['direction'] * (size - g['size']))
        self.renderer.resize(g['axis'], g['index'], float(size), location)
        self._thicken(HOVER_THICKNESS)

    def finish(self):
        self.dragging = False
        self._drag = None
