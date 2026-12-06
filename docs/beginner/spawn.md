# The spawn function

`spawn()` in `ue_spawn.py` spawns something from a file name or a keyword. It guesses the type from the extension or the word, and returns the Unreal actor.

```python
from ue_spawn import spawn
from unreal_engine import FVector, FRotator

spawn('cube', location=FVector(0, 0, 100))
spawn('C:/photos/sunset.jpg', location=FVector(300, 0, 200))
```

`location`, `rotation` and `scale` are Unreal values: `FVector` in centimetres with z up, and `FRotator(roll, pitch, yaw)`. For metres and y up, use [`Entity`](entity.md), which calls `spawn` for you.

## What it understands

| You pass | Type | Notes |
| --- | --- | --- |
| `.png .jpg .tga .exr .webp .gif .psd` ... | image | Other formats are converted to PNG. Keeps the aspect ratio. |
| `.mp4 .avi .mov .mkv .webm` ... | video | Converted to MP4 with ffmpeg if needed. |
| `.wav .mp3 .ogg .flac` or a sound asset | sound | Plays at once, or `as_sound_actor=True` for a clickable sphere. |
| `.fbx .obj .glb .gltf .dae .ply .stl .blend .3ds` ... | 3D model | |
| `'cube' 'sphere' 'cylinder' 'cone' 'plane'` | primitive | |
| `'camera' 'cam' 'cine'` | camera | A CineCameraActor that becomes your view |
| `'camera_pawn' 'flycam'` | camera pawn | A camera you can fly |
| `'earth' 'globe' 'cesium'` | earth | Cesium globe |
| `'table'` or `.zarr` | table | See [Tables](tables.md) |
| `'plot' 'surface' 'heatmap' 'graph'` | plot | See [Plots](plots.md) |
| `'latex' 'formula' 'equation'` | LaTeX | See [LaTeX](latex.md) |
| `'text3d' 'cell'` | 3D text cell | `text='...'` |
| `'gizmo'` | transform gizmo | |
| `'file_explorer' 'files'` | file explorer | |
| `'shell' 'terminal'` | shell cell | |
| `'sysmon' 'monitor'` | system monitor | |
| `'desktop'` | your desktop icons | |
| `'pyactor'` | a PyActor | needs `python_module=` and `python_class=` |
| `'/Game/...'` | Blueprint or asset | |

If it can't tell, pass `type=`:

```python
spawn('/Game/Sounds/Explosion', type='sound')
```

## Examples

=== "Pictures and video"

    ```python
    spawn('C:/photos/sunset.jpg', location=FVector(0, 0, 100))

    actor, player, texture = spawn('C:/videos/clip.mp4', location=FVector(400, 0, 100))
    player.call('Pause')
    player.call('Play')
    ```

=== "3D models"

    ```python
    spawn('C:/models/chair.glb', location=FVector(0, 0, 0))
    spawn('C:/models/scene.blend')          # converted with Blender

    # Load a glTF at runtime without importing it
    import os, unreal_engine as ue
    from ue_spawn import spawn_gltf_runtime
    spawn_gltf_runtime(os.path.join(ue.get_content_dir(), 'Models', 'Duck.glb'),
                       location=FVector(0, 0, 100))
    ```

=== "Shapes"

    ```python
    spawn('cylinder', scale=FVector(0.5, 0.5, 3.0), location=FVector(0, 300, 0))
    ```

=== "Sound"

    ```python
    spawn('C:/music/song.mp3', volume=0.5)
    spawn('/Game/Sounds/Ambient', type='sound', as_sound_actor=True,
          location=FVector(500, 0, 50))
    ```

=== "Cameras"

    ```python
    spawn('camera', camera_preset='bokeh_portrait', location=FVector(-500, 0, 200))
    spawn('camera', camera_preset='bokeh_macro', aperture=0.7, focus_distance=80.0)
    spawn('camera', camera_preset='panini', location=FVector(0, 0, 100))
    spawn('camera', camera_type='standard')

    from ue_spawn import disable_panini
    disable_panini()
    ```

    Presets: `default` (35 mm f/5.6), `cinematic` (24 mm f/2.8), `bokeh_portrait` (85 mm f/1.4), `bokeh_telephoto` (135 mm f/1.8), `bokeh_macro` (50 mm f/0.95), `panini` (14 mm with Panini projection), `cctv` (6 mm), `anamorphic` (40 mm f/2.0).

=== "Earth"

    ```python
    spawn('earth')                              # satellite
    spawn('earth', earth_preset='night')        # 'satellite_labels', 'map', 'night'
    spawn('earth', earth_asset_id=2)            # any Cesium Ion asset id
    ```

=== "Blueprints"

    ```python
    spawn('/Game/Blueprints/BP_Cell', location=FVector(300, 0, 0))
    ```

## The spawn_* functions

`spawn()` calls one of these. Call them yourself for options `spawn()` doesn't pass on.

| Function | Spawns |
| --- | --- |
| `spawn_primitive(type, location, rotation, scale)` | A shape |
| `spawn_image(path, ...)`, `spawn_video(path, ...)` | A picture or video plane |
| `spawn_sound(path, location, volume, pitch, ...)` | A sound |
| `spawn_obj(path, ...)`, `spawn_gltf_runtime(path, ...)` | A 3D model |
| `spawn_camera(...)`, `spawn_camera_pawn(...)` | Cameras |
| `spawn_earth(preset=...)` | Cesium Earth |
| `spawn_text3d(text, ...)` | 3D text |
| `spawn_text3d_executor(text, ...)` | A code cell |
| `spawn_table(table, ...)`, `spawn_table_actor(table, ...)` | [Tables](tables.md) |
| `spawn_plot(function_expr, ...)`, `spawn_zoom_plot(...)` | [Plots](plots.md) |
| `spawn_manim(scene, ...)` | [Manim](manim.md) |
| `spawn_latex(source, ...)` | [LaTeX](latex.md) |
| `spawn_gizmo(...)` | Transform gizmo |
| `spawn_icon(pil_image, ...)`, `spawn_icon_from_path(path, ...)` | Clickable icons |
| `spawn_file_explorer(...)`, `spawn_desktop_icons(...)`, `spawn_system_monitor(...)` | Desktop tools |
| `spawn_blueprint(bp_path, ...)`, `spawn_class(uclass, ...)` | Any Blueprint or class |
| `spawn_pyactor(module, class, ...)` | A [PyActor](../advanced/pyactors.md) |

## spawn_pyactor

`spawn_pyactor` spawns an actor that runs one of your Python classes:

```python
from ue_spawn import spawn_pyactor
from unreal_engine import FVector

actor = spawn_pyactor(
    'my_module', 'Spinner',
    location=FVector(0, 0, 200),
    components=[{'class_name': 'StaticMeshComponent', 'name': 'Mesh',
                 'mesh': '/Engine/BasicShapes/Cube.Cube', 'root': True}],
)
actor.get_py_proxy()     # your Spinner instance
```

```python title="Content/Scripts/my_module.py"
class Spinner:
    def begin_play(self):
        self.speed = 90          # degrees a second

    def tick(self, delta_time):
        rot = self.uobject.get_actor_rotation()
        rot.yaw += self.speed * delta_time
        self.uobject.set_actor_rotation(rot)
```

Components are added after `begin_play`, so use them from the first `tick` on.

## In the tests

These are the functions `test_spawn.py` runs, copied from the code when this site is built. Each one is a complete, working use of a spawn function. `base_y` is where along Y the test puts its actors; see [Tests as examples](../tests.md).

::: test Content/Scripts/test_spawn.py test_primitives
::: test Content/Scripts/test_spawn.py test_image
::: test Content/Scripts/test_spawn.py test_video
::: test Content/Scripts/test_spawn.py test_sound
::: test Content/Scripts/test_spawn.py test_cameras
::: test Content/Scripts/test_spawn.py test_earth
::: test Content/Scripts/test_spawn.py test_3d_object
::: test Content/Scripts/test_spawn.py test_glb_object_runtime
::: test Content/Scripts/test_spawn.py test_text3d_executor
::: test Content/Scripts/test_spawn.py test_gizmo
::: test Content/Scripts/test_spawn.py test_icon
::: test Content/Scripts/test_spawn.py test_desktop_icons
::: test Content/Scripts/test_spawn.py test_file_explorer
::: test Content/Scripts/test_spawn.py test_system_monitor
