"""
core.py - the scheduler and the Verse-style concurrency primitives.

Plain Python, no Unreal imports: everything here runs (and is tested) offline.
Coroutines are ordinary `async def` functions; this module is the event loop
that runs them, one step per game tick. asyncio is not used and its awaitables
(asyncio.sleep, asyncio futures) do not work here.

Everything is single-threaded: call it from the game thread only.
"""

import heapq
import inspect
import itertools
import sys
import traceback
from collections import deque

__all__ = [
    'Cancelled', 'Future', 'Task', 'Scheduler', 'Event', 'defer',
    'get_scheduler', 'set_scheduler', 'current_task',
    'spawn', 'branch', 'block', 'sync', 'race', 'rush',
    'sleep', 'next_tick', 'wait_until',
]


class Cancelled(BaseException):
    """Thrown into a coroutine when it is cancelled (it lost a race, its
    enclosing sync failed, its branch's owner finished, ...).

    It derives from BaseException, like asyncio.CancelledError, so a plain
    `except Exception` does not swallow it. Clean up with try/finally or defer.
    """


_PENDING, _DONE, _FAILED, _CANCELLED = range(4)

# Tasks whose coroutine is executing right now, innermost last. A task starts
# its children synchronously, so this can be several deep.
_stack = []


def current_task():
    """The Task whose code is running right now, or None outside coroutines."""
    return _stack[-1] if _stack else None


# --------------------------------------------------------------------------
# Future: a value that arrives later
# --------------------------------------------------------------------------

class Future:
    """A result that is not there yet. `await fut` suspends until it is.

    Done-callbacks never run inside set_result itself: they go through the
    scheduler's ready queue, which is drained at once when nothing else is
    running (so an Event signalled from an input callback resumes its waiters
    straight away) or at the end of the current step otherwise.
    """

    def __init__(self, scheduler=None):
        self._sched = scheduler or get_scheduler()
        self._state = _PENDING
        self._value = None
        self._callbacks = []

    # Futures made by this package for one waiter (sleep, Event.wait, gates):
    # cancelled along with that waiter. Futures you create are never touched.
    _internal = False

    def done(self):
        return self._state != _PENDING

    def cancelled(self):
        return self._state == _CANCELLED

    def result(self):
        if self._state == _DONE:
            return self._value
        if self._state == _PENDING:
            raise RuntimeError('result() of a future that is not done')
        if self._state == _CANCELLED:
            raise Cancelled()
        raise self._value

    def exception(self):
        if self._state == _PENDING:
            raise RuntimeError('exception() of a future that is not done')
        if self._state == _CANCELLED:
            raise Cancelled()
        return self._value if self._state == _FAILED else None

    def set_result(self, value=None):
        self._resolve(_DONE, value)

    def set_exception(self, exc):
        self._resolve(_FAILED, exc)

    def cancel(self):
        if self.done():
            return False
        self._resolve(_CANCELLED, None)
        return True

    def add_done_callback(self, fn):
        """fn(future) runs once this is done (soon, if it already is)."""
        if self.done():
            self._sched.call_soon(fn, self)
        else:
            self._callbacks.append(fn)

    def remove_done_callback(self, fn):
        try:
            self._callbacks.remove(fn)
        except ValueError:
            pass

    def _resolve(self, state, value):
        if self._state != _PENDING:
            raise RuntimeError(f'{self!r} is already done')
        self._state, self._value = state, value
        callbacks, self._callbacks = self._callbacks, []
        for fn in callbacks:
            self._sched.call_soon(fn, self)

    def __await__(self):
        if not self.done():
            yield self
        return self.result()

    __iter__ = __await__

    def __repr__(self):
        state = ('pending', 'done', 'failed', 'cancelled')[self._state]
        return f'<{type(self).__name__} {state}>'


# --------------------------------------------------------------------------
# Task: a running coroutine
# --------------------------------------------------------------------------

class Task(Future):
    """A coroutine being run by the scheduler. Also a Future of its result.

    The coroutine starts running immediately, inside the constructor, up to its
    first suspension, like a Verse expression starting as soon as it is reached.
    """

    def __init__(self, coro, scheduler=None, name=None):
        super().__init__(scheduler)
        self._coro = coro
        self.name = name or getattr(coro, '__qualname__', None) or repr(coro)
        self._waiting = None            # the Future we are suspended on
        self._cancel_pending = False    # cancel() was called while running
        self._cancelling = False        # Cancelled has been thrown into us
        self._branches = {}             # cancelled when this task finishes
        self._rush_losers = {}          # cancelled only if this task is
        self._sched._live[self] = None
        self._step()

    def cancel(self):
        """Stop the coroutine: Cancelled is raised at its current await, so its
        finally blocks and defers run now. Returns False if already done."""
        if self.done():
            return False
        if self in _stack:
            # Executing (perhaps starting a child that cancels us): a running
            # generator cannot be thrown into, so stop it at its next await.
            self._cancel_pending = True
            return True
        self._unwait()
        self._step(exc=Cancelled())
        return True

    # -- internals --

    def _unwait(self):
        fut, self._waiting = self._waiting, None
        if fut is not None:
            fut.remove_done_callback(self._wakeup)
            if fut._internal and not fut._callbacks:
                fut.cancel()        # nobody else waits on it: drop it

    def _wakeup(self, fut):
        if fut is not self._waiting or self.done():
            return              # stale: we were cancelled meanwhile
        self._waiting = None
        if fut._state == _DONE:
            self._step(fut._value)
        elif fut._state == _CANCELLED:
            self._step(exc=Cancelled())
        else:
            self._step(exc=fut._value)

    def _step(self, value=None, exc=None):
        try:
            while True:
                if self._cancel_pending and not isinstance(exc, Cancelled):
                    value, exc = None, Cancelled()
                self._cancel_pending = False
                if isinstance(exc, Cancelled):
                    self._cancelling = True
                _stack.append(self)
                try:
                    if exc is not None:
                        yielded = self._coro.throw(exc)
                    else:
                        yielded = self._coro.send(value)
                except StopIteration as e:
                    self._finish(_DONE, e.value)
                    return
                except Cancelled:
                    self._finish(_CANCELLED, None)
                    return
                except Exception as e:
                    self._finish(_FAILED, e)
                    return
                except BaseException as e:     # KeyboardInterrupt, SystemExit
                    self._finish(_FAILED, e)
                    raise
                finally:
                    _stack.pop()

                if not isinstance(yielded, Future):
                    value, exc = None, TypeError(
                        f'{self.name} awaited {yielded!r}; only unreal_coroutines '
                        f'awaitables work here (asyncio ones do not)')
                    continue
                if self._cancel_pending:
                    value, exc = None, Cancelled()
                    continue
                if self._cancelling:
                    # Caught Cancelled and suspended again. Verse forbids
                    # suspending while cancelling and so do we: close it.
                    self._coro.close()
                    self._finish(_CANCELLED, None)
                    self._sched.report(self, RuntimeError(
                        f'{self.name} suspended after being cancelled; '
                        f'clean-up code must not await'))
                    return
                self._waiting = yielded
                yielded.add_done_callback(self._wakeup)
                return
        finally:
            self._sched._kick()

    def _finish(self, state, value):
        self._sched._live.pop(self, None)
        for t in list(self._branches):
            t.cancel()
        losers = list(self._rush_losers)
        self._branches = self._rush_losers = {}
        if state == _CANCELLED:
            for t in losers:
                t.cancel()
        unobserved = state == _FAILED and not self._callbacks
        self._resolve(state, value)
        if unobserved:
            self._sched.report(self, value)

    def _adopt(self, child, group):
        group[child] = None
        child.add_done_callback(lambda t: group.pop(t, None))

    def __repr__(self):
        return f'<Task {self.name} {super().__repr__()[1:-1].split()[-1]}>'


# --------------------------------------------------------------------------
# Scheduler: the event loop, ticked once per frame
# --------------------------------------------------------------------------

class Scheduler:
    """Runs tasks. Call tick(dt) once per frame (ue_tick.install() does that
    with an Unreal ticker), or run_until_complete() to drive it offline."""

    def __init__(self, on_error=None):
        self.time = 0.0             # seconds of tick() time so far
        self.frame = 0
        self.on_error = on_error or _print_error
        self._ready = deque()
        self._timers = []           # heap of (due time, seq, Future)
        self._next_tick = []
        self._seq = itertools.count()
        self._draining = False
        self._live = {}             # unfinished tasks, in creation order

    # public

    def tick(self, dt):
        """Advance time by dt seconds and resume everything that is due."""
        self.time += dt
        self.frame += 1
        self._draining = True       # queue the wakeups, then run them in order
        try:
            due, self._next_tick = self._next_tick, []
            while self._timers and self._timers[0][0] <= self.time + 1e-9:
                due.append(heapq.heappop(self._timers)[2])
            for fut in due:
                if not fut.done():
                    fut.set_result(None)
        finally:
            self._draining = False
        self._drain()

    def call_soon(self, fn, arg=None):
        self._ready.append((fn, arg))
        self._kick()

    def tasks(self):
        """Unfinished tasks, oldest first."""
        return list(self._live)

    def cancel_all(self):
        """Cancel every unfinished task (e.g. when play ends)."""
        for t in list(self._live):
            t.cancel()

    def run_until_complete(self, awaitable, dt=1 / 60, max_time=3600.0):
        """Spawn awaitable and tick with a fixed dt until it finishes. For
        tests and offline use; in Unreal the ticker does the ticking."""
        task = spawn(awaitable, scheduler=self)
        stop = self.time + max_time
        while not task.done():
            if self.time >= stop:
                task.cancel()
                raise TimeoutError(f'{task.name} still running after {max_time}s')
            self.tick(dt)
        return task.result()

    def report(self, task, exc):
        try:
            self.on_error(task, exc)
        except Exception:
            traceback.print_exc()

    # internal

    def _kick(self):
        if not self._draining and not _stack:
            self._drain()

    def _drain(self):
        self._draining = True
        try:
            while self._ready:
                fn, arg = self._ready.popleft()
                try:
                    fn(arg)
                except Exception as e:
                    self.report(None, e)
        finally:
            self._draining = False

    def _sleep(self, seconds):
        fut = Future(self)
        fut._internal = True
        if seconds <= 0:
            self._next_tick.append(fut)
        else:
            heapq.heappush(self._timers,
                           (self.time + seconds, next(self._seq), fut))
        return fut


def _print_error(task, exc):
    where = f'task {task.name}' if task is not None else 'callback'
    print(f'unreal_coroutines: unhandled error in {where}:', file=sys.stderr)
    traceback.print_exception(type(exc), exc, exc.__traceback__)


_default = Scheduler()


def get_scheduler():
    return _default


def set_scheduler(scheduler):
    """Replace the default scheduler; returns the old one."""
    global _default
    old, _default = _default, scheduler
    return old


# --------------------------------------------------------------------------
# turning things into coroutines
# --------------------------------------------------------------------------

async def _await(awaitable):
    return await awaitable


def _as_coro(item):
    """A coroutine object from: a coroutine, any awaitable (Future, Task,
    Event), or a zero-argument callable returning one of those."""
    if inspect.iscoroutine(item):
        return item
    if hasattr(item, '__await__'):
        return _await(item)
    if callable(item):
        return _as_coro(item())
    raise TypeError(f'{item!r} is not awaitable')


def _close_unstarted(items):
    for item in items:
        if inspect.iscoroutine(item):
            item.close()        # avoids "coroutine was never awaited"


def _start_children(items, stop):
    """Start items in order as tasks; stop early once stop(task) is true."""
    items = list(items)
    children = []
    for i, item in enumerate(items):
        try:
            task = Task(_as_coro(item))
        except BaseException:
            _close_unstarted(items[i + 1:])
            for t in children:
                t.cancel()
            raise
        children.append(task)
        if stop(task):
            _close_unstarted(items[i + 1:])
            break
    return children


class _Gate(Future):
    """Done when any child is done ('any', result: that child) or when all
    are ('all', result: None) - but 'all' stops early, with the failed child
    as result, as soon as one does not succeed."""

    def __init__(self, children, mode):
        super().__init__()
        self._internal = True
        self._children = children
        self._mode = mode
        for t in children:
            if not t.done():
                t.add_done_callback(self._check)
        self._check()

    def _check(self, _=None):
        if self.done():
            return
        if self._mode == 'any':
            for t in self._children:
                if t.done():
                    self.set_result(t)
                    return
        else:
            for t in self._children:
                if t.done() and t._state != _DONE:
                    self.set_result(t)
                    return
            if all(t.done() for t in self._children):
                self.set_result(None)


# --------------------------------------------------------------------------
# the Verse expressions
# --------------------------------------------------------------------------

def spawn(awaitable, name=None, scheduler=None):
    """Verse `spawn`: start a coroutine that lives on its own; nothing
    cancels it when the caller finishes. Callable from anywhere. Returns its
    Task (await it for the result, .cancel() to stop it)."""
    if _spawn_hook is not None and scheduler is None:
        _spawn_hook()
    return Task(_as_coro(awaitable), scheduler, name)


# Set by the package __init__ inside Unreal so the first spawn() installs the
# ticker that drives the scheduler.
_spawn_hook = None


def branch(awaitable, name=None):
    """Verse `branch`: start a coroutine alongside the current one and carry
    on without waiting. It is cancelled when the current task finishes.
    Not awaited (it returns the Task immediately)."""
    parent = current_task()
    if parent is None:
        raise RuntimeError('branch() only works inside a running coroutine; '
                           'use spawn() at top level')
    task = Task(_as_coro(awaitable), name=name)
    if not task.done():
        parent._adopt(task, parent._branches)
    return task


async def block(*items):
    """Verse `block`: run items one after another; returns the last result.
    Inside an `async def` plain statements already do this - block() is for
    passing a sequence as one argument, e.g. race(block(a(), b()), c())."""
    items = list(items)
    result = None
    try:
        while items:
            result = await _as_coro(items.pop(0))
    finally:
        _close_unstarted(items)
    return result


async def sync(*items):
    """Verse `sync`: run all items at once, wait for all of them, return a
    tuple of their results. If one raises, the rest are cancelled and the
    error propagates."""
    children = _start_children(items, lambda t: t.done() and t._state != _DONE)
    try:
        failed = await _Gate(children, 'all')
    finally:
        for t in children:
            t.cancel()
    if failed is not None:
        return failed.result()      # raises
    return tuple(t.result() for t in children)


async def race(*items):
    """Verse `race`: run all items at once; the first to finish wins, the
    others are cancelled (their finally/defer blocks run). Returns the
    winner's result, or raises its error."""
    if not items:
        raise ValueError('race() needs at least one item')
    children = _start_children(items, Task.done)
    try:
        winner = await _Gate(children, 'any')
    finally:
        for t in children:
            t.cancel()
    return winner.result()


async def rush(*items):
    """Verse `rush`: run all items at once and return the first result as
    soon as there is one; the others keep running. They are cancelled only if
    the task that called rush gets cancelled."""
    if not items:
        raise ValueError('rush() needs at least one item')
    children = _start_children(items, Task.done)
    try:
        winner = await _Gate(children, 'any')
    except BaseException:
        for t in children:
            t.cancel()
        raise
    if winner._state != _DONE:
        for t in children:
            t.cancel()
        return winner.result()      # raises the child's error
    parent = current_task()
    for t in children:
        if not t.done() and parent is not None:
            parent._adopt(t, parent._rush_losers)
    return winner.result()


# --------------------------------------------------------------------------
# waiting
# --------------------------------------------------------------------------

def sleep(seconds):
    """Verse Sleep(): resume after `seconds` of tick time. sleep(0) waits for
    the next tick. Returns a Future, so it works directly in race()."""
    return get_scheduler()._sleep(seconds)


def next_tick():
    """Resume on the next tick."""
    return get_scheduler()._sleep(0)


async def wait_until(predicate):
    """Resume on the first tick where predicate() is true (checked now too)."""
    while not predicate():
        await next_tick()


class Event:
    """Verse `event`: coroutines `await ev` (or ev.wait()) and are resumed by
    ev.signal(value), which hands value to every current waiter.

        hit = Event()
        async def wait_for_hit():
            damage = await hit
        hit.signal(25)          # e.g. from an Unreal overlap callback
    """

    def __init__(self):
        self._waiters = []

    def wait(self):
        fut = Future()
        fut._internal = True
        self._waiters = [f for f in self._waiters if not f.done()]
        self._waiters.append(fut)
        return fut

    def __await__(self):
        return self.wait().__await__()

    def signal(self, value=None):
        waiters, self._waiters = self._waiters, []
        for fut in waiters:
            if not fut.done():
                fut.set_result(value)

    @property
    def waiting(self):
        return sum(not f.done() for f in self._waiters)


# --------------------------------------------------------------------------
# defer
# --------------------------------------------------------------------------

class defer:
    """Verse `defer`: run code when the enclosing block exits - normally, by
    an error, or by cancellation (losing a race). Deferred calls run last-in
    first-out and must not suspend.

        with defer(print, "world!"):
            print("hello ")                  # prints "hello world!"

        with defer() as later:
            later(close_door)
            @later
            def _():
                print("also runs on exit")
            await something_slow()
    """

    def __init__(self, fn=None, *args, **kwargs):
        self._calls = []
        if fn is not None:
            self(fn, *args, **kwargs)

    def __call__(self, fn, *args, **kwargs):
        self._calls.append((fn, args, kwargs))
        return fn

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        error = None
        while self._calls:
            fn, args, kwargs = self._calls.pop()
            try:
                result = fn(*args, **kwargs)
                if inspect.iscoroutine(result):
                    result.close()
                    raise TypeError(f'deferred {fn!r} is async; deferred code '
                                    f'cannot suspend (same as in Verse)')
            except Exception as e:
                if error is None:
                    error = e
                else:
                    get_scheduler().report(current_task(), e)
        if error is not None:
            if exc is None:
                raise error
            get_scheduler().report(current_task(), error)
        return False
