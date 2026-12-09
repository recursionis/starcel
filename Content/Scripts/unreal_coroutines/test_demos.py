"""
test_demos.py - the Unreal coroutine demos, run without actors

    python -m unreal_coroutines.test_demos        (in Content/Scripts)
"""

import contextlib
import io
import unittest

from unreal_coroutines import Scheduler, set_scheduler
from unreal_coroutines import demos

DT = 1 / 60


class Base(unittest.TestCase):

    def setUp(self):
        self.errors = []
        self.sched = Scheduler(on_error=lambda t, e: self.errors.append(e))
        self._old = set_scheduler(self.sched)

    def tearDown(self):
        set_scheduler(self._old)
        self.assertEqual(self.errors, [])

    def play(self, name, seconds=10.0, code=None):
        d = demos.offline_demo(name)
        with contextlib.redirect_stdout(io.StringIO()):
            d.start(code)
            self.assertNotEqual(d.state, 'error', d.lines)
            t = 0.0
            while d.running and t < seconds:
                self.sched.tick(DT)
                t += DT
        return d

    def colors(self, d):
        return [b.color for b in d.balls] + [d.next.color]


class EachDemo(Base):

    def test_block(self):
        d = self.play('block')
        self.assertEqual(self.colors(d), ['done'] * 5)
        self.assertAlmostEqual(self.sched.time, sum(demos.D) + 0.5, delta=0.1)

    def test_sync(self):
        d = self.play('sync')
        self.assertEqual(self.colors(d), ['done'] * 5)
        self.assertAlmostEqual(self.sched.time, max(demos.D) + 0.5, delta=0.1)

    def test_race(self):
        d = self.play('race')
        self.assertEqual(self.colors(d),
                         ['done', 'cancelled', 'cancelled', 'cancelled', 'done'])
        self.assertAlmostEqual(self.sched.time, min(demos.D) + 0.5, delta=0.1)

    def test_rush(self):
        d = self.play('rush')
        self.assertEqual(self.colors(d), ['done'] * 5)

    def test_branch(self):
        d = self.play('branch')
        # Next takes 2.5 s: Ball1 and Ball2 are done by 2.4 s, Ball3 is cut off
        self.assertEqual(self.colors(d),
                         ['done', 'done', 'cancelled', 'waiting', 'done'])

    def test_defer(self):
        d = self.play('defer')
        self.assertEqual(d.lines, ['hello ', 'world!'])
        self.assertEqual(d.balls[0].color, 'done')

    def test_race_defer(self):
        d = self.play('race_defer')
        self.assertEqual(self.colors(d)[:2], ['green', 'done'])
        self.assertLess(d.balls[0].frac, 1.0)       # stopped part way

    def test_suspends(self):
        d = demos.offline_demo('suspends')
        d.start()
        for _ in range(30):
            self.sched.tick(DT)
        self.assertTrue(d.running)
        self.assertEqual(d.balls[0].color, 'input')
        d.give_input(40)                    # the click on Ball1
        for _ in range(60):
            self.sched.tick(DT)
        self.assertFalse(d.running)
        self.assertEqual(d.lines, ['F(1) = 42'])
        self.assertEqual(d.next.color, 'done')


class Controls(Base):

    def test_click_stops_and_resets(self):
        d = demos.offline_demo('sync')
        d.click()
        self.assertEqual(d.state, 'playing')
        for _ in range(30):
            self.sched.tick(DT)
        d.click()                               # stop
        self.assertEqual(d.state, 'ready')
        self.assertIn('cancelled', self.colors(d))
        d.click()                               # again from the top
        self.assertEqual(self.colors(d)[:4], ['moving'] * 4)
        self.assertTrue(all(b.frac == 0.0 for b in d.balls))

    def test_edited_code_runs(self):
        code = ('Main()<suspends>:void =\n'
                '    race:\n'
                '        Drop(Ball3, 0.2)\n'
                '        Drop(Ball4, 1.0)\n')
        d = self.play('race', code=code)
        self.assertEqual(self.colors(d)[2:4], ['done', 'cancelled'])

    def test_bad_code_shows_error(self):
        d = demos.offline_demo('race')
        d.start('Main()<suspends>:void =\n    race:\n')
        self.assertEqual(d.state, 'error')     # an empty race fails at once
        self.assertIn('race', d.lines[-1])
        self.sched.tick(DT)
        d2 = demos.offline_demo('race')
        d2.start('Nothing := 1\n')
        self.assertEqual(d2.state, 'error')
        self.assertIn('Main', d2.lines[-1])

    def test_layout_fits_span(self):
        self.assertLess(demos.total_width(), 14000)


if __name__ == '__main__':
    unittest.main()
