"""
pyactor_main.py - MarcusMap controller (Content/Maps/MarcusMap.umap)

A 720x1280 portrait application: the chat box fills the top of the window and
Marcus (marcus_ai) the rest, with his feet on the bottom edge. A fixed camera
follows him, so that stays true when he walks or teleports. He looks at the
mouse, wherever it is. The floor, sky and light are in the level (build_marcus_level.py);
the rest is made here on Play.

Usage:
    In MarcusMap, a BP_PyActorEmpty with
        PythonModule = maps.marcus_map.pyactor_main
        PythonClass  = Main
    (StarcelGameInstance then skips auto-spawning main.Main here.)

    The game window becomes 720x1280 and transparent: Marcus and the chat box
    are on the desktop (standalone game or packaged build only; PIE has no
    window of its own and keeps its size, though the framing still holds).
    T switches transparency off and on; off shows the floor and sky.

    The chat box is ready to type into; Enter sends. Escape, or a click
    elsewhere, leaves it; a click on the box or on Marcus goes back to it.
    Drag the grip under the box to make it taller or shorter: Marcus takes
    the rest. The mouse wheel over Marcus does the same a line at a time
    (up: Marcus bigger). The size is kept in Saved/Marcus/layout.json.
    The Pop button beside the line to type into moves the chat into a
    window of its own (marcus_ai/popout.py) and Marcus takes the whole
    720x1280; closing that window, or its Pop back in, brings the box back.
    Which it was is kept too.
    The Mic button beside it (or F2, typing or not) listens instead: speak,
    and what you said is sent when you pause (marcus_ai/ears.py, Google
    Cloud Speech-to-Text); press it again to send sooner.
    G  gizmo     =  Python executor     T  transparent window     F2  speak
"""

import math

import unreal_engine as ue
from unreal_engine import FRotator, FVector

WINDOW = (720, 1280)                # the application's size
MARCUS = (0.0, 0.0, 0.0)            # where his feet start
SCALE = 1.6                         # his size at first
MIN_HEIGHT = 60.0                   # UU he is at least
HEAD = 130.0                        # top of his head above his feet, at scale 1
GAP = 12.0                          # between his head and the chat box
BOX_SCALE = 1.15
LOOK_DEPTH = 60.0                   # UU in front of him that his eyes meet the mouse, at scale 1
SIDE = 14.0                         # space left and right of the box
TOP = 10.0                          # space above the box, at least
FOV = 40.0                          # degrees across; less of it bends the picture less
FOCUS_AFTER = 1.5                   # seconds until the box is focused
TRANSPARENT = True                  # start with a transparent window
TRANSPARENT_AFTER = 1.0             # seconds: the sky light has seen the sky by then
# What build_marcus_level.py placed that would cover the desktop
SCENERY = ('MarcusFloor', 'MarcusSky', 'MarcusFog')

_begin_play_ran = False


def _is_scenery(actor):
    """True for the sky, fog and floor from SCENERY. Actor labels exist only
    in editor builds, so in a packaged game go by class (and for the floor,
    its 100 x 100 x 1 scale)."""
    if hasattr(actor, 'get_actor_label'):
        return actor.get_actor_label() in SCENERY
    cls = actor.get_class().get_name()
    if cls in ('BP_Sky_Sphere_C', 'ExponentialHeightFog'):
        return True
    if cls == 'StaticMeshActor':
        s = actor.get_actor_scale()
        return s.x >= 50 and s.y >= 50 and s.z <= 2
    return False


def framing(feet, box_width, box_height, view, gap=GAP):
    """(camera location, box location, Marcus's scale) for his *feet* (x, y, z)
    and a box of that size in UU, in a window *view* (width, height) pixels.
    The box is as wide as the window allows and its top at the top; his feet
    are on the bottom edge, and he is as tall as fits under the box (*gap*
    above his head: 0 and a box_height of 0 when there is no box). Only when
    he would be smaller than MIN_HEIGHT does the camera back off instead.
    The camera looks along +X, FOV degrees across (Unreal keeps the
    horizontal field of view when a window changes shape)."""
    x, y, z = feet
    across = math.tan(math.radians(FOV / 2))
    down = across * view[1] / max(1, view[0])          # tan of half the vertical FOV
    distance = (box_width / 2 + SIDE) / across
    height = 2 * distance * down - TOP - box_height - gap   # what is left for him
    if height < MIN_HEIGHT:
        height = MIN_HEIGHT
        distance = (MIN_HEIGHT + gap + box_height + TOP) / (2 * down)
    return ((x - distance, y, z + distance * down), (x, y, z + height + gap),
            height / HEAD)


def rows_for(box_height, box_width, view, line, bottom):
    """How many lines of conversation make a box *box_height* UU tall, at
    most as many as leave Marcus MIN_HEIGHT. *line*: UU between lines;
    *bottom*: UU of the box without any."""
    across = math.tan(math.radians(FOV / 2))
    down = across * view[1] / max(1, view[0])
    most = 2 * (box_width / 2 + SIDE) / across * down - TOP - GAP - MIN_HEIGHT
    return max(0, int(round((min(box_height, most) - bottom) / line)))


class Main:

    def begin_play(self):
        global _begin_play_ran
        self.box = self.popout = None
        if _begin_play_ran:
            return          # BeginPlay can come twice when the editor reloads modules
        _begin_play_ran = True
        import unreal_engine_tools
        from unreal_engine_tools import get_world, startup
        startup()
        self.world = unreal_engine_tools.world = get_world()
        self.t, self.focused, self.camera = 0.0, False, None
        self.view, self._drag, self._mouse_was_down = WINDOW, None, True
        self.transparent = None             # not yet decided
        self.uobject.SetActorTickEnabled(True)
        for step in (self._window, self._setup_input, self._setup_camera, self._spawn):
            try:
                step()
            except Exception as e:
                ue.log_warning(f'marcus_map: {step.__name__} failed: {e}')

    # SETUP

    def _window(self):
        from ue_spawn import _exec_console
        _exec_console(f'r.SetRes {WINDOW[0]}x{WINDOW[1]}w')

    def _setup_input(self):
        from gizmo_edit_mode import GizmoEditMode
        from input_devices import HotkeyManager, Keyboard, Mouse
        self.uobject.enable_input()
        self.input = HotkeyManager(self.uobject, Keyboard(), Mouse())
        self.gizmo_mode = GizmoEditMode(self.uobject, self.input)
        self.input.bind_press('G', self._unless_typing(self.gizmo_mode.toggle))
        self.input.bind_press('=', self._unless_typing(self._spawn_executor))
        self.input.bind_press('T', self._unless_typing(
            lambda: self.set_transparent(not self.transparent)))
        self.input.bind_press('F2', self._listen_key)
        self.input.bind_press('MouseScrollUp', lambda *a: self._scroll(-1))
        self.input.bind_press('MouseScrollDown', lambda *a: self._scroll(1))
        self.input.show_cursor(True)

    @staticmethod
    def _unless_typing(fn):
        """*fn* for a hotkey: not while typing, and not when the key was pressed in
        another program (keys are read wherever they are pressed)."""
        def wrapped(*args):
            from actors.pyactor_global_click import PyActorGlobalClick
            from marcus_ai.chat import in_game
            if in_game() and not PyActorGlobalClick.is_any_focused():
                fn()
        return wrapped

    @staticmethod
    def _listen_key(*args):
        """F2: speak to Marcus. Also while typing (it types nothing), but not
        when pressed in another program (keys are read wherever they are)."""
        from marcus_ai.chat import in_game, marcus
        if in_game():
            marcus.listen()

    @staticmethod
    def _spawn_executor():
        from ue_spawn import spawn_focused_text3d_executor
        spawn_focused_text3d_executor()

    def _setup_camera(self):
        from unreal_engine.classes import CameraActor
        self.camera = self.world.actor_spawn(CameraActor, FVector(-500, 0, 300), FRotator(0, 0, 0))
        cam = self.camera.get_actor_component_by_type(ue.find_class('CameraComponent'))
        cam.FieldOfView = FOV
        cam.bConstrainAspectRatio = False
        self._hold_view()

    def _hold_view(self):
        """Park whatever pawn the game mode gave us (hidden, no input) and
        look through the camera."""
        pc = self.uobject.get_player_controller()
        if pc is None:
            return
        pc.bAutoManageActiveCameraTarget = False
        pawn = pc.K2_GetPawn()
        if pawn is not None:
            try:
                pawn.SetActorHiddenInGame(True)
                pawn.DisableInput(pc)
                pawn.SetActorEnableCollision(False)
                proxy = pawn.get_py_proxy()
                if proxy is not None and hasattr(proxy, 'set_suspended'):
                    proxy.set_suspended(True)
            except Exception:
                pass
            pc.UnPossess()
        if pc.GetViewTarget() != self.camera:
            pc.SetViewTargetWithBlend(self.camera, 0.0)

    def _spawn(self):
        from marcus_ai import config
        from marcus_ai.chat import marcus
        from marcus_ai.game import spawn_marcus
        self.marcus = marcus
        self._make_box()
        self.box.log.load(config.load_history())
        self.box.update()
        marcus.always_face = True           # the camera is always in front of him
        spawn_marcus(FVector(*MARCUS), FRotator(0, 0, 180), SCALE)
        self.scale = SCALE
        self._frame()

    def _make_box(self, log=None):
        """The chat box in the world, with the conversation *log* if given."""
        from marcus_ai.chatbox import ChatBox
        rows = self._saved_rows()
        self.box = ChatBox(FVector(*MARCUS), 0.0, BOX_SCALE, shell=self.marcus,
                           rows=rows if rows is not None else 0)
        if log is not None:
            log.rows = self.box.log.rows
            self.box.log = log
        if rows is None:                    # at first: Marcus at SCALE
            rows = self._rows_for(self._room() - HEAD * SCALE - GAP - TOP)
        self.box.set_rows(rows)
        self.marcus.box = self.box

    # POPPING OUT

    def pop_out(self):
        """The chat into a window of its own; Marcus takes the whole window."""
        from marcus_ai.popout import Popout, foreground
        if self.popout is not None or self.box is None:
            return
        if self.marcus.typing:
            from actors.pyactor_text3d import PyActorText3D
            PyActorText3D._unfocus()
        self.popout = Popout(self.box.log, near=foreground())
        self.box.destroy()
        self.box, self.marcus.box = None, self.popout
        self._save_layout()

    def pop_in(self):
        """The chat box back in the world."""
        popout, self.popout = self.popout, None
        if popout is None:
            return
        popout.close()
        if popout.error:
            ue.log_warning(f'marcus_map: no chat window: {popout.error}')
        self._make_box(popout.log)
        self._save_layout()
        self.marcus.chat()

    def _popout_tick(self):
        if self.popout.warning:
            ue.log_warning(f'marcus_map: chat window: {self.popout.warning}')
            self.popout.warning = None
        for text in self.popout.sent():
            self.marcus(text)
        if self.popout.pressed_mic():
            self.marcus.listen()
        if self.popout.closed:
            self.pop_in()

    # EACH TICK

    def _view(self):
        try:
            view = ue.get_viewport_size()
        except Exception:
            view = None
        return view if view and view[0] and view[1] else WINDOW

    def _room(self):
        """UU from the bottom edge of the window to the top."""
        across = math.tan(math.radians(FOV / 2))
        return 2 * (self._box_width() / 2 + SIDE) / across * across * self.view[1] / self.view[0]

    @staticmethod
    def _box_width():
        """UU across the chat box; the framing keeps it when the box is popped out."""
        from marcus_ai import chatbox
        return chatbox.WIDTH * BOX_SCALE

    def _rows_for(self, box_height):
        from marcus_ai import chatbox
        s = BOX_SCALE
        return rows_for(box_height, self._box_width(), self.view, chatbox.LINE * s,
                        (3 * chatbox.MARGIN + chatbox.FIELD) * s)

    def _frame(self):
        """Camera, box and Marcus's size where framing() says, for where he is."""
        self.view = self._view()
        here = self.marcus.actor.get_actor_location() if self.marcus.actor else FVector(*MARCUS)
        if self.box is not None:
            camera, box, scale = framing((here.x, here.y, here.z), self.box.width,
                                         self.box.height, self.view)
            self.box.place(FVector(*box), self.marcus.typing)
        else:                               # popped out: he has it all
            camera, _, scale = framing((here.x, here.y, here.z), self._box_width(), 0.0,
                                       self.view, gap=0.0)
        self.camera.set_actor_location(FVector(*camera))
        if self.marcus.actor is not None and abs(scale - self.scale) > 1e-3:
            self.scale = scale
            self.marcus.actor.set_actor_scale(FVector(scale, scale, scale))
        self._look(camera)

    def _look(self, camera):
        """Point Marcus's eyes at the mouse."""
        from marcus_ai import gaze
        if self.marcus.body is None:
            return
        at = gaze.cursor_on_screen(self.view)
        if at is None:
            self.marcus.body.gaze = None
            return
        dx, dy, dz = gaze.ray(at[0], at[1], self.view, FOV)
        here = self.marcus.actor.get_actor_location()
        t = (here.x - LOOK_DEPTH * self.scale - camera[0]) / dx
        self.marcus.body.gaze = (camera[0] + t * dx, camera[1] + t * dy, camera[2] + t * dz)

    # RESIZING

    @staticmethod
    def _layout():
        """What layout.json says: {'rows': lines of the box, 'popout': popped out?}"""
        import json
        from marcus_ai import config
        try:
            with open(config.path('layout.json'), encoding='utf-8') as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _saved_rows(self):
        try:
            return int(self._layout()['rows'])
        except (KeyError, TypeError, ValueError):
            return None

    def _save_layout(self):
        import json
        import os
        from marcus_ai import config
        data = self._layout()
        if self.box is not None:
            data['rows'] = self.box.log.rows
        data['popout'] = self.popout is not None
        try:
            os.makedirs(config.DIR, exist_ok=True)
            with open(config.path('layout.json'), 'w', encoding='utf-8') as fh:
                json.dump(data, fh)
        except OSError as e:
            ue.log_warning(f'marcus_map: could not keep the size: {e}')

    def _cursor_height(self):
        """Where the mouse is, as a height on the box, or None."""
        from marcus_ai import gaze
        at = gaze.cursor_on_screen(self.view)
        if at is None:
            return None
        dx, dy, dz = gaze.ray(at[0], at[1], self.view, FOV)
        camera = self.camera.get_actor_location()
        return camera.z + (self.box.x - camera.x) / dx * dz

    def resize(self, rows):
        """Give the box *rows* lines; Marcus gets the rest of the window."""
        rows = max(0, min(rows, self._rows_for(10 ** 6)))
        if rows != self.box.log.rows:
            self.box.set_rows(rows)

    def _scroll(self, step):
        """The mouse wheel over Marcus: up makes him bigger."""
        from click_helpers import cursor_hit_actor
        from marcus_ai.chat import in_game
        if not in_game() or self.marcus.actor is None or self.box is None:
            return
        pc = self.uobject.get_player_controller()
        if cursor_hit_actor(self.marcus.actor, pc) == self.marcus.actor:
            self.resize(self.box.log.rows + step)
            self._save_layout()

    def _drag_grip(self):
        """Dragging the grip under the box sets its height; its Pop button pops
        it out, its Mic button listens."""
        from click_helpers import cursor_hit_actor, is_mouse_down
        from gizmo_edit_mode import GizmoEditMode
        pc = self.uobject.get_player_controller()
        down = is_mouse_down(pc)
        pressed, self._mouse_was_down = down and not self._mouse_was_down, down
        if pressed and getattr(GizmoEditMode, 'active', None) is None:
            if cursor_hit_actor(self.box.button, pc) == self.box.button:
                self.pop_out()
                return
            if cursor_hit_actor(self.box.mic_button, pc) == self.box.mic_button:
                self.marcus.listen()
                return
        if pressed and cursor_hit_actor(self.box.grip, pc) == self.box.grip:
            self._drag = True
        if self._drag:
            if not down:
                self._drag = None
                self._save_layout()
                return
            z = self._cursor_height()
            if z is not None:
                top = self.box.z + self.box.height
                self.resize(self._rows_for(top - z))

    def set_transparent(self, on):
        """Show the desktop behind Marcus and the chat box, or the floor and sky."""
        from unreal_engine_tools import _wt_call
        if on and not _wt_call('EnableWindowTransparency', False):
            # Keep the sky: hiding it without a transparent window leaves black.
            ue.log_warning('marcus_map: no transparent window (it needs a standalone game '
                           'or packaged build, see LogWindowTransparency)')
            on = False
        if not on:
            _wt_call('DisableWindowTransparency')
        self.transparent = on
        hidden = []
        for a in self.world.all_actors():
            try:
                if _is_scenery(a):
                    a.SetActorHiddenInGame(on)
                    hidden.append(a.get_name())
            except Exception as e:
                ue.log_warning(f'marcus_map: could not hide {a}: {e}')
        if on:
            ue.log(f'marcus_map: hid {", ".join(hidden) or "nothing"}')
        ue.log(f'marcus_map: transparent window {"on" if on else "off"}')

    def tick(self, dt):
        if self.box is None and self.popout is None:
            return
        self.t += dt
        if self.transparent is None and self.t > TRANSPARENT_AFTER:
            self.set_transparent(TRANSPARENT)
        if not self.focused and self.t > FOCUS_AFTER and self.marcus.body is not None:
            self.focused = True
            if self._layout().get('popout'):
                self.pop_out()              # as it was last time
            self.marcus.chat()
        try:
            self._hold_view()               # the game mode may take the view back
            if self.popout is not None:
                self._popout_tick()
            else:
                self._drag_grip()
            self._frame()
            if self.box is not None:
                self.box.tick(dt, self.marcus.typing)
                from click_helpers import is_mouse_down
                from gizmo_edit_mode import GizmoEditMode
                player = self.uobject.get_player_controller()
                if (self.box.clicked(player, is_mouse_down(player))
                        and getattr(GizmoEditMode, 'active', None) is None):
                    self.marcus.chat()
        except Exception as e:
            ue.log_warning(f'marcus_map: {e}')
            if self.popout is None:
                self.box = self.marcus.box = None   # someone destroyed it

    def end_play(self, reason):
        global _begin_play_ran
        if self.box is None and not hasattr(self, 'marcus'):
            return
        _begin_play_ran = False
        import unreal_engine_tools
        if self.transparent:
            unreal_engine_tools._wt_call('DisableWindowTransparency')
        if self.popout is not None:
            self.popout.close()             # it opens again next time, from layout.json
            self.popout = None
        self.marcus.box = None
        self.marcus.always_face = False
        if self.marcus.body is not None:
            self.marcus.body.gaze = None
        self.box = None
        unreal_engine_tools.invalidate_world_cache()
        for ticker in unreal_engine_tools.tickers:
            ue.remove_ticker(ticker)
        unreal_engine_tools.tickers.clear()
        if hasattr(self, 'input'):
            self.input.shutdown()
