# Controls

| Key | Does |
| --- | --- |
| ++w++ ++a++ ++s++ ++d++ | Move |
| Mouse | Look around |
| ++m++ | Show or hide the mouse cursor |
| ++equal++ | Spawn a code cell in front of you |
| ++ctrl+enter++ | Run the cell you are typing in |
| ++g++ | Gizmo mode: select and drag objects |
| ++c++ | Next camera from the [camera settings](../beginner/camera-settings.md) table |
| ++p++ | Switch pawn (drone / stick man) |
| ++l++ | Music on or off |
| ++alt++ (hold) | Free-look camera |
| Middle mouse (hold) | Roll the drone |
| Scroll | ++ctrl++ grow or shrink, ++alt++ camera closer or farther, ++shift++ faster or slower |
| ++grave++ | Unreal console |

Keys that type text are ignored while you are typing in a cell.

!!! tip
    The full list is generated from the code into `Content/Scripts/input_bindings.md`. To bind your own key, see `input_devices.py`; `main.py` has examples such as `self.input.bind_press('G', ...)`.
