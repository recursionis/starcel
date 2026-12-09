"""
unreal_coroutines - Verse-style structured concurrency for UnrealEnginePython.

A Verse `<suspends>` function is a Python `async def`; this package is the
loop that runs them, one step per game tick.

To write the Verse syntax itself (`race:`, `defer:`, `F(X:int)<suspends>:int =`,
`Y := X + 1`), put it in a .vpy file and `import unreal_coroutines.verse`
first; then `import game` loads game.vpy (see verse.py). The plain-Python
API below is what that translates to.

    Verse                                Python
    -----------------------------------  ---------------------------------------
    F(X:int)<suspends>:int =             async def f(x: int) -> int:
        Y := X + 1                           y = x + 1
        Z := WaitForInput()                  z = await input_event
        Y + Z                                return y + z

    block: A() B()                       await a(); await b()   /  block(a(), b())
    sync:  A() B()                       ra, rb = await sync(a(), b())
    race:  A() B()                       r = await race(a(), b())
    rush:  A() B()                       r = await rush(a(), b())
    branch: A()                          branch(a())            (no await)
    spawn{A()}                           spawn(a())             (no await)
    defer: Thingy()                      with defer(thingy): ...
    Sleep(2.0)                           await sleep(2.0)
    event(int) / Await / Signal          Event() / await ev / ev.signal(v)

Example - the "race with a defer" slide:

    async def main():
        await race(
            block_with_defer(),         # cancelled when the fast one wins...
            something_fast())

    async def block_with_defer():
        with defer(thingy):             # ...so thingy() runs right then
            await something_slow()

    spawn(main())

Items passed to sync/race/rush/block may be coroutines (`a()`), other
awaitables (sleep(1), an Event, a Task) or zero-argument callables (`a`).
Losing a race cancels the coroutine; a Task passed in is only *waited on*,
so losing does not cancel that task itself.

Cancellation raises `Cancelled` (a BaseException) at the coroutine's current
await: finally blocks and defers run immediately; clean-up must not await.

Inside Unreal the first spawn() hooks the default scheduler to an Unreal
ticker (see ue_tick). Offline, drive it yourself:

    get_scheduler().run_until_complete(main())     # or scheduler.tick(dt)

Tests:  python -m unreal_coroutines.test_unreal_coroutines   (in Content/Scripts)
"""

from . import core
from .core import (
    Cancelled, Future, Task, Scheduler, Event, defer,
    get_scheduler, set_scheduler, current_task,
    spawn, branch, block, sync, race, rush,
    sleep, next_tick, wait_until,
)

__all__ = list(core.__all__)

try:
    import unreal_engine  # noqa: F401
except ImportError:
    pass
else:
    from . import ue_tick
    core._spawn_hook = ue_tick.ensure_installed
