# Tables

Starcel's tables are spreadsheets of Python. A table can have 2, 3 or more dimensions, and every cell can hold a value, a formula or code.

## Your first table

```python
from ue_math.nd_table.ndtable import Table
from ue_spawn import spawn_table_actor
from unreal_engine import FVector

t = Table(shape=(3, 4))            # 3 rows, 4 columns
t['A1'] = 'Name';    t['B1'] = 'Size';  t['C1'] = 'Date';    t['D1'] = 'Type'
t['A2'] = 'file.py'; t['B2'] = '10 KB'; t['C2'] = '2024-01'; t['D2'] = '.py'
t[2, 0] = 'readme';  t[2, 1] = '1 KB';  t[2, 2] = '2024-01'; t[2, 3] = '.md'

spawn_table_actor(t, location=FVector(0, 0, 500))
```

Cells can be addressed by label (`'A1'`) or by index (`t[row, column]`, starting at 0).

## Formulas

A string that starts with `=` is a formula. Formulas are Python, and cell labels in them are cell values.

```python
t = Table(shape=(7, 5))
t['A1'], t['B1'], t['C1'], t['D1'] = 'Item', 'Qty', 'Price', 'Total'

items = [('Widget', 5, 12.50), ('Gadget', 3, 27.00), ('Bracket', 10, 4.75),
         ('Washer', 50, 0.30), ('Bolt', 20, 1.10)]
for i, (name, qty, price) in enumerate(items, start=2):
    t[f'A{i}'] = name
    t[f'B{i}'] = qty
    t[f'C{i}'] = price
    t[f'D{i}'] = f'=B{i} * C{i}'

t['A7'] = 'Sum'
t['D7'] = '=sum(D2:D6)'
t['E7'] = '=np.mean(D2:D6)'

t['D2']        # 62.5
```

- Ranges like `D2:D6` are lists of the non-empty values, so `sum`, `max`, `len` and `np.mean` work like SUM, MAX, COUNT and AVERAGE.
- `math` and `np` are available in formulas.
- Changing a cell updates the formulas that use it.
- Name a cell: `t.name_cell('D7', 'grand_total')`, then use `grand_total` in formulas.
- Refer to another table: `=table2.A1`.

## Editing in the world

Click a cell to type in it, ++ctrl+enter++ to run it. Drag a gridline to resize its row, column or layer. The cell's result is in `cell_actor.cell_data`.

Options of `spawn_table_actor`:

| Option | Default | Does |
| --- | --- | --- |
| `orientation` | `'wall_table'` | `'wall_table'` stands up, `'ground_table'` lies flat |
| `cell_spacing` | `100.0` | Space between cells, in UU (cm) |
| `render_gridlines` | `True` | Draw the grid |
| `render_text` | `True` | Draw the cell text |
| `enable_resize` | `True` | Drag gridlines to resize |
| `auto_size` | `True` | Refit rows and columns after you edit |
| `editable` | `True` | Click cells to type |

`spawn_table(t, ...)` does the same without a PyActor and returns the renderer.

## 3D tables

Give `shape` a third number for layers:

```python
t = Table(shape=(3, 3, 3))
for i in range(3):
    for j in range(3):
        for k in range(3):
            t[i, j, k] = f'r{i}c{j}l{k}'

spawn_table_actor(t, location=FVector(0, 0, 500))
```

Higher dimensions work too; `spawn('nd_grid')` shows tables from 2D to 7D.

## Save and load

```python
path = t.save('budget')            # Saved/Tables/budget.zarr
t2 = Table.load('budget')
spawn_table_actor('budget')        # spawn straight from the file
```

`Entity(model='budget.zarr')` and `spawn('C:/path/budget.zarr')` work too.

## NumPy

```python
import numpy as np
t = Table.from_numpy(np.arange(12).reshape(3, 4))
arr = t.to_numpy()
```

## Undo

```python
t.undo()
t.redo()
```

## In the tests

Copied from the code when this site is built. `test_table` is the example above with more formulas; the others spawn 3D and higher-dimensional tables.

::: test Content/Scripts/test_spawn.py test_table open
::: test Content/Scripts/test_spawn.py test_3d_table_resize
::: test Content/Scripts/test_spawn.py test_3d_table_5x5x5
::: test Content/Scripts/test_spawn.py test_nd_table
::: test Content/Scripts/test_spawn.py test_nd_table_text
::: test Content/Scripts/test_spawn.py test_nd_table_spread

The offline tests show saving and loading (they run without Unreal):

::: test Content/Scripts/ue_math/nd_table/test_zarr.py TestFormulasAndCode.test_formulas_come_back_and_recalculate
::: test Content/Scripts/ue_math/nd_table/test_zarr.py TestFormulasAndCode.test_named_cells
::: test Content/Scripts/ue_math/nd_table/test_zarr.py TestShapes.test_three_dimensions
