# Geometric algebra

`ue_math.ga_graph` draws [kingdon](https://github.com/tBuLi/kingdon) multivectors in the world, the way [ganja.js](https://github.com/enkimute/ganja.js) does in a browser. It knows plane-based (PGA), conformal (CGA) and vector (VGA) algebras.

## A triangle in 2D PGA

```python
from kingdon import Algebra
from ue_math.ga_graph import graph

alg = Algebra(2, 0, 1)
point = lambda x, y: alg.vector(e0=1, e1=x, e2=y).dual()
A, B, C = point(-1, -1), point(1, -1), point(0, 1)

graph(alg,
      0xD0FFE1, [A, B, C],                  # colour, then a polygon
      0x224488, A, 'A', B, 'B', C, 'C',     # labelled points
      0x882244, lambda: A & B, 'a line',    # recomputed on every update
      grid=True)
```

**Drag the points.** Hold the left mouse button on a point and move it. Everything given as a `lambda` follows, because it is recomputed from the moved point. Drag anywhere else on a 3D graph to turn it.

## In a code cell

In a [code cell](../getting-started/running-python.md), pass `at=actor` to draw next to the cell. Running the cell again replaces the graph.

```python
from kingdon import Algebra
from ue_math.ga_graph import graph

alg = Algebra(2, 0, 1)
point = lambda x, y: alg.vector(e0=1, e1=x, e2=y).dual()
A, B = point(0, 0), point(1, 1)
graph(alg, A, 'A', B, 'B', lambda: A & B, at=actor)
```

## What goes in the list

| Item | Means |
| --- | --- |
| `0xRRGGBB` | Colour for what follows. `0xAARRGGBB`: `AA` is transparency, `00` opaque. |
| `'text'` | Label for the item before it (`'_...'` isn't drawn) |
| a multivector | Drawn according to its algebra (below) |
| `[P, Q]` | Line segment; `[P, Q, R, ...]` a polygon |
| `lambda: ...` | Replaced by its result on every update |
| `lambda t: ...` | `t` from 0 to 1: points make a curve, motors an orbit, numbers `y = f(x)` |
| `lambda u, v: ...` | A surface; numbers or RGB make a heat map |
| `{'name': element}` | Elements labelled with their names |

| Algebra | Draws |
| --- | --- |
| PGA `Algebra(2, 0, 1)`, `Algebra(3, 0, 1)` | Points, lines, planes, ideal points as arrows |
| CGA `Algebra(3, 1)`, `Algebra(4, 1)` | Points, point pairs, circles, spheres, lines and planes. `ipns=True` for the inner product form. Imaginary rounds are red. `(3, 1)` needs `conformal=True`. |
| VGA `Algebra(2)`, `Algebra(3)` | Vectors as arrows, bivectors as squares |

## Options

ganja's options work: `animate`, `grid`, `labels`, `scale`, `lineWidth`, `pointRadius`, `fontSize`, `clip`, `range`, `dual`, `conformal`, `ipns`, `camera`, `h`, `p`.

For Unreal:

| Option | Does |
| --- | --- |
| `uu` | UU per unit (default 100) |
| `location` | Where, as an `FVector` |
| `orientation` | `'wall'` (y up, facing you) or `'ground'` (z up) |
| `at` | Draw next to this actor |
| `fps`, `planeSize` | Update rate, size of drawn planes |

## 3D CGA: spheres and planes through points

```python
from kingdon import Algebra
from ue_math.ga_graph import graph

alg = Algebra(4, 1)
ni = alg.vector(e4=1, e5=1)
no = alg.vector(e4=-0.5, e5=0.5)
up = lambda x=0., y=0., z=0.: no + alg.vector(e1=x, e2=y, e3=z) + 0.5 * (x*x + y*y + z*z) * ni

p1, p2, p3, p4 = up(1), up(0, 1), up(0, 0, -1), up(0, -1)
graph(alg,
      0x00FF0000, p1, 'p1', p2, 'p2', p3, 'p3', p4, 'p4',
      0xE0008800, lambda: p1 ^ p2 ^ p3 ^ ni, 'plane',
      0xE00000FF, lambda: p1 ^ p2 ^ p3 ^ p4, 'sphere',
      conformal=True, grid=True)
```

Drag `p1` ... `p4` and the sphere and plane follow.

## Built-in examples

```python
from ue_math import ga_graph

ga_graph.show('pga2d_triangle')
ga_graph.show('cga3d_project_reject')
graphs = ga_graph.show_all()      # all of them, side by side
```

Examples: `pga2d_triangle`, `cga3d_points_spheres_planes`, `cga3d_project_reject`, `pga3d_distances_and_angles` (animated), `pga3d_points_and_lines`.

## Translating ganja.js

| ganja.js | Python |
| --- | --- |
| `a ^ b`, `a & b`, `a << b` | `a ^ b`, `a & b`, `a.lc(b)` |
| `!x` | `x.dual()` |
| `~x` | `x.reverse()` |
| `x.Normalized`, `x.Length` | `x.normalized()`, `ga_graph.length(x)` |

!!! warning "Precedence"
    In Python `*` binds tighter than `&`, and `&` tighter than `^`. In ganja.js `^ & <<` bind tighter than `*`. Add brackets when you translate.

kingdon's own method works too: `alg.graph(A, B, graph_widget=ga_graph.UnrealGraph)`.

## In the tests

Copied from the code when this site is built. `test_ga_graph` in `test_spawn.py` draws every example in the game:

::: test Content/Scripts/test_spawn.py test_ga_graph

The offline tests in `ue_math/test_ga_graph.py` run without Unreal (`python -m ue_math.test_ga_graph` in `Content/Scripts`). `draw()` there returns what would be drawn, so they show what each kind of subject turns into:

::: test Content/Scripts/ue_math/test_ga_graph.py Subjects.test_ganja_list
::: test Content/Scripts/ue_math/test_ga_graph.py Subjects.test_functions_and_containers
::: test Content/Scripts/ue_math/test_ga_graph.py Subjects.test_curves
::: test Content/Scripts/ue_math/test_ga_graph.py Subjects.test_surfaces
::: test Content/Scripts/ue_math/test_ga_graph.py View.test_drag_updates_mv_and_dependents
