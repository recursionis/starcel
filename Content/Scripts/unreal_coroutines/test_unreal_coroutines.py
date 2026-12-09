"""
test_unreal_coroutines.py - checks of unreal_coroutines (no Unreal needed)

    python -m unreal_coroutines.test_unreal_coroutines        (in Content/Scripts)
"""

import unittest

from unreal_coroutines import (
    Cancelled, Event, Scheduler, block, branch, current_task, defer,
    get_scheduler, next_tick, race, rush, set_scheduler, sleep, spawn, sync,
    wait_until,
)

DT = 0.1


class Base(unittest.TestCase):

    def setUp(self):
        self.errors = []
        self.sched = Scheduler(on_error=lambda t, e: self.errors.append(e))
        self._old = set_scheduler(self.sched)
        self.log = []

    def tearDown(self):
        set_scheduler(self._old)

    def run_main(self, aw):
        return self.sched.run_until_complete(aw, dt=DT, max_time=100)

    def ticks(self, n):
        for _ in range(n):
            self.sched.tick(DT)

    async def work(self, name, seconds, result=None):
        try:
            self.log.append(f'{name} start')
            await sleep(seconds)
            self.log.append(f'{name} end')
            return name if result is None else result
        except Cancelled:
            self.log.append(f'{name} cancelled')
            raise


class Slides(Base):
    """The examples from the slides."""

    def test_defer_hello_world(self):
        out = []
        with defer(out.append, 'world!'):
            out.append('hello ')
        self.assertEqual(''.join(out), 'hello world!')

    def test_defer_runs_when_race_cancels(self):
        async def slow_block():
            with defer(self.log.append, 'Thingy'):
                await self.work('slow', 5)

        async def main():
            return await race(slow_block(), self.work('fast', 1))

        self.assertEqual(self.run_main(main()), 'fast')
        self.assertEqual(self.log, ['slow start', 'fast start', 'fast end',
                                    'slow cancelled', 'Thingy'])

    def test_suspends_function(self):
        user_input = Event()

        async def f(x):
            y = x + 1
            z = await user_input
            return y + z

        task = spawn(f(1))
        self.ticks(3)
        self.assertFalse(task.done())
        user_input.signal(40)               # resumes immediately
        self.assertEqual(task.result(), 42)


class Combinators(Base):

    def test_block_runs_in_sequence(self):
        r = self.run_main(block(self.work('a', .3), self.work('b', .2)))
        self.assertEqual(r, 'b')
        self.assertEqual(self.log, ['a start', 'a end', 'b start', 'b end'])
        self.assertAlmostEqual(self.sched.time, .5, places=6)

    def test_sync_waits_for_all(self):
        r = self.run_main(sync(self.work('a', .3), self.work('b', .1), lambda: sleep(.5)))
        self.assertEqual(r, ('a', 'b', None))
        self.assertAlmostEqual(self.sched.time, .5, places=6)

    def test_sync_error_cancels_rest(self):
        async def boom():
            await sleep(.2)
            raise ValueError('boom')

        async def main():
            with self.assertRaises(ValueError):
                await sync(self.work('a', 1), boom())
            return 'ok'

        self.assertEqual(self.run_main(main()), 'ok')
        self.assertIn('a cancelled', self.log)
        self.assertEqual(self.errors, [])

    def test_race_first_wins(self):
        r = self.run_main(race(self.work('a', .5), self.work('b', .2), self.work('c', .3)))
        self.assertEqual(r, 'b')
        self.assertEqual(sorted(x for x in self.log if 'cancelled' in x),
                         ['a cancelled', 'c cancelled'])

    def test_race_immediate_winner_skips_the_rest(self):
        async def now():
            return 'now'
        r = self.run_main(race(now(), self.work('never', 1)))
        self.assertEqual(r, 'now')
        self.assertEqual(self.log, [])      # second item never started

    def test_race_as_timeout(self):
        ev = Event()
        async def timeout():
            await sleep(1)
            return 'timeout'
        r = self.run_main(race(ev, timeout()))
        self.assertEqual(r, 'timeout')
        self.assertEqual(ev.waiting, 0)

    def test_rush_losers_keep_running(self):
        async def main():
            r = await rush(self.work('a', .2), self.work('b', .5))
            self.log.append(f'rush -> {r}')
            await sleep(1)

        self.run_main(main())
        self.assertEqual(self.log, ['a start', 'b start', 'a end',
                                    'rush -> a', 'b end'])

    def test_rush_losers_cancelled_with_caller(self):
        async def caller():
            await rush(self.work('a', .2), self.work('b', 5))
            await sleep(10)

        t = spawn(caller())
        self.ticks(4)
        t.cancel()
        self.assertIn('b cancelled', self.log)

    def test_branch_cancelled_when_owner_finishes(self):
        async def main():
            branch(self.work('side', 5))
            await sleep(.5)
            return current_task().name

        self.run_main(main())
        self.assertEqual(self.log, ['side start', 'side cancelled'])

    def test_branch_outside_coroutine_raises(self):
        with self.assertRaises(RuntimeError):
            branch(sleep(1))

    def test_spawn_outlives_caller(self):
        async def main():
            spawn(self.work('free', .5))

        self.run_main(main())
        self.ticks(10)
        self.assertEqual(self.log, ['free start', 'free end'])


class Cancellation(Base):

    def test_cancel_runs_finally_now(self):
        t = spawn(self.work('a', 5))
        self.ticks(2)
        self.assertTrue(t.cancel())
        self.assertTrue(t.cancelled())
        self.assertEqual(self.log, ['a start', 'a cancelled'])
        self.assertFalse(t.cancel())

    def test_nested_cancel_reaches_leaves(self):
        async def inner():
            with defer(self.log.append, 'inner defer'):
                await sync(self.work('x', 9), self.work('y', 9))

        t = spawn(race(inner(), self.work('z', 9)))
        self.ticks(1)
        t.cancel()
        self.assertEqual(sorted(self.log[-4:]),
                         ['inner defer', 'x cancelled', 'y cancelled', 'z cancelled'])
        self.assertEqual(self.sched.tasks(), [])

    def test_self_cancel_takes_effect_at_next_await(self):
        async def me():
            current_task().cancel()
            self.log.append('still running')
            await sleep(1)
            self.log.append('never')

        t = spawn(me())
        self.assertTrue(t.cancelled())
        self.assertEqual(self.log, ['still running'])

    def test_awaiting_in_cleanup_is_an_error(self):
        async def stubborn():
            try:
                await sleep(5)
            except Cancelled:
                await sleep(1)

        t = spawn(stubborn())
        t.cancel()
        self.assertTrue(t.cancelled())
        self.assertEqual(len(self.errors), 1)

    def test_cancel_all(self):
        for i in range(3):
            spawn(self.work(str(i), 5))
        self.sched.cancel_all()
        self.assertEqual(self.sched.tasks(), [])
        self.assertEqual(self.log.count('0 cancelled') + self.log.count('2 cancelled'), 2)


class Waiting(Base):

    def test_sleep_zero_is_next_tick(self):
        async def main():
            f0 = self.sched.frame
            await sleep(0)
            await next_tick()
            return self.sched.frame - f0
        self.assertEqual(self.run_main(main()), 2)

    def test_wait_until(self):
        box = {'n': 0}

        async def counter():
            while True:
                box['n'] += 1
                await next_tick()

        async def main():
            branch(counter())
            await wait_until(lambda: box['n'] >= 5)
            return box['n']
        self.assertEqual(self.run_main(main()), 5)

    def test_event_wakes_every_waiter(self):
        ev = Event()
        tasks = [spawn(_await(ev)) for _ in range(3)]
        ev.signal('go')
        self.assertEqual([t.result() for t in tasks], ['go'] * 3)

    def test_unobserved_error_is_reported(self):
        async def bad():
            await sleep(.1)
            raise KeyError('x')
        spawn(bad())
        self.ticks(2)
        self.assertEqual(len(self.errors), 1)

    def test_awaited_error_propagates_not_reported(self):
        async def bad():
            raise KeyError('x')

        async def main():
            try:
                await bad()
            except KeyError:
                return 'caught'
        self.assertEqual(self.run_main(main()), 'caught')
        self.assertEqual(self.errors, [])

    def test_foreign_awaitable_rejected(self):
        class Foreign:
            def __await__(self):
                yield 'not a future'

        async def main():
            try:
                await Foreign()
            except TypeError:
                return 'rejected'
        self.assertEqual(self.run_main(main()), 'rejected')


class Defer(Base):

    def test_lifo_and_decorator(self):
        out = []
        with defer() as later:
            later(out.append, 1)

            @later
            def _():
                out.append(2)
            out.append(0)
        self.assertEqual(out, [0, 2, 1])

    def test_runs_on_error(self):
        out = []
        with self.assertRaises(ZeroDivisionError):
            with defer(out.append, 'cleanup'):
                1 / 0
        self.assertEqual(out, ['cleanup'])

    def test_async_deferred_rejected(self):
        async def nope():
            pass
        with self.assertRaises(TypeError):
            with defer(nope):
                pass


async def _await(aw):
    return await aw


if __name__ == '__main__':
    unittest.main()
