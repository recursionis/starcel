# Manim animations

Starcel can play [manim](https://github.com/3b1b/manim) scenes (3Blue1Brown's manimgl) as real 3D actors: lines become cylinders and splines, dots become spheres, text becomes 3D letters.

```python
from ue_spawn import spawn_manim
from unreal_engine import FVector

spawn_manim('LorenzAttractor', location=FVector(0, 0, 400))
```

**Click the sphere at the lower left** of the scene to play, pause and resume it.

The first time, a scene is recorded by a Python process in the background (this can take a minute or two). Recordings are cached in `Saved/Manim`, so it starts at once after that. The sphere's colour tells you the state:

| Colour | State |
| --- | --- |
| Grey | Recording |
| Green | Ready |
| Yellow | Playing |
| Blue | Paused |
| Red | Failed (the log says why) |

## Built-in scenes

`FourierEpicycles`, `RiemannSums`, `ComplexMaps`, `LinearMap`, `TaylorSeries`, `VectorFieldFlow`, `DoublePendulumChaos`, `HilbertCurve`, `LorenzAttractor`, `SurfaceMorph`, `HopfFibration`, `BooleanAndText`.

They are in `Content/Scripts/ue_math/manim_render/examples.py`. Show them all as a wall:

```python
from ue_math.manim_render.client import example_names

for i, scene in enumerate(example_names()):
    row, column = divmod(i, 4)
    spawn_manim(scene, location=FVector(0, 400 + column * 700, 1000 - row * 400))
```

## Your own scene

From a file:

```python
spawn_manim('MyScene', path='C:/scenes/my_scene.py')
```

Or straight from code, for example in a code cell:

```python
spawn_manim(code='''
from manimlib import *

class Hello(Scene):
    def construct(self):
        circle = Circle(color=BLUE)
        square = Square(color=YELLOW)
        self.play(ShowCreation(circle))
        self.play(Transform(circle, square))
        self.wait()
''', autoplay=True)
```

With `path` or `code`, `scene` can be left out to use the last Scene in the file.

!!! note "manimgl, not Manim Community"
    Scenes are written for manimgl: use `ShowCreation`, `Tex` and `axes.get_graph`, not `Create`, `MathTex` and `axes.plot`.

## Options

| Option | Default | Does |
| --- | --- | --- |
| `location` | origin | Centre of the frame. The viewer looks along +X. |
| `uu` | `40.0` | Size of a manim unit in UU. The frame is 14.2 × 8 units. |
| `fps` | `30` | Frames per second |
| `autoplay` | `False` | Start without a click |
| `panel` | `False` | Dark rectangle behind the scene |

The returned actor's `actor.get_py_proxy().player` has `click()` and `state`.

## In the tests

Copied from the code when this site is built.

::: test Content/Scripts/test_spawn.py test_manim open

The offline tests (`python -m ue_math.manim_render.test_manim_render` in `Content/Scripts`) show what each kind of mobject becomes in Unreal:

::: test Content/Scripts/ue_math/manim_render/test_manim_render.py Actors.test_line_is_a_cylinder
::: test Content/Scripts/ue_math/manim_render/test_manim_render.py Actors.test_dots_are_spheres
::: test Content/Scripts/ue_math/manim_render/test_manim_render.py Actors.test_arrow_is_cylinder_and_cone
