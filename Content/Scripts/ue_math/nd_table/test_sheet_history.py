"""Offline tests of sheet_selection.active(back): the tables clicked last."""
import os
import sys
import unittest
from unittest import mock

SCRIPTS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        '..', '..'))
if os.path.dirname(os.path.abspath(__file__)) in map(os.path.abspath, sys.path[:1]):
    sys.path.pop(0)
sys.path.insert(0, SCRIPTS)
for _name in ('unreal_engine', 'unreal_engine.classes', 'unreal_engine.structs',
              'unreal_engine.enums', 'unreal_engine_tools'):
    sys.modules.setdefault(_name, mock.MagicMock())

from ue_math.nd_table import sheet_selection as ss      # noqa: E402


class FakeRenderer:
    def __init__(self, name):
        self._last_table = name
        self._root = object()

    def _live_root(self):
        return self._root


class FakeSheet:
    def __init__(self, name):
        self.renderer = FakeRenderer(name)
        self.table = name


class History(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(ss, '_history', [])
        patch.start()
        self.addCleanup(patch.stop)
        self.a, self.b, self.c = FakeSheet('a'), FakeSheet('b'), FakeSheet('c')

    def click(self, *sheets):
        for s in sheets:
            ss._remember(s)

    def test_last_and_before(self):
        self.click(self.a, self.b, self.c)
        self.assertIs(ss.active(0), self.c)
        self.assertIs(ss.active(-1), self.b)
        self.assertIs(ss.active(-2), self.a)
        self.assertIsNone(ss.active(-3))
        self.assertIs(ss.active(1), self.b)         # sign doesn't matter

    def test_clicking_again_moves_to_front(self):
        self.click(self.a, self.b, self.a)
        self.assertIs(ss.active(0), self.a)
        self.assertIs(ss.active(-1), self.b)
        self.assertIsNone(ss.active(-2))

    def test_gone_tables_are_skipped(self):
        self.click(self.a, self.b, self.c)
        self.b.renderer._root = None                # its root actor is gone
        self.b.renderer._live_root = lambda: None
        self.b.renderer._root = object()
        self.assertIs(ss.active(-1), self.a)
        self.c.renderer._last_table = None
        self.assertIs(ss.active(0), self.a)

    def test_forget(self):
        self.click(self.a, self.b)
        ss.forget(self.b.renderer)
        self.assertIs(ss.active(0), self.a)
        ss.forget()
        self.assertIsNone(ss.active(0))

    def test_size_limit(self):
        sheets = [FakeSheet(str(i)) for i in range(ss.HISTORY_SIZE + 5)]
        self.click(*sheets)
        self.assertEqual(len(ss._history), ss.HISTORY_SIZE)
        self.assertIs(ss.active(0), sheets[-1])

    def test_no_argument_is_still_the_keyboard_sheet(self):
        self.click(self.a)
        with mock.patch.object(ss, '_active', None):
            self.assertIsNone(ss.active())
            self.assertIs(ss.active(0), self.a)


    def test_table_active(self):
        from ue_math.nd_table.ndtable import Table
        self.assertIsNone(Table.active())
        self.click(self.a, self.b)
        self.assertEqual(Table.active(), 'b')       # the renderer's table
        self.assertEqual(Table.active(-1), 'a')
        self.assertIsNone(Table.active(-2))
        t = Table(shape=(2, 2))
        self.assertEqual(t.active(), 'b')           # from an instance too


if __name__ == '__main__':
    unittest.main()
