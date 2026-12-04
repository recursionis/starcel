"""
Excel / Google Sheets style selection of a table's cells, and autofill.

No Unreal here (tested offline); sheet_selection.py draws it and wires the
mouse and keyboard to it.

Cells are addressed by *position*: 0, 1, 2... along each axis, whatever the
axis' own indices are (an axis can start at -1). A range is a box of
positions, inclusive at both ends, over every axis of the table.

    sel = Selection((5, 4))          # a 5 x 4 table
    sel.select((1, 1))               # click
    sel.extend((3, 2))               # Shift+click, or drag
    sel.select((0, 0), add=True)     # Ctrl+click: another range
    sel.move(0, +1, extend=True)     # Shift+arrow

Autofill (the handle at the corner of a range):

    target, axis = fill_target(source, mouse_position)
    writes = autofill(source, target, axis, code_at)   # {position: code}

follows the spreadsheet rules: numbers continue their trend (one number is
copied, Ctrl makes it count up), 'Item 1' counts up, day and month names go
on, anything else repeats, and formulas have their cell references moved
along (=A1 filled down gives =A2, =A3...). Dragging the handle back into the
range clears the cells it leaves.
"""

import itertools
import re

from .layer_letters import LAYER_LETTERS, LAYER_CHARS


# ---- Ranges ----

def _box(a, b):
    return (tuple(min(x, y) for x, y in zip(a, b)),
            tuple(max(x, y) for x, y in zip(a, b)))


class Range:
    """Box of cell positions, inclusive at both ends."""

    __slots__ = ('lo', 'hi')

    def __init__(self, a, b=None):
        self.lo, self.hi = _box(a, a if b is None else b)

    @property
    def shape(self):
        return tuple(h - l + 1 for l, h in zip(self.lo, self.hi))

    @property
    def size(self):
        n = 1
        for s in self.shape:
            n *= s
        return n

    def contains(self, pos):
        return all(l <= p <= h for p, l, h in zip(pos, self.lo, self.hi))

    def cells(self):
        return itertools.product(*(range(l, h + 1) for l, h in zip(self.lo, self.hi)))

    def with_axis(self, axis, lo, hi=None):
        """This range with *axis* spanning lo..hi instead."""
        hi = lo if hi is None else hi
        a, b = list(self.lo), list(self.hi)
        a[axis], b[axis] = lo, hi
        return Range(tuple(a), tuple(b))

    def __eq__(self, other):
        return isinstance(other, Range) and (self.lo, self.hi) == (other.lo, other.hi)

    def __hash__(self):
        return hash((self.lo, self.hi))

    def __repr__(self):
        return f"Range({self.lo}, {self.hi})"


class Selection:
    """Ranges of selected cells and the active cell, like a spreadsheet's.

    ``active`` is the cell that typing goes into; ``anchor`` is where the
    last range started (Shift+click extends from it) and ``corner`` its
    other end (what Shift+arrows move).
    """

    def __init__(self, shape):
        self.shape = tuple(max(1, int(n)) for n in shape)
        origin = (0,) * len(self.shape)
        self.ranges = [Range(origin)]
        self.active = self.anchor = self.corner = origin

    # -- the table changed size --

    def reshape(self, shape):
        shape = tuple(max(1, int(n)) for n in shape)
        if shape == self.shape:
            return
        if len(shape) != len(self.shape):
            self.__init__(shape)
            return
        self.shape = shape
        self.ranges = [Range(self.clamp(r.lo), self.clamp(r.hi)) for r in self.ranges]
        self.active = self.clamp(self.active)
        self.anchor = self.clamp(self.anchor)
        self.corner = self.clamp(self.corner)

    def clamp(self, pos):
        return tuple(min(max(int(p), 0), n - 1) for p, n in zip(pos, self.shape))

    # -- what is selected --

    @property
    def last(self):
        return self.ranges[-1]

    def contains(self, pos):
        return any(r.contains(pos) for r in self.ranges)

    def cells(self):
        """Every selected position once, in range order."""
        seen = set()
        for r in self.ranges:
            for pos in r.cells():
                if pos not in seen:
                    seen.add(pos)
                    yield pos

    @property
    def is_single(self):
        return len(self.ranges) == 1 and self.last.size == 1

    # -- changing it --

    def select(self, pos, add=False):
        """Click (Ctrl+click with *add*: a new range beside the others)."""
        pos = self.clamp(pos)
        if add:
            self.ranges.append(Range(pos))
        else:
            self.ranges = [Range(pos)]
        self.active = self.anchor = self.corner = pos

    def extend(self, pos):
        """Shift+click or drag: the last range goes from its anchor to *pos*.
        The active cell stays where it is."""
        self.corner = self.clamp(pos)
        self.ranges[-1] = Range(self.anchor, self.corner)

    def select_range(self, rng, active=None):
        """Select *rng* only, with the active cell at *active* (or its start)."""
        rng = Range(self.clamp(rng.lo), self.clamp(rng.hi))
        self.ranges = [rng]
        self.active = self.anchor = self.clamp(active) if active else rng.lo
        if not rng.contains(self.active):
            self.active = self.anchor = rng.lo
        self.corner = tuple(h if a == l else l
                            for a, l, h in zip(self.anchor, rng.lo, rng.hi))

    def select_all(self):
        self.ranges = [Range((0,) * len(self.shape),
                             tuple(n - 1 for n in self.shape))]
        self.anchor = self.active
        self.corner = tuple(n - 1 if a == 0 else 0
                            for a, n in zip(self.active, self.shape))

    def select_lines(self, axes):
        """The whole of *axes* through the active cell (Shift+Space: the
        row, Ctrl+Space: the column)."""
        lo, hi = list(self.active), list(self.active)
        for a in axes:
            lo[a], hi[a] = 0, self.shape[a] - 1
        self.ranges = [Range(tuple(lo), tuple(hi))]
        self.anchor = tuple(lo)
        self.corner = tuple(hi)

    def move(self, axis, step, extend=False, filled=None):
        """Arrow key along *axis* (step +1 or -1). With *extend* (Shift) the
        last range grows or shrinks instead. With *filled* (Ctrl, a function
        telling whether a position holds anything) it jumps to the edge of
        the data, like Ctrl+arrow."""
        start = self.corner if extend else self.active
        target = list(start)
        if filled is not None:
            target[axis] = self._jump(start, axis, step, filled)
        else:
            target[axis] += step
        if extend:
            self.extend(tuple(target))
        else:
            self.select(tuple(target))

    def move_to(self, pos, extend=False):
        if extend:
            self.extend(pos)
        else:
            self.select(pos)

    def _jump(self, start, axis, step, filled):
        n = self.shape[axis]
        p = start[axis]

        def full(i):
            pos = list(start)
            pos[axis] = i
            return filled(tuple(pos))

        nxt = p + step
        if not 0 <= nxt < n:
            return p
        if full(p) and full(nxt):
            while 0 <= nxt + step < n and full(nxt + step):
                nxt += step
            return nxt
        i = nxt
        while 0 <= i < n and not full(i):
            i += step
        if 0 <= i < n:
            return i
        return n - 1 if step > 0 else 0

    def cycle(self, major, major_sign, minor=None, minor_sign=1, step=1):
        """Enter / Tab inside a selected range: the active cell walks the
        range along *major* (wrapping onto the next line of *minor*) without
        changing what is selected. Returns False when nothing is selected
        but the active cell (move it instead)."""
        rng = next((r for r in reversed(self.ranges) if r.contains(self.active)),
                   self.last)
        if len(self.ranges) == 1 and rng.size == 1:
            return False

        def key(pos):
            k = []
            if minor is not None:
                k.append(pos[minor] * minor_sign)
            k.append(pos[major] * major_sign)
            return tuple(k)

        fixed = [a for a in range(len(self.shape)) if a not in (major, minor)]
        line = [pos for pos in rng.cells()
                if all(pos[a] == self.active[a] for a in fixed)]
        line.sort(key=key)
        if len(line) <= 1:
            # The range is flat in the walking directions: on to the next range
            i = self.ranges.index(rng)
            nxt = self.ranges[(i + (1 if step > 0 else -1)) % len(self.ranges)]
            self.active = nxt.lo
            return True
        i = line.index(self.active) if self.active in line else 0
        j = i + step
        if 0 <= j < len(line) or len(self.ranges) == 1:
            self.active = line[j % len(line)]
        else:
            k = self.ranges.index(rng)
            nxt = self.ranges[(k + (1 if step > 0 else -1)) % len(self.ranges)]
            self.active = nxt.lo if step > 0 else nxt.hi
        return True


# ---- Autofill ----

def fill_target(source, pos):
    """(range, axis) covered when the fill handle of *source* is dragged to
    the cell at *pos*: it grows along the one axis the mouse went furthest
    outside, either way. Inside the range it shrinks (the cells left behind
    get cleared). axis is None when nothing changes."""
    lo, hi = list(source.lo), list(source.hi)
    out = []
    for a, p in enumerate(pos):
        if p > hi[a]:
            out.append((p - hi[a], a))
        elif p < lo[a]:
            out.append((lo[a] - p, a))
    if out:
        _, a = max(out, key=lambda x: (x[0], -x[1]))
        if pos[a] > hi[a]:
            hi[a] = pos[a]
        else:
            lo[a] = pos[a]
        return Range(tuple(lo), tuple(hi)), a
    shrink = [(hi[a] - p, a) for a, p in enumerate(pos) if p < hi[a]]
    if not shrink:
        return Range(source.lo, source.hi), None
    _, a = max(shrink, key=lambda x: (x[0], -x[1]))
    hi[a] = pos[a]
    return Range(tuple(lo), tuple(hi)), a


def autofill(source, target, axis, code_at, ctrl=False, copy=False):
    """{position: code} that filling *source* out to *target* along *axis*
    writes ('' clears). *code_at(position)* is the code in a cell. *ctrl*
    is the Ctrl key: it swaps copying and counting, as in a spreadsheet.
    *copy* only repeats the cells (formulas still move along: Ctrl+D)."""
    if axis is None or target == source:
        return {}
    if all(source.contains(p) for p in (target.lo, target.hi)):
        return {p: '' for p in source.cells() if not target.contains(p)}

    n = source.hi[axis] - source.lo[axis] + 1
    if target.hi[axis] > source.hi[axis]:
        offsets = list(range(n, n + target.hi[axis] - source.hi[axis]))
    else:
        offsets = list(range(-1, -(source.lo[axis] - target.lo[axis]) - 1, -1))

    writes = {}
    for start in source.with_axis(axis, source.lo[axis]).cells():
        line = []
        for i in range(n):
            p = list(start)
            p[axis] += i
            line.append(code_at(tuple(p)) or '')
        values = series(line, offsets, ctrl,
                        lambda code, d: shift_refs(code, axis, d), copy)
        for o, value in zip(offsets, values):
            p = list(start)
            p[axis] += o
            writes[tuple(p)] = value
    return writes


_NUM_RE = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
_TEXT_NUM_RE = re.compile(r'^(.*?)(\d+)(\D*)$', re.S)

DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday',
        'Saturday', 'Sunday']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']
NAME_LISTS = [MONTHS, [m[:3] for m in MONTHS], DAYS, [d[:3] for d in DAYS]]


def _series_number(code):
    """(value, is int) of code that is a plain number, else None."""
    s = code.strip()
    if s and _NUM_RE.fullmatch(s):
        return float(s), not any(c in s for c in '.eE')
    return None


def _fit(ys):
    """(a, b) of the straight line a + b*i through ys (least squares)."""
    n = len(ys)
    mx = (n - 1) / 2
    my = sum(ys) / n
    sxx = sum((i - mx) ** 2 for i in range(n))
    b = sum((i - mx) * (y - my) for i, y in enumerate(ys)) / sxx
    return my - b * mx, b


def _fmt(v, as_int):
    if as_int and abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    s = '%.12g' % v
    return '0' if s == '-0' else s


def _in_list(code):
    word = code.strip().lower()
    for lst in NAME_LISTS:
        for i, name in enumerate(lst):
            if name.lower() == word:
                return lst, i
    return None


def _same_case(word, template):
    if len(template) > 1 and template.isupper():
        return word.upper()
    if template[:1].islower():
        return word.lower()
    return word


def series(src, offsets, ctrl=False, shift=None, copy=False):
    """Values at *offsets* (len(src), len(src)+1... forwards, -1, -2...
    backwards) of the sequence the codes in *src* start. *shift(code, d)*
    moves a formula's references d cells along."""
    n = len(src)

    def repeat(o):
        base = src[o % n]
        d = o - o % n
        if d and shift is not None and base.startswith('='):
            return shift(base, d)
        return base

    if all(not s.strip() for s in src):
        return ['' for _ in offsets]
    if copy:
        return [repeat(o) for o in offsets]

    nums = [_series_number(s) for s in src]
    if all(x is not None for x in nums):
        if (n == 1) != ctrl:
            return [repeat(o) for o in offsets]
        ys = [v for v, _ in nums]
        a, b = (ys[0], 1.0) if n == 1 else _fit(ys)
        as_int = (all(i for _, i in nums) and abs(b - round(b)) < 1e-9
                  and abs(a - round(a)) < 1e-9)
        return [_fmt(a + b * o, as_int) for o in offsets]

    if not ctrl:
        matches = [None if s.startswith('=') else _TEXT_NUM_RE.match(s) for s in src]
        if all(matches) and len({(m.group(1), m.group(3)) for m in matches}) == 1:
            pre, digits, suf = matches[0].groups()
            width = len(digits) if digits.startswith('0') else 0
            ys = [int(m.group(2)) for m in matches]
            a, b = (ys[0], 1.0) if n == 1 else _fit(ys)
            return [f'{pre}{abs(int(round(a + b * o))):0{width}d}{suf}'
                    for o in offsets]

        names = [_in_list(s) for s in src]
        if all(names) and all(lst is names[0][0] for lst, _ in names):
            lst = names[0][0]
            size = len(lst)
            idx = [i for _, i in names]
            step = 1 if n == 1 else (idx[1] - idx[0]) % size
            if all((idx[k] - idx[0]) % size == (k * step) % size for k in range(n)):
                template = src[0].strip()
                return [_same_case(lst[(idx[0] + step * o) % size], template)
                        for o in offsets]

    return [repeat(o) for o in offsets]


# ---- Cell references in formulas ----

def col_number(label):
    """'A' -> 0, 'Z' -> 25, 'AA' -> 26 (spreadsheet columns)."""
    n = 0
    for c in label:
        n = n * 26 + ord(c) - ord('A') + 1
    return n - 1


def col_label(n):
    label = ''
    n += 1
    while n > 0:
        n, r = divmod(n - 1, 26)
        label = chr(ord('A') + r) + label
    return label


def layer_number(label):
    n = 0
    for c in label:
        n = n * 26 + LAYER_LETTERS.index(c) + 1
    return n - 1


def layer_label(n):
    label = ''
    n += 1
    while n > 0:
        n, r = divmod(n - 1, 26)
        label = LAYER_LETTERS[r] + label
    return label


# String literals first, so references inside quotes are left alone.
# $ before the column or row keeps that part where it is (as in a
# spreadsheet).
_SHIFT_RE = re.compile(
    r"""("[^"\n]*"|'[^'\n]*')"""
    rf"|(?<![\w$])(\$?)([A-Z]+)(\$?)(\d+)([{LAYER_CHARS}]*)(?!\w)")


def shift_refs(code, axis, delta):
    """Formula *code* with its cell references moved *delta* cells along
    *axis* (0: rows, the number; 1: columns, the letters; 2: layers, the
    script letters). Code that isn't a formula is returned as it is."""
    if not delta or not code.startswith('=') or not 0 <= axis <= 2:
        return code

    def move(m):
        if m.group(1):
            return m.group(1)
        dc, col, dr, row, layer = m.group(2, 3, 4, 5, 6)
        if axis == 0 and not dr:
            r = int(row) + delta
            if r < 1:
                return '#REF!'
            row = str(r)
        elif axis == 1 and not dc:
            c = col_number(col) + delta
            if c < 0:
                return '#REF!'
            col = col_label(c)
        elif axis == 2:
            p = (layer_number(layer) if layer else 0) + delta
            if p < 0:
                return '#REF!'
            layer = layer_label(p)
        return f'{dc}{col}{dr}{row}{layer}'

    return _SHIFT_RE.sub(move, code)


def shift_refs_by(code, deltas):
    """shift_refs along every axis: deltas[axis] cells."""
    for axis, d in enumerate(deltas[:3]):
        code = shift_refs(code, axis, d)
    return code


# ---- Inserting and deleting rows, columns, layers, cells ----

# As _SHIFT_RE, but table2.A1 (another table's cell) is left alone
_REMAP_RE = re.compile(
    r"""("[^"\n]*"|'[^'\n]*')"""
    rf"|(?<![\w$.])(\$?)([A-Z]+)(\$?)(\d+)([{LAYER_CHARS}]*)(?!\w)")


def remap_refs(code, remap):
    """Formula *code* with each cell reference sent where remap((row, col,
    layer)) says (positions; None: the cell was deleted, #REF!). Unlike
    copying, $ references move too: the cell they name moved."""
    if not code.startswith('='):
        return code

    def move(m):
        if m.group(1):
            return m.group(1)
        dc, col, dr, row, layer = m.group(2, 3, 4, 5, 6)
        pos = (int(row) - 1, col_number(col), layer_number(layer) if layer else 0)
        new = remap(pos)
        if new is None:
            return '#REF!'
        if tuple(new) == pos:
            return m.group(0)
        letters = layer_label(new[2]) if layer or new[2] else ''
        return f'{dc}{col_label(new[1])}{dr}{new[0] + 1}{letters}'

    return _REMAP_RE.sub(move, code)


def line_mover(axis, at, n, band=None):
    """Where a cell goes when *n* lines are inserted before position *at*
    along *axis* (n < 0: lines at..at-n-1 deleted). With *band* ({axis:
    (lo, hi)}) only cells inside it move ("insert cells and shift").
    move(pos) -> new position, or None when it was deleted."""
    def move(pos):
        if axis >= len(pos):
            return pos
        if band and any(a < len(pos) and not lo <= pos[a] <= hi
                        for a, (lo, hi) in band.items()):
            return pos
        p = pos[axis]
        if n > 0:
            if p < at:
                return pos
            p += n
        else:
            if p < at:
                return pos
            if p < at - n:
                return None
            p += n
        return pos[:axis] + (p,) + pos[axis + 1:]
    return move


def restructure(cells, axis, at, n, band=None, shape=None):
    """Insert (n > 0) or delete (n < 0) lines of cells, as a spreadsheet:
    *cells* is {position: code} of every filled cell. Returns ({position:
    new code} of the cells that change, '' to clear, and how many lines
    *axis* must grow so nothing falls off the end (with *shape*)).
    Formulas anywhere have their references to moved cells moved."""
    move = line_mover(axis, at, n, band)
    ndim = len(shape) if shape is not None else len(next(iter(cells), (0, 0, 0)))

    def remap(ref):
        if ndim < 3 and ref[2]:
            return ref          # a layer this table doesn't have
        new = move(tuple(ref[:ndim]))
        return None if new is None else tuple(new) + ref[len(new):]

    new = {}
    for pos, code in cells.items():
        to = move(pos)
        if to is not None:
            new[to] = remap_refs(code, remap)
    changes = {p: new.get(p, '') for p in set(cells) | set(new)
               if cells.get(p, '') != new.get(p, '')}
    grow = 0
    if shape is not None and new:
        grow = max(0, max(p[axis] for p in new) - (shape[axis] - 1))
    return changes, grow


def move_keys(values, move):
    """{position: value} with every position sent through *move* (dropped
    when it returns None)."""
    out = {}
    for pos, value in values.items():
        to = move(pos)
        if to is not None:
            out[to] = value
    return out


# ---- Clipboard ----

def to_tsv(rows):
    """Rows of cell texts as spreadsheet clipboard text (tabs between
    cells; cells with tabs, newlines or quotes are quoted)."""
    def cell(s):
        s = '' if s is None else str(s)
        if any(c in s for c in '\t\n\r"'):
            return '"' + s.replace('"', '""') + '"'
        return s
    return '\n'.join('\t'.join(cell(s) for s in row) for row in rows)


def parse_tsv(text):
    """Rows of cell texts from spreadsheet clipboard text."""
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    if text.endswith('\n'):
        text = text[:-1]
    rows, row, cell, i, quoted = [], [], [], 0, False
    while i < len(text):
        c = text[i]
        if quoted:
            if c == '"':
                if text[i + 1:i + 2] == '"':
                    cell.append('"')
                    i += 1
                else:
                    quoted = False
            else:
                cell.append(c)
        elif c == '"' and not cell:
            quoted = True
        elif c == '\t':
            row.append(''.join(cell))
            cell = []
        elif c == '\n':
            row.append(''.join(cell))
            rows.append(row)
            row, cell = [], []
        else:
            cell.append(c)
        i += 1
    row.append(''.join(cell))
    rows.append(row)
    return rows


def paste_cells(clip, clip_shape, target, table_shape, source_lo=None):
    """{position: code} for pasting *clip* ({offset: code} in a box of
    *clip_shape*) onto the selected range *target*: once at its start, or
    tiled when the range is a whole number of copies. With *source_lo*
    (where the clip was copied from) formulas have their references moved
    by how far they went."""
    shape = target.shape
    tile = all(s % c == 0 for s, c in zip(shape, clip_shape))
    reps = [s // c if tile else 1 for s, c in zip(shape, clip_shape)]
    out = {}
    for rep in itertools.product(*(range(r) for r in reps)):
        for off, code in clip.items():
            pos = tuple(l + r * c + o for l, r, c, o in
                        zip(target.lo, rep, clip_shape, off))
            if not all(0 <= p < n for p, n in zip(pos, table_shape)):
                continue
            if source_lo is not None and code.startswith('='):
                code = shift_refs_by(code, [p - (s + o) for p, s, o in
                                            zip(pos, source_lo, off)])
            out[pos] = code
    return out


def fill_with(code, active, cells):
    """Ctrl+Enter: *code* (in the *active* cell) put in every one of
    *cells*, formulas with their references moved as if copied there."""
    out = {}
    for pos in cells:
        out[pos] = shift_refs_by(code, [p - a for p, a in zip(pos, active)])
    return out


# ---- Number formats (Ctrl+Shift+1..6) ----

# Ctrl+Shift+1 .. 6, in order; 'datetime' is set by Ctrl+Alt+Shift+;
NUMBER_FORMATS = ('decimal', 'time', 'date', 'currency', 'percent', 'exponent')


def _when(value):
    """A datetime for *value*: a date / datetime, or a spreadsheet serial
    number (days since 1899-12-30, the fraction the time of day)."""
    import datetime as dt
    if isinstance(value, dt.datetime):
        return value
    if isinstance(value, dt.date):
        return dt.datetime(value.year, value.month, value.day)
    if isinstance(value, dt.time):
        return dt.datetime.combine(dt.date(1899, 12, 30), value)
    if isinstance(value, bool):
        return None
    try:
        days = float(value)
    except (TypeError, ValueError):
        return None
    try:
        return dt.datetime(1899, 12, 30) + dt.timedelta(seconds=round(days * 86400))
    except (OverflowError, ValueError):
        return None


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def date_text(when):
    """12/2/2026, as Google Sheets shows a date (US)."""
    return f'{when.month}/{when.day}/{when.year}'


def time_text(when):
    """3:04:05 PM"""
    hour = when.hour % 12 or 12
    return f"{hour}:{when.minute:02d}:{when.second:02d} {'AM' if when.hour < 12 else 'PM'}"


def number_format(value, fmt):
    """*value* shown in number format *fmt* (one of NUMBER_FORMATS);
    str(value) when it isn't a number (or a date, for date / time)."""
    if fmt in ('date', 'time', 'datetime'):
        when = _when(value)
        if when is None:
            return str(value)
        if fmt == 'date':
            return date_text(when)
        if fmt == 'time':
            return time_text(when)
        return f'{date_text(when)} {time_text(when)}'
    v = _number(value)
    if v is None:
        return str(value)
    if fmt == 'decimal':
        return f'{v:,.2f}'
    if fmt == 'currency':
        return f'-${-v:,.2f}' if v < 0 else f'${v:,.2f}'
    if fmt == 'percent':
        return f'{v * 100:,.2f}%'
    if fmt == 'exponent':
        return f'{v:.2E}'
    return str(value)


def now_text(kind, when=None):
    """What Ctrl+; ('date'), Ctrl+Shift+; ('time') and Ctrl+Alt+Shift+;
    ('datetime') type into a cell being edited."""
    import datetime as dt
    when = when or dt.datetime.now()
    return number_format(when, kind)


def now_cell(kind, when=None):
    """(code, number format) those keys put in a selected cell: like
    Google Sheets, a serial number shown as a date / time, so it can be
    calculated with (=A1+7 is a week later)."""
    import datetime as dt
    when = when or dt.datetime.now()
    delta = when.replace(microsecond=0) - dt.datetime(1899, 12, 30)
    days, seconds = delta.days, delta.seconds
    if kind == 'date':
        return str(days), 'date'
    fraction = round(seconds / 86400, 10)
    if kind == 'time':
        return repr(fraction), 'time'
    return repr(round(days + fraction, 10)), 'datetime'
