"""Renamed: system_tools/sphere_buttons.py, which every clickable sphere uses
(file icons and play spheres). Kept so that old imports still work; import
sphere_buttons in new code."""
from system_tools.sphere_buttons import (  # noqa: F401
    PICK_TOLERANCE_PX, STICKY_TOLERANCE_PX, hovered, register, unregister)
from system_tools.sphere_buttons import update as maybe_run  # noqa: F401
from system_tools.sphere_buttons import viewport_size as _viewport_size  # noqa: F401


def __getattr__(name):
    """_hovered, read live: a copy made at import would go stale."""
    if name == '_hovered':
        return hovered()
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
