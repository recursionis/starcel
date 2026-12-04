"""
startup_watch — time a slow startup and frozen frames, from the game
thread only.

No background thread: an earlier version sampled the game thread from a
Python thread, and UE crashed in _PyEval_EvalFrame the moment Play started
(this editor runs Python 3.9 through a plugin built against 3.7 headers,
so extra Python threads are not safe here).  Everything below runs inside
calls main.py makes on the game thread, and every public function swallows
its own errors so the watch can never break Play.

What it records, in ``Saved/Logs/StartupWatch.log`` (flushed per line):

  * how long each named phase took (``mark()`` boundaries),
  * an actor census by class at the end of begin_play (``census()``),
  * every frame time for the first ``FRAME_LOG_FIRST`` ticks, and any
    frame slower than ``SLOW_FRAME`` after that,
  * for each long gap between ticks: how much CPU the game thread and the
    whole process used during it (Windows API) - near 100% game-thread CPU
    means the game thread was busy, near 0% means it was waiting on
    another thread (render thread / GPU / loading),
  * optionally an engine stats capture (``stat startfile`` ...
    ``stat stopfile``) around the first frames after begin_play, so the
    frozen frame can be opened in Session Frontend > Profiler with a full
    per-scope breakdown.  File lands in Saved/Profiling/UnrealStats/.
"""

import collections
import os
import sys
import time

FRAME_LOG_FIRST = 60    # log every frame time for this many ticks
SLOW_FRAME = 0.5        # after that, log only frames slower than this (s)
STALL = 2.0             # gaps longer than this get a CPU breakdown (s)
CAPTURE_STATS = True    # capture_stats() runs `stat startfile`
STATS_STOP_AFTER = 30   # ticks after the capture starts before `stat stopfile`

_STATE_KEY = '_startup_watch_state'   # kept on sys so module reloads share it


def _log_path():
    try:
        import unreal_engine as ue
        root = os.path.dirname(os.path.abspath(ue.get_content_dir()))
    except Exception:
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    d = os.path.join(root, 'Saved', 'Logs')
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, 'StartupWatch.log')


def _ue_log(msg):
    try:
        import unreal_engine as ue
        ue.log(msg)
    except Exception:
        print(msg)


def _console(cmd):
    from unreal_engine.classes import KismetSystemLibrary
    from unreal_engine_tools import get_world
    KismetSystemLibrary.ExecuteConsoleCommand(get_world(), cmd)


class _Cpu:
    """CPU seconds used by the game thread and the whole process."""

    # Plain kernel32 calls through ctypes.  Deliberately NOT psutil: its
    # _psutil_windows.pyd links the version-agnostic python3.dll, and the one
    # in UE's Python folder forwards to python37.dll, which is never
    # initialised in this editor (it runs python39.dll) - importing psutil
    # in UE crashes with a null thread state in _PyEval_EvalFrame.

    def __init__(self):
        self.ok = False
        try:
            import ctypes
            from ctypes import wintypes

            class _MemCounters(ctypes.Structure):
                _fields_ = [('cb', wintypes.DWORD),
                            ('PageFaultCount', wintypes.DWORD),
                            ('PeakWorkingSetSize', ctypes.c_size_t),
                            ('WorkingSetSize', ctypes.c_size_t),
                            ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                            ('QuotaPagedPoolUsage', ctypes.c_size_t),
                            ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                            ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                            ('PagefileUsage', ctypes.c_size_t),
                            ('PeakPagefileUsage', ctypes.c_size_t)]

            k = ctypes.WinDLL('kernel32')
            pft = ctypes.POINTER(wintypes.FILETIME)
            k.GetCurrentThread.restype = wintypes.HANDLE
            k.GetCurrentProcess.restype = wintypes.HANDLE
            k.GetThreadTimes.argtypes = [wintypes.HANDLE, pft, pft, pft, pft]
            k.GetThreadTimes.restype = wintypes.BOOL
            k.GetProcessTimes.argtypes = [wintypes.HANDLE, pft, pft, pft, pft]
            k.GetProcessTimes.restype = wintypes.BOOL
            k.K32GetProcessMemoryInfo.argtypes = [
                wintypes.HANDLE, ctypes.POINTER(_MemCounters), wintypes.DWORD]
            k.K32GetProcessMemoryInfo.restype = wintypes.BOOL
            self._k, self._ct, self._FT, self._MC = k, ctypes, wintypes.FILETIME, _MemCounters
            self.ok = True
        except Exception:
            pass

    @staticmethod
    def _secs(ft):
        return ((ft.dwHighDateTime << 32) | ft.dwLowDateTime) / 1e7

    def _times(self, fn, handle):
        ft = [self._FT() for _ in range(4)]
        if not fn(handle, *[self._ct.byref(f) for f in ft]):
            return None
        return self._secs(ft[2]) + self._secs(ft[3])   # kernel + user

    def read(self):
        """(wall, game-thread cpu s or None, process cpu s or None, RSS MB).
        Must be called on the game thread.  ~microseconds."""
        now = time.monotonic()
        if not self.ok:
            return now, None, None, None
        gt = pc = rss = None
        try:
            k = self._k
            gt = self._times(k.GetThreadTimes, k.GetCurrentThread())
            proc = k.GetCurrentProcess()
            pc = self._times(k.GetProcessTimes, proc)
            mc = self._MC()
            mc.cb = self._ct.sizeof(mc)
            if k.K32GetProcessMemoryInfo(proc, self._ct.byref(mc), mc.cb):
                rss = mc.WorkingSetSize / 1e6
        except Exception:
            pass
        return now, gt, pc, rss

    @staticmethod
    def describe(a, b):
        """Text for the interval between two read() results."""
        wall = b[0] - a[0]
        bits = []
        if wall > 0 and a[1] is not None and b[1] is not None:
            bits.append(f'game thread CPU {100.0 * (b[1] - a[1]) / wall:.0f}%')
        if wall > 0 and a[2] is not None and b[2] is not None:
            bits.append(f'process CPU {100.0 * (b[2] - a[2]) / wall:.0f}% '
                        f'(100% = one core)')
        if b[3] is not None:
            delta = f', {b[3] - a[3]:+.0f} MB' if a[3] is not None else ''
            bits.append(f'RSS {b[3]:.0f} MB{delta}')
        return ', '.join(bits) or 'no CPU data'


class _Watch:
    def __init__(self, path):
        self.path = path
        self.t_start = time.monotonic()
        self.cpu = _Cpu()
        self.phase = None
        self.phase_t0 = None
        self.phase_cpu = None
        self.last_tick = None
        self.last_cpu = None
        self.frames = 0
        self.stats_started_at = None
        self.closed = False
        self._file = open(path, 'a', encoding='utf-8', buffering=1)

    def write(self, msg):
        if self.closed:
            return
        t = time.monotonic() - self.t_start
        try:
            self._file.write(f'[{time.strftime("%H:%M:%S")} +{t:7.2f}s] {msg}\n')
        except Exception:
            pass

    def mark(self, name):
        snap = self.cpu.read()
        if self.phase is not None:
            self.write(f'END   {self.phase}  {snap[0] - self.phase_t0:.2f}s  '
                       f'({_Cpu.describe(self.phase_cpu, snap)})')
        self.phase, self.phase_t0, self.phase_cpu = name, snap[0], snap
        self.write(f'PHASE {name}')

    def start_stats(self):
        if not CAPTURE_STATS or self.stats_started_at is not None:
            return
        try:
            _console('stat startfile')
            self.stats_started_at = self.frames
            self.write('stats capture started (stat startfile)')
        except Exception as e:
            self.write(f'stat startfile failed: {type(e).__name__}: {e}')

    def stop_stats(self):
        if self.stats_started_at is None:
            return
        self.stats_started_at = None
        try:
            _console('stat stopfile')
            self.write('stats capture stopped (stat stopfile) - open the newest '
                       'file in Saved/Profiling/UnrealStats/ with Window > '
                       'Developer Tools > Session Frontend > Profiler > Load')
        except Exception as e:
            self.write(f'stat stopfile failed: {type(e).__name__}: {e}')

    def tick(self, dt):
        snap = self.cpu.read()
        now = snap[0]
        gap = None if self.last_tick is None else now - self.last_tick
        self.frames += 1
        if self.frames == 1:
            wait = now - self.phase_t0 if self.phase_t0 is not None else 0.0
            self.write(f'FIRST TICK  dt={dt:.3f}s, {wait:.2f}s after phase '
                       f'"{self.phase}" began')
            if self.phase_cpu is not None and wait > STALL:
                self.write(f'STALL before first tick: {wait:.1f}s  '
                           f'({_Cpu.describe(self.phase_cpu, snap)})')
                _ue_log(f'startup_watch: {wait:.1f}s from "{self.phase}" to the '
                        f'first tick. Details: {self.path}')
            self.mark('ticking')
        elif gap is not None and gap > STALL:
            self.write(f'STALL frame {self.frames}: {gap:.1f}s since the last tick  '
                       f'({_Cpu.describe(self.last_cpu, snap)})')
            _ue_log(f'startup_watch: frame {self.frames} took {gap:.1f}s. '
                    f'Details: {self.path}')
        elif self.frames <= FRAME_LOG_FIRST or (gap and gap > SLOW_FRAME):
            self.write(f'frame {self.frames:5d}  gap={gap:7.3f}s  dt={dt:.3f}s')
        self.last_tick, self.last_cpu = now, snap
        if (self.stats_started_at is not None
                and self.frames - self.stats_started_at >= STATS_STOP_AFTER):
            self.stop_stats()

    def census(self, world=None, top=25):
        t0 = time.monotonic()
        if world is None:
            from unreal_engine_tools import get_world
            world = get_world()
        counts = collections.Counter()
        for a in world.all_actors():
            try:
                counts[a.get_class().get_name()] += 1
            except Exception:
                counts['?'] += 1
        self.write(f'CENSUS {sum(counts.values())} actors, {len(counts)} classes '
                   f'({time.monotonic() - t0:.2f}s to count)')
        for cls, c in counts.most_common(top):
            self.write(f'    {c:6d}  {cls}')

    def stop(self):
        self.stop_stats()
        if self.phase is not None:
            self.mark('stopped')
        self.write('watch stopped')
        self.closed = True
        try:
            self._file.close()
        except Exception:
            pass


def _get():
    w = getattr(sys, _STATE_KEY, None)
    return None if w is None or w.closed else w


def _safe(fn):
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except Exception as e:
            try:
                _ue_log(f'startup_watch.{fn.__name__} failed: {type(e).__name__}: {e}')
            except Exception:
                pass
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


@_safe
def start():
    """Start (or restart) the watch."""
    old = getattr(sys, _STATE_KEY, None)
    if old is not None and not old.closed:
        old.stop()
    w = _Watch(_log_path())
    setattr(sys, _STATE_KEY, w)
    w.write('=' * 70)
    w.write('watch started (game thread only, cpu stats='
            f'{"yes" if w.cpu.ok else "no"})')


@_safe
def begin(name, max_age=120.0):
    """Mark *name*, first restarting the watch if it is missing or older
    than *max_age* s (main.py is imported once per editor session, so a
    second Play needs a fresh watch)."""
    w = _get()
    if w is None or time.monotonic() - w.t_start > max_age:
        start()
    mark(name)


@_safe
def mark(name):
    w = _get()
    if w is not None:
        w.mark(name)


@_safe
def tick(dt):
    w = _get()
    if w is not None:
        w.tick(dt)


@_safe
def note(msg):
    w = _get()
    if w is not None:
        w.write(msg)


@_safe
def census(world=None, top=25):
    """Write actor counts by class to the watch log."""
    w = _get()
    if w is not None:
        w.census(world, top)


@_safe
def capture_stats():
    """Start an engine stats capture; it stops itself STATS_STOP_AFTER
    ticks later."""
    w = _get()
    if w is not None:
        w.start_stats()


@_safe
def stop():
    w = _get()
    if w is not None:
        w.stop()
