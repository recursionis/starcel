"""Offline tests of plot_column.column_xy (no Unreal)."""
import math
import os
import sys
import unittest
from unittest import mock

SCRIPTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.dirname(os.path.abspath(__file__)) in map(os.path.abspath, sys.path[:1]):
    sys.path.pop(0)
sys.path.insert(0, SCRIPTS)
for _name in ('unreal_engine', 'unreal_engine.classes', 'unreal_engine.structs',
              'unreal_engine.enums', 'unreal_engine_tools'):
    sys.modules.setdefault(_name, mock.MagicMock())

from ue_math.nd_table.ndtable import Table, Axis
from ue_math.nd_table.plot_column import column_xy, find_table, _nice_step
from ue_math.nd_table import plot_column as pc
from ue_math.nd_table import unreal_integration as ui
from ue_math.nd_table import sheet_selection as ss
from ue_math.nd_table.ndtable import register_table, unregister_table


class P:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


class FakeRenderer:
    def __init__(self, table):
        self._last_table = table

    def _live_root(self):
        return True


class FakeRoot:
    def __init__(self, x, y, z):
        self.loc = P(x, y, z)

    def get_actor_location(self):
        return self.loc


def sheet(rows, cols):
    return Table(axes=[Axis(0, rows - 1), Axis(0, cols - 1)])


class ColumnXY(unittest.TestCase):
    def test_b_against_c_with_header_and_gaps(self):
        t = sheet(6, 4)
        t[(0, 1)], t[(0, 2)] = "time", "speed"
        for r, (x, y) in enumerate([(1, 2), (2, 4.5), ("n/a", 9), (4, "16")], 1):
            t[(r, 1)], t[(r, 2)] = x, y
        xs, ys, xl, yl = column_xy(t, 'B', 'C')
        self.assertEqual(xs, [1.0, 2.0, 4.0])
        self.assertEqual(ys, [2.0, 4.5, 16.0])
        self.assertEqual((xl, yl), ("time", "speed"))

    def test_formulas_and_default_labels(self):
        t = sheet(3, 3)
        for r in range(3):
            t[(r, 1)] = r
        t[(0, 2)] = "=B1*10"
        t[(1, 2)] = "=B2*10"
        t[(2, 2)] = "=B3*10"
        xs, ys, xl, yl = column_xy(t)
        self.assertEqual((xs, ys), ([0.0, 1.0, 2.0], [0.0, 10.0, 20.0]))
        self.assertEqual((xl, yl), ("B", "C"))

    def test_bad_column(self):
        with self.assertRaises(ValueError):
            column_xy(sheet(2, 2), 'B', 'C')

    def test_nice_step(self):
        self.assertEqual(_nice_step(10), 2)
        self.assertEqual(_nice_step(0.7), 0.1)


class FindTable(unittest.TestCase):
    def setUp(self):
        self.a, self.b = sheet(2, 3), sheet(2, 3)
        self.roots = {FakeRoot(-20000, 0, 0): FakeRenderer(self.a),
                      FakeRoot(500, 0, 0): FakeRenderer(self.b)}
        patch = mock.patch.dict(ui._ROOTS, self.roots, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def test_table_and_name(self):
        self.assertIs(find_table(self.a), self.a)
        register_table('combinators', self.b)
        self.addCleanup(unregister_table, 'combinators')
        self.assertIs(find_table('combinators'), self.b)
        with self.assertRaises(ValueError):
            find_table('nope')

    def test_actor(self):
        actor = mock.MagicMock()
        actor.get_py_proxy.return_value = mock.Mock(_table=self.b)
        self.assertIs(find_table(actor), self.b)

    def test_nearest_point(self):
        self.assertIs(find_table(P(-19000, 100, 0)), self.a)
        self.assertIs(find_table(P(0, 0, 0)), self.b)

    def test_none_uses_selected_else_only_one(self):
        sheet_ = mock.Mock()
        sheet_.renderer._last_table = self.b
        with mock.patch.object(ss, 'active', return_value=sheet_):
            self.assertIs(find_table(), self.b)
        with mock.patch.object(ss, 'active', return_value=None):
            with self.assertRaises(ValueError):     # two spawned
                find_table()
            ui._ROOTS.pop(next(r for r in ui._ROOTS if r.loc.x == 500))
            self.assertIs(find_table(), self.a)

    def test_location_of_table(self):
        self.assertEqual(pc._where(self.a).x, -20000)



class LogPlot(unittest.TestCase):
    def test_big_numbers_loglog(self):
        import ue_math.ue_math_plotter as mp
        t = sheet(5, 3)
        t[(0, 1)], t[(0, 2)] = "x", "y"
        big = [(2834747239748, 27893643746),
               (832478347879439847, 398473897498347389047),
               (7234678, 23897823987), (238748972347, 3467243762)]
        for r, (x, y) in enumerate(big, 1):
            t[(r, 1)], t[(r, 2)] = x, y
        with mock.patch.object(mp.MathPlotter, 'show', lambda self: self):
            p = pc.plot_columns(t, world=mock.MagicMock(),
                                origin=mp.FVector(0, 0, 0),
                                xscale='log', yscale='log')
        self.assertEqual((p.get_xscale(), p.get_yscale()), ('log', 'log'))
        item = next(i for i in p._queue if i['type'] == 'scatter')
        pts = p._scaled(dict(item))['points']
        self.assertEqual(len(pts), 4)
        for (X, Y), (x, y) in zip(pts, sorted(big)):
            self.assertAlmostEqual(X, math.log10(x))
            self.assertAlmostEqual(Y, math.log10(y))
        b = p.bounds
        for X, Y in pts:                # all inside the plot
            self.assertTrue(b.x_range[0] < X < b.x_range[1])
            self.assertTrue(b.y_range[0] < Y < b.y_range[1])
        span = max(b.x_range[1] - b.x_range[0], b.y_range[1] - b.y_range[0])
        self.assertAlmostEqual(span * b.units_per_uu, 300.0)

if __name__ == '__main__':
    unittest.main()
