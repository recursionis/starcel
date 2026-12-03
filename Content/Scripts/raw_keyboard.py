"""Buffered keyboard input that doesn't drop keys when the game lags.

Polling GetAsyncKeyState once per frame (what PyActorText3D used to do)
only sees keys that are *down at the moment of the poll*.  When a frame
takes 100+ ms, a quick tap (press + release inside one frame) is never
seen, and two keys pressed in the same frame come out in VK-code order
instead of the order they were typed.

This module registers for Win32 Raw Input on a private message-only
window owned by a background thread.  Windows queues every key event in
that thread's message queue, so nothing is lost while the game thread is
busy, and order is preserved.  The thread blocks in GetMessageW (ctypes
releases the GIL there), so it costs nothing while idle and never stalls
other programs' keyboard input the way a low-level hook would.

Each event carries a 256-byte key-state snapshot taken at the moment of
the event, so Shift/Ctrl/Alt are read as they were when the key was
pressed, not when the game finally gets around to processing it.

No `unreal_engine` import: this runs (and is tested) in plain Python.

    kb = raw_keyboard.start()        # None if Raw Input is unavailable
    for ev in kb.drain(): ...        # KeyEvent(vk, down, repeat, make_code, flags, kb_state)
"""
import collections
import ctypes
import sys
import threading
from ctypes import wintypes

__all__ = ['KeyEvent', 'RawKeyboard', 'start', 'stop', 'current']

KeyEvent = collections.namedtuple(
    'KeyEvent', 'vk down repeat make_code flags kb_state')

WM_INPUT = 0x00FF
WM_QUIT = 0x0012
RID_INPUT = 0x10000003
RIM_TYPEKEYBOARD = 1
RIDEV_INPUTSINK = 0x00000100
RIDEV_REMOVE = 0x00000001
RI_KEY_BREAK = 0x01
RI_KEY_E0 = 0x02
HWND_MESSAGE = wintypes.HWND(-3)

# Generic modifier VK -> (left VK, right VK).  Raw Input reports the
# generic code; ToUnicode and our modifier probes want both forms set.
_MOD_LR = {0x10: (0xA0, 0xA1), 0x11: (0xA2, 0xA3), 0x12: (0xA4, 0xA5)}

# Keep at most this many undrained events (game paused / no one draining).
MAX_QUEUE = 512

LRESULT = ctypes.c_ssize_t


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [('usUsagePage', wintypes.USHORT), ('usUsage', wintypes.USHORT),
                ('dwFlags', wintypes.DWORD), ('hwndTarget', wintypes.HWND)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [('dwType', wintypes.DWORD), ('dwSize', wintypes.DWORD),
                ('hDevice', wintypes.HANDLE), ('wParam', wintypes.WPARAM)]


class RAWKEYBOARD(ctypes.Structure):
    _fields_ = [('MakeCode', wintypes.USHORT), ('Flags', wintypes.USHORT),
                ('Reserved', wintypes.USHORT), ('VKey', wintypes.USHORT),
                ('Message', wintypes.UINT), ('ExtraInformation', wintypes.ULONG)]


class RAWINPUT_KB(ctypes.Structure):
    _fields_ = [('header', RAWINPUTHEADER), ('keyboard', RAWKEYBOARD),
                ('_pad', ctypes.c_byte * 16)]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.UINT), ('style', wintypes.UINT),
                ('lpfnWndProc', ctypes.c_void_p), ('cbClsExtra', ctypes.c_int),
                ('cbWndExtra', ctypes.c_int), ('hInstance', wintypes.HINSTANCE),
                ('hIcon', wintypes.HICON), ('hCursor', wintypes.HANDLE),
                ('hbrBackground', wintypes.HBRUSH),
                ('lpszMenuName', wintypes.LPCWSTR),
                ('lpszClassName', wintypes.LPCWSTR), ('hIconSm', wintypes.HICON)]


def _api():
    u = ctypes.WinDLL('user32', use_last_error=True)
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT,
                                 wintypes.WPARAM, wintypes.LPARAM]
    u.DefWindowProcW.restype = LRESULT
    u.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    u.RegisterClassExW.restype = wintypes.ATOM
    u.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    u.CreateWindowExW.restype = wintypes.HWND
    u.DestroyWindow.argtypes = [wintypes.HWND]
    u.RegisterRawInputDevices.argtypes = [
        ctypes.POINTER(RAWINPUTDEVICE), wintypes.UINT, wintypes.UINT]
    u.RegisterRawInputDevices.restype = wintypes.BOOL
    u.GetRawInputData.argtypes = [
        wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p,
        ctypes.POINTER(wintypes.UINT), wintypes.UINT]
    u.GetRawInputData.restype = wintypes.UINT
    u.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                              wintypes.UINT, wintypes.UINT]
    u.GetMessageW.restype = wintypes.BOOL
    u.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    u.DispatchMessageW.restype = LRESULT
    u.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT,
                                     wintypes.WPARAM, wintypes.LPARAM]
    u.PostThreadMessageW.restype = wintypes.BOOL
    k.GetCurrentThreadId.restype = wintypes.DWORD
    k.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    k.GetModuleHandleW.restype = wintypes.HMODULE
    return u, k


class RawKeyboard:
    """Background Raw Input reader.  Thread-safe: the reader thread only
    appends to a deque; drain() is called from the game thread."""

    def __init__(self):
        self._events = collections.deque(maxlen=MAX_QUEUE)
        self._down = bytearray(256)   # 0x80 = down, as GetKeyboardState
        self._ready = threading.Event()
        self._thread = None
        self._tid = 0
        self.ok = False
        self.error = None

    # ---- lifecycle ----

    def start(self, timeout=2.0):
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name='starcel-raw-keyboard')
        self._thread.start()
        self._ready.wait(timeout)
        return self.ok

    def stop(self, timeout=1.0):
        if self._tid:
            try:
                u, _ = _api()
                u.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout)
        self.ok = False

    @property
    def alive(self):
        return self.ok and self._thread is not None and self._thread.is_alive()

    # ---- game-thread API ----

    def drain(self):
        """Every event since the last drain, oldest first."""
        out = []
        pop = self._events.popleft
        while True:
            try:
                out.append(pop())
            except IndexError:
                return out

    def is_down(self, vk):
        return bool(self._down[vk] & 0x80)

    # ---- reader thread ----

    def _run(self):
        hwnd = None
        try:
            u, k = _api()
            self._u = u
            hinst = k.GetModuleHandleW(None)
            # Our window never needs Python in its wndproc: point it at
            # DefWindowProcW directly so the OS never has to take the GIL.
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = ctypes.cast(u.DefWindowProcW, ctypes.c_void_p)
            wc.hInstance = hinst
            wc.lpszClassName = 'StarcelRawKeyboard'
            u.RegisterClassExW(ctypes.byref(wc))   # fails harmlessly if it exists
            hwnd = u.CreateWindowExW(0, 'StarcelRawKeyboard', None, 0,
                                     0, 0, 0, 0, HWND_MESSAGE, None, hinst, None)
            if not hwnd:
                raise OSError(f'CreateWindowExW failed ({ctypes.get_last_error()})')
            # Usage page 1 / usage 6 = keyboard.  INPUTSINK: keep receiving
            # when another window (the UE viewport) is in front.  No
            # NOLEGACY, so UE still gets its normal WM_KEYDOWN/WM_CHAR.
            rid = RAWINPUTDEVICE(0x01, 0x06, RIDEV_INPUTSINK, hwnd)
            if not u.RegisterRawInputDevices(ctypes.byref(rid), 1,
                                             ctypes.sizeof(RAWINPUTDEVICE)):
                raise OSError(
                    f'RegisterRawInputDevices failed ({ctypes.get_last_error()})')
            self._tid = k.GetCurrentThreadId()
            self.ok = True
        except Exception as e:
            self.error = e
            self.ok = False
            self._ready.set()
            if hwnd:
                try:
                    u.DestroyWindow(hwnd)
                except Exception:
                    pass
            return
        self._ready.set()

        msg = wintypes.MSG()
        buf = RAWINPUT_KB()
        hdr = ctypes.sizeof(RAWINPUTHEADER)
        try:
            while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_INPUT:
                    size = wintypes.UINT(ctypes.sizeof(buf))
                    got = u.GetRawInputData(msg.lParam, RID_INPUT,
                                            ctypes.byref(buf), ctypes.byref(size), hdr)
                    if got != 0xFFFFFFFF and buf.header.dwType == RIM_TYPEKEYBOARD:
                        kb = buf.keyboard
                        self._on_key(kb.VKey, kb.Flags, kb.MakeCode)
                # WM_INPUT must reach DefWindowProc so Windows frees it.
                u.DispatchMessageW(ctypes.byref(msg))
        finally:
            self.ok = False
            try:
                u.RegisterRawInputDevices(
                    ctypes.byref(RAWINPUTDEVICE(0x01, 0x06, RIDEV_REMOVE, None)),
                    1, ctypes.sizeof(RAWINPUTDEVICE))
                u.DestroyWindow(hwnd)
            except Exception:
                pass

    def _on_key(self, vk, flags, make_code):
        """Update key state and queue one event.  Split out for tests."""
        if vk == 0 or vk >= 0xFF:    # 0xFF: fake key from E1 / Pause sequences
            return
        down = not (flags & RI_KEY_BREAK)
        state = self._down
        if vk in _MOD_LR:
            left, right = _MOD_LR[vk]
            if vk == 0x10:
                side = right if make_code == 0x36 else left
            else:
                side = right if flags & RI_KEY_E0 else left
            repeat = down and bool(state[side] & 0x80)
            state[side] = 0x80 if down else 0
            state[vk] = 0x80 if (state[left] or state[right]) else 0
        else:
            repeat = down and bool(state[vk] & 0x80)
            state[vk] = 0x80 if down else 0
        self._events.append(KeyEvent(vk, down, repeat, make_code, flags,
                                     bytes(state)))


# ---- process-wide singleton (survives module reloads via sys) ----

_SYS_ATTR = '_starcel_raw_keyboard'


def current():
    kb = getattr(sys, _SYS_ATTR, None)
    return kb if kb is not None and kb.alive else None


def start():
    """Start (or restart) the shared reader.  Returns it, or None if Raw
    Input couldn't be set up (caller should fall back to polling)."""
    stop()
    kb = RawKeyboard()
    if kb.start():
        setattr(sys, _SYS_ATTR, kb)
        return kb
    try:
        kb.stop()
    except Exception:
        pass
    return None


def stop():
    old = getattr(sys, _SYS_ATTR, None)
    if old is not None:
        try:
            old.stop()
        except Exception:
            pass
        setattr(sys, _SYS_ATTR, None)
