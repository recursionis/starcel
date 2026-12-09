"""Stop Cesium from moving the world origin every 100 m.

Every CesiumGeoreference (one comes with any Cesium tileset, globe or sun
sky) defaults to KeepWorldOriginNearCamera = True with
MaximumWorldOriginDistanceFromCamera = 10000 cm, so the whole world is
shifted ("WORLD TRANSLATION BEGIN/END" in the log) whenever the camera is
100 m from the origin. UE4 floats are fine to ~1 mm out to ~10 km, so we
don't need that.

install() does two things to every georeference in the game world, and to
the class default object (so ones spawned later start out that way):
  * KeepWorldOriginNearCamera = False
  * MaximumWorldOriginDistanceFromCamera = 5 km, in case something turns
    rebasing back on.
It repeats every few seconds for georeferences that set their own values
(placed in a level with rebasing on, or streamed or spawned later).

UnrealEnginePython can't read or write double properties ("unsupported
value type DoubleProperty"), so the distance goes through the console
command `set <Class> <Property> <Value>`. That sets every live object of the
class; during PIE only the PIE copies, never the editor's level.
"""
import unreal_engine as ue

MAX_DISTANCE_CM = 500000.0      # 5 km
SWEEP_SECONDS = 5.0

_ticker = None
_distance_set_for = set()       # georeferences the console `set` has reached


def _georeference_class():
    try:
        return ue.find_class('CesiumGeoreference')
    except Exception:
        return None             # Cesium plugin not loaded


def _turn_off(geo):
    """KeepWorldOriginNearCamera = False. True if it was on."""
    if geo.KeepWorldOriginNearCamera:
        geo.KeepWorldOriginNearCamera = False
        return True
    return False


def _set_distance(world):
    from unreal_engine.classes import KismetSystemLibrary
    KismetSystemLibrary.ExecuteConsoleCommand(
        world,
        f'set CesiumGeoreference MaximumWorldOriginDistanceFromCamera {MAX_DISTANCE_CM:.0f}')


def _world_name(obj):
    try:
        w = obj.get_world()
        return w.get_full_name() if w is not None else None
    except Exception:
        return None


def apply(world):
    """Patch the class default and every georeference in `world`.
    Returns how many had rebasing on."""
    cls = _georeference_class()
    if cls is None:
        return 0
    try:
        _turn_off(cls.get_cdo())
    except Exception as e:
        ue.log_warning(f'cesium_origin: class default not patched ({e})')

    want = world.get_full_name()
    changed = 0
    new = False
    for geo in ue.tobject_iterator(cls):
        try:
            name = geo.get_name()
            if name.startswith('Default__'):
                continue        # class defaults / blueprint archetypes
            if _world_name(geo) != want:
                continue        # not in a world, or in the editor's copy during PIE
            if _turn_off(geo):
                changed += 1
                ue.log(f'cesium_origin: origin rebasing off on {name}')
            full = geo.get_full_name()
            if full not in _distance_set_for:
                _distance_set_for.add(full)
                new = True
        except Exception as e:
            ue.log_warning(f'cesium_origin: {e}')

    if new:
        _try_set_distance(world)
    return changed


def _try_set_distance(world):
    try:
        _set_distance(world)
    except Exception as e:
        ue.log_warning(f'cesium_origin: distance not set ({e})')


def install(world, tickers=None):
    """Patch now and keep patching every SWEEP_SECONDS. Pass a list the
    caller clears with ue.remove_ticker at end of play (main.Main.end_play
    clears unreal_engine_tools.tickers)."""
    global _ticker
    if _georeference_class() is None:
        ue.log('cesium_origin: Cesium not loaded, nothing to do')
        return
    _distance_set_for.clear()
    _try_set_distance(world)    # class default too, outside PIE
    apply(world)

    def sweep(delta_time):
        try:
            apply(world)
        except Exception as e:
            ue.log_warning(f'cesium_origin: sweep failed ({e})')
        return True

    _ticker = ue.add_ticker(sweep, SWEEP_SECONDS)
    if tickers is not None:
        tickers.append(_ticker)
