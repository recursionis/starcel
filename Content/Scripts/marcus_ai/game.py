"""
game.py - the tools of tools.py that touch Unreal, and spawn_marcus()

Each tool takes the arguments Gemini gave and returns text or content blocks.
Only call these on Unreal's thread.
"""

import base64
import io
import math
import os
import time

import unreal_engine as ue
from unreal_engine import FRotator, FVector

from marcus_ai.tools import ToolError, arg

MESH = '/Game/Models/marcus/SK_marcus_neon.SK_marcus_neon'
# M_Marcus with "Used with Morph Targets". Without it a game shows the grey default
# material as soon as his mouth or eyes move.
MATERIAL = '/Game/Models/marcus/M_Marcus_Morphs.M_Marcus_Morphs'
TEXT = 'Text3DComponent'

_spawned = set()            # names of actors Marcus spawned


def world():
    import ue_spawn
    return ue_spawn._get_world()


def camera():
    cam = world().get_player_controller(0).PlayerCameraManager
    return cam.GetCameraLocation(), cam.GetCameraRotation()


def ahead(distance, z=None):
    """A point *distance* in front of the player."""
    loc, rot = camera()
    a = math.radians(rot.yaw)
    return FVector(loc.x + distance * math.cos(a), loc.y + distance * math.sin(a),
                   loc.z if z is None else z)


def spawn_marcus(location=None, rotation=None, scale=1.0, floor=None):
    """Marcus, by default on the floor in front of the player, facing them.
    *floor*: put him on the floor below *location* (default without one)."""
    from ue_spawn import spawn_pyactor
    from unreal_engine.enums import ECollisionChannel, ECollisionResponse
    if location is None:
        location = ahead(300.0 * scale)
        if rotation is None:
            rotation = FRotator(0, 0, camera()[1].yaw + 180)
        floor = floor is not False
    if floor:
        hit = None
        try:
            hit = world().line_trace_single_by_channel(
                location, FVector(location.x, location.y, location.z - 2000),
                ECollisionChannel.ECC_Visibility)
        except Exception:
            pass
        location.z = hit.impact_point.z if hit is not None else location.z - 100 * scale
    actor = spawn_pyactor(
        'actors.pyactor_marcus', 'PyActorMarcus', location=location, rotation=rotation,
        scale=FVector(scale, scale, scale), name='Marcus',
        components=[
            dict(class_name='SceneComponent', name='MarcusRoot', root=True),
            # The model looks along +Y, an actor along +X
            dict(class_name='SkeletalMeshComponent', name='Body', skeletal_mesh=MESH,
                 rotation=FRotator(0, 0, -90)),
            # What the mouse hits: the model has no physics asset
            dict(class_name='StaticMeshComponent', name='Hit', hidden_in_game=True,
                 mesh='/Engine/BasicShapes/Cylinder.Cylinder')])
    try:
        from unreal_engine.classes import Material
        actor.get_actor_component('Body').SetMaterial(0, ue.load_object(Material, MATERIAL))
    except Exception as e:
        ue.log_warning(f'marcus: no {MATERIAL}: {e}')
    hit = actor.get_actor_component('Hit')
    hit.set_relative_location(FVector(0, 0, 65))
    hit.set_relative_scale(FVector(0.5, 0.5, 1.3))
    for channel in ('ECC_Pawn', 'ECC_Visibility', 'ECC_Camera', 'ECC_PhysicsBody'):
        hit.SetCollisionResponseToChannel(getattr(ECollisionChannel, channel),
                                          ECollisionResponse.ECR_Ignore)
    return actor


# HELPERS

def find(name):
    exact, part = [], []
    for a in world().all_actors():
        try:
            names = [a.get_name()]
            try:
                names.append(a.get_actor_label())
            except Exception:
                pass
        except Exception:
            continue
        if name in names:
            exact.append(a)
        elif any(name.lower() in n.lower() for n in names):
            part.append(a)
    found = exact or part
    if not found:
        raise ToolError(f'No actor called {name}.')
    if len(found) > 1 and not exact:
        raise ToolError('Which one? ' + ', '.join(a.get_name() for a in found[:20]))
    return found[0]


def _v(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def _place(given, distance=300.0):
    return FVector(*arg(given, 'location', 'vector')) if given.get('location') else ahead(distance)


def _made(actor, what):
    if actor is None:
        raise ToolError(f'Unreal could not make the {what}.')
    _spawned.add(actor.get_name())
    return f'Spawned {actor.get_name()} at {_v(actor.get_actor_location())}.'


def _text_of(actor):
    try:
        t = actor.get_actor_component(TEXT)
        return str(t.Text) if t is not None else None
    except Exception:
        return None


def _paint(actor, color):
    from unreal_engine_tools import apply_material
    r, g, b = (max(0.0, min(1.0, c)) for c in color)
    apply_material(actor=actor, params={'Color': (r, g, b, 1)})


# TOOLS

def spawned_by_marcus(given, marcus):
    return find(arg(given, 'name')).get_name() in _spawned


def look(given, marcus):
    import numpy as np
    from PIL import Image
    from unreal_engine.classes import KismetRenderingLibrary, SceneCapture2D
    w, h = 960, 540
    loc, rot = camera()
    rt = KismetRenderingLibrary.CreateRenderTarget2D(world(), w, h)
    actor = world().actor_spawn(SceneCapture2D, loc, rot)
    try:
        c = actor.get_actor_component_by_type(ue.find_class('SceneCaptureComponent2D'))
        c.bCaptureEveryFrame = c.bCaptureOnMovement = False
        c.TextureTarget, c.CaptureSource, c.FOVAngle = rt, 2, 90.0
        # The player's own body, which the camera can be in
        c.HiddenActors = [p for p in (world().get_player_controller(0).GetViewTarget(),
                                      world().get_player_controller(0).K2_GetPawn()) if p]
        c.CaptureScene()
        raw = np.frombuffer(bytes(rt.render_target_get_data()), np.uint8)
    finally:
        actor.actor_destroy()
    out = io.BytesIO()
    Image.fromarray(raw.reshape(h, w, 4)[:, :, 2::-1].copy()).save(out, 'JPEG', quality=85)
    return [{'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/jpeg',
                                         'data': base64.b64encode(out.getvalue()).decode()}}]


def player_info(given, marcus):
    loc, rot = camera()
    me = marcus.actor
    return (f'Player camera at {_v(loc)}, yaw {rot.yaw:.0f}, pitch {rot.pitch:.0f}\n'
            f'You at {_v(me.get_actor_location())}, yaw {me.get_actor_rotation().yaw:.0f}\n'
            f'Level {world().get_name()}\n{time.strftime("%A %Y-%m-%d %H:%M")}')


def list_actors(given, marcus):
    want, limit = arg(given, 'filter', str, '').lower(), min(200, arg(given, 'limit', int, 50))
    loc, _ = camera()
    rows = []
    for a in world().all_actors():
        try:
            name, cls, p = a.get_name(), a.get_class().get_name(), a.get_actor_location()
            if want in name.lower() or want in cls.lower():
                d = math.dist((p.x, p.y, p.z), (loc.x, loc.y, loc.z))
                rows.append((d, f'{name} ({cls}) at {_v(p)}'))
        except Exception:
            continue
    rows.sort(key=lambda r: r[0])
    more = f'\n(and {len(rows) - limit} more)' if len(rows) > limit else ''
    return '\n'.join(r for _, r in rows[:limit]) + more or 'None.'


def get_actor(given, marcus):
    a = find(arg(given, 'name'))
    r = a.get_actor_rotation()
    out = [f'{a.get_name()} ({a.get_class().get_name()})',
           f'location {_v(a.get_actor_location())}',
           f'rotation roll {r.roll:.0f} pitch {r.pitch:.0f} yaw {r.yaw:.0f}',
           f'scale {_v(a.get_actor_scale())}']
    try:
        center, extent = a.get_actor_bounds()
        out.append(f'bounds center {_v(center)} half size {_v(extent)}')
    except Exception:
        pass
    out.append('components ' + ', '.join(c.get_name() for c in a.get_components()[:30]))
    text = _text_of(a)
    if text is not None:
        out.append('text ' + text[:2000])
    return '\n'.join(out)


def move_actor(given, marcus):
    a = find(arg(given, 'name'))
    if given.get('location'):
        a.set_actor_location(FVector(*arg(given, 'location', 'vector')))
    if given.get('rotation'):
        a.set_actor_rotation(FRotator(*arg(given, 'rotation', 'vector')))
    if given.get('scale'):
        a.set_actor_scale(FVector(*arg(given, 'scale', 'vector')))
    return f'{a.get_name()} is at {_v(a.get_actor_location())}, scale {_v(a.get_actor_scale())}.'


def color_actor(given, marcus):
    a = find(arg(given, 'name'))
    _paint(a, arg(given, 'color', 'vector'))
    return f'Colored {a.get_name()}.'


def spawn_text(given, marcus):
    from ue_spawn import spawn_text3d
    s = max(0.01, min(50.0, arg(given, 'scale', float, 1.0)))
    return _made(spawn_text3d(arg(given, 'text')[:5000], location=_place(given),
                              rotation=FRotator(0, 0, camera()[1].yaw),
                              scale=FVector(s, s, s)), 'text')


def spawn_shape(given, marcus):
    from ue_spawn import spawn_primitive
    scale = FVector(*arg(given, 'scale', 'vector', [1.0, 1.0, 1.0]))
    a = spawn_primitive(arg(given, 'shape'), location=_place(given), scale=scale)
    out = _made(a, 'shape')
    if given.get('color'):
        _paint(a, arg(given, 'color', 'vector'))
    return out


def spawn_file(given, marcus):
    from ue_spawn import spawn
    place = _place(given, 500.0)
    a = spawn(arg(given, 'path'), location=place)
    if hasattr(a, 'get_name'):
        return _made(a, 'file')
    return f'Put {os.path.basename(given["path"])} at {_v(place)}.'


def set_text(given, marcus):
    a = find(arg(given, 'name'))
    if _text_of(a) is None:
        raise ToolError('That actor has no 3D text.')
    a.get_actor_component(TEXT).Text = arg(given, 'text')[:5000]
    return f'Changed the text of {a.get_name()}.'


def destroy_actor(given, marcus):
    a = find(arg(given, 'name'))
    if a == marcus.actor:
        raise ToolError('That is you.')
    name = a.get_name()
    a.actor_destroy()
    _spawned.discard(name)
    return f'Removed {name}.'


def change_background(given, marcus):
    from unreal_engine_tools import change_background as change
    kind = arg(given, 'background')
    if kind not in ('sky', 'white', 'black', 'stars'):
        raise ToolError('sky, white, black or stars.')
    change(kind)
    return f'The background is {kind}.'


def go_to(given, marcus):
    place = None if given.get('to_player') else tuple(arg(given, 'location', 'vector'))
    marcus.body.go_to(place, arg(given, 'teleport', bool, False))
    return 'On your way.'


def console_command(given, marcus):
    from ue_spawn import _exec_console
    _exec_console(arg(given, 'command'))
    return 'Done. Console commands return nothing.'


def run_python(given, marcus):
    from actors.pyactor_text3d_executor import execute_code
    out = io.StringIO()

    def show(*args, **kw):          # UEP's print doesn't go through sys.stdout
        out.write(str(kw.get('sep', ' ')).join(map(str, args)) + str(kw.get('end', '\n')))
    result, error = execute_code(arg(given, 'code'), {
        '__name__': '__marcus__', 'ue': ue, 'marcus': marcus, 'print': show})
    text = out.getvalue()
    if error is not None:
        raise ToolError(f'{text}{type(error).__name__}: {error}')
    return text + (repr(result)[:20000] if result is not None else '') or 'Done.'


TOOLS = {f.__name__: f for f in (
    spawned_by_marcus, look, player_info, list_actors, get_actor, move_actor, color_actor,
    spawn_text, spawn_shape, spawn_file, set_text, destroy_actor, change_background, go_to,
    console_command, run_python)}
