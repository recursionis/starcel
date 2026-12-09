import unreal_engine as ue

# UnrealEnginePython reloads this module when the actor spawns, which makes a
# second PyActorGlobalClick class. A reload keeps the module's globals, so the
# state shared by both classes is here.
_STATE = globals().get('_STATE') or {'focused': None, 'unfocus_handlers': []}


class PyActorGlobalClick:
    """Singleton PyActor that hosts the world's global click/input tick.

    Owns the per-frame work for global LMB hit-tests, keyboard poll,
    caret blink, focus management, highlight rendering — i.e. anything
    that needs one tick across all Text3D actors rather than per-instance.

    Call set_tick_fn(fn) after spawn with the tick closure built by
    test_text3d_click (which still owns the state machine via closures — a
    future refactor could migrate that state onto this class directly).

    Focus tracking is global: only one Text3D actor can be focused at a
    time. Use ``set_focused_actor(actor)`` from the focus state machine,
    and ``is_any_focused()`` from any other system that wants to suppress
    its own input while the user is typing (e.g. PyPawnDrone WASD).
    Register an unfocus handler with ``add_unfocus_handler(fn)`` to react
    to focus loss (e.g. recompute table layout).
    """

    @classmethod
    def set_focused_actor(cls, actor):
        """Set the currently focused Text3D actor (or None to clear).
        Fires registered unfocus handlers for the previous actor if it
        differs from `actor`."""
        prev = _STATE['focused']
        if prev is actor:
            return
        _STATE['focused'] = actor
        for a, focused in ((prev, False), (actor, True)):
            executor = getattr(a, 'text3d_executor', None)
            if executor is not None:
                try:
                    executor.on_focus(focused)
                except Exception:
                    pass    # destroyed actor
        if prev is not None:
            for handler in list(_STATE['unfocus_handlers']):
                try:
                    handler(prev)
                except Exception as e:
                    try:
                        ue.log_warning(
                            f'PyActorGlobalClick unfocus handler error: {e}')
                    except Exception:
                        pass

    @classmethod
    def get_focused_actor(cls):
        return _STATE['focused']

    @classmethod
    def forget_focused_actor(cls):
        """Clear a focused actor that no longer exists (no handlers fire)."""
        _STATE['focused'] = None

    @classmethod
    def is_any_focused(cls):
        """Is the keyboard taken: a text being typed in, or a table's cell
        selection (arrows, typing over a cell...)?"""
        return (_STATE['focused'] is not None
                or _STATE.get('keyboard_owner') is not None)

    @classmethod
    def set_keyboard_owner(cls, owner):
        """Something other than a text that takes the keyboard (a table's
        cell selection), or None."""
        _STATE['keyboard_owner'] = owner

    @classmethod
    def mark_synthetic_click(cls):
        """A fake LMB click is about to fire (HotkeyManager.toggle_cursor's
        viewport-focus click at screen centre)."""
        import time
        _STATE['synthetic_click_at'] = time.monotonic()

    @classmethod
    def is_synthetic_click(cls, window=0.25):
        """Is the LMB press seen now that fake click? Clicks on cells and
        gizmo selection skip it."""
        import time
        at = _STATE.get('synthetic_click_at')
        return at is not None and time.monotonic() - at < window

    @classmethod
    def set_idle_escape(cls, fn):
        """fn() runs when Esc is pressed while nothing has the keyboard (no
        text focused, no cell selection), e.g. after the Esc that left a
        cell. Called from the Text3D raw key reader, one press at a time,
        so the Esc that leaves a cell never reaches it. None to clear."""
        _STATE['idle_escape'] = fn

    @classmethod
    def run_idle_escape(cls):
        fn = _STATE.get('idle_escape')
        if fn is None:
            return
        try:
            fn()
        except Exception as e:
            ue.log_warning(f'PyActorGlobalClick idle Esc handler error: {e}')

    @classmethod
    def get_keyboard_owner(cls):
        return _STATE.get('keyboard_owner')

    @classmethod
    def add_unfocus_handler(cls, fn):
        """Register fn(prev_actor) to fire when an actor loses focus."""
        if fn not in _STATE['unfocus_handlers']:
            _STATE['unfocus_handlers'].append(fn)

    @classmethod
    def remove_unfocus_handler(cls, fn):
        try:
            _STATE['unfocus_handlers'].remove(fn)
        except ValueError:
            pass

    def begin_play(self):
        self._tick_fn = None
        ue.log('PyActorGlobalClick: ready (awaiting set_tick_fn)')

    def set_tick_fn(self, fn):
        self._tick_fn = fn
        ue.log('PyActorGlobalClick: tick function attached')

    def tick(self, dt):
        fn = self._tick_fn
        if fn is None:
            return
        try:
            fn(dt)
        except Exception as e:
            try:
                ue.log_warning(f'PyActorGlobalClick tick error: {e}')
            except Exception:
                pass
