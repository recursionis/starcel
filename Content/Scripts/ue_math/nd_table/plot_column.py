"""
Plot one column of a table against another: x from one column, y from another.

    from ue_math.nd_table.plot_column import plot_columns
    plot_columns()                  # the selected table: x = column B, y = C
    plot_columns('combinators', 'B', 'E')       # a table spawned with name=
    plot_columns(actor)             # actor = spawn(constants.combinator_table())
    plot_columns(FVector(-20000, 0, 0))         # the table nearest that point

The table can be a Table, a table actor, the name it was spawned with, a
point (the nearest spawned table), or None: the table you last clicked
(the one with the keyboard), else the only one spawned. Columns inserted
after spawning are there: the table is changed in place.

Rows where either cell is not a number are skipped, so a text header row is
fine: the header in the first row becomes the axis label. Formula cells are
plotted by their value. The plot goes above the table unless origin= says.

column_xy() reads the numbers with no Unreal (tested offline);
plot_columns() draws them with ue_math_plotter.MathPlotter: points, joined by
a line in x order.
"""
import math
import numbers

from .cell_selection import col_label


def _col_pos(table, col):
    """Position along the column axis of *col*: a letter ('B') or a
    0-based position (1)."""
    n = table.shape[1]
    if isinstance(col, str):
        want = col.strip().upper()
        for p in range(n):
            if col_label(p) == want:
                return p
        raise ValueError(f"No column {col!r} (the table has {n} columns)")
    p = int(col)
    if not 0 <= p < n:
        raise ValueError(f"No column {p} (the table has {n} columns)")
    return p


def _number(v):
    """*v* as a finite float, or None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, numbers.Real):
        f = float(v)
    else:
        try:
            f = float(str(v).strip().replace(',', ''))
        except ValueError:
            return None
    return f if math.isfinite(f) else None


def column_xy(table, x_col='B', y_col='C', layer=0):
    """(xs, ys, x_label, y_label) from columns *x_col* and *y_col* of
    *table*, one pair per row where both cells are numbers. *layer* is the
    position along the other axes of a 3D+ table. The labels are the text of
    the first row's cells ('' if it holds numbers)."""
    if table.ndim < 2:
        raise ValueError("The table needs at least two axes to have columns")
    px, py = _col_pos(table, x_col), _col_pos(table, y_col)
    axes = table.axes
    rest = tuple(ax.indices[layer if layer < len(ax.indices) else 0]
                 for ax in axes[2:])

    def value(row, p):
        return table[(axes[0].indices[row], axes[1].indices[p]) + rest]

    xs, ys = [], []
    for row in range(table.shape[0]):
        x, y = _number(value(row, px)), _number(value(row, py))
        if x is not None and y is not None:
            xs.append(x)
            ys.append(y)

    def label(p, fallback):
        if not table.shape[0]:
            return fallback
        head = value(0, p)
        return str(head) if head is not None and _number(head) is None else fallback

    return (xs, ys, label(px, col_label(px)), label(py, col_label(py)))


def _live_tables():
    """(table, root actor) of every spawned table still in the world."""
    from . import unreal_integration as ui
    out = []
    for root, r in list(ui._ROOTS.items()):
        table = getattr(r, '_last_table', None)
        if table is not None and r._live_root() is not None:
            out.append((table, root))
    return out


def _where(table):
    """The world location of spawned *table*, or None."""
    for t, root in _live_tables():
        if t is table:
            try:
                return root.get_actor_location()
            except Exception:
                return None
    return None


def find_table(ref=None):
    """The Table *ref* stands for: a Table, a table actor (what spawn()
    returns), the name a table was spawned with, a point (FVector: the
    nearest spawned table), or None (the selected table, else the only
    spawned one)."""
    from .ndtable import Table
    if isinstance(ref, Table):
        return ref
    if isinstance(ref, str):
        table = Table._global_tables.get(ref)
        if table is None:
            names = ', '.join(sorted(Table._global_tables)) or 'none'
            raise ValueError(f"No table named {ref!r} (named tables: {names}). "
                             "Spawn it with name='...' to name it.")
        return table
    if ref is None:
        from . import sheet_selection
        sheet = sheet_selection.active() or sheet_selection.active(0)
        if sheet is not None and sheet.renderer._last_table is not None:
            return sheet.renderer._last_table
        live = _live_tables()
        if len(live) == 1:
            return live[0][0]
        raise ValueError(f"{len(live)} tables are spawned: click a cell of the "
                         "one to plot, or pass it (a name, actor or location)")
    if hasattr(ref, 'get_py_proxy'):            # the table's actor
        proxy = ref.get_py_proxy()
        table = getattr(proxy, '_table', None) or getattr(proxy, 'table', None)
        if table is None:
            raise ValueError(f"{ref} holds no table")
        return table
    if all(hasattr(ref, c) for c in 'xyz'):     # a point: the nearest table
        best, best_d = None, None
        for table, root in _live_tables():
            try:
                loc = root.get_actor_location()
            except Exception:
                continue
            d = (loc.x - ref.x) ** 2 + (loc.y - ref.y) ** 2 + (loc.z - ref.z) ** 2
            if best_d is None or d < best_d:
                best, best_d = table, d
        if best is None:
            raise ValueError("No tables are spawned")
        return best
    raise TypeError(f"Can't find a table from {ref!r}")


def _padded(lo, hi, pad=0.1):
    if hi <= lo:
        span = abs(lo) or 1.0
        return lo - span * 0.5, hi + span * 0.5
    d = (hi - lo) * pad
    return lo - d, hi + d


def plot_columns(table=None, x_col='B', y_col='C', world=None, origin=None,
                 size=300.0, layer=0, orientation='wall_graph',
                 line=True, points=True, color=(0.2, 0.6, 1.0, 1.0),
                 title=None, grid=True, xscale='linear', yscale='linear'):
    """Plot column *y_col* (y) against column *x_col* (x) of *table* and
    return the MathPlotter. *table* is anything find_table() takes (None:
    the selected table). The plot is about *size* UU across, centred on
    *origin* (an FVector; above the table when None). *line* joins the
    points in x order; *points* draws a sphere at each. xscale / yscale
    'log' draws that axis in powers of ten (rows with values <= 0 there are
    left out), for numbers spanning many of them."""
    table = find_table(table)
    xs, ys, x_label, y_label = column_xy(table, x_col, y_col, layer)
    if not xs:
        raise ValueError(f"No rows with numbers in both column {x_col} and {y_col}")

    from unreal_engine import FVector
    from ..ue_math_plotter import (create_plotter, PlotBounds, to_scale,
                                   from_scale, check_scale)
    check_scale(xscale), check_scale(yscale)
    if world is None:
        from unreal_engine_tools import get_world
        world = get_world()

    # Ranges where the points are drawn (log10 of the data on a log axis)
    drawn = [(to_scale(x, xscale), to_scale(y, yscale)) for x, y in zip(xs, ys)]
    drawn = [(X, Y) for X, Y in drawn if math.isfinite(X) and math.isfinite(Y)]
    if not drawn:
        raise ValueError("No rows with values > 0 on the log axes")
    x_range = _padded(min(X for X, _ in drawn), max(X for X, _ in drawn))
    y_range = _padded(min(Y for _, Y in drawn), max(Y for _, Y in drawn))
    span = max(x_range[1] - x_range[0], y_range[1] - y_range[0])
    units = size / span                     # UU per drawn unit

    # Move the plot so the middle of the data, not data (0, 0), is at origin
    bounds = PlotBounds(x_range, y_range, (-1, 1), units, orientation)
    mid = bounds.to_uu((x_range[0] + x_range[1]) / 2,
                       (y_range[0] + y_range[1]) / 2)
    o = origin
    if o is None:
        at = _where(table)
        o = (FVector(at.x, at.y, at.z + size) if at is not None
             else FVector(0, 0, 0))
    p = create_plotter(world=world,
                       origin=FVector(o.x - mid.x, o.y - mid.y, o.z - mid.z),
                       x_range=[from_scale(v, xscale) for v in x_range],
                       y_range=[from_scale(v, yscale) for v in y_range],
                       z_range=(-1, 1), units_per_uu=units,
                       orientation=orientation, xscale=xscale, yscale=yscale)

    if grid:
        p.grid(True, spacing=_nice_step(span))
    pairs = sorted(zip(xs, ys))
    if line and len(pairs) > 1:
        for a, b in zip(pairs, pairs[1:]):
            p.line(a, b, color=color)
    if points:
        p.scatter(pairs, color=color)
    p.xlabel(x_label).ylabel(y_label)
    p.title(title if title is not None else f"{y_label} vs {x_label}")
    p.show()
    return p


def _nice_step(span, ticks=8):
    """A 1, 2 or 5 times a power of ten giving about *ticks* grid lines."""
    raw = span / ticks
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag
