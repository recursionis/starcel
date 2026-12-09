"""Clickable spheres, and the one picker that clicks them all.

Its users: the file icons (actors/pyactor_icon.IconSphere), and the play
spheres (SphereButton, below) of manim scenes (manim_render/client.py),
animated plots (ue_math_plotter.animate) and ga_graph graphs.

One picker for all of them, so a press clicks exactly one sphere whichever
system made it, and ga_graph's mouse can ask hovered() whether the cursor is
on any sphere (a press there is that sphere's click, not the start of a drag).

Lives in its own module ON PURPOSE: UnrealEnginePython reloads a Python
component's module every time a component initialises (PythonComponent.cpp,
`PyImport_ReloadModule` under WITH_EDITOR). A registry kept on a component's
class would split into one class per component. This module is only ever
imported, never reloaded by UEP, so its state is truly shared.

A target (what register() takes) has:
    uobject         its actor (get_actor_location)
    base_scale      its unshrunk scale; None while it isn't ready (skipped)
    name()          for the click log
    pick_radius()   its world radius, from the unshrunk scale
    set_hovered(b)  the cursor came onto it (True) or left it (False)
    on_click()      a press on it

Why not UE's OnBeginCursorOver?
  It needs a pixel-exact hit on the sphere, so small/distant spheres are hard
  to hover, and the hover-shrink pulls the sphere out from under the cursor
  at the edge (flicker).

What update() does instead (once per frame, for all targets):
  1. Build the camera basis + tan(half-FOV) per axis from
     DeprojectScreenPositionToWorld.
  2. Project each target's centre to screen pixels, and a point on its rim to
     get its on-screen radius.
     NOTE: assumes a plain perspective image: r.Upscale.Panini.D must be 0,
     or the drawn image no longer matches this projection.
  3. Compare to the mouse in pixels: a target is hit if the cursor is within
     its drawn radius + PICK_TOLERANCE_PX (STICKY_TOLERANCE_PX for the one
     already hovered, measured from its unshrunk radius -> no flicker).
     Cursor inside several -> nearest to camera wins; otherwise the
     smallest pixel gap wins.
  4. LMB rising edge -> click the hovered target (exactly one per click).

No one actor is always there to run it, so every owner of a sphere calls
update() from its tick; it runs once a frame however many call it.
"""
import math
import time

try:
    import unreal_engine as ue
except ImportError:                 # outside Unreal (tests)
    ue = None

PICK_TOLERANCE_PX = 6.0
STICKY_TOLERANCE_PX = 14.0
DEBUG_CLICKS = True
DEBUG_MISS_PX = 40.0    # log a click that picked nothing only this close to a sphere

# A play sphere's colour (linear) for each state of what it plays
COLORS = {
    'baking':  (0.18, 0.18, 0.18),
    'ready':   (0.02, 0.60, 0.05),
    'playing': (0.90, 0.65, 0.02),
    'paused':  (0.05, 0.20, 0.90),
    'error':   (0.80, 0.02, 0.02),
}

_registry = []
_hovered = None
_was_mouse_down = False
_last_pick_time = 0.0


# Registration

def register(target):
    if target not in _registry:
        _registry.append(target)


def unregister(target):
    global _hovered
    try:
        _registry.remove(target)
    except ValueError:
        pass
    if _hovered is target:
        _hovered = None


def hovered():
    """The target under the cursor, or None."""
    return _hovered


# The play sphere

class SphereButton:
    """A sphere that shrinks while the cursor is on it and calls *on_click*
    when pressed. Wraps an actor already spawned: a sphere mesh 100 UU across
    at scale 1, scaled evenly. *mid*, if given, is the material instance
    (with a 'Color' parameter) that set_color() and show_state() recolour.
    Registered from here until destroy()."""

    SHRINK, SPEED, UNIT_RADIUS = 0.2, 8.0, 50.0

    def __init__(self, actor, label: str, on_click, mid=None):
        self.uobject, self.label, self.on_click = actor, label, on_click
        self.mid = mid
        self.base_scale = actor.get_actor_scale()
        self.factor = self.target = 1.0
        self._pc = None
        register(self)

    # for the picker

    def name(self):
        return self.label

    def pick_radius(self):
        return self.UNIT_RADIUS * self.base_scale.x

    def set_hovered(self, hovered):
        self.target = 1.0 - self.SHRINK if hovered else 1.0

    # for its owner

    def show_state(self, state: str):
        """Colour it as COLORS has for *state* (ready, playing, paused...)."""
        self.set_color(COLORS[state])

    def set_color(self, color):
        if self.mid is not None:
            from unreal_engine import FVector
            self.mid.set_material_vector_parameter(
                'Color', FVector(*(float(c) for c in color[:3])))

    def tick(self, dt, pc=None):
        """Every frame: run the picker, and shrink or grow toward the hover
        target. *pc*: the player controller, else the actor's."""
        if pc is None:
            if self._pc is None:
                self._pc = self.uobject.get_player_controller()
            pc = self._pc
        if pc is not None:
            update(pc, dt)
        if abs(self.target - self.factor) < 1e-3:
            return
        from unreal_engine import FVector
        self.factor += (self.target - self.factor) * min(1.0, self.SPEED * dt)
        s = self.base_scale.x * self.factor
        self.uobject.set_actor_scale(FVector(s, s, s))

    def destroy(self):
        unregister(self)
        try:
            self.uobject.actor_destroy()
        except Exception:                  # gone with its world
            pass


# Vector helpers (plain tuples; avoids relying on FVector operators)

def _v(x):
    return (float(x.x), float(x.y), float(x.z))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _normalize(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-9 else a


# Camera / projection

class _View:
    """Camera basis for projecting world points to screen pixels."""

    def __init__(self, pc, vw, vh):
        cx, cy = vw * 0.5, vh * 0.5
        ok0, o, f = pc.DeprojectScreenPositionToWorld(cx, cy)
        ok1, _, dr = pc.DeprojectScreenPositionToWorld(vw, cy)   # right edge
        ok2, _, du = pc.DeprojectScreenPositionToWorld(cx, 0.0)  # top edge
        if not (ok0 and ok1 and ok2):
            raise RuntimeError('deproject failed')
        self.o = _v(o)
        self.f = _normalize(_v(f))
        dr, du = _v(dr), _v(du)
        self.r = _normalize(_sub(dr, _mul(self.f, _dot(dr, self.f))))
        self.u = _normalize(_sub(du, _mul(self.f, _dot(du, self.f))))
        self.tan_x = _dot(dr, self.r) / _dot(dr, self.f)
        self.tan_y = _dot(du, self.u) / _dot(du, self.f)
        self.cx, self.cy, self.hw, self.hh = cx, cy, vw * 0.5, vh * 0.5

    def project(self, p):
        """World point -> (screen x, screen y, depth), or None if behind."""
        v = _sub(p, self.o)
        z = _dot(v, self.f)
        if z <= 1e-3:
            return None
        x = _dot(v, self.r) / z   # tangent space (== ScreenPos * tanHalfFOV)
        y = _dot(v, self.u) / z
        return (self.cx + x / self.tan_x * self.hw,
                self.cy - y / self.tan_y * self.hh,
                z)


def viewport_size(pc):
    """(width, height) of the game viewport in pixels."""
    try:
        w, h = ue.get_viewport_size()
        if w > 0 and h > 0:
            return float(w), float(h)
    except Exception:
        pass
    w, h = pc.GetViewportSize()
    return float(w), float(h)


# Per-frame entry point

def update(pc, dt):
    """Hover and click; runs once a frame however many sphere owners call it."""
    global _last_pick_time
    now = time.perf_counter()
    if now - _last_pick_time < dt * 0.5:
        return
    _last_pick_time = now
    try:
        _run(pc)
    except Exception as e:
        _log(f'sphere_buttons: {e}', warning=True)


def _run(pc):
    global _hovered, _was_mouse_down
    from click_helpers import is_mouse_down
    hovered = None
    debug = None

    ok, mx, my = False, 0.0, 0.0
    try:
        ok, mx, my = pc.GetMousePosition()
    except Exception:
        pass
    try:
        if not pc.bShowMouseCursor:
            ok = False
    except Exception:
        pass

    if ok:
        view = _View(pc, *viewport_size(pc))
        best_inside = None   # (depth, target)
        best_near = None     # (gap_px, target)
        ranked = []
        for target in list(_registry):
            if target.base_scale is None:
                continue
            try:
                c = _v(target.uobject.get_actor_location())
            except Exception:
                unregister(target)  # stale actor (e.g. previous PIE session)
                continue
            sc = view.project(c)
            if sc is None:
                continue  # behind the camera
            r = target.pick_radius()
            rim = [view.project(_add(c, _mul(axis, r)))
                   for axis in (view.r, view.u)]
            r_px = max([math.hypot(p[0] - sc[0], p[1] - sc[1])
                        for p in rim if p is not None] or [0.0])
            gap = math.hypot(mx - sc[0], my - sc[1]) - r_px
            ranked.append((gap, target, r_px))
            if gap <= 0.0:
                if best_inside is None or sc[2] < best_inside[0]:
                    best_inside = (sc[2], target)
            else:
                allow = STICKY_TOLERANCE_PX if target is _hovered \
                    else PICK_TOLERANCE_PX
                if gap <= allow and (best_near is None or gap < best_near[0]):
                    best_near = (gap, target)
        if best_inside is not None:
            hovered = best_inside[1]
        elif best_near is not None:
            hovered = best_near[1]
        debug = (mx, my, view, ranked)

    if hovered is not _hovered:
        if _hovered is not None:
            _hovered.set_hovered(False)
        if hovered is not None:
            hovered.set_hovered(True)
        _hovered = hovered

    mouse_down = is_mouse_down(pc)
    if mouse_down and not _was_mouse_down:
        _log_click(hovered, debug)
        if hovered is not None:
            hovered.on_click()
    _was_mouse_down = mouse_down


def _log(message, warning=False):
    if ue is None:
        print(message)
    elif warning:
        ue.log_warning(message)
    else:
        ue.log(message)


def _log_click(hovered, debug):
    if not DEBUG_CLICKS:
        return
    if debug is None:       # cursor hidden (mouse look): no sphere to click
        return
    mx, my, view, ranked = debug
    top = sorted(ranked, key=lambda t: t[0])[:3]
    # Every LMB press comes through here (text, tables, the gizmo...): a
    # click far from any sphere wasn't meant for one, so don't log it.
    if hovered is None and (not top or top[0][0] > DEBUG_MISS_PX):
        return
    near = ', '.join(f'{t.name()} gap={g:.0f}px r={r:.0f}px'
                     for g, t, r in top)
    _log(f'sphere_buttons click: mouse=({mx:.0f},{my:.0f}) '
         f'targets={len(_registry)} '
         f'picked={hovered.name() if hovered else None} nearest=[{near}]')
