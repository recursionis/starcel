"""
Excel / Google Sheets style cell selection on a rendered table.

The selection model and autofill rules are in cell_selection.py (no
Unreal); this module draws them and wires them to the mouse and keyboard
(PyActorText3D's global tick calls mouse_down / drag / mouse_up and hands
keys to the active Sheet).

Mouse
    click                select a cell (it is not edited yet)
    drag                 select a range
    Shift+click          extend the range from the active cell
    Ctrl+click / drag    add another range
    wheel while dragging select into the layers (3D tables): up goes away
                         from you, down comes back; Shift+wheel does it to
                         a selection already made
    double-click         edit the cell, caret where you clicked
    fill handle          the sphere at the range's bottom-right corner: drag
                         it to autofill (Ctrl while letting go swaps copying
                         and counting); drag it back into the range to clear
    right-click          the menu: cut, copy, paste (special), insert and
                         delete rows / columns / layers / cells
                         (context_menu.py)

Keys while cells are selected (the selection has the keyboard; Esc or a
click away from the table gives it back)
    arrows               move; Shift extends; Ctrl jumps to the data's edge
    PageUp / PageDown    the layer in front / behind (3D tables)
    Home, Ctrl+Home, Ctrl+End
    Enter / Shift+Enter  down / up; Tab / Shift+Tab right / left (inside a
                         selected range they walk the range)
    typing               replaces the cell ("enter" mode: Enter, Tab and the
                         arrows then commit and move, Alt+Enter is a new
                         line, Esc cancels)
    F2                   edit the cell (caret at the end; a text editor:
                         Enter is a new line, Ctrl+Enter runs, Esc stops)
    Delete               clear the selected cells; Backspace: clear and type
    Ctrl+C / X / V       copy, cut, paste (tab separated, so other
                         spreadsheets understand it; formulas pasted inside
                         a table have their references moved)
    Ctrl+D / Ctrl+R      fill down / right from the first row / column
    Ctrl+A               select all; Shift+Space the row; Ctrl+Space the
                         column
    Ctrl+S               save the table

More Google Sheets shortcuts (SHORTCUTS below; Ctrl+/ logs them).

Leaving a cell you changed runs it, as a spreadsheet would.
"""
import itertools
import time

import numpy as np

import unreal_engine as ue
from unreal_engine import FVector, FLinearColor

from .cell_image import CellImage
from .cell_selection import (NUMBER_FORMATS, Range, Selection, autofill,
                             fill_target, fill_with, line_mover, move_keys,
                             now_cell, now_text, paste_cells, parse_tsv,
                             restructure, to_tsv)

BLUE = (0.02, 0.25, 0.9)
GREY = (0.15, 0.15, 0.15)
FILL_OPACITY = 0.18
FRAME_OPACITY = 0.9
PREVIEW_OPACITY = 0.6
# How much the frame lines stick out past a gridline (see _thick): the
# gridlines are opaque cylinders on the same cell borders, so a thinner line
# is hidden inside them.
ACTIVE_THICKNESS = 4.0
RANGE_THICKNESS = 2.0
PREVIEW_THICKNESS = 2.0
HANDLE_SIZE = 42.0
HANDLE_HOVER_SCALE = 1.5
HANDLE_PICK = 0.036         # radians around the handle that grab it
MATERIAL = '/Game/Materials/M_Color_Translucent.M_Color_Translucent'

VK_BACK, VK_TAB, VK_RETURN, VK_ESCAPE, VK_SPACE = 0x08, 0x09, 0x0D, 0x1B, 0x20
VK_PRIOR, VK_NEXT, VK_END, VK_HOME = 0x21, 0x22, 0x23, 0x24
VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN = 0x25, 0x26, 0x27, 0x28
VK_DELETE, VK_F2, VK_F4 = 0x2E, 0x71, 0x73
VK_SEMICOLON, VK_SLASH, VK_BACKQUOTE, VK_BACKSLASH = 0xBA, 0xBF, 0xC0, 0xDC
ARROWS = {VK_LEFT: ('right', -1), VK_RIGHT: ('right', 1),
          VK_UP: ('down', -1), VK_DOWN: ('down', 1)}
STYLE_KEYS = {ord('B'): 1, ord('I'): 2, ord('U'): 4}    # Text3D style flags
UNDO_LIMIT = 200

SHORTCUTS = """Table shortcuts (Google Sheets style; cells selected, nothing typed in)
  Arrows / Shift / Ctrl     move / extend / jump to the data's edge
  Home, End                 start / last filled cell of the row
  Ctrl+Home, Ctrl+End       start / last filled cell of the sheet
  PageUp/PageDown, Alt+Up/Down   layer in front / behind (3D tables)
  Enter, Tab (+Shift)       move down / right (up / left)
  F2, double-click          edit the cell; typing replaces it
  Delete                    clear; Backspace clears and types
  Ctrl+Z                    undo; Ctrl+Y, Ctrl+Shift+Z, F4 redo
  Ctrl+C / X / V            copy, cut, paste; Ctrl+Shift+V paste values only
  Ctrl+D / Ctrl+R           fill down / right
  Ctrl+Enter                fill the selection with the active cell
                            (also while typing: the typed text)
  Ctrl+A, Ctrl+Shift+Space  select all; Shift+Space row; Ctrl+Space column
  Ctrl+B / I / U            bold / italic / underline the cells
  Ctrl+Shift+1..6           decimal, time, date, currency, percent, exponent
  Ctrl+\\                    clear formatting
  Ctrl+;  Ctrl+Shift+;      insert date / time (Ctrl+Alt+Shift+; both)
  Ctrl+~                    show all formulas
  Ctrl+S                    save the table
  Ctrl+/                    this list
  Esc                       give the keyboard back"""

_active = None              # the Sheet that has the keyboard
_history = []               # Sheets in the order last clicked, newest last
HISTORY_SIZE = 20
_last_click = (None, None, 0.0)     # renderer, position, time


class _Moved(str):
    """Code of a non-formula cell moved by inserting or deleting rows,
    columns, layers or cells, with the result it had: write() stores it as
    it is instead of running it again (moving doesn't change a value, and
    running could do something, like spawn())."""

    def __new__(cls, code, result, error=None):
        moved = super().__new__(cls, code)
        moved.result, moved.error = result, error
        return moved


def _T():
    from actors.pyactor_text3d import PyActorText3D
    return PyActorText3D


def _vec(a):
    return FVector(float(a[0]), float(a[1]), float(a[2]))


def _arr(v):
    return np.array([v.x, v.y, v.z], float)


# Name of every highlight actor _spawn_mesh made, by id of its wrapper.
# A wrapper can outlive its actor (e.g. across PIE sessions, since Python
# lives on) and then point at whatever UObject reuses that memory, such
# as a level's own cubes; is_valid() still says yes, so check the name too.
_spawned_names = {}


def _is_valid(actor):
    try:
        if actor is None or not actor.is_valid():
            return False
        name = _spawned_names.get(id(actor))
        return name is None or actor.get_name() == name
    except Exception:
        return False


def active(back=None):
    """The Sheet that has the keyboard, or None.

    With *back*, the Sheet of a table clicked before, even after clicking
    away: active(0) the table clicked last, active(-1) the one clicked
    before that, active(-2) the one before, ... None when there is no such
    table (still spawned). Its table is .table, e.g. active(-1).table.
    """
    global _active
    if back is not None:
        _history[:] = [s for s in _history if _alive(s)]
        i = len(_history) - 1 - abs(int(back))
        return _history[i] if i >= 0 else None
    if _active is not None and _active.renderer._last_table is None:
        _active.deactivate()
    return _active


def _alive(sheet):
    """*sheet*'s table is still spawned."""
    r = sheet.renderer
    if r._last_table is None:
        return False
    live_root = getattr(r, '_live_root', None)
    if live_root is None or getattr(r, '_root', None) is None:
        return True             # a table without a root actor
    try:
        return live_root() is not None
    except Exception:
        return False


def _remember(sheet):
    """Note *sheet* as the table clicked last (see active)."""
    if sheet in _history:
        _history.remove(sheet)
    _history.append(sheet)
    del _history[:-HISTORY_SIZE]


def forget(renderer=None):
    """Drop the keyboard-owning selection (of *renderer*, or any) without
    touching its actors: call at end play, when they are going away."""
    global _active, _last_click
    if _active is not None and (renderer is None or _active.renderer is renderer):
        sheet, _active = _active, None
        sheet.shown = sheet.dragging = False
        try:
            from actors.pyactor_global_click import PyActorGlobalClick
            if PyActorGlobalClick.get_keyboard_owner() is sheet:
                PyActorGlobalClick.set_keyboard_owner(None)
        except Exception:
            pass
    if renderer is None or _last_click[0] is renderer:
        _last_click = (None, None, 0.0)
    _history[:] = [s for s in _history
                   if renderer is not None and s.renderer is not renderer]


# ---- Where cells are ----

def _orient(r):
    from .unreal_integration import UnrealAxisPresets
    return [_arr(UnrealAxisPresets.get_orientation_vector(r.orientation_preset, a))
            for a in range(3)]


def _sizes(r, axis):
    """Sizes of the cells along *axis* (None: the table has no such axis)."""
    table = r._last_table
    if axis >= table.ndim:
        return None
    d = (r.cell_width_per_row, r.cell_height_per_column, r.cell_size_per_layer)[axis]
    indices = table.axes[axis].indices
    if table.ndim > 3:      # blocks are laid out by position
        return [d.get(p, r.base_cell_spacing) for p in range(len(indices))]
    return [d.get(i, r.base_cell_spacing) for i in indices]


def _span(r, axis, p0, p1):
    """(start, end) along *axis* of positions p0..p1 from the block's corner."""
    sizes = _sizes(r, axis)
    if sizes is None:
        if axis == 2:       # as deep as the cubes of empty cells
            return 0.0, r.EMPTY_DEPTH + r.EMPTY_MARGIN
        return 0.0, r.get_effective_size(axis, 0)
    start = sum(sizes[:p0])
    return start, start + sum(sizes[p0:p1 + 1])


def _extra(r, pos):
    table = r._last_table
    return tuple(table.axes[a].indices[pos[a]] for a in range(3, table.ndim))


def _block_origin(r, extra):
    off = r.block_offsets.get(tuple(extra))
    loc = r._last_world_location
    if off is None or loc is None:
        return None
    return _arr(loc) + np.array(off, float)


def _pad(pos):
    return tuple(pos[a] if a < len(pos) else 0 for a in range(3))


def cell_box(r, lo, hi):
    """World (min, max) corners of positions lo..hi (one block)."""
    origin = _block_origin(r, _extra(r, lo))
    if origin is None:
        return None
    o = _orient(r)
    lo3, hi3 = _pad(lo), _pad(hi)
    a0, a1 = origin.copy(), origin.copy()
    for a in range(3):
        s, e = _span(r, a, lo3[a], hi3[a])
        a0 += o[a] * s
        a1 += o[a] * e
    return np.minimum(a0, a1), np.maximum(a0, a1)


def _locate(sizes, s):
    """Position along an axis that offset *s* falls in (-1 or len: outside)."""
    if s < 0:
        return -1
    acc = 0.0
    for p, size in enumerate(sizes):
        acc += size
        if s < acc:
            return p
    return len(sizes)


def pos_at_ray(r, origin, direction, keep=None):
    """(distance, position) of the cell a mouse ray points at, the nearest
    one first, or None. With *keep* (a position) only its block and layer
    are tried, and the position is clamped into the table (dragging)."""
    table = r._last_table
    if table is None or r._last_world_location is None:
        return None
    # The table may be moved / turned (its root): work in its layout space
    origin, direction = r.ray_to_layout(origin, direction)
    ndim = table.ndim
    o = _orient(r)
    extras = [_extra(r, keep)] if keep is not None else list(r.block_offsets)
    best = None
    for extra in extras:
        base = _block_origin(r, extra)
        if base is None:
            continue
        if ndim >= 3:
            layers = [keep[2]] if keep is not None else range(len(table.axes[2]))
        else:
            layers = [0]
        for layer in layers:
            s, e = _span(r, 2, layer, layer)
            n = o[2]
            denom = direction @ n
            if abs(denom) < 1e-6:
                continue
            t = ((base + n * (s + e) / 2 - origin) @ n) / denom
            if t <= 0:
                continue
            rel = origin + direction * t - base
            pos, inside = [], True
            for a in range(2):
                if a < ndim:
                    p = _locate(_sizes(r, a), rel @ o[a])
                    count = len(table.axes[a])
                else:
                    s1, e1 = _span(r, a, 0, 0)
                    p, count = (0 if s1 <= rel @ o[a] < e1 else -1), 1
                if keep is not None:
                    p = min(max(p, 0), count - 1)
                elif not 0 <= p < count:
                    inside = False
                if a < ndim:
                    pos.append(p)
            if not inside:
                continue
            if ndim >= 3:
                pos.append(layer)
            pos += [table.axes[a].indices.index(extra[a - 3]) for a in range(3, ndim)]
            if best is None or t < best[0]:
                best = (float(t), tuple(pos))
    return best


def _camera(r):
    """(location, forward, up) of the view in *r*'s layout space, or None."""
    try:
        from unreal_engine_tools import get_world
        from .resize_controller import _camera_axes
        loc, forward, up = _camera_axes(get_world().get_player_controller(0))
    except Exception:
        return None
    return r.to_layout(loc, real=True), r.dir_to_layout(forward), r.dir_to_layout(up)


def screen_axes(r):
    """Which table axis goes right, down and away on screen, and which way:
    {'right': (axis, sign), 'down': ..., 'depth': ..., 'forward': vector}.
    axis is None when the table has no axis for it."""
    ndim = r._last_table.ndim
    o = _orient(r)
    cam = _camera(r)
    if cam is None:         # as if looking at a wall table from the front
        right, down, forward = (np.array([0.0, 1.0, 0.0]),
                                np.array([0.0, 0.0, -1.0]),
                                np.array([1.0, 0.0, 0.0]))
    else:
        _, forward, up = cam
        right, down = np.cross(up, forward), -up
    axes = list(range(min(ndim, 3)))

    def best(v, among):
        a = max(among, key=lambda a: abs(o[a] @ v))
        return a, (1 if o[a] @ v >= 0 else -1)

    out = {'right': (None, 1), 'down': (None, 1), 'depth': (None, 1),
           'forward': forward}
    if len(axes) == 3:
        out['depth'] = best(forward, axes)
        axes.remove(out['depth'][0])
    if len(axes) == 1:
        a = axes[0]
        role = 'right' if abs(o[a] @ right) >= abs(o[a] @ down) else 'down'
        out[role] = best(right if role == 'right' else down, axes)
    elif axes:
        out['right'] = best(right, axes)
        out['down'] = best(down, [a for a in axes if a != out['right'][0]])
    return out


def _thick(r, extra):
    """Thickness of a frame line: the gridline's diameter (its cylinder mesh
    is 100 units across) plus *extra*, so the line shows around it instead
    of being buried in it."""
    try:
        grid = float(r.gridline_thickness) * 100.0
    except Exception:
        grid = 0.0
    return max(grid, 0.0) + extra


def _edges(lo, hi, t):
    """(min, max) of the 12 edges of the box lo..hi, *t* thick."""
    out = []
    for a in range(3):
        b, c = [k for k in range(3) if k != a]
        for vb in (lo[b], hi[b]):
            for vc in (lo[c], hi[c]):
                mn, mx = np.empty(3), np.empty(3)
                mn[a], mx[a] = lo[a] - t / 2, hi[a] + t / 2
                mn[b], mx[b] = vb - t / 2, vb + t / 2
                mn[c], mx[c] = vc - t / 2, vc + t / 2
                out.append((mn, mx))
    return out


def _minus(lo, hi, c):
    """Boxes of positions lo..hi without the cell *c*."""
    if not all(l <= p <= h for p, l, h in zip(c, lo, hi)):
        return [(lo, hi)]
    pieces, lo, hi = [], list(lo), list(hi)
    for a in range(len(c)):
        if lo[a] < c[a]:
            p_hi = list(hi)
            p_hi[a] = c[a] - 1
            pieces.append((tuple(lo), tuple(p_hi)))
        if hi[a] > c[a]:
            p_lo = list(lo)
            p_lo[a] = c[a] + 1
            pieces.append((tuple(p_lo), tuple(hi)))
        lo[a] = hi[a] = c[a]
    return pieces


def _blocks(lo, hi):
    """lo..hi split into one box per 4D+ block."""
    if len(lo) <= 3:
        return [(lo, hi)]
    out = []
    for extra in itertools.product(*(range(l, h + 1) for l, h in zip(lo[3:], hi[3:]))):
        out.append((tuple(lo[:3]) + extra, tuple(hi[:3]) + extra))
    return out


# ---- Drawing ----

class _Boxes:
    """Pool of translucent cubes of one colour."""

    def __init__(self, renderer, colour, opacity):
        self.r = renderer
        self.colour = colour
        self.opacity = opacity
        self.actors = []
        self.used = 0

    def begin(self):
        self.used = 0

    def box(self, lo, hi):
        if self.used < len(self.actors) and not _is_valid(self.actors[self.used]):
            self.actors[self.used] = None
        if self.used == len(self.actors):
            self.actors.append(None)
        if self.actors[self.used] is None:
            self.actors[self.used] = _spawn_mesh(self.r, self.r.cube_mesh,
                                                 self.colour, self.opacity)
        actor = self.actors[self.used]
        if actor is None:
            return
        self.used += 1
        size = np.maximum(hi - lo, 0.5)
        # Turned with the table: attached to its root (see _spawn_mesh)
        actor.set_actor_location(_vec(self.r.to_world((lo + hi) / 2)))
        actor.set_actor_scale(_vec(size / 100.0))
        actor.SetActorHiddenInGame(False)

    def end(self):
        for actor in self.actors[self.used:]:
            if _is_valid(actor):
                actor.SetActorHiddenInGame(True)

    def destroy(self):
        for actor in self.actors:
            if _is_valid(actor):
                try:
                    actor.actor_destroy()
                except Exception:
                    pass
        self.actors = []


def _spawn_mesh(r, mesh_asset, colour, opacity):
    from unreal_engine.classes import StaticMeshActor, Material
    from unreal_engine.enums import EComponentMobility, ECollisionEnabled
    if mesh_asset is None or r.world is None:
        return None
    try:
        actor = r.world.actor_spawn(StaticMeshActor)
        mesh = actor.StaticMeshComponent
        mesh.Mobility = EComponentMobility.Movable
        mesh.SetStaticMesh(mesh_asset)
        mesh.SetCollisionEnabled(ECollisionEnabled.NoCollision)
        mesh.SetCastShadow(False)
        mid = mesh.create_material_instance_dynamic(ue.load_object(Material, MATERIAL))
        mid.set_material_vector_parameter('Color', FLinearColor(*colour, 1.0))
        mid.set_material_scalar_parameter('Opacity', opacity)
        mesh.set_material(0, mid)
        actor.SetActorHiddenInGame(True)
        _spawned_names[id(actor)] = actor.get_name()
        adopt = getattr(r, 'adopt', None)
        if adopt is not None:
            adopt(actor)        # moves and turns with the table
        return actor
    except Exception as e:
        ue.log_warning(f"Cell selection: highlight not spawned: {e!r}")
        return None


# ---- The sheet ----

class Sheet:
    """Selection of one table (renderer.sheet_selection)."""

    def __init__(self, renderer):
        self.renderer = renderer
        self.table = renderer._last_table
        self.sel = Selection(self._shape())
        self.edit = None            # the cell being typed in, see begin_edit
        self.dragging = False       # selecting with the mouse
        self.shown = False
        self._fill = _Boxes(renderer, BLUE, FILL_OPACITY)
        self._frame = _Boxes(renderer, BLUE, FRAME_OPACITY)
        self.handle = FillHandle(self)
        self._clip = None
        # Undo / redo: entries {'codes': {position: (before, after)},
        # 'formats': {index: (before, after)}, 'styles': {index: ...}}
        self._undo = []
        self._redo = []
        self._recorded = 0          # entries ever added (see on_edit_key)

    # -- positions --

    def _shape(self):
        return tuple(len(a) for a in self.renderer._last_table.axes)

    def index(self, pos):
        return tuple(ax.indices[p] for ax, p in zip(self.renderer._last_table.axes, pos))

    def pos(self, index):
        return tuple(ax.indices.index(i) for ax, i in
                     zip(self.renderer._last_table.axes, index))

    def code_at(self, pos):
        """A cell's code; for a picture cell its CellImage (a str: its path),
        so moving, undoing and redoing take the picture along."""
        try:
            table = self.renderer._last_table
            index = self.index(pos)
            code = table.get_code(index) or ''
            cell = (table.cells or {}).get(index)
            value = getattr(cell, 'raw_value', None)
            if isinstance(value, CellImage) and code == str(value):
                return value
            return code
        except Exception:
            return ''

    def filled(self, pos):
        return bool(self.code_at(pos).strip())

    @property
    def position_label(self):
        return self.renderer._last_table.position_label(self.index(self.sel.active))

    # -- shown / keyboard --

    def activate(self):
        global _active
        if _active is not self:
            if _active is not None:
                _active.deactivate()
            _active = self
        _remember(self)
        from actors.pyactor_global_click import PyActorGlobalClick
        PyActorGlobalClick.set_keyboard_owner(self)
        PyActorGlobalClick.add_unfocus_handler(_on_unfocus)
        self.shown = True
        self.redraw()

    def deactivate(self):
        global _active
        if _active is self:
            _active = None
            from actors.pyactor_global_click import PyActorGlobalClick
            if PyActorGlobalClick.get_keyboard_owner() is self:
                PyActorGlobalClick.set_keyboard_owner(None)
        self.shown = False
        self.dragging = False
        self.redraw()

    def destroy(self):
        self.deactivate()
        self._fill.destroy()
        self._frame.destroy()
        self.handle.destroy()

    def layout_changed(self):
        table = self.renderer._last_table
        if table is not self.table:
            self.table = table
            self.sel = Selection(self._shape())
            self.edit = None
            self._clip = None
            self._undo, self._redo = [], []
        else:
            self.sel.reshape(self._shape())
        if self.shown:
            self.redraw()

    def redraw(self):
        self._fill.begin()
        self._frame.begin()
        if self.shown and self.renderer._last_table is not None:
            try:
                self._draw()
            except Exception as e:
                ue.log_warning(f"Cell selection: not drawn: {e!r}")
        self._fill.end()
        self._frame.end()
        self.handle.update()

    def _draw(self):
        r, sel = self.renderer, self.sel
        multi = not sel.is_single
        for rng in sel.ranges:
            if multi:
                for lo, hi in _minus(rng.lo, rng.hi, sel.active):
                    for blo, bhi in _blocks(lo, hi):
                        box = cell_box(r, blo, bhi)
                        if box is not None:
                            self._fill.box(*box)
            if multi:
                for blo, bhi in _blocks(rng.lo, rng.hi):
                    box = cell_box(r, blo, bhi)
                    if box is not None:
                        for edge in _edges(*box, _thick(r, RANGE_THICKNESS)):
                            self._frame.box(*edge)
        box = cell_box(r, sel.active, sel.active)
        if box is not None:
            for edge in _edges(*box, _thick(r, ACTIVE_THICKNESS)):
                self._frame.box(*edge)

    def changed(self):
        self.redraw()

    # -- editing --

    def begin_edit(self, mode, text=None, hit=None):
        """Type into the active cell: *mode* 'enter' (typing replaced it:
        Enter / Tab / arrows commit and move) or 'edit' (F2, double-click:
        a text editor). *text* replaces what is in it; *hit* places the
        caret where the cell was clicked."""
        T = _T()
        r = self.renderer
        index = self.index(self.sel.active)
        actor = r.open_cell(index)
        if actor is None:
            return False
        self.edit = dict(actor=actor, index=index, mode=mode, keep=False,
                         code=r._last_table.get_code(index),
                         runs=r.run_counts.get(index, 0))
        if text is not None:
            component, _ = r._cell_text(actor)
            component.Text = text
        T._set_focused_actor(actor)
        r._refresh_world_location()
        r._layout()
        if hit is not None and getattr(hit, 'actor', None) is not None \
                and hit.actor == actor:
            T._position_cursor(actor, hit, extend=False, click_count=1)
        else:
            T.focus_at_end(actor)
        self.redraw()
        return True

    def begin_typing(self):
        return self.begin_edit('enter', text='')

    def commit(self):
        """Run the cell being typed in and stop typing."""
        e = self.edit
        if e is None:
            return
        try:
            self.renderer.run_cell(e['actor'])
        except Exception as ex:
            ue.log_warning(f"Cell selection: {ex!r}")
        _T()._unfocus()

    def cancel_edit(self):
        """Esc while typing over a cell: put back what it showed."""
        e = self.edit
        r = self.renderer
        try:
            component, _ = r._cell_text(e['actor'])
            component.Text = r._shown_text.get(e['index'], '')
        except Exception:
            pass
        e['keep'] = True
        _T()._unfocus()

    def finished_edit(self, actor):
        """The cell lost the keyboard focus (any way): run it when it was
        changed and not run already."""
        e = self.edit
        if e is None or e['actor'] is not actor:
            return
        self.edit = None
        r = self.renderer
        if not e['keep']:
            try:
                r.sync_cell_code(actor)
                if (r.run_counts.get(e['index'], 0) == e['runs']
                        and r._last_table.get_code(e['index']) != e['code']):
                    r.run_cell(actor)
            except Exception as ex:
                ue.log_warning(f"Cell selection: {ex!r}")
        try:
            new = r._last_table.get_code(e['index']) or ''
            if new != (e['code'] or ''):
                self._record(codes={self.pos(e['index']): (e['code'] or '', new)})
            r.restyle(e['index'])
        except Exception as ex:
            ue.log_warning(f"Cell selection: undo not recorded: {ex!r}")
        self.redraw()

    # -- undo / redo --

    def _record(self, codes=None, formats=None, styles=None, merge=False):
        """Remember a change ({key: (before, after)}) for Ctrl+Z; *merge*
        adds it to the last one (one Ctrl+Z undoes both)."""
        entry = {'codes': dict(codes or {}), 'formats': dict(formats or {}),
                 'styles': dict(styles or {})}
        if not any(entry.values()):
            return
        self._redo = []
        if merge and self._undo:
            last = self._undo[-1]
            for kind, changes in entry.items():
                for key, (before, after) in changes.items():
                    old = last[kind].get(key)
                    last[kind][key] = (before if old is None else old[0], after)
            return
        self._undo.append(entry)
        self._recorded += 1
        del self._undo[:-UNDO_LIMIT]

    def undo(self):
        self._step(self._undo, self._redo, 0)

    def redo(self):
        self._step(self._redo, self._undo, 1)

    def _step(self, source, dest, which):
        if not source:
            ue.log('Nothing to ' + ('undo' if which == 0 else 'redo'))
            return
        entry = source.pop()
        dest.append(entry)
        shape = self.sel.shape
        if entry['formats']:
            self._apply_formats({i: v[which] for i, v in entry['formats'].items()})
        if entry['styles']:
            self._apply_styles({i: v[which] for i, v in entry['styles'].items()})
        codes = {p: v[which] for p, v in entry['codes'].items()
                 if all(0 <= a < n for a, n in zip(p, shape))}
        self.write(codes, record=False)
        # Select what changed, like a spreadsheet
        touched = list(codes)
        for index in list(entry['formats']) + list(entry['styles']):
            try:
                touched.append(self.pos(index))
            except ValueError:
                pass
        if touched:
            lo = tuple(min(p[a] for p in touched) for a in range(len(shape)))
            hi = tuple(max(p[a] for p in touched) for a in range(len(shape)))
            self.sel.select_range(Range(lo, hi), active=lo)
        self.changed()

    # -- formats --

    def _apply_formats(self, formats):
        """{index: number format or None}, shown at once."""
        r = self.renderer
        for index, fmt in formats.items():
            if fmt:
                r.cell_formats[index] = fmt
                if self.filled(self.pos(index)):
                    r._showing_code.discard(index)      # show the result
            else:
                r.cell_formats.pop(index, None)
        r.refresh_results()
        r.recompute_layout()

    def _apply_styles(self, styles):
        """{index: style flags}, shown at once."""
        r = self.renderer
        for index, flags in styles.items():
            if flags:
                r.cell_styles[index] = flags
            else:
                r.cell_styles.pop(index, None)
            r.restyle(index, force=True)
        r.recompute_layout()

    def _selected_indices(self):
        return [self.index(p) for p in self.sel.cells()]

    def set_format(self, fmt, merge=False):
        """Ctrl+Shift+1..6: number format of the selected cells (None:
        none)."""
        r = self.renderer
        changes = {}
        for index in self._selected_indices():
            before = r.cell_formats.get(index)
            if before != fmt:
                changes[index] = (before, fmt)
        self._record(formats=changes, merge=merge)
        self._apply_formats({i: v[1] for i, v in changes.items()})

    def toggle_style(self, flag):
        """Ctrl+B / I / U: on for every selected cell, or off when all of
        them have it."""
        r = self.renderer
        indices = self._selected_indices()
        on = not all(r.cell_styles.get(i, 0) & flag for i in indices)
        changes = {}
        for index in indices:
            before = r.cell_styles.get(index, 0)
            after = before | flag if on else before & ~flag
            if after != before:
                changes[index] = (before, after)
        self._record(styles=changes)
        self._apply_styles({i: v[1] for i, v in changes.items()})

    def clear_formatting(self):
        """Ctrl+\\: number formats and styles off."""
        r = self.renderer
        indices = self._selected_indices()
        formats = {i: (r.cell_formats[i], None) for i in indices if i in r.cell_formats}
        styles = {i: (r.cell_styles[i], 0) for i in indices if r.cell_styles.get(i)}
        self._record(formats=formats, styles=styles)
        if formats:
            self._apply_formats({i: None for i in formats})
        if styles:
            self._apply_styles({i: 0 for i in styles})

    def insert_now(self, kind):
        """Ctrl+; (date), Ctrl+Shift+; (time), Ctrl+Alt+Shift+; (both): a
        serial number in the active cell, formatted as one."""
        code, fmt = now_cell(kind)
        active = self.sel.active
        index = self.index(active)
        before = self.renderer.cell_formats.get(index)
        self._record(formats={index: (before, fmt)} if before != fmt else None,
                     codes={active: (self.code_at(active), code)})
        self.renderer.cell_formats[index] = fmt
        self.write({active: code}, record=False)
        self.changed()

    def toggle_formulas(self):
        """Ctrl+~: every formula cell shows its formula (again: results)."""
        r = self.renderer
        r.show_formulas = not r.show_formulas
        r.refresh_results()
        r.recompute_layout()
        ue.log('Showing formulas' if r.show_formulas else 'Showing results')

    # -- writing cells --

    def write(self, codes, record=True, merge=False):
        """Put code into cells ({position: code}, '' clears) and run them.
        Ctrl+Z undoes it unless *record* is False; *merge*: together with
        the change before (see _record)."""
        if not codes:
            return
        if record:
            self._record(codes={p: (self.code_at(p), c) for p, c in codes.items()
                                if self.code_at(p) != c}, merge=merge)
        from .ndtable import CodeResult
        T = _T()
        r = self.renderer
        table = r._last_table
        focused = T._get_focused()
        for pos, code in codes.items():
            index = self.index(pos)
            actor = r._actor_by_index.get(index)
            if focused is not None and actor is not None and actor is focused:
                T._unfocus()
                focused = None
            if isinstance(code, CellImage) and r.set_picture(index, code):
                continue
            if actor is not None and r.is_picture(actor):
                r.drop_cell(index)      # text (or nothing) takes the picture's place
                table[index] = CodeResult('')
                actor = None
            if actor is None:
                if not code:
                    if index in (table.cells or {}):
                        table[index] = CodeResult('')
                    continue
                actor = r.open_cell(index)
                if actor is None:
                    continue
            if focused is not None and actor is focused:
                T._unfocus()
                focused = None
            try:
                component, _ = r._cell_text(actor)
                if isinstance(code, _Moved):
                    # Moved as it is, with its result: not run again
                    table[index] = CodeResult(str(code), code.result, code.error)
                    shown = r._display_text(table, index)
                    shown = str(code) if shown is None else shown
                    component.Text = shown
                    r._shown_text[index] = shown
                    r._showing_code.discard(index)
                else:
                    component.Text = str(code)
                    r.run_cell(actor, refresh=False)
                r.restyle(index)
            except Exception as e:
                ue.log_warning(f"Cell selection: {table.position_label(index)}: {e!r}")
        r.refresh_results()
        r.recompute_layout()

    # -- keys --

    def on_key(self, vk, ctrl, shift, alt):
        """A key while cells are selected and nothing is typed in. True
        when used; False: it may type (and replace the active cell)."""
        sel = self.sel
        nav = screen_axes(self.renderer)
        if vk in (VK_UP, VK_DOWN) and alt and not ctrl and not shift:
            vk = VK_PRIOR if vk == VK_UP else VK_NEXT       # next / previous sheet
            alt = False
        if vk in ARROWS and not alt:
            self.arrow(vk, shift, ctrl, nav)
            return True
        if vk == VK_SEMICOLON and ctrl and alt and shift:
            self.insert_now('datetime')
            return True
        if vk == VK_END and not ctrl and not alt:
            self._end_of_row(nav, shift)
            return True
        if vk == VK_F4 and not ctrl and not alt and not shift:
            self.redo()
            return True
        if vk == VK_RETURN and ctrl and not alt and not shift:
            active = sel.active
            self.write(fill_with(self.code_at(active), active,
                                 [p for p in sel.cells() if p != active]))
            self.changed()
            return True
        if vk in (VK_PRIOR, VK_NEXT) and not alt:
            axis, sign = nav['depth']
            if axis is not None:
                step = (-1 if vk == VK_PRIOR else 1) * sign
                sel.move(axis, step, extend=shift, filled=self.filled if ctrl else None)
                self.changed()
            return True
        if vk == VK_HOME and not alt:
            self._home(nav, ctrl, shift)
            return True
        if vk == VK_END and ctrl and not alt:
            self._end(nav, shift)
            return True
        if vk == VK_RETURN and not ctrl and not alt:
            self.step_enter(-1 if shift else 1, nav)
            return True
        if vk == VK_TAB and not ctrl and not alt:
            self.step_tab(-1 if shift else 1, nav)
            return True
        if vk == VK_ESCAPE:
            self.deactivate()
            return True
        if vk == VK_DELETE:
            self.write({p: '' for p in sel.cells()
                        if self.filled(p)
                        or self.index(p) in self.renderer._actor_by_index})
            return True
        if vk == VK_BACK:
            self.begin_edit('enter', text='')
            return True
        if vk == VK_F2:
            self.begin_edit('edit')
            return True
        if vk == VK_SPACE and (ctrl or shift) and not alt:
            if ctrl and shift:
                sel.select_all()
            else:
                axis = nav['right' if shift else 'down'][0]
                if axis is not None:
                    sel.select_lines([axis])
            self.changed()
            return True
        if ctrl and not alt:
            if vk == ord('A'):
                sel.select_all()
                self.changed()
            elif vk == ord('C'):
                self.copy()
            elif vk == ord('X'):
                self.copy(cut=True)
            elif vk == ord('V'):
                self.paste(nav, values_only=shift)
            elif vk == ord('Z'):
                self.redo() if shift else self.undo()
            elif vk == ord('Y'):
                self.redo()
            elif vk in STYLE_KEYS and not shift:
                self.toggle_style(STYLE_KEYS[vk])
            elif shift and ord('1') <= vk <= ord('6'):
                self.set_format(NUMBER_FORMATS[vk - ord('1')])
            elif vk == VK_BACKSLASH and not shift:
                self.clear_formatting()
            elif vk == VK_SEMICOLON:
                self.insert_now('time' if shift else 'date')
            elif vk == VK_BACKQUOTE:
                self.toggle_formulas()
            elif vk == VK_SLASH:
                ue.log(SHORTCUTS)
            elif vk == ord('D'):
                self.fill_toward(nav['down'])
            elif vk == ord('R'):
                self.fill_toward(nav['right'])
            elif vk == ord('S'):
                try:
                    self.renderer.save()
                except Exception as e:
                    ue.log_warning(f"Table not saved: {e}")
            return True
        return False

    def on_edit_key(self, vk, ctrl, shift, alt):
        """A key while a cell started from the selection is typed in. True
        when used (the text editor doesn't get it)."""
        e = self.edit
        if e is None or _T()._get_focused() is not e['actor']:
            return False
        if vk == VK_ESCAPE:
            if e['mode'] == 'enter':
                self.cancel_edit()
            else:
                e['keep'] = True        # keep the text, run nothing
                _T()._unfocus()
            return True
        if vk == VK_SEMICOLON and ctrl:
            kind = 'datetime' if alt and shift else 'time' if shift else 'date'
            if alt and not shift:
                return False            # AltGr+; may type a character
            for c in now_text(kind):
                _T()._handle_typed_char(c)
            return True
        if (vk == VK_RETURN and ctrl and not alt and not shift
                and not self.sel.is_single
                and e['index'] == self.index(self.sel.active)):
            # Ctrl+Enter: what was typed goes in every selected cell
            r = self.renderer
            active = self.sel.active
            r.sync_cell_code(e['actor'])
            code = r._last_table.get_code(e['index']) or ''
            n = self._recorded
            self.commit()
            self.write(fill_with(code, active, [p for p in self.sel.cells() if p != active]),
                       merge=self._recorded > n)
            self.changed()
            return True
        if vk == ord('Z') and ctrl and not alt and not shift and e['mode'] == 'enter':
            self.cancel_edit()
            return True
        if e['mode'] != 'enter' or ctrl:
            return False
        nav = None
        if vk == VK_RETURN:
            if alt:
                _T()._handle_typed_char('\n')
                return True
            if shift:
                return False            # the executor's run chord
            self.commit()
            self.step_enter(1)
            return True
        if alt:
            return False
        if vk == VK_TAB:
            self.commit()
            self.step_tab(-1 if shift else 1)
            return True
        if vk in ARROWS:
            self.commit()
            self.arrow(vk, shift, False, nav)
            return True
        return False

    def arrow(self, vk, shift, ctrl, nav=None):
        nav = nav or screen_axes(self.renderer)
        role, step = ARROWS[vk]
        axis, sign = nav[role]
        if axis is None:
            return
        self.sel.move(axis, step * sign, extend=shift,
                      filled=self.filled if ctrl else None)
        self.changed()

    def step_enter(self, step, nav=None):
        nav = nav or screen_axes(self.renderer)
        (major, ms), (minor, ns) = nav['down'], nav['right']
        if major is None:
            (major, ms), minor = (minor, ns), None
        if major is None:
            return
        if not self.sel.cycle(major, ms, minor, ns, step):
            self.sel.move(major, ms * step)
        self.changed()

    def step_tab(self, step, nav=None):
        nav = nav or screen_axes(self.renderer)
        (major, ms), (minor, ns) = nav['right'], nav['down']
        if major is None:
            (major, ms), minor = (minor, ns), None
        if major is None:
            return
        if not self.sel.cycle(major, ms, minor, ns, step):
            self.sel.move(major, ms * step)
        self.changed()

    def _home(self, nav, ctrl, shift):
        start = self.sel.corner if shift else self.sel.active
        pos = list(start)
        for role in (('right', 'down') if ctrl else ('right',)):
            axis, sign = nav[role]
            if axis is not None:
                pos[axis] = 0 if sign > 0 else self.sel.shape[axis] - 1
        self.sel.move_to(tuple(pos), extend=shift)
        self.changed()

    def _end_of_row(self, nav, shift):
        """End: the last cell of the row holding anything (the row's end
        when none does)."""
        axis, sign = nav['right']
        if axis is None:
            return
        start = self.sel.corner if shift else self.sel.active
        n = self.sel.shape[axis]
        order = range(n - 1, -1, -1) if sign > 0 else range(n)
        pos = list(start)
        pos[axis] = n - 1 if sign > 0 else 0
        for p in order:
            probe = list(start)
            probe[axis] = p
            if self.filled(tuple(probe)):
                pos[axis] = p
                break
        self.sel.move_to(tuple(pos), extend=shift)
        self.changed()

    def _end(self, nav, shift):
        """Ctrl+End: the last cell holding anything, in this layer / block."""
        start = self.sel.corner if shift else self.sel.active
        roles = [nav[k] for k in ('right', 'down') if nav[k][0] is not None]
        moving = {axis for axis, _ in roles}
        used = []
        for index in list((self.renderer._last_table.cells or {}).keys()):
            try:
                p = self.pos(index)
            except ValueError:
                continue
            if any(p[a] != start[a] for a in range(len(p)) if a not in moving):
                continue
            if self.filled(p):
                used.append(p)
        if not used:
            return
        pos = list(start)
        for axis, sign in roles:
            values = [p[axis] for p in used]
            pos[axis] = max(values) if sign > 0 else min(values)
        self.sel.move_to(tuple(pos), extend=shift)
        self.changed()

    # -- clipboard, fill --

    def _grid(self, rng, nav, text_of):
        """Rows (screen down) of cells (screen right) of *rng* in the layer
        and block of the active cell."""
        def line(role):
            axis, sign = nav[role]
            if axis is None:
                return None, [None]
            ps = list(range(rng.lo[axis], rng.hi[axis] + 1))
            return axis, ps if sign > 0 else ps[::-1]
        down, rows = line('down')
        right, cols = line('right')
        rows_out = []
        base = [min(max(a, l), h) for a, l, h in zip(self.sel.active, rng.lo, rng.hi)]
        for rp in rows:
            row = []
            for cp in cols:
                pos = list(base)
                if down is not None:
                    pos[down] = rp
                if right is not None:
                    pos[right] = cp
                row.append(text_of(tuple(pos)))
            rows_out.append(row)
        return rows_out

    def copy(self, cut=False):
        r = self.renderer
        table = r._last_table
        rng = self.sel.last
        cells = {tuple(p - l for p, l in zip(pos, rng.lo)): self.code_at(pos)
                 for pos in rng.cells()}

        def shown(pos):
            text = r._display_text(table, self.index(pos))
            return '' if text is None else text

        text = to_tsv(self._grid(rng, screen_axes(r), shown))
        _T()._clipboard_set_text(text)
        formats = {}            # for Paste special > Format only
        for pos in rng.cells():
            index = self.index(pos)
            fmt, style = r.cell_formats.get(index), r.cell_styles.get(index, 0)
            if fmt or style:
                formats[tuple(p - l for p, l in zip(pos, rng.lo))] = (fmt, style)
        self._clip = dict(cells=cells, shape=rng.shape, lo=rng.lo, hi=rng.hi,
                          text=text, cut=cut, table=table, formats=formats)
        ue.log(f"{'Cut' if cut else 'Copied'} {rng.size} cell(s)")

    def paste(self, nav, values_only=False):
        """Ctrl+V; Ctrl+Shift+V (*values_only*): what the copied cells
        showed, not their formulas."""
        text = _T()._clipboard_get_text() or ''
        clip = self._clip
        target = self.sel.last
        norm = lambda s: s.replace('\r\n', '\n').rstrip('\n')
        if (clip is not None and clip['table'] is self.renderer._last_table
                and norm(text) == norm(clip['text']) and not values_only):
            writes = paste_cells(clip['cells'], clip['shape'], target, self.sel.shape,
                                 None if clip['cut'] else clip['lo'])
            pasted = list(writes)
            if clip['cut']:
                for pos in Range(clip['lo'], clip['hi']).cells():
                    writes.setdefault(pos, '')
                self._clip = None
        else:
            if not text:
                return
            rows = parse_tsv(text)
            cells, shape = {}, [1] * len(self.sel.shape)
            (down, ds), (right, rs) = nav['down'], nav['right']
            if down is None:
                rows = [[c for row in rows for c in row]]
            if right is None:
                rows = [[c] for row in rows for c in row]
            n_rows = len(rows)
            n_cols = max(len(row) for row in rows)
            if down is not None:
                shape[down] = n_rows
            if right is not None:
                shape[right] = n_cols
            for i, row in enumerate(rows):
                for j, code in enumerate(row):
                    off = [0] * len(shape)
                    if down is not None:
                        off[down] = i if ds > 0 else n_rows - 1 - i
                    if right is not None:
                        off[right] = j if rs > 0 else n_cols - 1 - j
                    cells[tuple(off)] = code
            writes = paste_cells(cells, tuple(shape), target, self.sel.shape)
            pasted = list(writes)
        self.write(writes)
        if pasted:
            lo = tuple(min(p[a] for p in pasted) for a in range(len(target.lo)))
            hi = tuple(max(p[a] for p in pasted) for a in range(len(target.lo)))
            if Range(lo, hi).contains(target.lo):
                self.sel.select_range(Range(lo, hi), active=self.sel.active)
        self.changed()

    def fill_toward(self, role):
        """Ctrl+D / Ctrl+R: copy the first row / column of the selection
        over the rest (one cell: copy the one above / to the left)."""
        axis, sign = role
        if axis is None:
            return
        rng = self.sel.last
        first = rng.lo[axis] if sign > 0 else rng.hi[axis]
        if rng.lo[axis] == rng.hi[axis]:
            src = first - sign
            if not 0 <= src < self.sel.shape[axis]:
                return
            source = rng.with_axis(axis, src)
            target = rng.with_axis(axis, min(src, first), max(src, first))
        else:
            source, target = rng.with_axis(axis, first), rng
        self.write(autofill(source, target, axis, self.code_at, copy=True))
        self.changed()

    def paste_format(self):
        """Paste special > Format only: the number formats and styles of
        the copied cells, not what is in them."""
        clip = self._clip
        if clip is None:
            return
        r = self.renderer
        # Every copied cell, so cells copied without a format clear it
        offsets = {off: clip['formats'].get(off, (None, 0)) for off in clip['cells']}
        target = paste_cells(offsets, clip['shape'], self.sel.last, self.sel.shape)
        formats, styles = {}, {}
        for pos, (fmt, style) in target.items():
            index = self.index(pos)
            if r.cell_formats.get(index) != fmt:
                formats[index] = (r.cell_formats.get(index), fmt)
            if r.cell_styles.get(index, 0) != style:
                styles[index] = (r.cell_styles.get(index, 0), style)
        self._record(formats=formats, styles=styles)
        if formats:
            self._apply_formats({i: v[1] for i, v in formats.items()})
        if styles:
            self._apply_styles({i: v[1] for i, v in styles.items()})
        self.changed()

    # -- inserting / deleting (the right-click menu, context_menu.py) --

    def insert_lines(self, axis, after=False):
        """Insert as many rows (axis 0) / columns (1) / layers (2) as are
        selected, before the selection (*after*: after it). A table without
        that axis gets it, two long: its cells first, a new line behind
        (a 2D table becomes 3D, its cells layer 𝒜, a new layer ℬ)."""
        if axis >= len(self.sel.shape):
            self.add_axes(axis + 1)
            return
        rng = self.sel.last
        at = rng.hi[axis] + 1 if after else rng.lo[axis]
        self.restructure(axis, at, rng.hi[axis] - rng.lo[axis] + 1)

    def add_axes(self, ndim):
        """Insert layer behind on a 1D / 2D table: give it axes up to
        *ndim*, the last one two long (the cells, then an empty line), and
        draw it again. Ctrl+Z can't undo it (nor what came before)."""
        r = self.renderer
        table = r._last_table
        if table is None or table.cells is None or hasattr(table, '_zarr_arr'):
            ue.log_warning("Table: can't add layers to this table")
            return False
        rng, active = self.sel.last, self.sel.active
        new = []
        while table.ndim < ndim:
            table.add_dimension()
            new.append(table.axes[-1].indices[0])
        table.add_layer() if ndim == 3 else table.add_column()
        pad = tuple(new)

        def rekey(d):
            return {tuple(i) + pad: v for i, v in d.items()}
        for index in list(r._actor_by_index):       # spawned again below
            r.drop_cell(index)
        r.cell_formats = rekey(r.cell_formats)
        r.cell_styles = rekey(r.cell_styles)
        r.run_counts = rekey(r.run_counts)
        r.render_table(table, r._last_world_location,
                       r._last_render_gridlines, r._last_render_text)
        # Positions changed length: old undo entries no longer apply
        self._undo, self._redo = [], []
        self._clip = None
        self.sel = Selection(self._shape())
        zeros = (0,) * len(new)
        self.sel.select_range(Range(rng.lo + zeros, rng.hi + zeros),
                              active=active + zeros)
        ue.log(f"Table: now {table.ndim}D, {' x '.join(map(str, table.shape))}")
        self.changed()
        return True

    def delete_lines(self, axis):
        rng = self.sel.last
        self.restructure(axis, rng.lo[axis], -(rng.hi[axis] - rng.lo[axis] + 1))

    def _band(self, axis):
        rng = self.sel.last
        return {a: (rng.lo[a], rng.hi[a]) for a in range(len(rng.lo)) if a != axis}

    def insert_cells(self, axis):
        """Insert cells and shift right (axis 1) / down (axis 0)."""
        rng = self.sel.last
        self.restructure(axis, rng.lo[axis], rng.hi[axis] - rng.lo[axis] + 1,
                         self._band(axis))

    def delete_cells(self, axis):
        """Delete cells and shift left (axis 1) / up (axis 0)."""
        rng = self.sel.last
        self.restructure(axis, rng.lo[axis], -(rng.hi[axis] - rng.lo[axis] + 1),
                         self._band(axis))

    def restructure(self, axis, at, n, band=None):
        """Insert *n* lines before position *at* along *axis* (n < 0: delete
        at..at-n-1), only the cells inside *band* ({axis: (lo, hi)}) when
        given. Cells, their formats and the references to them move; the
        table grows when filled cells would fall off its end. One Ctrl+Z
        undoes it (but the table keeps its new size)."""
        r = self.renderer
        table = r._last_table
        if table is None or table.ndim > 3 or axis >= table.ndim or table.cells is None:
            ue.log_warning("Table: rows / columns can't be inserted or deleted here")
            return
        cells = {}
        for index in list(table.cells.keys()):
            try:
                pos = self.pos(index)
            except ValueError:
                continue
            code = self.code_at(pos)
            if code.strip():
                cell = table.cells[index]
                if not (cell.formula or code.startswith('=')
                        or isinstance(code, CellImage)):
                    code = _Moved(code, cell.raw_value, cell.error)
                cells[pos] = code
        changes, grow = restructure(cells, axis, at, n, band, self.sel.shape)
        if grow:
            add = (table.add_row, table.add_column, table.add_layer)[axis]
            for _ in range(grow):
                add()
            r._refresh_world_location()
            r._layout()             # empty cubes for the new cells; reshapes self.sel
        move = line_mover(axis, at, n, band)

        def moved(values, empty):
            by_pos = {}
            for index, value in values.items():
                try:
                    by_pos[self.pos(index)] = value
                except ValueError:
                    pass
            after = {self.index(p): v for p, v in move_keys(by_pos, move).items()}
            before = {self.index(p): v for p, v in by_pos.items()}
            return {i: (before.get(i, empty), after.get(i, empty))
                    for i in set(before) | set(after)
                    if before.get(i, empty) != after.get(i, empty)}

        formats = moved(r.cell_formats, None)
        styles = moved(r.cell_styles, 0)
        self._record(codes={p: (cells.get(p, ''), c) for p, c in changes.items()},
                     formats=formats, styles=styles)
        if formats:
            self._apply_formats({i: v[1] for i, v in formats.items()})
        if styles:
            self._apply_styles({i: v[1] for i, v in styles.items()})
        self.write(changes, record=False)
        what = ('rows', 'columns', 'layers')[axis] if band is None else 'cells'
        ue.log(f"Table: {'inserted' if n > 0 else 'deleted'} {abs(n)} {what}"
               + (f" (grew by {grow})" if grow else ''))
        self.changed()


def _on_unfocus(prev_actor):
    """PyActorGlobalClick unfocus handler."""
    sheet = _active
    if sheet is not None:
        sheet.finished_edit(prev_actor)


# ---- Fill handle ----

class FillHandle:
    """The sphere at the bottom-right corner of the selection: drag it to
    autofill. Served by resize_controller's ticker like the gridlines."""

    def __init__(self, sheet):
        self.sheet = sheet
        self.actor = None
        self.visible = False
        self.dragging = False
        self._hover = False
        self._drag = None
        self._preview = _Boxes(sheet.renderer, GREY, PREVIEW_OPACITY)

    def update(self):
        s = self.sheet
        show = (s.shown and len(s.sel.ranges) == 1 and s.edit is None
                and s.renderer.sphere_mesh is not None)
        if not show:
            self.visible = False
            if not self.dragging:
                self._preview.begin()
                self._preview.end()
            if _is_valid(self.actor):
                self.actor.SetActorHiddenInGame(True)
            return
        if not _is_valid(self.actor):
            self.actor = _spawn_mesh(s.renderer, s.renderer.sphere_mesh, BLUE, 0.95)
            if self.actor is None:
                return
        self._scale(HANDLE_HOVER_SCALE if self._hover else 1.0)
        corner = self.corner()
        if corner is None:
            return
        self.actor.set_actor_location(_vec(s.renderer.to_world(corner)))
        self.actor.SetActorHiddenInGame(False)
        self.visible = True
        from .resize_controller import watch
        watch(self)

    def corner(self):
        """World point of the range's corner that is bottom-right on screen
        (on its side facing the camera)."""
        s = self.sheet
        r = s.renderer
        rng = s.sel.last
        origin = _block_origin(r, _extra(r, rng.hi))
        if origin is None:
            return None
        nav = screen_axes(r)
        o = _orient(r)
        roles = {}
        for role in ('right', 'down', 'depth'):
            axis, sign = nav[role]
            if axis is not None:
                roles[axis] = (role, sign)
        lo3, hi3 = _pad(rng.lo), _pad(rng.hi)
        point = origin.copy()
        for a in range(3):
            start, end = _span(r, a, lo3[a], hi3[a])
            role, sign = roles.get(a, ('depth', 1 if o[a] @ nav['forward'] >= 0 else -1))
            if role == 'depth':
                at = start if sign > 0 else end         # the near face
            else:
                at = end if sign > 0 else start
            point += o[a] * at
        return point

    def _scale(self, factor):
        if _is_valid(self.actor):
            k = HANDLE_SIZE / 100.0 * factor
            self.actor.set_actor_scale(FVector(k, k, k))

    def destroy(self):
        self._preview.destroy()
        if _is_valid(self.actor):
            try:
                self.actor.actor_destroy()
            except Exception:
                pass
        self.actor = None
        self.visible = False

    # controller interface (resize_controller)

    def alive(self):
        return (self.visible or self.dragging) and _is_valid(self.actor) \
            and _active is self.sheet

    def any_actor(self):
        return self.actor

    def pick(self, origin, direction):
        if not self.visible or not _is_valid(self.actor):
            return None
        to = _arr(self.actor.get_actor_location()) - origin
        t = to @ direction
        if t <= 1.0:
            return None
        gap = np.linalg.norm(to - t * direction)
        if gap > max(HANDLE_SIZE * HANDLE_HOVER_SCALE / 2, t * HANDLE_PICK):
            return None
        return -1.0, 0, (float(gap / t), float(t))     # before any gridline

    def reachable(self, pc, ray, index, pick):
        return True

    def cursor(self, index):
        from unreal_engine.enums import EMouseCursor
        return EMouseCursor.Crosshairs

    def hover(self, index):
        if not self._hover:
            self._hover = True
            self._scale(HANDLE_HOVER_SCALE)

    def cancel(self):
        self.dragging = False
        self._drag = None
        self._hover = False
        self._scale(1.0)
        self._preview.begin()
        self._preview.end()

    def start(self, index, ray, distance, camera):
        T = _T()
        if T._get_focused() is not None:
            T._unfocus()
        rng = self.sheet.sel.last
        self._drag = dict(source=Range(rng.lo, rng.hi), target=None, axis=None,
                          layers=0, ray=None)
        self.dragging = True

    def wheel(self, steps):
        """Wheel while dragging the handle: fill into the layers."""
        g = self._drag
        g['layers'] += steps * _layer_sign(self.sheet.renderer)
        if g['ray'] is not None:
            g['target'] = None          # redraw even if the mouse is still
            self.drag(*g['ray'])

    def drag(self, origin, direction):
        g = self._drag
        s = self.sheet
        g['ray'] = (origin, direction)
        hit = pos_at_ray(s.renderer, origin, direction, keep=g['source'].hi)
        if hit is None:
            return
        pos = list(hit[1])
        if g['layers'] and len(pos) >= 3:
            src = g['source']
            base = src.hi[2] if g['layers'] > 0 else src.lo[2]
            pos[2] = min(max(base + g['layers'], 0), s.sel.shape[2] - 1)
        target, axis = fill_target(g['source'], tuple(pos))
        if (target, axis) == (g['target'], g['axis']):
            return
        g['target'], g['axis'] = target, axis
        self._preview.begin()
        if axis is not None:
            for blo, bhi in _blocks(target.lo, target.hi):
                box = cell_box(s.renderer, blo, bhi)
                if box is not None:
                    for edge in _edges(*box, _thick(s.renderer, PREVIEW_THICKNESS)):
                        self._preview.box(*edge)
        self._preview.end()

    def finish(self):
        g = self._drag
        self.dragging = False
        self._drag = None
        self._preview.begin()
        self._preview.end()
        if g is None or g['axis'] is None:
            return
        s = self.sheet
        ctrl = False
        try:
            ctrl = bool(_T()._ctrl_down())
        except Exception:
            pass
        writes = autofill(g['source'], g['target'], g['axis'], s.code_at, ctrl=ctrl)
        s.write(writes)
        s.sel.select_range(g['target'], active=s.sel.active)
        s.changed()
        ue.log(f"Autofill: {len(writes)} cell(s)")


# ---- Mouse (called by PyActorText3D._poll_mouse_click) ----

def _renderers():
    from actors.pyactor_text_cell import table_renderers
    return table_renderers()


def _cell_under(hit):
    """(renderer, position) of the table cell under the mouse, or None."""
    T = _T()
    hit_actor = getattr(hit, 'actor', None) if hit is not None else None
    if hit_actor is not None:
        data = getattr(hit_actor, 'cell_data', None)
        renderer = T._watched_renderer.get(hit_actor)
        if data is not None and renderer is not None \
                and renderer._last_table is data.table:
            return renderer, _sheet_of(renderer).pos(data.index)
        empty = getattr(hit_actor, 'empty_cell', None)
        if empty is not None:
            renderer, index = empty
            return renderer, _sheet_of(renderer).pos(index)
        if hit_actor in T._watched:
            return None             # some other text in front
    ray = T._mouse_ray()
    if ray is None:
        return None
    origin, direction = _arr(ray[0]), _arr(ray[1])
    limit = getattr(hit, 'distance', None) if hit_actor is not None else None
    best = None
    for renderer in _renderers():
        if renderer.text_mode != '3d' or not renderer.editable:
            continue
        found = pos_at_ray(renderer, origin, direction)
        if found is None or (limit is not None and found[0] > limit + 5.0):
            continue
        if best is None or found[0] < best[0]:
            best = (found[0], renderer, found[1])
    return None if best is None else (best[1], best[2])


def _sheet_of(renderer):
    if renderer.sheet_selection is None:
        renderer.sheet_selection = Sheet(renderer)
    return renderer.sheet_selection


def mouse_down(hit):
    """Left button pressed. True when the click was for a table cell (the
    text editor must not take it)."""
    global _last_click
    T = _T()
    target = _cell_under(hit)
    if target is None:
        if _active is not None:
            _active.deactivate()
        return False
    renderer, pos = target
    sheet = _sheet_of(renderer)
    focused = T._get_focused()
    actor = renderer._actor_by_index.get(sheet.index(pos))
    if focused is not None and actor is not None and actor is focused:
        return False                # placing the caret in the cell being edited
    if focused is not None:
        T._unfocus()                # leaving a cell runs it

    shift, ctrl = T._shift_held(), T._ctrl_down()
    now = time.perf_counter()
    last_renderer, last_pos, last_time = _last_click
    double = (renderer is last_renderer and pos == last_pos and not shift
              and not ctrl and now - last_time <= T._double_click_secs())
    _last_click = (renderer, pos, 0.0 if double else now)

    sheet.activate()
    if double:
        sheet.sel.select(pos)
        sheet.begin_edit('edit', hit=hit)
        return True
    if shift:
        sheet.sel.extend(pos)
    else:
        sheet.sel.select(pos, add=ctrl)
    sheet.dragging = True
    sheet.changed()
    return True


def right_click(hit):
    """Right button pressed. On a table cell: select it (unless it is
    selected already) and open the menu (context_menu.py). True when it
    did."""
    T = _T()
    target = _cell_under(hit)
    if target is None:
        return False
    renderer, pos = target
    sheet = _sheet_of(renderer)
    focused = T._get_focused()
    actor = renderer._actor_by_index.get(sheet.index(pos))
    if focused is not None and actor is not None and actor is focused:
        return False                # typing in that cell
    if focused is not None:
        T._unfocus()                # leaving a cell runs it
    if _active is not sheet or not sheet.sel.contains(pos):
        sheet.activate()
        sheet.sel.select(pos)
    sheet.dragging = False
    sheet.changed()
    from . import context_menu
    context_menu.request(sheet)
    return True


def dragging():
    return _active is not None and _active.dragging


def drag():
    """Left button held after a click on a cell: extend the selection."""
    sheet = _active
    T = _T()
    ray = T._mouse_ray()
    if sheet is None or ray is None:
        return
    keep = sheet.sel.anchor
    if len(keep) >= 3:      # on the layer the wheel took the corner to
        keep = keep[:2] + (sheet.sel.corner[2],) + keep[3:]
    found = pos_at_ray(sheet.renderer, _arr(ray[0]), _arr(ray[1]), keep=keep)
    if found is None:
        return
    if found[1] != sheet.sel.corner:
        sheet.sel.extend(found[1])
        sheet.changed()


def _layer_sign(renderer):
    """+1 when the layers go away from the camera, else -1."""
    cam = _camera(renderer)
    forward = cam[1] if cam is not None else _orient(renderer)[2]
    return 1 if _orient(renderer)[2] @ forward >= 0 else -1


def wheel(steps):
    """Mouse wheel (+1 up, -1 down), offered by whoever has the wheel
    (the pawns) before they use it. While cells are drag-selected, the fill
    handle is dragged, or Shift is held on a selection, it takes the
    selection *steps* layers away from the camera (towards it when
    negative). True when it was used."""
    sheet = active()
    if sheet is None or sheet.renderer._last_table.ndim < 3:
        return False
    if sheet.handle.dragging:
        sheet.handle.wheel(steps)
        return True
    if not sheet.dragging:
        try:
            if not _T()._shift_held():
                return False
        except Exception:
            return False
    corner = list(sheet.sel.corner)
    corner[2] += steps * _layer_sign(sheet.renderer)
    corner = sheet.sel.clamp(corner)
    if corner != sheet.sel.corner:
        sheet.sel.extend(corner)
        sheet.changed()
    return True


def mouse_up():
    if _active is not None:
        _active.dragging = False
