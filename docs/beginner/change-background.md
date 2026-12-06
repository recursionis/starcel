# Backgrounds

`change_background()` in `unreal_engine_tools.py` swaps the sky, lights and post-processing of the main map.

```python
from unreal_engine_tools import change_background

change_background('stars')
```

| Background | Looks like |
| --- | --- |
| `'white'` | A white studio, lit by a sun |
| `'white_no_bloom'` | White without glow |
| `'white_less_emissive'` | A softer white; Starcel's default in `main.py` |
| `'black'` | Black |
| `'stars'` | A star field |
| `'sky'` | A sky with time of day |
| `'sky_no_time'` | A sky with a fixed sun |
| `'custom_material'` | A sky sphere with a material of your own |
| `'image'` | A picture on the sky sphere: pass `path=` |
| `'video'` | A video on the sky sphere: pass `path=` |
| `'transparent'` | Hides the sky so a transparent window shows your desktop |

## Pictures and video

```python
change_background('image', path='C:/Users/me/Pictures/panorama.jpg')
change_background('video', path='C:/Users/me/Videos/loop.mp4')
```

The path must exist. Equirectangular (360°) pictures and videos look best.

## Transparent window

```python
from unreal_engine_tools import toggle_window_transparency

toggle_window_transparency()     # on: the desktop shows wherever nothing is drawn
toggle_window_transparency()     # off: back to the previous background
```

This only works in the standalone game or a packaged build, not in Play In Editor.

To run Starcel as your desktop wallpaper, see [the window functions](unreal-engine-tools.md#background-and-window) and the video there.

## Cycling through backgrounds

```python
from unreal_engine_tools import rotate_background
rotate_background()      # next one in unreal_engine_tools.backgrounds
```

## Make it the default

Change the `change_background(...)` line in `main.py`:

```python
change_background("stars")
```

!!! note
    `change_background` looks for the sky, fog, light and post-process actors in the main map. In other maps it logs `no sky/fog/light/post-process actors in this map` and does nothing.

## In the tests

Copied from the code when this site is built. It switches through the backgrounds and then restores the one that was set.

::: test Content/Scripts/test_spawn.py test_change_background open
