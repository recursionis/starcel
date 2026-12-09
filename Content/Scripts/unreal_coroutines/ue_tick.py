"""
ue_tick.py - drive the default scheduler from an Unreal ticker.

spawn() calls ensure_installed() itself when running inside Unreal, so you
rarely need this module directly. Main.end_play removes every ticker in
unreal_engine_tools.tickers; the next spawn() after that (next PIE session)
cancels the previous session's leftover tasks and installs a fresh ticker.

To tick from a PyActor instead (e.g. tied to that actor's lifetime), make your
own Scheduler and call scheduler.tick(dt) from the actor's tick().
"""

import traceback

from . import core

_ticker = None


def _tickers():
    try:
        from unreal_engine_tools import tickers
        return tickers
    except Exception:
        return None


def is_installed():
    if _ticker is None:
        return False
    tickers = _tickers()
    return tickers is None or _ticker in tickers


def ensure_installed():
    """Install the ticker unless it is already running."""
    if not is_installed():
        install()


def install():
    """(Re)start ticking the default scheduler every frame. Leftover tasks from
    an earlier play session are cancelled first."""
    global _ticker
    import unreal_engine as ue
    uninstall()
    sched = core.get_scheduler()
    sched.on_error = _log_error
    _ticker = ue.add_ticker(_on_tick, 0.0)
    tickers = _tickers()
    if tickers is not None:
        tickers.append(_ticker)         # Main.end_play removes it


def uninstall():
    """Cancel all tasks and stop ticking."""
    global _ticker
    core.get_scheduler().cancel_all()
    if _ticker is None:
        return
    import unreal_engine as ue
    tickers = _tickers()
    if tickers is not None and _ticker in tickers:
        tickers.remove(_ticker)
        try:
            ue.remove_ticker(_ticker)
        except Exception:
            pass
    _ticker = None


def _on_tick(dt):
    try:
        core.get_scheduler().tick(dt)
    except Exception as e:
        _log_error(None, e)
    return True


def _log_error(task, exc):
    import unreal_engine as ue
    where = f'task {task.name}' if task is not None else 'callback'
    text = ''.join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    ue.log_error(f'unreal_coroutines: unhandled error in {where}:\n{text}')
