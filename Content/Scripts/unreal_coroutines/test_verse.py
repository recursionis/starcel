"""
test_verse.py - the slide examples, written in .vpy syntax (no Unreal needed)

    python -m unreal_coroutines.test_verse        (in Content/Scripts)
"""

import contextlib
import io
import os
import sys
import tempfile
import textwrap
import unittest

from unreal_coroutines import Scheduler, set_scheduler
from unreal_coroutines.verse import exec_source, translate, VerseSyntaxError


def run(src):
    """Run .vpy source; returns (namespace, printed lines)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ns = exec_source(textwrap.dedent(src))
    return ns, out.getvalue().splitlines()


class Base(unittest.TestCase):

    def setUp(self):
        self.errors = []
        self.sched = Scheduler(on_error=lambda t, e: self.errors.append(e))
        self._old = set_scheduler(self.sched)

    def tearDown(self):
        set_scheduler(self._old)
        self.assertEqual(self.errors, [])

    def finish(self, ns, call):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = self.sched.run_until_complete(ns[call](), dt=0.1, max_time=100)
        return result, out.getvalue().splitlines()


class Slides(Base):

    def test_defer_hello_world(self):
        _, printed = run('''
            defer:
                Print("world!")
            Print("hello ")

            # Prints "hello world!"
        ''')
        self.assertEqual(printed, ['hello ', 'world!'])

    def test_race_with_defer(self):
        ns, _ = run('''
            Log := []
            Thingy():void =
                Log.append("Thingy")
            SomethingSlow()<suspends>:void =
                Sleep(5.0)
                Log.append("slow done")
            SomethingFast()<suspends>:void =
                Sleep(1.0)
                Log.append("fast done")

            Main()<suspends>:void =
                race:
                    block:
                        defer:
                            Thingy()
                        SomethingSlow()
                    SomethingFast()
        ''')
        self.finish(ns, 'Main')
        self.assertEqual(ns['Log'], ['fast done', 'Thingy'])
        self.assertAlmostEqual(self.sched.time, 1.0, places=6)

    def test_suspends_function(self):
        ns, _ = run('''
            Input := Event()
            WaitForInput()<suspends>:int =
                Input.Await()

            F(X:int)<suspends>:int =
                Y := X + 1
                Z := WaitForInput()
                Y + Z

            Task := spawn{F(1)}
        ''')
        task = ns['Task']
        self.sched.tick(0.1)
        self.assertFalse(task.done())
        ns['Input'].Signal(40)
        self.assertEqual(task.result(), 42)

    def test_the_five_expressions(self):
        ns, _ = run('''
            Log := []
            Coro(Name:string, T:float)<suspends>:string =
                Sleep(T)
                Log.append(Name)
                Name

            Main()<suspends>:tuple =
                B := block:
                    Coro("b1", 0.1)
                    Coro("b2", 0.1)
                S := sync:
                    Coro("s1", 0.3)
                    Coro("s2", 0.1)
                R := race:
                    Coro("r1", 0.3)
                    Coro("r2", 0.1)
                U := rush:
                    Coro("u1", 0.3)
                    Coro("u2", 0.1)
                branch:
                    Coro("br", 0.05)
                Sleep(0.5)
                (B, S, R, U)
        ''')
        result, _ = self.finish(ns, 'Main')
        self.assertEqual(result, ('b2', ('s1', 's2'), 'r2', 'u2'))
        self.assertEqual(ns['Log'], ['b1', 'b2', 's2', 's1', 'r2', 'u2', 'br', 'u1'])


class Syntax(Base):

    def test_set_loop_for(self):
        ns, _ = run('''
            var Total:int = 0
            Count()<suspends>:int =
                var N:int = 0
                for (I := 1..4):
                    set N += I
                for (X : [10, 20]):
                    set N += X
                loop:
                    set N += 1
                    if N >= 40:
                        break
                    Sleep(0.0)
                race:
                    block:
                        set Total = N
                    Sleep(1.0)
                N
        ''')
        result, _ = self.finish(ns, 'Count')
        self.assertEqual(result, 41)
        self.assertEqual(ns["Total"], 41)

    def test_python_passes_through(self):
        ns, _ = run('''
            import math
            class Thing:
                def __init__(self):
                    self.ok = true
            def plain(x):
                """docstring"""
                if x > 0:
                    return math.sqrt(x)
                else:
                    return 0
            async def py_coro():
                await Sleep(0.1)
                return plain(16)
        ''')
        self.assertTrue(ns['Thing']().ok)
        self.assertEqual(self.finish(ns, 'py_coro')[0], 4.0)

    def test_race_needs_suspends(self):
        with self.assertRaises(VerseSyntaxError):
            translate('race:\n    Sleep(1.0)\n')

    def test_import_vpy_file(self):
        import unreal_coroutines.verse  # noqa: F401  installs the finder
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, 'vpy_probe_mod.vpy'), 'w') as f:
                f.write('Double(X:int):int = X * 2\n')
            sys.path.insert(0, d)
            try:
                import vpy_probe_mod
                self.assertEqual(vpy_probe_mod.Double(21), 42)
            finally:
                sys.path.remove(d)
                sys.modules.pop('vpy_probe_mod', None)


if __name__ == '__main__':
    unittest.main()
