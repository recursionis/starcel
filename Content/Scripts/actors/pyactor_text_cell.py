"""
pyactor_text_cell.py — a table's cell: a Text3D executor that knows its table.

Every cell (and label) of an editable table is a BP_Cell Text3D child under a
BP_PyActorEmpty hosting PyActorTextCell (see
UnrealTableRenderer._spawn_text). Typing, the caret and Ctrl+Enter come from
PyActorText3DExecutor; this class adds what a spreadsheet cell knows:

    cell = actor.text3d_executor        # or renderer.text_cell('B3𝒟')
    cell.table, cell.renderer           # the table it belongs to
    cell.index, cell.position           # (2, 1, 3), 'B3𝒟'
    cell.code, cell.result, cell.error  # live: what is typed, what it is now
    cell.before, cell.after             # CellState just before / after the
                                        # last calculation of this cell
    cell.info()                         # all of the above as a dict

A formula cell (code starting with '=') shows its result; clicking it shows
the formula again for editing, and Ctrl+Enter commits it, like a
spreadsheet. Python cells keep showing their code.

Formulas outside a table
------------------------
Walk up to a table, spawn a text (main.py's executor key) and type ``=B3``,
``=B3𝒟 * 2`` or ``=sum([A1, A2])``: Ctrl+Enter evaluates it against the
nearest table within REACH and shows the value, which then follows the table.
Plain Python typed near a table can use the cell names too (``print(B3)``).
"""

import math
import time

import unreal_engine as ue

from actors.pyactor_text3d_executor import PyActorText3DExecutor

# How near (Unreal units, from the text to the table's bounds) a loose
# formula must be to a table to read its cells.
REACH = 1500.0


class CellState:
    """A cell at one moment: the code in it and what that calculated to."""

    def __init__(self, code='', result=None, error=None):
        self.code = code
        self.result = result
        self.error = error
        self.time = time.time()

    def as_dict(self):
        return {'code': self.code, 'result': self.result,
                'error': self.error, 'time': self.time}

    def __repr__(self):
        return (f"CellState(code={self.code!r}, result={self.result!r}, "
                f"error={self.error!r})")


class PyActorTextCell(PyActorText3DExecutor):
    """Cell (or label) of a table.

    Clicking it edits it; Ctrl+Enter runs it through the table, so formulas
    and cell references work. Runs only while focused, and only ticks then:
    tables have hundreds of these. Labels are never bound (index is None)
    and run as plain Python.
    """

    def begin_play(self):
        PyActorText3DExecutor.begin_play(self)
        self.uobject.SetActorTickEnabled(False)
        self.renderer = None
        self.index = None
        self.before = None
        self.after = None

    # ---- What the cell knows ----

    def bind(self, renderer, index, actor=None):
        """Make this the cell at *index* of *renderer*'s table."""
        self.renderer = renderer
        self.index = tuple(index)
        if actor is not None:
            self._text3d_actor = actor

    @property
    def table(self):
        """The Table this cell belongs to, or None for a label."""
        return getattr(self.renderer, '_last_table', None)

    @property
    def cell_data(self):
        table = self.table
        if table is None or self.index is None:
            return None
        return table.cell_data(self.index)

    @property
    def position(self):
        """Position label, e.g. 'B3𝒟'."""
        data = self.cell_data
        return data.position if data is not None else None

    @property
    def code(self):
        data = self.cell_data
        return data.code if data is not None else None

    @property
    def result(self):
        data = self.cell_data
        return data.result if data is not None else None

    @property
    def error(self):
        data = self.cell_data
        return data.error if data is not None else None

    def info(self):
        """Owner table, position, code, result and the last calculation."""
        return {
            'table': self.table, 'index': self.index,
            'position': self.position, 'code': self.code,
            'result': self.result, 'error': self.error,
            'before': self.before, 'after': self.after,
        }

    def __repr__(self):
        return (f"PyActorTextCell({self.position}, code={self.code!r}, "
                f"result={self.result!r})")

    def _state(self):
        data = self.cell_data
        return CellState(data.code, data.result, data.error)

    # ---- Focus and input ----

    def _actor(self):
        if self._text3d_actor is None:
            self._text3d_actor = getattr(self.uobject, 'text3d_actor', None)
        return self._text3d_actor

    def on_focus(self, focused):
        # An Enter already held down isn't a new press
        self._prev_ctrl_enter_down = self._prev_shift_enter_down = True
        self._watch_relayout = False
        self._pending_reveal = None
        actor = self._actor()
        if self.renderer is not None and actor is not None:
            if focused:
                # Show the formula instead of its result, once the click
                # that focused us has placed its caret (next tick)
                if self.renderer.shows_formula_result(actor):
                    self._pending_reveal = self._reveal_formula
            else:
                self.renderer.show_result(actor)
        self.uobject.SetActorTickEnabled(focused)

    def _reveal_formula(self):
        actor = self._actor()
        if self.renderer.show_code(actor):
            self._caret_to_end()

    def _poll_click(self):
        pass    # clicks place the caret

    def _is_target_focused(self):
        from actors.pyactor_global_click import PyActorGlobalClick
        return PyActorGlobalClick.get_focused_actor() is self._actor()

    # ---- Running ----

    def _run_code(self, trigger='?'):
        actor = self._actor()
        if self.renderer is None or getattr(actor, 'cell_data', None) is None:
            PyActorText3DExecutor._run_code(self, trigger)
            return
        self.renderer.sync_cell_code(actor)
        self.before = self._state()
        caret = self._snapshot_caret()
        data = self.renderer.run_cell(actor)
        self.after = self._state()
        self.last_code = data.code
        self.last_result, self.last_error = data.result, data.error
        if data.code.startswith('='):
            # A formula is committed like in a spreadsheet: leave the cell,
            # which then shows the result
            from actors.pyactor_text3d import PyActorText3D
            if PyActorText3D._get_focused() is actor:
                PyActorText3D._unfocus()
            return
        self._restore_caret(caret)
        self._arm_relayout_watch(caret is not None)


# ---- Formulas outside a table ----

def table_renderers():
    """Renderers of the tables in the world (with editable cells)."""
    from actors.pyactor_text3d import PyActorText3D
    renderers = []
    for actor, renderer in list(PyActorText3D._watched_renderer.items()):
        if any(r is renderer for r in renderers):
            continue
        if getattr(renderer, '_last_table', None) is None:
            continue
        if PyActorText3D._actor_alive(actor):
            renderers.append(renderer)
    return renderers


def _distance_to_box(point, low, high):
    d = [max(lo - p, 0.0, p - hi) for p, lo, hi in
         ((point.x, low.x, high.x), (point.y, low.y, high.y),
          (point.z, low.z, high.z))]
    return math.sqrt(sum(x * x for x in d))


def nearest_renderer(actor, reach=REACH):
    """Renderer of the table nearest *actor*, if one is within *reach*."""
    try:
        location = actor.get_actor_location()
    except Exception:
        return None
    best = None
    for renderer in table_renderers():
        try:
            bounds = renderer.get_bounds()
        except Exception:
            continue    # destroyed actors
        if bounds is None:
            continue
        distance = _distance_to_box(location, *bounds)
        if distance <= reach and (best is None or distance < best[0]):
            best = distance, renderer
    return best[1] if best else None


def nearby_cell_values(actor, code):
    """{name: value} of the cells *code* names, from the nearest table, so
    Python typed near a table can use B3, B3𝒟... Empty when there is none."""
    from ue_math.nd_table.ndtable import _REF_RE
    if not _REF_RE.search(code):
        return {}
    renderer = nearest_renderer(actor)
    if renderer is None:
        return {}
    table = renderer._last_table
    values = {}
    for name, index in table.refs_in(code).items():
        try:
            values[name] = table[index]
        except Exception:
            pass    # failed cell: the code gets a NameError
    return values


def evaluate_formula(table, code):
    """(result, error text) of formula *code* ('=B3*2') against *table*,
    which is left unchanged."""
    if table is None:
        return None, 'no table within reach'
    try:
        return table._run_formula(None, code.strip()[1:]), None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def formula_display(result, error):
    """What a formula shows: its value, or a spreadsheet-style error."""
    if error is not None:
        return '#NO TABLE' if error == 'no table within reach' else '#ERROR'
    return '' if result is None else str(result)


# Executors showing the result of a loose formula, refreshed with their table
_LOOSE = []


def _text_of(actor):
    t3d = actor.get_actor_component(PyActorText3DExecutor.TEXT_COMPONENT_NAME)
    return t3d, (str(t3d.Text or '') if t3d is not None else '')


def run_loose_formula(executor, code):
    """Evaluate formula *code* typed into a free executor against the nearest
    table and show the value. Clicking the text shows the formula again."""
    from actors.pyactor_text3d import PyActorText3D
    actor = executor._text3d_actor
    renderer = nearest_renderer(actor)
    table = renderer._last_table if renderer is not None else None
    previous = getattr(executor, 'after', None)
    result, error = evaluate_formula(table, code)

    executor.table_renderer = renderer
    executor._loose_formula = code
    executor.before = CellState(
        code, previous.result if previous else None,
        previous.error if previous else None)
    executor.after = CellState(code, result, error)
    executor.last_code, executor.last_result = code, result
    executor.last_error = error
    if error:
        ue.log_warning(f'{code}: {error}')
    else:
        ue.log(f'{code} = {result!r}')

    if PyActorText3D._get_focused() is actor:
        PyActorText3D._unfocus()
    _show_loose_result(executor)
    if renderer is not None and not any(e is executor for e in _LOOSE):
        _LOOSE.append(executor)


def _show_loose_result(executor):
    t3d, _ = _text_of(executor._text3d_actor)
    shown = formula_display(executor.after.result, executor.after.error)
    t3d.Text = shown
    executor._loose_shown = shown


def loose_formula_focus(executor, focused):
    """Focus change of an executor that holds a loose formula: show the
    formula while editing, the value otherwise."""
    actor = executor._text3d_actor
    if actor is None:
        return
    _, text = _text_of(actor)
    if focused:
        if text == executor._loose_shown:
            def reveal():
                t3d, _ = _text_of(actor)
                t3d.Text = executor._loose_formula
                executor._caret_to_end()
            executor._pending_reveal = reveal
    elif text == executor._loose_formula:
        _show_loose_result(executor)      # looked at, not changed
    elif text != executor._loose_shown:
        executor._loose_formula = None    # edited: plain text until run
        _forget_loose(executor)


def _forget_loose(executor):
    _LOOSE[:] = [e for e in _LOOSE if e is not executor]


def refresh_loose_formulas(renderer):
    """Recalculate the loose formulas that read *renderer*'s table."""
    from actors.pyactor_text3d import PyActorText3D
    for executor in list(_LOOSE):
        actor = executor._text3d_actor
        if not PyActorText3D._actor_alive(actor) \
                or executor._loose_formula is None:
            _forget_loose(executor)
            continue
        if executor.table_renderer is not renderer \
                or PyActorText3D._get_focused() is actor:
            continue
        try:
            _, text = _text_of(actor)
            if text != executor._loose_shown:
                continue
            result, error = evaluate_formula(renderer._last_table,
                                             executor._loose_formula)
            executor.after = CellState(executor._loose_formula, result, error)
            _show_loose_result(executor)
        except Exception as e:
            ue.log_warning(f'Loose formula refresh failed: {e}')
