import sys
import time

import unreal_engine as ue
from unreal_engine import FRotator, FVector

# Python proxy for ue_spawn.spawn_latex: a Text3D executor that typesets its text
# as LaTeX instead of running it as Python. Same structure as
# PyActorText3DExecutor (BP_PyActorEmpty parent + BP_Cell Text3D child at
# parent.text3d_actor); the formula is on the parent.
#
#   Click the formula    show its source below it and edit that; the formula
#                        follows while typing
#   Ctrl+Enter, Escape,
#   click elsewhere      done: the source disappears again
#   Enter, Shift+Enter   new line
#
# Nothing happens on clicks in gizmo mode, where they select and drag.
#
#   actor.get_py_proxy().set_source(r'\pi')     change it from code
#   actor.get_py_proxy().source                 read it
#   actor.get_py_proxy().errors                 what was wrong with it

from actors.pyactor_text3d_executor import PyActorText3DExecutor


class PyActorLatex(PyActorText3DExecutor):
    """Formula whose source is edited like a Text3D executor's code."""

    PREVIEW_DELAY = 0.12        # seconds after a key until the formula follows
    SOURCE_GAP = 12.0           # UU between the formula and its source

    formula = None

    def setup(self, source='', size=None, depth=None, color=None,
              anchor='bottom', transform=None):
        """Called by spawn_latex, once text3d_actor is there."""
        from ue_math.latex.client import SIZE, FormulaMesh
        self._text3d_actor = self.uobject.text3d_actor
        self._text3d_actor.text3d_executor = self      # for on_focus
        self.editing = False
        self._pending = None        # (source, when to show it)
        self.formula = FormulaMesh(self.uobject, SIZE if size is None else size,
                                   depth, color, anchor, transform)
        # the formula is the parent's root, there was nothing to attach to before
        self._text3d_actor.attach_to_actor(self.uobject)
        self._text3d_actor.get_actor_root_component().set_relative_rotation(
            FRotator(0, 0, 0))
        self._shown = None
        self._render(source)
        self._show_source(False)

    # what it shows

    @property
    def source(self):
        t3d = self._t3d()
        return '' if t3d is None else str(t3d.Text or '')

    @property
    def errors(self):
        return list(self.formula.errors)

    def set_source(self, source):
        t3d = self._t3d()
        if t3d is not None:
            t3d.Text = source
        self._render(source)

    def _t3d(self):
        try:
            return self._text3d_actor.get_actor_component(self.TEXT_COMPONENT_NAME)
        except Exception:
            return None

    def _render(self, source):
        self._pending = None
        if source == self._shown:
            return
        self._shown = source
        try:
            self.formula.show(source)
        except Exception as e:
            # keep showing what was there
            ue.log_warning(f'PyActorLatex: cannot show {source!r}: {e!r}')
        self._place_source()

    def _place_source(self):
        """Keep the source right below the formula."""
        left, bottom, _, _ = self.formula.bounds
        self._text3d_actor.get_actor_root_component().set_relative_location(
            FVector(0, left, bottom - self.SOURCE_GAP))    # its top is at its origin

    def _show_source(self, shown):
        from actors.pyactor_text3d import PyActorText3D
        child = self._text3d_actor
        child.SetActorHiddenInGame(not shown)
        child.SetActorEnableCollision(shown)
        if shown:
            PyActorText3D.register_actor(child)
        else:
            # not a typing target while it can't be seen
            PyActorText3D._watched.discard(child)

    # editing

    def edit(self):
        """Show the source and give it keyboard focus."""
        if self.editing:
            return
        from ue_spawn import focus_text3d
        self.editing = True
        self._edit_since = time.monotonic()
        self._show_source(True)
        # an Enter already held down isn't a new press
        self._prev_ctrl_enter_down = self._prev_shift_enter_down = True
        focus_text3d(self._text3d_actor, 0.1,
                     'LaTeX: editing (Ctrl+Enter or Escape when done)')

    def finish(self):
        """Hide the source again and show the final formula."""
        if not self.editing:
            return
        from actors.pyactor_text3d import PyActorText3D
        self.editing = False
        if PyActorText3D._get_focused() is self._text3d_actor:
            PyActorText3D._unfocus()
        self._render(self.source)
        self._show_source(False)
        if self.errors:
            ue.log_warning('LaTeX: ' + '; '.join(self.errors))

    def on_focus(self, focused):
        if not focused:
            self.finish()

    def tick(self, dt):
        if self.formula is None:
            return
        first = self._first_tick
        super().tick(dt)
        if first and not self.editing:
            self._show_source(False)    # the base class registered it for typing
        if not self.editing:
            return
        source = self.source
        if source != self._shown:
            now = time.monotonic()
            if self._pending is None or self._pending[0] != source:
                self._pending = source, now + self.PREVIEW_DELAY
            elif now >= self._pending[1]:
                self._render(source)
                self._reshow_caret()
        # Another text got the focus without this one losing it
        from actors.pyactor_text3d import PyActorText3D
        if (time.monotonic() - self._edit_since > 0.5
                and PyActorText3D._get_focused() is not self._text3d_actor):
            self.finish()

    def _is_target_focused(self):
        from actors.pyactor_text3d import PyActorText3D
        return self.editing and PyActorText3D._get_focused() is self._text3d_actor

    def _run_code(self, trigger='?'):
        self.finish()

    def _poll_click(self):
        from click_helpers import cursor_hit_actor, is_mouse_down
        down = is_mouse_down(self._player_controller)
        pressed, self._prev_mouse_down = (
            down and not self._prev_mouse_down, down)
        if not pressed or self.editing:
            return
        gizmo = sys.modules.get('gizmo_edit_mode')
        if gizmo is not None and gizmo.GizmoEditMode.active is not None:
            return
        if cursor_hit_actor(self.uobject, self._player_controller) == self.uobject:
            self.edit()
