# Beginner guide

Each page is a short, working example you can paste into a [code cell](../getting-started/running-python.md) (press ++equal++, paste, ++ctrl+enter++).

| Page | You learn to |
| --- | --- |
| [Entities](entity.md) | Spawn anything Ursina-style: `Entity(model='cube', color=color.red, y=2)` |
| [The spawn function](spawn.md) | Spawn by file or keyword with `spawn('photo.jpg')`, `spawn('camera')`, `spawn('earth')` |
| [Backgrounds](change-background.md) | Switch between sky, white, black, stars, an image, a video or a transparent window |
| [Camera settings](camera-settings.md) | Edit cinema cameras in a table and cycle them with ++c++ |
| [Tables](tables.md) | Build Python spreadsheets in 2D and 3D, with formulas |
| [Plots](plots.md) | Plot surfaces, heat maps and curves |
| [Geometric algebra](geometric-algebra.md) | Draw kingdon multivectors (PGA, CGA, VGA) ganja.js style |
| [Manim](manim.md) | Play manim scenes as 3D actors |
| [LaTeX](latex.md) | Show formulas as solid 3D letters |
| [unreal_engine_tools](unreal-engine-tools.md) | Find actors, apply materials, go fullscreen and more |

## Units and axes, in one minute

Starcel has two ways to say where something is:

- **`Entity`** uses **metres** with **y up**: `x` is right, `y` is up, `z` is forward. `Entity(model='cube', y=2)` is 2 m up.
- **Unreal** (and every `spawn_*` function) uses **centimetres** with **z up**, through `FVector(x, y, z)`. `spawn('cube', location=FVector(0, 0, 200))` is also 2 m up.

```python
from unreal_engine import FVector, FRotator
FVector(100, 0, 0)      # 1 m forward along Unreal's X
FRotator(0, 0, 90)      # roll, pitch, yaw in degrees
```
