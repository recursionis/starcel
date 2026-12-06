# Tests as examples

Starcel's tests double as its examples. The code shown in the **From the tests** boxes on these pages is copied from the test files every time this site is built, so it always matches the code that actually runs.

## The spawn tests (in the game)

`Content/Scripts/test_spawn.py` has one `test_*` function per feature. Each spawns its objects in a band along the Y axis starting at `base_y`, and `test_spawn_all()` runs a set of them side by side and writes a PASS/FAIL report to the Output Log.

Run them from a [code cell](getting-started/running-python.md) or the console:

```python
from test_spawn import test_spawn_all

test_spawn_all()                              # everything
test_spawn_all(tests=['table', 'entity'])     # some, with or without the test_ prefix
```

`main.py` runs a set of them when the map starts:

```python
results = test_spawn_all(uobject=self.uobject, input_manager=self.input,
                         tests=['test_table', 'test_plot', 'test_manim', 'test_ga_graph', ...])
```

Pass `uobject` and `input_manager`, as `main.py` does, to also run the interactive tests (`test_gizmo`, `test_text3d_click`).

| Test | Shows | Page |
| --- | --- | --- |
| `test_primitives`, `test_image`, `test_video`, `test_sound`, `test_3d_object`, `test_glb_object_runtime` | Shapes, pictures, video, sound, 3D models | [spawn](beginner/spawn.md#in-the-tests) |
| `test_cameras`, `test_earth` | Camera presets, Cesium Earth | [spawn](beginner/spawn.md#in-the-tests) |
| `test_text3d_executor`, `test_gizmo`, `test_icon`, `test_desktop_icons`, `test_file_explorer`, `test_system_monitor` | Code cells and desktop tools | [spawn](beginner/spawn.md#in-the-tests) |
| `test_table`, `test_3d_table_resize`, `test_3d_table_5x5x5`, `test_nd_table`, `test_nd_table_text`, `test_nd_table_spread` | Tables | [Tables](beginner/tables.md#in-the-tests) |
| `test_plot`, `test_math_examples`, `test_swaptube`, `test_zoom_plot` | Plots | [Plots](beginner/plots.md#in-the-tests) |
| `test_ga_graph` | Geometric algebra | [Geometric algebra](beginner/geometric-algebra.md#in-the-tests) |
| `test_manim` | Manim scenes | [Manim](beginner/manim.md#in-the-tests) |
| `test_latex` | LaTeX | [LaTeX](beginner/latex.md#in-the-tests) |
| `test_entity` | Ursina-style entities | [Entities](beginner/entity.md#in-the-tests) |
| `test_change_background` | Every background, then the one before | [Backgrounds](beginner/change-background.md#in-the-tests) |
| `test_camera_settings` | The camera settings table | [Camera settings](beginner/camera-settings.md#in-the-tests) |

## The offline tests

These run in plain Python 3.9, without Unreal. Run them from `Content/Scripts`:

```powershell
python -m ue_math.test_ga_graph
python -m ue_math.manim_render.test_manim_render
python -m ue_math.latex.test_latex
python -m ue_math.nd_table.test_zarr
```

## Adding an example to the docs

Write a test, then put a line like this on its own in any page under `docs/`:

```text
::: test Content/Scripts/test_spawn.py test_table
```

It becomes a collapsible box with that function's source. Add `open` at the end to show it expanded. `Class.method` works for unittest methods. The hook that does this is `docs/hooks/test_source.py`; the build stops if the file or function is missing, so a renamed test can't leave a stale example behind.
