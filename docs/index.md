# Starcel

![Starcel](assets/icon.png){ width="96" align=right }

**Starcel is a Python-controlled 3D spreadsheet.** It is a full Unreal Engine 4.27 game that you drive with Python 3.9: spawn objects, plot functions, draw geometric algebra, play manim animations and type Python into spreadsheet cells that float in 3D space.

It is meant for content creators, educators, students, hobbyists, developers, spreadsheet users, physicists, engineers and anyone who wants to prototype in Unreal with Python.

## Install

Starcel runs on Windows. You need [Python 3.9](https://www.python.org/downloads/release/python-3913/): add it to PATH and disable the path length limit when the installer asks. Then run:

```powershell
python -m pip install --upgrade pip
python -m pip install starcel
python -m starcel install
```

| | Where |
| --- | --- |
| Starcel executable | `%USERPROFILE%\Documents\Starcel\WindowsNoEditor\Starcel9.exe` |
| Scripts folder | `%USERPROFILE%\Documents\Starcel\WindowsNoEditor\Starcel9\Content\Scripts` |

### How To Download Starcel

<div class="video">
<iframe src="https://www.youtube-nocookie.com/embed/EsvKKhYkBZI" title="How To Download Starcel" allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen" allowfullscreen loading="lazy"></iframe>
</div>

More videos and building from source: [Install](getting-started/install.md).

## Your first lines

```python
from entity import Entity, color

ground = Entity(model='cube', color=color.magenta, y=-3, scale=(50, 1, 10), collider='box')
ball = Entity(model='sphere', color=color.gold, y=1)
ball.y += 2
```

<div class="grid cards" markdown>

-   :material-download: **[Install](getting-started/install.md)**

    Get Python 3.9 and the Starcel build running.

-   :material-school: **[Beginner guide](beginner/index.md)**

    Entities, `spawn()`, backgrounds, cameras, tables, plots, GA, manim and more.

-   :material-language-python: **[Where to run Python](getting-started/running-python.md)**

    Code cells, the console, `main.py` and PyActors.

-   :material-cog: **[Advanced](advanced/index.md)**

    PyActors, the `unreal_engine` API, mod paks and servers.

</div>

## What you can do

| Feature | Start here |
| --- | --- |
| Spawn shapes, pictures, videos, sounds and 3D models with one line | [Entities](beginner/entity.md), [`spawn()`](beginner/spawn.md) |
| Python spreadsheets in 2D, 3D and beyond | [Tables](beginner/tables.md) |
| Plot `z = f(x, y)`, heat maps and curves | [Plots](beginner/plots.md) |
| Draw PGA, CGA and VGA multivectors, ganja.js style | [Geometric algebra](beginner/geometric-algebra.md) |
| Render 3Blue1Brown-style manim scenes as 3D actors | [Manim](beginner/manim.md) |
| Formulas as solid 3D characters | [LaTeX](beginner/latex.md) |
| Swap sky, white studio, stars, images, video or a transparent window | [Backgrounds](beginner/change-background.md) |
| Cinema cameras with lens, depth of field and Panini projection | [Camera settings](beginner/camera-settings.md) |

## Built on

Starcel runs Python inside Unreal with the [UnrealEnginePython](https://github.com/20tab/UnrealEnginePython) plugin by 20tab (ported to UE 4.27 and Python 3.9 for Starcel). See [The unreal_engine API](advanced/unreal-engine-api.md) for how the plugin works.

## Support the project

You can donate on [Patreon](https://www.patreon.com/RecursionIs) or [PayPal](https://www.paypal.com/paypalme/RecursionIs). Questions and ideas are welcome on [Discord](https://discord.gg/nAfm6knz) and on [GitHub](https://github.com/recursionis/starcel).
