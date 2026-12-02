"""
gaze.py - where the mouse is, and how Marcus's head and eyes turn to it

Nothing here needs Unreal; body.py and maps/marcus_map use it.
"""

import math

HEAD_TURN = 45.0            # degrees his head turns, sideways
HEAD_TILT = 25.0            # and up or down
EYE_TURN = 25.0             # degrees his eyes turn on top of that
EYE_TILT = 20.0
BODY_TURN = 35.0            # beyond this his body turns too


def clamp(v, limit):
    return max(-limit, min(limit, v))


def aim(dx, dy, dz, yaw):
    """(sideways, up) degrees to look along world direction (dx, dy, dz),
    for a body facing *yaw* degrees (the model looks along +Y of its mesh,
    which is turned -90 degrees in the actor). Sideways is positive towards
    his left as seen in the mesh, the way a positive yaw turns +Y."""
    a = math.radians(-(yaw - 90.0))             # into the mesh's own space
    x = dx * math.cos(a) - dy * math.sin(a)
    y = dx * math.sin(a) + dy * math.cos(a)
    return math.degrees(math.atan2(-x, y)), math.degrees(math.atan2(dz, math.hypot(x, y)))


def share(side, up):
    """((head side, head up), (eyes side, eyes up)): the head turns as far as
    it can, the eyes do the rest."""
    head = clamp(side, HEAD_TURN), clamp(up, HEAD_TILT)
    eyes = clamp(side - head[0], EYE_TURN), clamp(up - head[1], EYE_TILT)
    return head, eyes


def ray(px, py, view, fov):
    """Direction (x, y, z) through pixel (px, py) of a camera looking along +X
    with *fov* degrees across a view of (width, height) pixels. Pixels outside
    the view work too: Unreal keeps the horizontal field of view."""
    w, h = view
    t = math.tan(math.radians(fov / 2))
    return 1.0, (px - w / 2) / (w / 2) * t, -(py - h / 2) / (w / 2) * t


_window = []


def cursor_on_screen(view):
    """Where the mouse is, in pixels of the game's view of size *view*
    (width, height); outside the window too. None when it can't be known."""
    try:
        import ctypes
        import os
        from ctypes import wintypes
        user32 = ctypes.WinDLL('user32')
    except (ImportError, OSError, AttributeError):
        return None
    if not _window or not user32.IsWindow(_window[0]):
        _window[:] = []
        pid, found = os.getpid(), []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def each(hwnd, _):
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and user32.IsWindowVisible(hwnd):
                rect = wintypes.RECT()
                user32.GetClientRect(hwnd, ctypes.byref(rect))
                found.append((rect.right * rect.bottom, hwnd))
            return True
        user32.EnumWindows(each, 0)
        if not found:
            return None
        _window.append(max(found)[1])           # the biggest is the game's
    hwnd = _window[0]
    rect, corner, mouse = wintypes.RECT(), wintypes.POINT(0, 0), wintypes.POINT()
    if not (user32.GetClientRect(hwnd, ctypes.byref(rect))
            and user32.ClientToScreen(hwnd, ctypes.byref(corner))
            and user32.GetCursorPos(ctypes.byref(mouse))):
        return None
    if rect.right <= 0 or rect.bottom <= 0:
        return None
    return ((mouse.x - corner.x) * view[0] / rect.right,
            (mouse.y - corner.y) * view[1] / rect.bottom)
