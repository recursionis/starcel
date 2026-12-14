"""Print every closed lambda term, smallest first, forever, without freezing Unreal.

Run this file in Starcel and it keeps printing: each game tick it prints
terms for a few milliseconds, then hands control back to the engine. Every
term goes to the Output Log. Run from a text3d cell, the cell's output also
keeps updating with the latest SHOW_LINES terms (until that cell runs
something else). Stop it with:

    import sys; sys._alllambdafuncs_task.cancel()

Running the file again stops the old printer and starts over.

Offline (plain Python), it just prints until you press Ctrl+C.

The numbers grow fast: 506 terms of size 8, 7558 of size 10, 2.6 million of
size 14. So terms are generated lazily instead of storing every size in a
cache, which would eat all memory around size 14.
"""

import sys
import time
from functools import lru_cache
from itertools import count


# De Bruijn AST:
# ("v", i)       Variable
# ("l", body)    Abstraction
# ("a", f, x)    Application

CACHE_SIZE = 9          # sizes up to this are kept in memory; larger are lazy
TICK_BUDGET = 0.004     # seconds of printing per game tick
SHOW_LINES = 30         # latest terms shown under the cell
SHOW_EVERY = 0.25       # seconds between cell updates (Text3D rebuilds are slow)
SHOW_WIDTH = 120        # longer lines are cut in the cell (not in the log)


@lru_cache(maxsize=None)
def _cached_terms(size, depth):
    return tuple(_gen_terms(size, depth))


def terms(size, depth):
    """Every term of this size whose free variables are below depth."""
    if size <= CACHE_SIZE:
        return _cached_terms(size, depth)
    return _gen_terms(size, depth)


def _gen_terms(size, depth):
    # Rule 1: Variable
    if size == 1:
        for i in range(depth):
            yield ("v", i)
        return

    # Rule 2: Abstraction
    for body in terms(size - 1, depth + 1):
        yield ("l", body)

    # Rule 3: Application
    for left_size in range(1, size - 1):
        right_size = size - 1 - left_size
        for left in terms(left_size, depth):
            for right in terms(right_size, depth):
                yield ("a", left, right)


def pretty(term, env=()):
    kind = term[0]

    if kind == "v":
        return env[term[1]]

    if kind == "l":
        name = f"x{len(env)}"
        return f"(λ{name}.{pretty(term[1], (name,) + env)})"

    if kind == "a":
        return f"({pretty(term[1], env)} {pretty(term[2], env)})"


def enumerate_lambda_terms():
    for size in count(1):
        for term in terms(size, 0):
            yield size, term


def _running_cell_executor():
    """The text3d executor whose cell is running this file, or None."""
    try:
        import cell_context
        cell = cell_context.current()
        if cell is None:
            return None
        for actor in cell.get_world().all_actors():
            try:
                proxy = actor.get_py_proxy()
            except Exception:
                continue
            if getattr(proxy, "_text3d_actor", None) is cell:
                return proxy
    except Exception:
        pass
    return None


class _CellShow:
    """Keeps the running cell's output showing the latest lines."""

    def __init__(self):
        from collections import deque
        self.executor = _running_cell_executor()
        self.lines = deque(maxlen=SHOW_LINES)
        self.next_show = 0.0
        self.code = None    # the cell's code once its run has finished

    def add(self, line):
        if self.executor is not None:
            self.lines.append(line if len(line) <= SHOW_WIDTH
                              else line[:SHOW_WIDTH - 3] + "...")

    def show(self):
        ex = self.executor
        if ex is None or time.perf_counter() < self.next_show:
            return
        self.next_show = time.perf_counter() + SHOW_EVERY
        if self.code is None:
            self.code = getattr(ex, "last_code", None)
        elif getattr(ex, "last_code", None) != self.code:
            self.executor = None    # the cell ran something else: leave it
            return
        try:
            ex._show_output("\n".join(self.lines), None, None)
        except Exception as e:
            print(f"alllambdafuncs: cell display stopped: {e}")
            self.executor = None


async def print_forever():
    from unreal_coroutines import next_tick
    terms_iter = enumerate_lambda_terms()
    cell = _CellShow()      # found now, while the cell's run is going on
    first = True
    while True:
        end = time.perf_counter() + TICK_BUDGET
        while time.perf_counter() < end:
            size, term = next(terms_iter)
            line = f"{size}: {pretty(term)}"
            print(line)
            cell.add(line)
        if not first:       # the first batch is shown by the cell's own run
            cell.show()
        first = False
        await next_tick()


def start():
    """Start printing in Unreal; returns the task (call .cancel() on it)."""
    from unreal_coroutines import spawn
    old = getattr(sys, "_alllambdafuncs_task", None)
    if old is not None:
        old.cancel()
    sys._alllambdafuncs_task = spawn(print_forever(), name="alllambdafuncs")
    return sys._alllambdafuncs_task


try:
    import unreal_engine  # noqa: F401
except ImportError:
    if __name__ == "__main__":
        for size, term in enumerate_lambda_terms():
            print(f"{size}: {pretty(term)}")
else:
    task = start()
