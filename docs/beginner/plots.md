# Plots

`spawn_plot` draws a function of `x` and `y`.

```python
from ue_spawn import spawn_plot
from unreal_engine import FVector

spawn_plot('sin(x)+cos(y)', location=FVector(0, 0, 0))
```

## Kinds of plot

```python
spawn_plot('sin(sqrt(x**2+y**2))', plot_type='surface', colormap='plasma')
spawn_plot('sin(x)*cos(y)',        plot_type='heatmap', colormap='inferno')
spawn_plot('x**2-y**2',            plot_type='contour')
spawn_plot('x**2-y**2',            plot_type='wireframe')
```

## Options

| Option | Default | Does |
| --- | --- | --- |
| `plot_type` | `'surface'` | `'surface'`, `'heatmap'`, `'contour'`, `'wireframe'` |
| `mesh_mode` | `'mesh_section'` | `'mesh_section'`, `'triangles'`, `'spheres'`, `'sphere_lines'`, `'glb'` |
| `orientation` | `'ground_table'` | `'ground_table'` flat, `'wall_table'` (y down), `'wall_graph'` (y up) |
| `resolution` | `32` | Samples per axis; 64 is more detailed |
| `x_range`, `y_range`, `z_range` | `(-π, π)`, `(-π, π)`, `(-2, 2)` | Axis limits |
| `units_per_uu` | `100.0` | Scale |
| `show_grid` | `True` | Axis grid |
| `colormap` | `'viridis'` | See `ue_math/ue_math_color.py` |
| `color_function` | `None` | Colour by `f(x, y, z)` instead of height, such as `'atan2(y,x)'` |

The expression can use `sin cos tan sqrt log exp abs pi e`.

## Change colours live

Surfaces, heat maps and domain-colouring plots can change colormap while you look at them: ++bracket-left++ ++bracket-right++ ++c++ ++backslash++, or

```python
from ue_math.plot_color_controls import CONTROLS
CONTROLS.set('sin(x)*y', 'plasma')
```

## Mandelbrot zoom

```python
from ue_spawn import spawn_zoom_plot
spawn_zoom_plot(location=FVector(0, 0, 300))
```

Point at it and scroll to zoom. It is computed on the GPU.

## In the tests

Copied from the code when this site is built.

::: test Content/Scripts/test_spawn.py test_plot open
::: test Content/Scripts/test_spawn.py test_math_examples
::: test Content/Scripts/test_spawn.py test_swaptube
::: test Content/Scripts/test_spawn.py test_zoom_plot
