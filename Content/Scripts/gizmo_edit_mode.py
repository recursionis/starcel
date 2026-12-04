"""
gizmo_edit_mode.py — "G" key gizmo editing mode

Toggle with G (bound in main.py). While on:
  * the mouse cursor is shown
  * LMB on any actor in the map attaches the translate/rotate/scale gizmo
    (gizmo.build_gizmo) to it
  * LMB on the gizmo handles / the selected actor drags as usual
    (pyactor_gizmo.GizmoController)
  * LMB on empty space deselects
  * Ctrl+Z undoes the last drag (move / rotate / scale / bbox resize);
    Ctrl+Y or Ctrl+Shift+Z redoes it. History survives toggling the mode.
Toggling off destroys the gizmo and restores the previous cursor state.

Usage (main.py):
    from gizmo_edit_mode import GizmoEditMode
    self.gizmo_mode = GizmoEditMode(self.uobject, self.input)
    self.input.bind_press("G", self.gizmo_mode.toggle)
"""

import time
import unreal_engine as ue
from unreal_engine.enums import ECollisionChannel, EComponentMobility

# Actor classes that should never be picked (world geometry / infrastructure).
_UNSELECTABLE_CLASSES = (
    'Landscape', 'LandscapeProxy', 'LandscapeStreamingProxy',
    'Brush', 'Volume', 'WorldSettings', 'SkyAtmosphere', 'SkyLight',
    'ExponentialHeightFog', 'PostProcessVolume',
)

# Ignore selection clicks this long after enabling — toggle_cursor fires a
# synthetic LMB at screen centre to grab viewport focus.
_ENABLE_GRACE_S = 0.2


_HISTORY_LIMIT = 100
_EPS = 1e-3


def _log(msg):
    try:
        ue.log_warning(f"[GizmoEditMode] {msg}")
    except Exception:
        pass


# undo / redo
def read_transform(actor):
    """Actor transform as plain floats: ((x,y,z), (pitch,yaw,roll), (sx,sy,sz))."""
    loc = actor.get_actor_location()
    rot = actor.get_actor_rotation()
    try:
        scl = actor.GetActorScale3D()
    except Exception:
        scl = actor.get_actor_scale()
    return ((loc.x, loc.y, loc.z),
            (rot.pitch, rot.yaw, rot.roll),
            (scl.x, scl.y, scl.z))


def apply_transform(actor, t):
    from unreal_engine import FVector, FRotator, FTransform
    (x, y, z), (pitch, yaw, roll), (sx, sy, sz) = t
    rot = FRotator(0, 0, 0)
    rot.pitch, rot.yaw, rot.roll = pitch, yaw, roll
    actor.set_actor_transform(FTransform(FVector(x, y, z), rot, FVector(sx, sy, sz)))


def transforms_equal(a, b, eps=_EPS):
    return all(abs(p - q) <= eps
               for va, vb in zip(a, b) for p, q in zip(va, vb))


class TransformHistory:
    """Undo/redo stack of (actor, before, after) transform edits.

    read/apply are injectable so the stack can be tested without UE."""

    def __init__(self, limit=_HISTORY_LIMIT, read=read_transform, apply=apply_transform):
        self.limit = limit
        self._read = read
        self._apply = apply
        self.undo_stack = []
        self.redo_stack = []

    def record(self, actor, before, after):
        """Push an edit. No-op if nothing changed. Clears redo."""
        if actor is None or before is None or after is None:
            return False
        if transforms_equal(before, after):
            return False
        self.undo_stack.append((actor, before, after))
        if len(self.undo_stack) > self.limit:
            del self.undo_stack[0]
        self.redo_stack.clear()
        return True

    @staticmethod
    def _alive(actor):
        try:
            return actor.is_valid()
        except AttributeError:
            return True
        except Exception:
            return False

    def _step(self, src, dst, which):
        while src:
            actor, before, after = src.pop()
            if not self._alive(actor):
                continue            # actor destroyed since — drop the entry
            try:
                self._apply(actor, before if which == 'undo' else after)
            except Exception as e:
                _log(f"{which} failed: {e}")
                continue
            dst.append((actor, before, after))
            return actor
        return None

    def undo(self):
        """Restore the most recent edit's 'before'. Returns the actor or None."""
        return self._step(self.undo_stack, self.redo_stack, 'undo')

    def redo(self):
        """Re-apply the most recently undone edit. Returns the actor or None."""
        return self._step(self.redo_stack, self.undo_stack, 'redo')

    def clear(self):
        self.undo_stack.clear()
        self.redo_stack.clear()


class GizmoEditMode:
    active = None               # the one that is enabled

    def __init__(self, uobject, input_manager):
        self.uobject = uobject
        self.input = input_manager
        self.enabled = False
        self.target = None
        self._gizmo = None          # dict from gizmo.build_gizmo
        self._controller = None     # GizmoController py proxy
        self._controller_actor = None
        self._cursor_was_visible = False
        self._enabled_at = 0.0
        self.history = TransformHistory()
        self._drag_before = None    # (actor, transform) captured on press

        # Bound once; the handlers no-op while the mode is off.
        self.input.bind_press("LeftMouseButton", self._on_press)
        self.input.bind_release("LeftMouseButton", self._on_release)
        self.input.bind_press("Z", self._on_z)
        self.input.bind_press("Y", self._on_y)

    # toggle
    def toggle(self):
        if self.enabled:
            self.disable()
        else:
            self.enable()

    def enable(self):
        if self.enabled:
            return
        self.enabled = True
        GizmoEditMode.active = self
        self._enabled_at = time.monotonic()
        self._cursor_was_visible = bool(getattr(self.input, '_cursor_visible', False))
        if not self._cursor_was_visible:
            self.input.toggle_cursor()  # same path as "M": shows cursor + focus click
        self._ensure_controller()
        _log("ON — click an actor to attach the gizmo (G to exit)")

    def disable(self):
        if not self.enabled:
            return
        self.enabled = False
        GizmoEditMode.active = None
        self.deselect()
        if not self._cursor_was_visible and getattr(self.input, '_cursor_visible', False):
            self.input.show_cursor(False)
        _log("OFF")

    # controller
    def _ensure_controller(self):
        if self._controller is not None:
            return
        try:
            from ue_spawn import spawn_pyactor
            self._controller_actor = spawn_pyactor(
                'actors.pyactor_gizmo', 'GizmoController', name='GizmoEditController')
            self._controller = self._controller_actor.get_py_proxy()
            self._controller.setup(
                uobject=self.uobject, input_manager=None, target=None,
                handles={}, piece_offsets={}, bind_input=False)
        except Exception as e:
            _log(f"could not spawn GizmoController: {e}")
            self._controller = None

    # selection
    def _pick_under_cursor(self):
        try:
            hit = self.uobject.get_hit_result_under_cursor(ECollisionChannel.ECC_Visibility)
        except Exception:
            return None
        return hit.actor if hit else None

    def _is_selectable(self, actor):
        if actor is None:
            return False
        try:
            cls = actor.get_class().get_name()
            if any(cls == c or cls.startswith(c) for c in _UNSELECTABLE_CLASSES):
                return False
        except Exception:
            pass
        try:  # never grab the player's own pawn
            pawn = self.uobject.get_player_controller().K2_GetPawn()
            if pawn is not None and actor == pawn:
                return False
        except Exception:
            pass
        return True

    def select(self, actor):
        from gizmo import build_gizmo, gizmo_size_for
        self.deselect()
        self._ensure_controller()

        # Static actors can't be moved at runtime — promote the root.
        try:
            root = actor.RootComponent
            if root is not None:
                root.SetMobility(EComponentMobility.Movable)
        except Exception as e:
            _log(f"SetMobility failed on {actor.get_name()}: {e}")

        self.target = actor
        self._gizmo = build_gizmo(actor, size=gizmo_size_for(actor))
        if self._controller is not None:
            self._controller.retarget(
                actor, self._gizmo['handles'],
                self._gizmo['piece_offsets'], self._gizmo['bbox_dynamic'])
        _log(f"selected {actor.get_name()}")

    def deselect(self):
        from gizmo import destroy_gizmo, forget_target
        if self._controller is not None:
            self._controller.retarget(None)
        if self._gizmo is not None:
            destroy_gizmo(self._gizmo)
            self._gizmo = None
        if self.target is not None:
            forget_target(self.target)
            self.target = None

    # input
    def _on_press(self):
        """Select / drag in gizmo mode"""
        if not self.enabled:
            return
        if time.monotonic() - self._enabled_at < _ENABLE_GRACE_S:
            return
        actor = self._pick_under_cursor()

        # Clicked the gizmo or the selected actor → let the controller drag.
        if self._controller is not None and self._controller.owns(actor):
            self._capture_before()
            self._controller._press()
            return

        if self._is_selectable(actor):
            self.select(actor)
        else:
            self.deselect()

    def _on_release(self):
        if self.enabled and self._controller is not None:
            self._controller._release()
        self._commit_drag()

    # undo / redo
    def _capture_before(self):
        self._drag_before = None
        if self.target is None:
            return
        try:
            self._drag_before = (self.target, read_transform(self.target))
        except Exception as e:
            _log(f"could not read transform for undo: {e}")

    def _commit_drag(self):
        pending, self._drag_before = self._drag_before, None
        if pending is None:
            return
        actor, before = pending
        try:
            after = read_transform(actor)
        except Exception:
            return
        if self.history.record(actor, before, after):
            _log(f"recorded edit on {actor.get_name()} "
                 f"({len(self.history.undo_stack)} undo)")

    def _ctrl_down(self):
        return self._key_down("LeftControl") or self._key_down("RightControl")

    def _shift_down(self):
        return self._key_down("LeftShift") or self._key_down("RightShift")

    def _key_down(self, key):
        try:
            return bool(self.uobject.is_input_key_down(key))
        except Exception:
            return False

    def _shortcuts_live(self):
        """Ctrl+Z/Y only act in gizmo mode, not mid-drag, not while typing."""
        if not self.enabled or not self._ctrl_down():
            return False
        if self._drag_before is not None:
            return False
        try:
            from actors.pyactor_global_click import PyActorGlobalClick
            if PyActorGlobalClick.is_any_focused():
                return False
        except Exception:
            pass
        return True

    def _on_z(self):
        if not self._shortcuts_live():
            return
        if self._shift_down():
            self.redo()
        else:
            self.undo()

    def _on_y(self):
        if self._shortcuts_live():
            self.redo()

    def undo(self):
        actor = self.history.undo()
        _log(f"undo → {actor.get_name()}" if actor is not None else "nothing to undo")

    def redo(self):
        actor = self.history.redo()
        _log(f"redo → {actor.get_name()}" if actor is not None else "nothing to redo")
