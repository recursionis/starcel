"""
Tests for saving and loading tables as Zarr files (zarr_integration.py).
Plain Python, no Unreal. Needs zarr 2.x and numcodecs. From Content/Scripts:

    python ue_math/nd_table/test_zarr.py

(Not `python -m ...`: the nd_table package imports Unreal, so stand-ins for
the Unreal modules are installed before it is imported.)
"""

import os
import shutil
import sys
import tempfile
import unittest
import warnings
from unittest import mock

import numpy as np

SCRIPTS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        '..', '..'))
if os.path.dirname(os.path.abspath(__file__)) in map(os.path.abspath, sys.path[:1]):
    sys.path.pop(0)         # this folder; its modules aren't top-level ones
sys.path.insert(0, SCRIPTS)

try:
    import unreal_engine    # noqa: F401  (inside Unreal: use the real one)
except ImportError:
    for _name in ('unreal_engine', 'unreal_engine.classes', 'unreal_engine.structs',
                  'unreal_engine.enums', 'unreal_engine_tools'):
        sys.modules[_name] = mock.MagicMock()

import zarr                                                             # noqa: E402
from numcodecs import Pickle                                            # noqa: E402

from ue_math.nd_table import zarr_integration as zi                     # noqa: E402
from ue_math.nd_table.ndtable import Axis, CodeResult, Table            # noqa: E402
from ue_math.nd_table.zarr_integration import (                         # noqa: E402
    ZarrTable, load_table, save_table, table_path)


class TempDir(unittest.TestCase):
    """Each test gets its own folder, also used as Saved/Tables."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='zarr_test_')
        patcher = mock.patch.object(zi, 'TABLES_DIR', self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def path(self, name):
        return os.path.join(self.dir, name)

    def round_trip(self, table, name='t', **kw):
        return Table.load(table.save(self.path(name), **kw))


# ---------------------------------------------------------------------------
# Table.save / Table.load
# ---------------------------------------------------------------------------

class TestValues(TempDir):

    VALUES = {
        (0, 0): 'hello',
        (0, 1): 42,
        (0, 2): 2.5,
        (1, 0): True,
        (1, 1): 3 + 4j,
        (1, 2): [1, 'two', [3.0]],
        (2, 0): (1, 2),
        (2, 1): {'a': 1, 'b': [None, 'x']},
        (2, 2): 'with unicode 𝒟 ✓',
    }

    def test_round_trip_keeps_values_and_types(self):
        t = Table(shape=(3, 3))
        for idx, v in self.VALUES.items():
            t[idx] = CodeResult(repr(v), v)
        t2 = self.round_trip(t)
        for idx, v in self.VALUES.items():
            self.assertEqual(t2[idx], v, idx)
            self.assertIs(type(t2[idx]), type(v), idx)

    def test_numpy_array_in_a_cell(self):
        t = Table(shape=(1, 2))
        t[(0, 0)] = CodeResult('a', np.arange(6, dtype='int16').reshape(2, 3))
        t[(0, 1)] = CodeResult('b', np.array([1.5, 2.5]))
        t2 = self.round_trip(t)
        a = t2[(0, 0)]
        self.assertIsInstance(a, np.ndarray)
        self.assertEqual(a.dtype, np.int16)
        np.testing.assert_array_equal(a, np.arange(6).reshape(2, 3))
        np.testing.assert_array_equal(t2[(0, 1)], [1.5, 2.5])

    def test_empty_cells_stay_empty(self):
        t = Table(shape=(3, 3))
        t[(1, 1)] = 7
        t2 = self.round_trip(t)
        self.assertEqual(set(t2.cells), {(1, 1)})
        self.assertIsNone(t2[(0, 0)])

    def test_empty_table(self):
        t2 = self.round_trip(Table(shape=(2, 4)))
        self.assertEqual(t2.shape, (2, 4))
        self.assertEqual(t2.cells, {})


class TestFormulasAndCode(TempDir):

    def test_formulas_come_back_and_recalculate(self):
        t = Table(shape=(3, 3))
        t[(0, 0)] = 5
        t[(0, 1)] = '=A1*2'
        self.assertEqual(t[(0, 1)], 10)
        t2 = self.round_trip(t)
        self.assertEqual(t2.cells[(0, 1)].formula, 'A1*2')
        self.assertEqual(t2.get_code((0, 1)), '=A1*2')
        self.assertEqual(t2[(0, 1)], 10)
        t2[(0, 0)] = 7
        self.assertEqual(t2[(0, 1)], 14)

    def test_loading_runs_no_code(self):
        t = Table(shape=(1, 2))
        t[(0, 0)] = 5
        t[(0, 1)] = '=A1*2'
        t[(0, 1)]
        t2 = Table.load(t.save(self.path('t')))
        cell = t2.cells[(0, 1)]
        self.assertTrue(cell._evaluated)        # stored result, not rerun
        self.assertEqual(cell._cached_value, 10)

    def test_named_cells(self):
        t = Table(shape=(2, 2))
        t[(0, 0)] = 5
        t.name_cell((0, 0), 'price')
        t[(1, 1)] = '=price+1'
        t2 = self.round_trip(t)
        self.assertEqual(t2.named_cells, {'price': (0, 0)})
        self.assertEqual(t2.cells[(0, 0)].name, 'price')
        self.assertEqual(t2['price'], 5)
        self.assertEqual(t2[(1, 1)], 6)

    def test_code_and_errors(self):
        t = Table(shape=(1, 2))
        t[(0, 0)] = CodeResult('2 + 2', 4)
        t[(0, 1)] = CodeResult('1/0', None, 'ZeroDivisionError: division by zero')
        t2 = self.round_trip(t)
        self.assertEqual(t2[(0, 0)], 4)
        self.assertEqual(t2.get_code((0, 0)), '2 + 2')
        self.assertEqual(t2.get_code((0, 1)), '1/0')
        self.assertEqual(t2.cells[(0, 1)].error, 'ZeroDivisionError: division by zero')

    def test_result_that_cannot_be_stored_keeps_its_code(self):
        t = Table(shape=(1, 2))
        t[(0, 0)] = CodeResult('open', open)
        t[(0, 1)] = 'kept'
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            t2 = self.round_trip(t)
        self.assertEqual([str(w.message) for w in caught],
                         ['Saved the code but not the result of: A1'])
        self.assertIsNone(t2[(0, 0)])
        self.assertEqual(t2.get_code((0, 0)), 'open')
        self.assertEqual(t2[(0, 1)], 'kept')


class TestShapes(TempDir):

    def test_custom_axes(self):
        t = Table(axes=[Axis(-2, 2, name='r'),
                        Axis(-1, 1, name='c', labels=['L', 'M', 'R'])])
        t[(-2, -1)] = 'corner'
        t[(2, 1)] = 'other corner'
        t2 = self.round_trip(t)
        self.assertEqual(t2.shape, (5, 3))
        self.assertEqual([a.name for a in t2.axes], ['r', 'c'])
        self.assertEqual(t2.axes[0].indices, [-2, -1, 0, 1, 2])
        self.assertEqual(t2.axes[1].custom_labels, ['L', 'M', 'R'])
        self.assertEqual(t2[(-2, -1)], 'corner')
        self.assertEqual(t2[(2, 1)], 'other corner')

    def test_added_rows(self):
        t = Table(shape=(2, 2))
        t.add_row()
        t[(2, 1)] = 'new row'
        t2 = self.round_trip(t)
        self.assertEqual(t2.shape, (3, 2))
        self.assertEqual(t2[(2, 1)], 'new row')

    def test_three_dimensions(self):
        t = Table(shape=(2, 3, 4))
        t[(1, 2, 3)] = 'deep'
        t2 = self.round_trip(t)
        self.assertEqual(t2.shape, (2, 3, 4))
        self.assertEqual(t2[(1, 2, 3)], 'deep')

    def test_big_sparse_table_writes_only_used_chunks(self):
        t = Table(shape=(3000, 3000))
        t[(0, 0)] = 'first'
        t[(2999, 2999)] = 'last'
        path = t.save(self.path('big'))
        arr = zarr.open_group(path, mode='r')['data']
        self.assertGreater(arr.nchunks, 2)
        self.assertEqual(arr.nchunks_initialized, 2)
        t2 = Table.load(path)
        self.assertEqual(t2[(0, 0)], 'first')
        self.assertEqual(t2[(2999, 2999)], 'last')
        self.assertEqual(len(t2.cells), 2)

    def test_numpy_backend(self):
        t = Table(shape=(2, 2), use_numpy_backend=True)
        t[(0, 0)] = 1.5
        t[(1, 1)] = 'text'
        t2 = self.round_trip(t)
        self.assertTrue(t2.use_numpy_backend)
        self.assertEqual(t2[(0, 0)], 1.5)
        self.assertEqual(t2[(1, 1)], 'text')

    def test_numpy_backend_all_numbers(self):
        t = Table(shape=(2, 2), use_numpy_backend=True)
        t.data_array = np.array([[1.0, 2.0], [3.0, 4.0]])
        t2 = self.round_trip(t)
        np.testing.assert_array_equal(t2.data_array, [[1.0, 2.0], [3.0, 4.0]])


class TestTableSettings(TempDir):

    def test_settings_and_view(self):
        t = Table(shape=(2, 2), lazy_eval=False, always_reevaluate=True)
        view = {'orientation': 'floor', 'cell_spacing': 120.0}
        t2 = self.round_trip(t, view=view)
        self.assertFalse(t2.lazy_eval)
        self.assertTrue(t2.always_reevaluate)
        self.assertEqual(t2.view, view)

    def test_view_is_kept_on_resave(self):
        t = Table(shape=(1, 1))
        t.view = {'orientation': 'wall_table'}
        self.assertEqual(self.round_trip(t).view, {'orientation': 'wall_table'})


class TestFiles(TempDir):

    def test_table_path(self):
        self.assertEqual(table_path('budget'), self.path('budget.zarr'))
        self.assertEqual(table_path('budget.zarr'), self.path('budget.zarr'))
        self.assertEqual(table_path('budget.zip'), self.path('budget.zip'))
        self.assertEqual(table_path('sub/b'), os.path.abspath(self.path('sub/b.zarr')))
        other = os.path.join(tempfile.gettempdir(), 'elsewhere.zarr')
        self.assertEqual(table_path(other), other)

    def test_bare_name_goes_to_saved_tables(self):
        t = Table(shape=(1, 1))
        t[(0, 0)] = 1
        path = t.save('budget')
        self.assertEqual(path, self.path('budget.zarr'))
        self.assertTrue(os.path.isdir(path))
        self.assertEqual(Table.load('budget')[(0, 0)], 1)

    def test_save_without_name_reuses_the_file(self):
        t = Table(shape=(1, 1))
        first = t.save()                       # new dated name
        self.assertTrue(os.path.basename(first).startswith('table_'))
        self.assertEqual(t.file, first)
        t[(0, 0)] = 'second save'
        self.assertEqual(t.save(), first)
        loaded = Table.load(first)
        self.assertEqual(loaded[(0, 0)], 'second save')
        self.assertEqual(loaded.file, first)
        self.assertEqual(loaded.save(), first)

    def test_zip_file(self):
        t = Table(shape=(2, 2))
        t[(0, 0)] = 'zipped'
        t[(1, 1)] = '=A1'
        path = t.save(self.path('t.zip'))
        self.assertTrue(os.path.isfile(path))
        t2 = Table.load(path)
        self.assertEqual(t2[(0, 0)], 'zipped')
        self.assertEqual(t2[(1, 1)], 'zipped')
        t2[(0, 0)] = 'again'
        t2.save()                              # replace a zip
        self.assertEqual(Table.load(path)[(0, 0)], 'again')

    def test_overwrite_replaces_the_old_table(self):
        t = Table(shape=(2, 2))
        t[(0, 0)] = 'old'
        t[(1, 1)] = 'removed later'
        path = t.save(self.path('t'))
        t2 = Table(shape=(1, 1))
        t2[(0, 0)] = 'new'
        self.assertEqual(t2.save(path), path)
        t3 = Table.load(path)
        self.assertEqual(t3.shape, (1, 1))
        self.assertEqual(t3[(0, 0)], 'new')
        self.assertEqual(os.listdir(self.dir), ['t.zarr'])    # no leftovers

    def test_refuses_to_replace_other_files(self):
        folder = self.path('photos.zarr')
        os.makedirs(folder)
        with open(os.path.join(folder, 'keep.txt'), 'w') as f:
            f.write('precious')
        with self.assertRaises(FileExistsError):
            Table(shape=(1, 1)).save(folder)
        with open(os.path.join(folder, 'keep.txt')) as f:
            self.assertEqual(f.read(), 'precious')

    def test_refuses_to_replace_plain_zarr(self):
        path = self.path('plain.zarr')
        zarr.open_group(path, mode='w').create_dataset('data', shape=(1,))
        with self.assertRaises(FileExistsError):
            Table(shape=(1, 1)).save(path)
        self.assertIn('data', zarr.open_group(path, mode='r'))

    def test_failed_save_keeps_the_old_file(self):
        t = Table(shape=(1, 1))
        t[(0, 0)] = 'safe'
        path = t.save(self.path('t'))
        with mock.patch.object(zi, '_write_table', side_effect=RuntimeError('disk')):
            with self.assertRaises(RuntimeError):
                Table(shape=(1, 1)).save(path)
        self.assertEqual(Table.load(path)[(0, 0)], 'safe')
        self.assertEqual(os.listdir(self.dir), ['t.zarr'])

    def test_load_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            Table.load(self.path('nothing'))

    def test_load_something_else(self):
        path = self.path('plain.zarr')
        zarr.open_group(path, mode='w').create_dataset('data', shape=(1,))
        with self.assertRaises(ValueError):
            Table.load(path)

    def test_load_refuses_pickle(self):
        path = self.path('pickled.zarr')
        group = zarr.open_group(path, mode='w')
        group.create_dataset('data', shape=(1, 1), dtype=object, object_codec=Pickle())
        group.attrs['nd_table'] = zi._base_meta(Table(shape=(1, 1)))
        with self.assertRaises(ValueError):
            Table.load(path)

    def test_damaged_file(self):
        path = Table(shape=(2, 2)).save(self.path('t'))
        meta = zarr.open_group(path, mode='r').attrs['nd_table']
        meta['axes'] = meta['axes'][:1]
        zarr.open_group(path, mode='r+').attrs['nd_table'] = meta
        with self.assertRaises(ValueError):
            Table.load(path)


# ---------------------------------------------------------------------------
# ZarrTable: every write goes straight to the store
# ---------------------------------------------------------------------------

class TestZarrTable(TempDir):

    def test_writes_reach_disk(self):
        path = self.path('live.zarr')
        zt = ZarrTable(path, shape=(3, 3))
        zt[(0, 0)] = 5
        zt[(0, 1)] = '=A1*2'
        self.assertEqual(zt[(0, 1)], 10)
        zt.name_cell((0, 0), 'price')
        zt[(2, 2)] = CodeResult('1/0', None, 'ZeroDivisionError')

        again = ZarrTable.open(path)
        self.assertEqual(again[(0, 0)], 5)
        self.assertEqual(again.cells[(0, 1)].formula, 'A1*2')
        self.assertEqual(again[(0, 1)], 10)
        self.assertEqual(again.named_cells, {'price': (0, 0)})
        self.assertEqual(again.get_code((2, 2)), '1/0')
        self.assertEqual(again.cells[(2, 2)].error, 'ZeroDivisionError')

    def test_clearing_a_cell(self):
        path = self.path('live.zarr')
        zt = ZarrTable(path, shape=(2, 2))
        zt[(0, 0)] = 'x'
        zt[(0, 0)] = None
        self.assertIsNone(ZarrTable.open(path)[(0, 0)])

    def test_load_table_reads_a_zarr_table(self):
        path = self.path('live.zarr')
        zt = ZarrTable(path, shape=(2, 2))
        zt[(1, 0)] = [1, 2]
        t = load_table(path)
        self.assertIs(type(t), Table)
        self.assertEqual(t[(1, 0)], [1, 2])

    def test_memory_store(self):
        zt = ZarrTable(None, shape=(2, 2))
        zt[(1, 1)] = 'in memory'
        self.assertIsInstance(zt.store, zarr.MemoryStore)
        self.assertEqual(ZarrTable.open(zt.store)[(1, 1)], 'in memory')

    def test_zip_store(self):
        path = self.path('live.zip')
        with ZarrTable(path, shape=(2, 2)) as zt:
            zt[(0, 0)] = 'zipped'
        again = ZarrTable.open(path, mode='r')
        self.assertEqual(again[(0, 0)], 'zipped')
        again.close()

    def test_read_only(self):
        path = self.path('live.zarr')
        ZarrTable(path, shape=(1, 1))[(0, 0)] = 1
        ro = ZarrTable.open(path, mode='r')
        with self.assertRaises(Exception):
            ro[(0, 0)] = 2
        self.assertEqual(ZarrTable.open(path)[(0, 0)], 1)

    def test_numeric_dtype(self):
        path = self.path('nums.zarr')
        zt = ZarrTable(path, shape=(4, 4), dtype='float64', chunks=(2, 2))
        zt.write_region((slice(0, 2), slice(0, 4)), np.arange(8.0).reshape(2, 4))
        self.assertEqual(zt.chunks, (2, 2))
        again = ZarrTable.open(path)
        self.assertEqual(again.zarr_array.dtype, np.float64)
        np.testing.assert_array_equal(again.read_region((slice(0, 2), slice(1, 3))),
                                      [[1.0, 2.0], [5.0, 6.0]])
        self.assertEqual(again[(3, 3)], 0.0)      # fill value is a real value

    def test_regions_of_objects(self):
        zt = ZarrTable(self.path('obj.zarr'), shape=(2, 2))
        data = np.empty((1, 2), dtype=object)
        data[0, 0], data[0, 1] = 'a', [1, 2]
        zt.write_region((slice(0, 1), slice(0, 2)), data)
        self.assertEqual(zt[(0, 1)], [1, 2])
        region = zt.read_region((slice(0, 1), slice(0, 2)))
        self.assertEqual(region[0, 0], 'a')
        self.assertEqual(region[0, 1], [1, 2])

    def test_write_region_without_mirror_still_reads(self):
        path = self.path('obj.zarr')
        zt = ZarrTable(path, shape=(2, 2), dtype='int32')
        zt.write_region((slice(0, 2), slice(0, 2)), np.full((2, 2), 9, 'int32'),
                        mirror_cells=False)
        self.assertEqual(zt[(1, 1)], 9)
        self.assertEqual(ZarrTable.open(path)[(1, 1)], 9)

    def test_grows_after_add_row(self):
        path = self.path('grow.zarr')
        zt = ZarrTable(path, shape=(2, 2))
        zt.add_row()
        zt[(2, 0)] = 'new row'
        self.assertEqual(zt.zarr_array.shape, (3, 2))
        again = ZarrTable.open(path)
        self.assertEqual(again.shape, (3, 2))
        self.assertEqual(again[(2, 0)], 'new row')

    def test_row_and_column_inserted_at_the_front(self):
        path = self.path('grow.zarr')
        zt = ZarrTable(path, shape=(2, 2))
        zt[(0, 0)] = 'a'
        zt[(1, 1)] = 'd'
        zt.add_row(0)                      # new index -1, before the others
        zt.add_column(0)
        self.assertEqual(zt.read_region((slice(1, 3), slice(1, 3)))[0, 0], 'a')
        self.assertEqual(zt.to_numpy()[2, 2], 'd')
        zt[(-1, -1)] = 'new corner'
        again = ZarrTable.open(path)
        self.assertEqual(again.shape, (3, 3))
        self.assertEqual(again.axes[0].indices, [-1, 0, 1])
        self.assertEqual(again[(-1, -1)], 'new corner')
        self.assertEqual(again[(0, 0)], 'a')
        self.assertEqual(again[(1, 1)], 'd')
        np.testing.assert_array_equal(
            again.zarr_array[...] == None,                       # noqa: E711
            [[False, True, True], [True, False, True], [True, True, False]])

    def test_unmirrored_values_move_with_inserted_rows(self):
        path = self.path('nums.zarr')
        zt = ZarrTable(path, shape=(2, 2), dtype='int32')
        zt.write_region((slice(0, 2), slice(0, 2)), np.array([[1, 2], [3, 4]], 'int32'),
                        mirror_cells=False)
        zt.add_row(0)
        self.assertEqual(zt[(1, 1)], 4)
        self.assertEqual(zt[(-1, 0)], 0)
        zt[(-1, 0)] = 9
        np.testing.assert_array_equal(ZarrTable.open(path).zarr_array[...],
                                      [[9, 0], [1, 2], [3, 4]])

    def test_copy_after_add_row(self):
        zt = ZarrTable(self.path('a.zarr'), shape=(1, 1))
        zt[(0, 0)] = 'x'
        zt.add_row(0)
        copy = zt.copy_to(self.path('b.zarr'))
        self.assertEqual(copy.shape, (2, 1))
        self.assertEqual(copy[(0, 0)], 'x')

    def test_from_table_and_copy_to(self):
        t = Table(shape=(2, 2))
        t[(0, 0)] = 3
        t[(0, 1)] = '=A1+1'
        t.name_cell((0, 0), 'x')
        t[(1, 1)] = CodeResult('sum([1])', 1)
        zt = ZarrTable.from_table(t, self.path('from.zarr'))
        self.assertEqual(zt[(0, 1)], 4)
        copy = zt.copy_to(self.path('copy.zarr'))
        for table in (ZarrTable.open(self.path('from.zarr')), copy):
            self.assertEqual(table[(0, 0)], 3)
            self.assertEqual(table[(0, 1)], 4)
            self.assertEqual(table.named_cells, {'x': (0, 0)})
            self.assertEqual(table.get_code((1, 1)), 'sum([1])')

    def test_open_refuses_pickle(self):
        path = self.path('pickled.zarr')
        group = zarr.open_group(path, mode='w')
        group.create_dataset('data', shape=(1, 1), dtype=object, object_codec=Pickle())
        group.attrs['nd_table'] = zi._base_meta(Table(shape=(1, 1)))
        with self.assertRaises(ValueError):
            ZarrTable.open(path)
        self.assertIsNotNone(ZarrTable.open(path, allow_pickle=True))

    def test_open_missing(self):
        zarr.open_group(self.path('empty.zarr'), mode='w')
        with self.assertRaises(Exception):
            ZarrTable.open(self.path('empty.zarr'))

    def test_save_snapshot_of_zarr_table(self):
        zt = ZarrTable(self.path('live.zarr'), shape=(2, 2))
        zt[(0, 0)] = 'snap'
        t = Table.load(zt.save(self.path('snapshot')))
        self.assertEqual(t[(0, 0)], 'snap')


if __name__ == '__main__':
    unittest.main()
