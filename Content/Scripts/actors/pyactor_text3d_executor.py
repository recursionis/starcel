import ast
import contextlib
import sys

import unreal_engine as ue


# Python proxy for spawn_text3d_executor — hosted on BP_PyActorEmpty, paired
# with a BP_Cell Text3D child set up by ue_spawn.spawn_text3d_pyactor.
#
# Spawn structure:
#   parent  = BP_PyActorEmpty (this proxy)
#   child   = BP_Cell  (attached to parent, exposed as parent.text3d_actor)
#
# Three ways to fire:
#   - Ctrl+Enter (rising edge) — Win32 GetAsyncKeyState polling, works
#     regardless of UE focus. Fires when this executor's text3d is the
#     globally-focused actor (PyActorGlobalClick) OR when no actor is
#     focused (so a freshly-spawned executor works without test_text3d_click
#     set up first).
#   - Shift+Enter (rising edge) — same polling/focus gating as Ctrl+Enter.
#     Jupyter parity: either chord runs the cell.
#   - Mouse click on the Text3D child (rising edge) — tick-based cursor
#     trace via click_helpers.cursor_hit_actor. No focus gating; clicking
#     directly is an unambiguous "run me now" gesture.
#
# Tick is force-enabled in begin_play so the polling runs even if the
# host BP forgot to flip bStartWithTickEnabled.


def execute_code(code, env):
    """Run *code* in *env*. Returns (result, error).

    The result is the value of the last line when it is an expression (like
    a notebook cell), else None. error is the exception raised, or None.
    """
    try:
        tree = ast.parse(code, '<text3d>')
        last = None
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            last = ast.Expression(tree.body.pop().value)
        exec(compile(tree, '<text3d>', 'exec'), env)
        if last is None:
            return None, None
        return eval(compile(last, '<text3d>', 'eval'), env), None
    except Exception as e:
        return None, e


_CLI_NAMES = None


def cli_names():
    """{name: command} of cli.py (ls, cat, git, es...), so cell code can run
    them: ls('-la'), git.status(), cat('notes.txt').stdout. Names Python
    already has (sum, dir, id) keep their Python meaning."""
    global _CLI_NAMES
    if _CLI_NAMES is None:
        import builtins
        try:
            import cli
            commands = cli._default_cli
            _CLI_NAMES = {name: getattr(commands, name) for name in dir(commands)
                          if not name.startswith('_')
                          and not hasattr(builtins, name)}
        except Exception as e:
            ue.log_warning(f'cli commands not available: {e}')
            _CLI_NAMES = {}
    return _CLI_NAMES


_TOOL_NAMES = None


def tool_names():
    """{name: function} defined in constants, unreal_engine_tools and ue_spawn
    (combinator_table, spawn, spawn_table_actor, find_actor, get_world...),
    so cell code can call them without importing, plus the constants module
    itself. Only their own functions/classes, not the modules they import
    (os, np...)."""
    global _TOOL_NAMES
    if _TOOL_NAMES is None:
        import inspect
        names = {}
        # later ones win: ue_spawn over unreal_engine_tools over constants
        for mod_name in ('constants', 'unreal_engine_tools', 'ue_spawn'):
            try:
                mod = __import__(mod_name)
            except Exception as e:
                ue.log_warning(f'{mod_name} not available to cells: {e}')
                continue
            if mod_name == 'constants':
                names['constants'] = mod
            for name, value in list(vars(mod).items()):
                # UE objects (enums, UClasses) raise a plain Exception on an
                # unknown attribute, so only look at real functions/classes
                try:
                    if (not name.startswith('_')
                            and (inspect.isfunction(value)
                                 or inspect.isclass(value))
                            and value.__module__ == mod_name):
                        names[name] = value
                except Exception:
                    pass
        _TOOL_NAMES = names     # only once complete, so a failure retries
    return _TOOL_NAMES


def cli_result(code, result, printed=False):
    """What a cell shows for a cli value: a command's output (its errors if
    it printed nothing else), and the text itself for a bare command name,
    so a label like 'cat' or 'yes' stays text. With *printed* (the run's
    print output is shown already) neither shows anything more."""
    cli = sys.modules.get('cli')
    if cli is None:
        return result
    if printed and isinstance(result, (cli.CommandResult, cli._CommandNode)):
        return None
    if isinstance(result, cli.CommandResult):
        return (result.stdout or result.stderr or '').rstrip('\n')
    if isinstance(result, cli._CommandNode):
        return code
    return result


def registered_tables():
    """{name: Table} of tables registered by name (spawn_table_actor(name=))."""
    try:
        from ue_math.nd_table.ndtable import Table
    except Exception:
        return {}
    return dict(Table._global_tables)


class _Tee:
    """stdout that keeps what is printed and still passes it on (the log)."""

    def __init__(self, target):
        self._target, self._parts = target, []

    def write(self, s):
        self._parts.append(s)
        try:
            return self._target.write(s)
        except Exception:
            return len(s)

    def flush(self):
        try:
            self._target.flush()
        except Exception:
            pass

    def text(self):
        return ''.join(self._parts)


@contextlib.contextmanager
def capturing_print(printed):
    """Send print() to *printed* (a _Tee) during the block. UE's print
    doesn't go through sys.stdout, so redirect_stdout alone never sees it;
    this print keeps the text and still sends it to the log."""
    import builtins
    real_print = builtins.print

    def cell_print(*args, sep=' ', end='\n', file=None, flush=False):
        if file is not None and file is not sys.stdout:
            # print(..., file=sys.stderr / an open file) goes where it said
            return real_print(*args, sep=sep, end=end, file=file, flush=flush)
        # one write per print (_Tee passes it on to the log)
        printed.write((' ' if sep is None else sep).join(map(str, args))
                      + ('\n' if end is None else end))

    builtins.print = cell_print
    try:
        yield
    finally:
        builtins.print = real_print


_output_tickers = []    # UEP GCs tickers with no live reference


def format_output(printed, result, error):
    """The text shown under a cell after a run: what it printed, then the
    last line's value or the error. Output past cell_settings'
    output_max_lines / output_max_width is cut short (None: no limit)."""
    import cell_settings
    max_lines = getattr(cell_settings, 'output_max_lines', None)
    max_width = getattr(cell_settings, 'output_max_width', None)
    lines = printed.strip('\n').split('\n') if printed.strip() else []
    if error is not None:
        where = ''
        if isinstance(error, SyntaxError) and error.lineno:
            where = f' (line {error.lineno})'
            error = error.msg
            lines.append(f'SyntaxError{where}: {error}')
        else:
            lines.append(f'{type(error).__name__}: {error}')
    elif result is not None:
        lines.append(repr(result))
    if max_width:
        lines = [l if len(l) <= max_width else l[:max_width - 3] + '...'
                 for l in lines]
    if max_lines and len(lines) > max_lines:
        n = len(lines) - max_lines + 1
        lines = lines[:max_lines - 1] + [f'... ({n} more lines)']
    return '\n'.join(lines)


def is_plain_text(code, error):
    """True when *code* failed because it is text rather than Python: it
    doesn't parse, or is just an unknown name ('Hello', 'file.py')."""
    if isinstance(error, SyntaxError):
        return True
    if not isinstance(error, NameError):
        return False
    try:
        node = ast.parse(code.strip(), mode='eval').body
    except (SyntaxError, ValueError):
        return False
    while isinstance(node, ast.Attribute):
        node = node.value
    return isinstance(node, ast.Name)


class PyActorText3DExecutor:
    """Run the BP_Cell child's text as Python on Ctrl+Enter, Shift+Enter, or click."""

    TEXT_COMPONENT_NAME = 'Text3DComponent'

    # TEMP: interaction logging (run + code dump) disabled. Flip to True to restore.
    _VERBOSE = False

    VK_CONTROL = 0x11
    VK_SHIFT = 0x10
    VK_RETURN = 0x0D

    def begin_play(self):
        # parent.text3d_actor is set by spawn_text3d_pyactor AFTER actor_spawn
        # returns from BeginPlay, so it's not visible here. Read on first tick.
        self._text3d_actor = None
        self._first_tick = True
        # Outcome of the last run
        self.last_code = None
        self.last_result = None
        self.last_error = None
        self._prev_ctrl_enter_down = False
        self._prev_shift_enter_down = False
        self._prev_mouse_down = False
        # Relayout-watch state: only armed briefly after a run (see
        # _arm_relayout_watch / _sync_caret_to_geometry).
        self._watch_relayout = False
        self._watch_idx = None
        self._geom_sig = None
        self._relayout_changed = False
        # Run on the next tick: text swapped in when focus arrives (the
        # click that focused us places its caret against the old text first)
        self._pending_reveal = None
        # A formula ('=B3') typed outside a table, see pyactor_text_cell:
        # the formula, the value shown for it, and the table it reads
        self._loose_formula = None
        self._loose_shown = None
        self.table_renderer = None
        self.before = None      # CellState before / after the last formula run
        self.after = None
        # Text3D under the cell showing print output / value / error. A
        # run's output (or error) is shown in a Text3D executor
        # instead: then
        # _output_parent is its BP_PyActorEmpty host (_output_actor its text).
        self._output_actor = None
        self._output_parent = None
        self._trigger = None

        # Force tick on regardless of BP defaults — without this the Win32
        # poll never runs and Ctrl+Enter / Shift+Enter silently do nothing.
        try:
            self.uobject.SetActorTickEnabled(True)
        except Exception as e:
            ue.log_warning(
                f'PyActorText3DExecutor: SetActorTickEnabled failed ({e})')

        # Player controller for cursor trace + click event routing.
        self._player_controller = None
        try:
            from click_helpers import setup_player_controller
            self._player_controller = setup_player_controller(self.uobject)
        except Exception as e:
            ue.log_warning(
                f'PyActorText3DExecutor: player controller setup failed ({e}); '
                'click-to-run disabled.')

        self._win32_ok = False
        self._user32 = None
        try:
            import ctypes
            self._user32 = ctypes.WinDLL('user32', use_last_error=True)
            self._user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
            self._user32.GetAsyncKeyState.restype = ctypes.c_short
            self._win32_ok = True
        except Exception as e:
            ue.log_warning(
                f'PyActorText3DExecutor: ctypes init failed ({e}); '
                'Ctrl+Enter / Shift+Enter execution disabled.')

        if self._VERBOSE:
            ue.log(f'PyActorText3DExecutor: ready on {self.uobject.get_name()}')

    def tick(self, dt):
        if self._first_tick:
            self._first_tick = False
            try:
                self._text3d_actor = getattr(self.uobject, 'text3d_actor', None)
            except Exception:
                self._text3d_actor = None
            if self._text3d_actor is None:
                ue.log_warning(
                    'PyActorText3DExecutor: parent.text3d_actor missing — '
                    'spawn via ue_spawn.spawn_text3d_executor.')
            else:
                if self._VERBOSE:
                    ue.log(
                        f'PyActorText3DExecutor: bound to '
                        f'{self._text3d_actor.get_name()} '
                        f'(Ctrl+Enter, Shift+Enter, or click to run)')
                # Register the child with PyActorText3D's typing system so
                # clicking the text focuses it for editing.  Without this,
                # the global click poll treats every click on this child
                # as off-target and unfocuses.  Both calls are idempotent.
                try:
                    from actors.pyactor_text3d import PyActorText3D
                    PyActorText3D.register_actor(self._text3d_actor)
                    PyActorText3D._ensure_global_typing()
                except Exception as e:
                    ue.log_warning(
                        f'PyActorText3DExecutor: typing registration failed ({e})')
                # Focus changes reach on_focus through the child
                if getattr(self._text3d_actor, 'text3d_executor', None) is None:
                    try:
                        self._text3d_actor.text3d_executor = self
                    except Exception:
                        pass

        if self._text3d_actor is None:
            return

        reveal, self._pending_reveal = self._pending_reveal, None
        if reveal is not None:
            try:
                reveal()
            except Exception as e:
                ue.log_warning(f'PyActorText3DExecutor: reveal failed: {e}')

        # Ctrl+Enter / Shift+Enter (Win32 polling). Tracked separately so a
        # rolling chord (e.g. release Ctrl, press Shift while still holding
        # Enter) doesn't double-fire and so each chord's rising edge is clean.
        if self._win32_ok and self._is_target_focused():
            ctrl_enter = self._is_ctrl_enter_down()
            shift_enter = self._is_shift_enter_down()
            if ctrl_enter and not self._prev_ctrl_enter_down:
                self._run_code(trigger='Ctrl+Enter')
            elif shift_enter and not self._prev_shift_enter_down:
                self._insert_newline() 
            self._prev_ctrl_enter_down = ctrl_enter
            self._prev_shift_enter_down = shift_enter
        else:
            self._prev_ctrl_enter_down = False
            self._prev_shift_enter_down = False

        # Click on the child Text3D
        self._poll_click()

        # After a run, re-pin the caret once this cell's relayout settles —
        # but bow out the moment the user types (the typing system relayouts
        # synchronously and renders the caret itself, so it owns it then).
        self._sync_caret_to_geometry()

    def _poll_click(self):
        if self._player_controller is None:
            return
        try:
            from click_helpers import is_mouse_down, cursor_hit_actor
        except Exception:
            return

        mouse_down = is_mouse_down(self._player_controller)
        try:
            on_target = (
                cursor_hit_actor(self.uobject, self._player_controller)
                is self._text3d_actor)
        except Exception:
            on_target = False

        if mouse_down and not self._prev_mouse_down and on_target:
            self._run_code(trigger='click')
        self._prev_mouse_down = mouse_down

    def _is_target_focused(self):
        """True only when our text3d is the globally-focused actor.

        "Nothing focused" must NOT count: while a table's cell selection
        has the keyboard (or after clicking off), the focused actor is None,
        and treating that as ours made Ctrl+Enter run every executor in the
        world. The child is registered with the typing system on the first
        tick, so clicking it always focuses it."""
        try:
            from actors.pyactor_global_click import PyActorGlobalClick
            focused = PyActorGlobalClick.get_focused_actor()
        except Exception:
            return False
        return focused is not None and focused is self._text3d_actor

    def _is_ctrl_enter_down(self):
        ctrl = self._user32.GetAsyncKeyState(self.VK_CONTROL) & 0x8000
        enter = self._user32.GetAsyncKeyState(self.VK_RETURN) & 0x8000
        return bool(ctrl) and bool(enter)

    def _is_shift_enter_down(self):
        shift = self._user32.GetAsyncKeyState(self.VK_SHIFT) & 0x8000
        enter = self._user32.GetAsyncKeyState(self.VK_RETURN) & 0x8000
        return bool(shift) and bool(enter)

    def _insert_newline(self):
        try:
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is not self._text3d_actor:
                return
            t3d = self._text3d_actor.get_actor_component(self.TEXT_COMPONENT_NAME)
            text = str(t3d.Text or '')
            a, b = sorted((PyActorText3D._string_idx, PyActorText3D._anchor))
            PyActorText3D._record_undo(self._text3d_actor, t3d, 'type', '\n',
                                       merge=(a == b))
            t3d.Text = text[:a] + '\n' + text[b:]
            PyActorText3D._string_idx = PyActorText3D._anchor = a + 1
            PyActorText3D._end_edit(self._text3d_actor)
            self._reshow_caret()
            self._arm_relayout_watch(True)
        except Exception as e:
            ue.log_warning(f'PyActorText3DExecutor: newline insert failed: {e}')

    def _run_code(self, trigger='?'):
        self._trigger = trigger     # _show_output: Ctrl+Enter errors -> executor
        try:
            t3d = self._text3d_actor.get_actor_component(self.TEXT_COMPONENT_NAME)
        except Exception as e:
            ue.log_warning(
                f'PyActorText3DExecutor: get_actor_component failed: {e}')
            return
        if t3d is None:
            return
        try:
            code = str(t3d.Text or '')
        except Exception:
            return
        if not code.strip():
            return

        # A host that runs its own text (unreal_coroutines.demos: Verse code)
        # sets parent.run_override; Ctrl+Enter / Shift+Enter hand it the text.
        # A click only focuses the text for editing (the demo has a play sphere).
        try:
            override = getattr(self.uobject, 'run_override', None)
        except Exception:
            override = None
        if override is not None:
            if trigger != 'click':
                try:
                    override(code)
                except Exception as e:
                    ue.log_warning(f'PyActorText3DExecutor: run_override failed: {e}')
            return

        # '=B3' reads the nearest table (walk up to it and type)
        if code.lstrip().startswith('='):
            from actors.pyactor_text_cell import run_loose_formula
            run_loose_formula(self, code.strip())
            return

        # Several executors can co-exist (e.g. test_text3d_pyactor spawns one
        # whose text is a plain English label, not Python). When Ctrl+Enter
        # fires unfocused, all executors run — silently skip texts that don't
        # parse as Python rather than spamming SyntaxError warnings.
        try:
            compile(code, '<text3d>', 'exec')
        except SyntaxError as e:
            # ...but a cell being typed in, or clicked, gets told why
            if trigger == 'click' or self._has_typing_focus():
                self._show_output('', None, e)
            return

        if self._VERBOSE:
            ue.log(
                f'PyActorText3DExecutor: running {trigger} on '
                f'{self._text3d_actor.get_name()}\n{code}')
        # Shared by every cell (like a notebook kernel) unless turned off in
        # cell_settings, so a def/import/variable is usable from any cell.
        import cell_settings
        env = cell_settings.run_namespace()
        # Shell commands (ls(), git.status()) and named tables, unless a
        # cell has defined something with the same name
        for name, value in cli_names().items():
            env.setdefault(name, value)
        # spawn(), find_actor(), get_world()... from ue_spawn and
        # unreal_engine_tools, again unless a cell defined the name
        for name, value in tool_names().items():
            env.setdefault(name, value)
        env.update(registered_tables())
        env.update({
            'cell_settings': cell_settings,
            '__name__': '__main__',
            'ue': ue,
            'self': self,
            'actor': self._text3d_actor,
            'parent': self.uobject,
        })
        # Cell names (B3, B3𝒟) read the nearest table, if one is in reach
        try:
            from actors.pyactor_text_cell import nearby_cell_values
            env.update(nearby_cell_values(self._text3d_actor, code))
        except Exception as e:
            ue.log_warning(f'PyActorText3DExecutor: no table cells: {e}')
        if 'marcus' in code:
            try:
                from marcus_ai import marcus    # the Gemini chatbot: marcus("Hello")
                env['marcus'] = marcus
            except Exception as e:
                ue.log_warning(f'PyActorText3DExecutor: no marcus: {e}')
        if 'camera_settings' in code:
            try:
                from camera_settings import camera_settings   # the camera table
                env['camera_settings'] = camera_settings
            except Exception as e:
                ue.log_warning(f'PyActorText3DExecutor: no camera_settings: {e}')
        # Running must not move the edit caret. Executed code routinely
        # rebuilds the scene, which resets PyActorText3D's class-level caret
        # state to 0 — so snapshot the caret before exec and re-pin it after,
        # leaving the user where they were typing.
        caret = self._snapshot_caret()
        printed = _Tee(sys.stdout)
        import cell_context     # spawn() without location= lands at this cell
        with contextlib.redirect_stdout(printed), capturing_print(printed), \
                cell_context.running(self._text3d_actor):
            result, error = execute_code(code, env)
        # A command already printed its output (shown under the cell)
        result = cli_result(code, result, printed=True)
        self.last_code, self.last_result, self.last_error = code, result, error
        if error is not None:
            ue.log_warning(
                f'PyActorText3DExecutor: exec failed: '
                f'{type(error).__name__}: {error}')
        elif result is not None:
            ue.log(repr(result))
        self._show_output(printed.text(), result, error)
        self._restore_caret(caret)
        self._arm_relayout_watch(caret is not None)

    def end_play(self, reason):
        self._remove_output()

    # ---- Output under the cell ----

    def _has_typing_focus(self):
        try:
            from actors.pyactor_text3d import PyActorText3D
            return PyActorText3D._get_focused() is self._text3d_actor
        except Exception:
            return False

    def _show_output(self, printed, result, error):
        """Show what the run printed, its value, or its error under the cell
        (a run with nothing to show removes the line)."""
        import cell_settings
        text = format_output(printed, result, error) \
            if cell_settings.show_output else ''
        if error is not None:
            try:      # also flash it on screen, in case the line is hidden
                ue.add_on_screen_debug_message(
                    0xC311, 5.0, f'{type(error).__name__}: {error}')
            except Exception:
                pass
        if not text:
            self._remove_output()
            return
        # All output (printed text, a returned value, an error) becomes an
        # editable, runnable executor
        as_executor = True
        self._output_name = 'ErrorExecutor' if error is not None \
            else 'OutputExecutor'
        try:
            self._place_output(text, cell_settings.output_scale, as_executor)
        except Exception as e:
            ue.log_warning(f'PyActorText3DExecutor: output display failed: {e}')

    def _remove_output(self):
        for a in (self._output_actor, self._output_parent):
            if a is not None:
                try:
                    a.actor_destroy()
                except Exception:
                    pass
        self._output_actor = self._output_parent = None

    def _place_output(self, text, scale, as_executor=False):
        from unreal_engine import FVector
        from unreal_engine.classes import KismetMathLibrary
        cell = self._text3d_actor
        rot = cell.get_actor_rotation()
        s = cell.get_actor_scale()
        # Switching between a plain output line and an error executor
        if (self._output_parent is not None) != as_executor:
            self._remove_output()
        out = self._output_actor
        if out is None:
            if as_executor:
                from ue_spawn import spawn_text3d_executor
                parent = spawn_text3d_executor(
                    text, location=cell.get_actor_location(), rotation=rot,
                    name=getattr(self, '_output_name', 'OutputExecutor'))
                out = getattr(parent, 'text3d_actor', None) \
                    if parent is not None else None
                if out is None:
                    if parent is not None:
                        parent.actor_destroy()
                    return
                self._output_parent = parent
            else:
                from ue_spawn import spawn_text3d
                out = spawn_text3d(text, location=cell.get_actor_location(),
                                   rotation=rot,
                                   generate_overlap_events=False,
                                   enable_collision=False)
                if out is None:
                    return
                try:
                    out.SetActorEnableCollision(False)
                except Exception:
                    pass
            self._output_actor = out
        else:
            out.get_actor_component(self.TEXT_COMPONENT_NAME).Text = text
        # An executor's text is attached to its host: move the host
        mover = self._output_parent or out
        mover.set_actor_rotation(rot)
        mover.SetActorScale3D(FVector(s.x * scale, s.y * scale, s.z * scale))
        mover.set_actor_location(cell.get_actor_location())
        up = KismetMathLibrary.GetUpVector(rot)

        def below(_dt):
            # Text3D builds its glyphs after the text changes, so measure
            # both a moment later and hang the output under the cell.
            try:
                if self._output_actor is not out:
                    return False
                co, ce = cell.GetActorBounds()
                oo, oe = out.GetActorBounds()
                gap = 10.0 * s.z
                drop = (oo.z + oe.z) - (co.z - ce.z) + gap
                mover.set_actor_location(mover.get_actor_location() - up * drop)
            except Exception as e:
                ue.log_warning(f'PyActorText3DExecutor: output placement: {e}')
            return False

        _output_tickers.append(ue.add_ticker(below, 0.05))
        del _output_tickers[:-16]

    def on_focus(self, focused):
        """Called by PyActorGlobalClick when the child gains or loses focus."""
        if self._loose_formula is not None:
            from actors.pyactor_text_cell import loose_formula_focus
            loose_formula_focus(self, focused)

    def _caret_to_end(self):
        """After the text was replaced: caret at its end, re-pinned once
        the Text3D has rebuilt its glyphs."""
        try:
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is not self._text3d_actor:
                return
            t3d = self._text3d_actor.get_actor_component(self.TEXT_COMPONENT_NAME)
            n = len(str(t3d.Text or '')) if t3d is not None else 0
            PyActorText3D._string_idx = PyActorText3D._anchor = n
            PyActorText3D._hide_highlights()
            self._reshow_caret()
            self._arm_relayout_watch(True)
        except Exception as e:
            ue.log_warning(f'PyActorText3DExecutor: caret move failed: {e}')

    def _snapshot_caret(self):
        """Caret (string_idx, anchor) iff our text3d is focused, else None."""
        try:
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is self._text3d_actor:
                return (PyActorText3D._string_idx, PyActorText3D._anchor)
        except Exception:
            pass
        return None

    def _restore_caret(self, caret):
        """Re-pin the caret captured before a run. No-op if focus moved
        (executed code may have intentionally focused another cell)."""
        if caret is None:
            return
        try:
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is not self._text3d_actor:
                return
            t3d = self._text3d_actor.get_actor_component(self.TEXT_COMPONENT_NAME)
            text = str(t3d.Text or '') if t3d is not None else ''
            si = max(0, min(caret[0], len(text)))
            anc = max(0, min(caret[1], len(text)))
            PyActorText3D._string_idx = si
            PyActorText3D._anchor = anc
            PyActorText3D.show_cursor_at(
                self._text3d_actor,
                PyActorText3D._string_idx_to_glyph(text, si),
                string_idx=si, text=text)
        except Exception as e:
            ue.log_warning(f'PyActorText3DExecutor: caret restore failed: {e}')

    def _reshow_caret(self):
        """Re-render the caret at its CURRENT index against fresh Text3D
        geometry. Reads (not resets) _string_idx, so caret moves the user
        makes right after a run are preserved."""
        try:
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is not self._text3d_actor:
                return
            t3d = self._text3d_actor.get_actor_component(self.TEXT_COMPONENT_NAME)
            text = str(t3d.Text or '') if t3d is not None else ''
            si = max(0, min(PyActorText3D._string_idx, len(text)))
            PyActorText3D.show_cursor_at(
                self._text3d_actor,
                PyActorText3D._string_idx_to_glyph(text, si),
                string_idx=si, text=text)
        except Exception:
            pass

    def _arm_relayout_watch(self, armed):
        """Begin watching this cell's relayout after a run so the caret can be
        re-pinned once the layout settles. Records the caret index now so we
        can tell if the user later moves it (types/navigates) and bow out."""
        self._watch_relayout = False
        self._watch_idx = None
        self._relayout_changed = False
        if not armed:
            return
        try:
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is not self._text3d_actor:
                return
            self._watch_relayout = True
            self._watch_idx = PyActorText3D._string_idx
            self._geom_sig = self._geometry_signature()
        except Exception:
            self._watch_relayout = False

    def _sync_caret_to_geometry(self):
        """Re-pin the caret once a run's relayout settles. Inert unless armed
        by a run; once armed it disarms on the first of: relayout settled (and
        re-pinned), user took over, or focus lost.

        Bows out the instant the user types or moves the caret: the typing
        system relayouts synchronously and renders the caret itself, so once
        the user takes over it owns the caret and we must not fight it. If the
        user does nothing, we wait for the layout signature to go stable after
        a change (the relayout finishing — however long the command took) and
        re-pin exactly once."""
        if not self._watch_relayout:
            return
        try:
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is not self._text3d_actor:
                self._watch_relayout = False
                return
            # User took over (typed / moved caret) → stop; typing owns it now.
            if PyActorText3D._string_idx != self._watch_idx:
                self._watch_relayout = False
                return
            sig = self._geometry_signature()
            if sig != self._geom_sig:
                self._geom_sig = sig
                self._relayout_changed = True     # relayout in progress
            elif self._relayout_changed:
                self._watch_relayout = False       # settled → re-pin once, done
                self._reshow_caret()
        except Exception:
            self._watch_relayout = False

    def _geometry_signature(self):
        """Fingerprint of the cell's glyph layout — glyph count plus the
        first and last kerning positions. Changes whenever the Text3D
        relayouts (char count or glyph positions shift)."""
        t3d = self._text3d_actor.get_actor_component(self.TEXT_COMPONENT_NAME)
        kernings = t3d.CharacterKernings if t3d is not None else None
        n = len(kernings) if kernings else 0
        sig = [n]
        seen = set()
        for i in (0, n - 1):
            if i in seen or not (0 <= i < n):
                continue
            seen.add(i)
            k = kernings[i]
            if k is None:
                sig += [None, None, None]
                continue
            try:
                r = k.get_relative_location()
                sig += [round(r.x, 1), round(r.y, 1), round(r.z, 1)]
            except Exception:
                sig += [None, None, None]
        return tuple(sig)



# Table cells: actors/pyactor_text_cell.py (PyActorTextCell)
