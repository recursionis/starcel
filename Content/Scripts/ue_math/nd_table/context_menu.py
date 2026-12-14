"""
Right-click menu of a table's cells, as in Google Sheets.

A right click on a cell selects it (unless it is already selected) and opens
the menu at the mouse:

    Cut, Copy, Paste                     Ctrl+X / C / V
    Paste special >  Values only, Format only
    Insert N rows above / below, N columns left / right,
           N layers in front / behind (3D)
    Insert cells >   shift right, shift down
    Delete rows / columns / layers
    Delete cells >   shift left, shift up

Rows are the table's first axis (the number in A1), columns the second (the
letter), layers the third (the script letter), whichever way the camera
looks. Inserting moves the cells after the selection along and grows the
table when filled cells would fall off its end; deleting moves the cells
after it back. Formulas have their references moved with the cells.

The menu is a native Windows popup (TrackPopupMenuEx): it runs its own
message loop, so the game waits while it is open. It opens a couple of
ticks after the click, so the new selection is drawn first.

items(sheet) builds the menu with no Unreal or Windows (tested offline).
"""
import sys

PAUSE_TICKS = 2             # ticks between the click and the menu
_pending = None             # [sheet, ticks left, (x, y) on the screen]


def _plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _span(word, lo, hi, label):
    if lo == hi:
        return f"Delete {word}"
    return f"Delete {word}s {label(lo)} - {label(hi)}"


def _col(p):
    from .cell_selection import col_label
    return col_label(p)


def _layer(p):
    from .cell_selection import layer_label
    return layer_label(p)


def items(sel_range, ndim, can_paste=True, has_clip_format=False):
    """The menu for the selected range *sel_range* (a cell_selection.Range)
    of a table of *ndim* axes: a list of (key, label, shortcut, enabled),
    None for a separator, or (label, [items]) for a submenu."""
    lo, hi = sel_range.lo, sel_range.hi
    lines = ndim <= 3           # inserting / deleting lines of 4D+ tables: no
    n = [hi[a] - lo[a] + 1 for a in range(ndim)]
    out = [
        ('cut', 'Cut', 'Ctrl+X', True),
        ('copy', 'Copy', 'Ctrl+C', True),
        ('paste', 'Paste', 'Ctrl+V', can_paste),
        ('Paste special', [
            ('paste_values', 'Values only', 'Ctrl+Shift+V', can_paste),
            ('paste_format', 'Format only', '', has_clip_format),
        ]),
        None,
        ('insert_0', f"Insert {_plural(n[0], 'row')} above", '', lines),
        ('insert_after_0', f"Insert {_plural(n[0], 'row')} below", '', lines),
    ]
    if ndim >= 2:
        out.append(('insert_1', f"Insert {_plural(n[1], 'column')} left", '', lines))
        out.append(('insert_after_1', f"Insert {_plural(n[1], 'column')} right", '',
                    lines))
    if ndim >= 3:
        out.append(('insert_2', f"Insert {_plural(n[2], 'layer')} in front", '', lines))
        out.append(('insert_after_2', f"Insert {_plural(n[2], 'layer')} behind", '',
                    lines))
    else:                       # makes the table 3D (Sheet.add_axes)
        out.append(('insert_after_2', "Insert 1 layer behind", '', lines))
    if ndim >= 2:
        out.append(('Insert cells', [
            ('insert_cells_1', 'Insert cells and shift right', '', lines),
            ('insert_cells_0', 'Insert cells and shift down', '', lines),
        ]))
    out.append(None)
    out.append(('delete_0', _span('row', lo[0], hi[0], lambda p: str(p + 1)), '', lines))
    if ndim >= 2:
        out.append(('delete_1', _span('column', lo[1], hi[1], _col), '', lines))
    if ndim >= 3:
        out.append(('delete_2', _span('layer', lo[2], hi[2], _layer), '', lines))
    if ndim >= 2:
        out.append(('Delete cells', [
            ('delete_cells_1', 'Delete cells and shift left', '', lines),
            ('delete_cells_0', 'Delete cells and shift up', '', lines),
        ]))
    return out


def run(sheet, key):
    """Do what the menu item *key* says to *sheet*."""
    from .sheet_selection import screen_axes
    if key == 'cut':
        sheet.copy(cut=True)
    elif key == 'copy':
        sheet.copy()
    elif key in ('paste', 'paste_values'):
        sheet.paste(screen_axes(sheet.renderer), values_only=key == 'paste_values')
    elif key == 'paste_format':
        sheet.paste_format()
    elif key.startswith('insert_cells_'):
        sheet.insert_cells(int(key[-1]))
    elif key.startswith('delete_cells_'):
        sheet.delete_cells(int(key[-1]))
    elif key.startswith('insert_after_'):
        sheet.insert_lines(int(key[-1]), after=True)
    elif key.startswith('insert_'):
        sheet.insert_lines(int(key[-1]))
    elif key.startswith('delete_'):
        sheet.delete_lines(int(key[-1]))


# ---- Opening it (Unreal's game thread) ----

def request(sheet):
    """Open the menu for *sheet* at the mouse, after PAUSE_TICKS ticks."""
    global _pending
    _pending = [sheet, PAUSE_TICKS, _cursor_pos()]


def tick():
    """Called each tick (PyActorText3D's global tick). True when the menu
    was open (the caller should forget input that happened meanwhile)."""
    global _pending
    if _pending is None:
        return False
    _pending[1] -= 1
    if _pending[1] > 0:
        return False
    sheet, _, where = _pending
    _pending = None
    from . import sheet_selection
    if sheet_selection.active() is not sheet:
        return False
    rng = sheet.sel.last
    ndim = len(rng.lo)
    clip = sheet._clip
    menu = items(rng, ndim, can_paste=True,
                 has_clip_format=clip is not None and bool(clip.get('formats')))
    key = _popup(menu, where)
    if key:
        try:
            run(sheet, key)
        except Exception as e:
            import unreal_engine as ue
            ue.log_warning(f"Table menu: {key}: {e!r}")
    return True


def _user32():
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL('user32', use_last_error=True)
    u.CreatePopupMenu.restype = wintypes.HMENU
    u.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t,
                              wintypes.LPCWSTR]
    u.TrackPopupMenuEx.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int,
                                   ctypes.c_int, wintypes.HWND, ctypes.c_void_p]
    u.TrackPopupMenuEx.restype = ctypes.c_int
    u.DestroyMenu.argtypes = [wintypes.HMENU]
    u.GetActiveWindow.restype = wintypes.HWND
    u.GetForegroundWindow.restype = wintypes.HWND
    u.SetForegroundWindow.argtypes = [wintypes.HWND]
    u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                               wintypes.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.c_void_p]
    u.GetWindowThreadProcessId.restype = wintypes.DWORD
    return u


def _cursor_pos():
    try:
        import ctypes
        from ctypes import wintypes
        p = wintypes.POINT()
        ctypes.WinDLL('user32').GetCursorPos(ctypes.byref(p))
        return p.x, p.y
    except Exception:
        return None


def _owner(u):
    """A window of this thread to own the menu (the game's), or None."""
    import ctypes
    hwnd = u.GetActiveWindow()
    if hwnd:
        return hwnd
    hwnd = u.GetForegroundWindow()
    if hwnd and u.GetWindowThreadProcessId(hwnd, None) == \
            ctypes.WinDLL('kernel32').GetCurrentThreadId():
        return hwnd
    return None


MF_STRING, MF_GRAYED, MF_POPUP, MF_SEPARATOR = 0x0, 0x1, 0x10, 0x800
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x2, 0x100, 0x80
WM_NULL = 0


def _popup(menu, where):
    """Show *menu* (see items) at *where* (screen pixels); the chosen key or
    None."""
    if sys.platform != 'win32':
        return None
    import unreal_engine as ue
    try:
        u = _user32()
    except Exception as e:
        ue.log_warning(f"Table menu: no user32: {e!r}")
        return None
    hwnd = _owner(u)
    if hwnd is None:
        ue.log_warning("Table menu: no game window to open it on")
        return None
    where = where or _cursor_pos() or (0, 0)
    keys = []
    handles = []

    def build(entries):
        h = u.CreatePopupMenu()
        handles.append(h)
        for entry in entries:
            if entry is None:
                u.AppendMenuW(h, MF_SEPARATOR, 0, None)
            elif isinstance(entry[1], list):
                u.AppendMenuW(h, MF_POPUP, build(entry[1]), entry[0])
            else:
                key, label, shortcut, enabled = entry
                keys.append(key)
                text = f"{label}\t{shortcut}" if shortcut else label
                u.AppendMenuW(h, MF_STRING | (0 if enabled else MF_GRAYED),
                              len(keys), text)
        return h

    root = build(menu)
    try:
        u.SetForegroundWindow(hwnd)
        chosen = u.TrackPopupMenuEx(root, TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
                                    int(where[0]), int(where[1]), hwnd, None)
        u.PostMessageW(hwnd, WM_NULL, 0, 0)     # so it closes on a click away
    finally:
        u.DestroyMenu(root)                      # its submenus too
    return keys[chosen - 1] if 0 < chosen <= len(keys) else None
