"""
Save the Python-driven actors of the world to a file and bring them back.

    import world_save
    world_save.save_world('lab')          # Saved/Worlds/lab.world.pkl
    world_save.load_world('lab')          # destroys the saveable actors there
                                          # now, then respawns the saved ones
    world_save.list_saves()

Every actor is visited and its get_py_proxy() looked at. A proxy is saved
when one of these says how to rebuild it, checked in this order:

1. the proxy has ``save_state()`` returning a picklable dict, and its class a
   ``restore_state(state, location, rotation, scale, label)`` classmethod or
   staticmethod returning the new actor;
2. RECIPES below has an entry for its class ('module.Class');
3. its class says ``saveable = True``: it is respawned with spawn_pyactor and
   the picklable entries of its __dict__ are put back on the new proxy,
   after its begin_play has run.

Everything else (cursors, gizmo controllers, the camera pawn, Text3D children,
blueprint-placed actors) is left alone. Proxies are not pickled themselves:
they hold UObjects, components and tickers. Only a description is: its type,
transform, label and the arguments its spawn_* function needs.

The file is a pickle, so only load saves you made yourself.
"""
import importlib
import os
import pickle
import time

VERSION = 1
SAVE_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Saved', 'Worlds'))
EXT = '.world.pkl'
TEXT_COMPONENT = 'Text3DComponent'


def _log(msg):
    try:
        import unreal_engine as ue
        ue.log(f'world_save: {msg}')
    except ImportError:
        print(f'world_save: {msg}')


def _warn(msg):
    try:
        import unreal_engine as ue
        ue.log_warning(f'world_save: {msg}')
    except ImportError:
        print(f'world_save: WARNING {msg}')


def save_path(name):
    """A bare name goes in SAVE_DIR; a path is used as it is."""
    if os.path.dirname(name) or name.endswith(EXT) or name.endswith('.pkl'):
        return os.path.abspath(name)
    return os.path.join(SAVE_DIR, name + EXT)


def list_saves():
    if not os.path.isdir(SAVE_DIR):
        return []
    return sorted(f[:-len(EXT)] for f in os.listdir(SAVE_DIR) if f.endswith(EXT))


# transforms as plain tuples (FVector / FRotator don't pickle)

def _transform_of(actor):
    loc = actor.get_actor_location()
    rot = actor.get_actor_rotation()
    scl = actor.get_actor_scale()
    return ((loc.x, loc.y, loc.z), (rot.roll, rot.pitch, rot.yaw),
            (scl.x, scl.y, scl.z))


def _ue_transform(t):
    from unreal_engine import FVector, FRotator
    (lx, ly, lz), (rr, rp, ry), (sx, sy, sz) = t
    return FVector(lx, ly, lz), FRotator(rr, rp, ry), FVector(sx, sy, sz)


def _apply_transform(actor, t):
    from unreal_engine import FTransform
    loc, rot, scl = _ue_transform(t)
    actor.set_actor_transform(FTransform(loc, rot, scl))


def _picklable(value):
    try:
        pickle.dumps(value)
        return True
    except Exception:
        return False


def _label(actor):
    for get in ('get_actor_label', 'get_name'):
        try:
            return str(getattr(actor, get)())
        except Exception:
            pass
    return None


def _key(proxy):
    cls = type(proxy)
    return f'{cls.__module__}.{cls.__qualname__}'


def _text_of(actor):
    """Text of the BP_Cell child that spawn_text3d_pyactor hangs on *actor*."""
    child = getattr(actor, 'text3d_actor', None)
    if child is None:
        return ''
    try:
        t3d = child.get_actor_component(TEXT_COMPONENT)
        return '' if t3d is None else str(t3d.Text or '')
    except Exception:
        return ''


# recipes for the actor types spawned from ue_spawn
#
# capture(proxy, actor) -> dict of picklable values
# restore(state, location, rotation, scale, label) -> actor
# Positions are put back afterwards from the saved transform, so a recipe
# only needs to get the actor built.

def _plot_capture(proxy, actor):
    state = {k: getattr(proxy, k) for k in (
        'function_expr', 'plot_type', 'mesh_mode', 'curve_mode', 'orientation',
        'resolution', 'x_range', 'y_range', 'z_range', 'units_per_uu',
        'show_grid', 'colormap', 'color_function')}
    if not _picklable(state['color_function']):
        _warn(f'{_label(actor)}: color_function {state["color_function"]!r} '
              'can\'t be saved, it will be coloured by height')
        state['color_function'] = None
    return state


def _plot_restore(state, location, rotation, scale, label):
    import ue_spawn
    return ue_spawn.spawn_plot(location=location, rotation=rotation, name=label,
                               **state)


def _zoom_capture(proxy, actor):
    return dict(x_range=tuple(proxy.x_range), y_range=tuple(proxy.y_range),
                colormap=proxy.colormap, pixels=proxy.pixels,
                width=actor.get_actor_scale().x)


def _zoom_restore(state, location, rotation, scale, label):
    import ue_spawn
    from actors.pyactor_zoom_plot import PLANE
    state = dict(state)
    size = state.pop('width') * PLANE
    # orientation only sets the rotation, which the saved transform overrides;
    # the size has to be right from the start, the frame is built from it
    return ue_spawn.spawn_zoom_plot(location=location, size=size, name=label,
                                    **state)


def _executor_capture(proxy, actor):
    return dict(text=_text_of(actor))


def _executor_restore(state, location, rotation, scale, label):
    import ue_spawn
    return ue_spawn.spawn_text3d_executor(
        text=state['text'], location=location, rotation=rotation, scale=scale,
        name=label)


def _latex_capture(proxy, actor):
    f = proxy.formula
    color = f.color
    if not _picklable(color):
        color = tuple(color)
    return dict(source=proxy.source, size=f.size, depth=f.depth, color=color,
                anchor=f.anchor)


def _latex_restore(state, location, rotation, scale, label):
    import ue_spawn
    return ue_spawn.spawn_latex(location=location, rotation=rotation,
                                scale=scale, name=label, **state)


def _manim_capture(proxy, actor):
    p = proxy.player
    if p is None:
        return None
    job = p.job
    view = getattr(p, 'view', None)
    # a scene from a code cell was written to job['path'] in the cache; it is
    # loaded from there again, so the cache must still have it
    return dict(scene=job.get('scene'), path=job.get('path'),
                fps=job.get('fps', 30), uu=p.uu,
                panel=getattr(view, 'panel', None) is not None)


def _manim_restore(state, location, rotation, scale, label):
    import ue_spawn
    return ue_spawn.spawn_manim(location=location, name=label, **state)


RECIPES = {
    'actors.pyactor_plotter.PyActorPlotter': (_plot_capture, _plot_restore),
    'actors.pyactor_zoom_plot.PyActorZoomPlot': (_zoom_capture, _zoom_restore),
    'actors.pyactor_text3d_executor.PyActorText3DExecutor':
        (_executor_capture, _executor_restore),
    'actors.pyactor_latex.PyActorLatex': (_latex_capture, _latex_restore),
    'actors.pyactor_manim.PyActorManim': (_manim_capture, _manim_restore),
}

GENERIC = '__generic__'
HOOK = '__hook__'


def _how(proxy):
    """'__hook__', a RECIPES key, '__generic__' or None (not saved)."""
    cls = type(proxy)
    if callable(getattr(proxy, 'save_state', None)) and \
            callable(getattr(cls, 'restore_state', None)):
        return HOOK
    key = _key(proxy)
    if key in RECIPES:
        return key
    if getattr(cls, 'saveable', False):
        return GENERIC
    return None


def _generic_capture(proxy):
    state = {}
    for k, v in vars(proxy).items():
        if k == 'uobject' or not _picklable(v):
            continue
        state[k] = v
    return state


def _generic_restore(key, state, location, rotation, scale, label):
    import ue_spawn
    module, _, cls = key.rpartition('.')
    actor = ue_spawn.spawn_pyactor(module, cls, location=location,
                                   rotation=rotation, scale=scale, name=label)
    if actor is not None:
        vars(actor.get_py_proxy()).update(state)
    return actor


# finding the actors

def _world(world=None):
    if world is not None:
        return world
    from unreal_engine_tools import get_world
    return get_world()


def _proxies(world):
    """(actor, proxy, how) for every saveable actor of *world*. Output cells of
    executors are left out: their executor makes them again when it runs."""
    found, outputs = [], set()
    for actor in list(world.all_actors()):
        try:
            proxy = actor.get_py_proxy()
        except Exception:
            continue
        if proxy is None:
            continue
        out = getattr(proxy, '_output_parent', None)
        if out is not None:
            outputs.add(_label(out))
        how = _how(proxy)
        if how is not None:
            found.append((actor, proxy, how))
    return [f for f in found if _label(f[0]) not in outputs]


def capture(world=None):
    """The records save_world() writes, one dict per saveable actor."""
    records = []
    for actor, proxy, how in _proxies(_world(world)):
        label = _label(actor)
        key = _key(proxy)
        try:
            if how == HOOK:
                state = proxy.save_state()
            elif how == GENERIC:
                state = _generic_capture(proxy)
            else:
                state = RECIPES[how][0](proxy, actor)
            if state is None:
                continue
            rec = dict(key=key, how=how, label=label,
                       transform=_transform_of(actor), state=state)
            pickle.dumps(rec)
        except Exception as e:
            _warn(f'skipped {label} ({key}): {e!r}')
            continue
        records.append(rec)
    return records


def save_world(name='default', world=None):
    """Write the saveable actors to *name*; returns the path."""
    w = _world(world)
    try:
        map_name = w.get_name()
    except Exception:
        map_name = None
    records = capture(w)
    path = save_path(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = dict(version=VERSION, map=map_name, time=time.time(), actors=records)
    tmp = path + '.tmp'
    with open(tmp, 'wb') as fh:
        pickle.dump(data, fh)
    os.replace(tmp, path)
    _log(f'saved {len(records)} actors to {path}')
    return path


def read_save(name):
    with open(save_path(name), 'rb') as fh:
        data = pickle.load(fh)
    if data.get('version') != VERSION:
        raise ValueError(f'{name}: save version {data.get("version")}, '
                         f'this is {VERSION}')
    return data


def _destroy(actor, proxy):
    output = getattr(proxy, '_output_parent', None)
    if output is not None:
        _destroy(output, None)
    child = getattr(actor, 'text3d_actor', None)
    try:
        if child is not None:
            child.actor_destroy()
    except Exception:
        pass
    try:
        actor.actor_destroy()
    except Exception as e:
        _warn(f'could not destroy {_label(actor)}: {e!r}')


def clear_world(world=None):
    """Destroy the actors save_world() would save. Returns how many."""
    found = _proxies(_world(world))
    for actor, proxy, _ in found:
        _destroy(actor, proxy)
    return len(found)


def restore(rec):
    """Spawn the actor of one record; returns it or None."""
    loc, rot, scl = _ue_transform(rec['transform'])
    how, key, state, label = rec['how'], rec['key'], rec['state'], rec['label']
    if how == HOOK:
        module, _, cls_name = key.rpartition('.')
        cls = getattr(importlib.import_module(module), cls_name)
        actor = cls.restore_state(state, loc, rot, scl, label)
    elif how == GENERIC:
        actor = _generic_restore(key, state, loc, rot, scl, label)
    elif how in RECIPES:
        actor = RECIPES[how][1](state, loc, rot, scl, label)
    else:
        raise KeyError(f'no recipe for {how}')
    if actor is not None:
        _apply_transform(actor, rec['transform'])
    return actor


def load_world(name='default', clear=True, world=None):
    """Spawn the actors saved in *name*. With *clear*, the saveable actors that
    are there now are destroyed first. Returns the new actors."""
    data = read_save(name)
    w = _world(world)
    try:
        here = w.get_name()
    except Exception:
        here = None
    if data.get('map') and here and data['map'] != here:
        _warn(f'{name} was saved in {data["map"]}, this is {here}')
    if clear:
        n = clear_world(w)
        if n:
            _log(f'cleared {n} actors')
    actors = []
    for rec in data['actors']:
        try:
            actor = restore(rec)
        except Exception as e:
            _warn(f'could not restore {rec.get("label")} ({rec.get("key")}): {e!r}')
            continue
        if actor is not None:
            actors.append(actor)
    _log(f'loaded {len(actors)} of {len(data["actors"])} actors from '
         f'{save_path(name)}')
    return actors
