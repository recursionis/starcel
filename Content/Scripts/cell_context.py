"""The Text3D cell whose code is running right now, if any.

pyactor_text3d_executor sets it around a run; spawn() reads it so that
`spawn('cube')` typed in a cell appears at that cell instead of the origin.

Kept in its own module (not ue_spawn) so reloading ue_spawn doesn't lose it,
and cells holding an older spawn() still see the same state.
"""

import contextlib

# Added to the cell's location (cm, world axes) for things spawned from it.
SPAWN_OFFSET = (0.0, 0.0, 0.0)

_cell = None


@contextlib.contextmanager
def running(cell_actor):
    """Mark *cell_actor* as the running cell for the duration of the block."""
    global _cell
    previous, _cell = _cell, cell_actor
    try:
        yield
    finally:
        _cell = previous


def current():
    """The running cell's actor, or None outside a cell run."""
    return _cell


def spawn_location():
    """Where something spawned from the running cell goes (an FVector),
    or None outside a cell run."""
    if _cell is None:
        return None
    try:
        loc = _cell.get_actor_location()
    except Exception:
        return None     # the cell was destroyed by its own code
    dx, dy, dz = SPAWN_OFFSET
    if dx or dy or dz:
        from unreal_engine import FVector
        loc = loc + FVector(dx, dy, dz)
    return loc
