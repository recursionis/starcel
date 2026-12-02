"""
build_marcus_level.py - puts the contents of MarcusMap into the level (editor only)

A floor, sky, sun, sky light, thin fog, locked exposure, a player start, and the
BP_PyActorEmpty that runs maps.marcus_map.pyactor_main on Play. Lights are
movable, so nothing has to be baked.

With MarcusMap open, from the Python console:
    import importlib, maps.marcus_map.build_marcus_level as b; importlib.reload(b); b.build()
Safe to run again: actors are found by their tag and set up again; others in
the level are left alone.
"""

import unreal_engine as ue
from unreal_engine import FRotator, FVector

MODULE = 'maps.marcus_map.pyactor_main'
PYACTOR_BP = '/Game/Blueprints/Assets/BP_PyActorEmpty.BP_PyActorEmpty'
SKY_BP = '/Engine/EngineSky/BP_Sky_Sphere.BP_Sky_Sphere'
FLOOR_MATERIAL = '/Game/Materials/M_ColorWhite.M_ColorWhite'
MOVABLE = 2


def _ensure(world, label, cls, location=(0, 0, 0), rotation=(0, 0, 0)):
    """The actor of this script called *label*, made if needed."""
    from unreal_engine.classes import EditorLevelLibrary
    a = next((x for x in world.all_actors()
              if x.get_actor_label() == label and x.is_a(cls)), None)
    if a is None:
        a = EditorLevelLibrary.SpawnActorFromClass(
            cls, FVector(*location), FRotator(*rotation), False)
        if a is None:
            raise RuntimeError(f'build_marcus_level: could not place {label}')
        a.set_actor_label(label)
        ue.log(f'build_marcus_level: placed {label}')
    a.set_actor_location(FVector(*location))
    a.set_actor_rotation(FRotator(*rotation))
    return a


def _component(actor, name):
    return actor.get_actor_component_by_type(ue.find_class(name))


def _try(what, fn):
    try:
        fn()
    except Exception as e:
        ue.log_warning(f'build_marcus_level: {what}: {e}')


def build(save=True):
    from unreal_engine.classes import EditorLevelLibrary, MaterialInterface, StaticMesh
    from unreal_engine_tools import load_blueprint_class
    world = ue.get_editor_world()
    if world.get_name() != 'MarcusMap':
        raise RuntimeError(f'build_marcus_level: open MarcusMap first, not {world.get_name()}')

    controller = _ensure(world, 'MarcusMapController', load_blueprint_class(PYACTOR_BP))
    controller.PythonModule = MODULE
    controller.PythonClass = 'Main'

    floor = _ensure(world, 'MarcusFloor', ue.find_class('StaticMeshActor'), (0, 0, -50))
    mesh = floor.StaticMeshComponent
    mesh.SetStaticMesh(ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube.Cube'))
    mesh.SetMaterial(0, ue.load_object(MaterialInterface, FLOOR_MATERIAL))
    floor.set_actor_scale(FVector(100, 100, 1))

    sun = _ensure(world, 'MarcusSun', ue.find_class('DirectionalLight'), (0, 0, 800), (0, -42, 35))
    light = _component(sun, 'DirectionalLightComponent')
    light.SetMobility(MOVABLE)
    light.SetIntensity(3.0)

    sky_light = _ensure(world, 'MarcusSkyLight', ue.find_class('SkyLight'), (0, 0, 800))
    light = _component(sky_light, 'SkyLightComponent')
    light.SetMobility(MOVABLE)
    light.SetIntensity(1.0)

    sky = _ensure(world, 'MarcusSky', load_blueprint_class(SKY_BP))

    def link():
        setattr(sky, 'Directional light actor', sun)
    _try('sky colors', link)

    fog = _ensure(world, 'MarcusFog', ue.find_class('ExponentialHeightFog'), (0, 0, -100))
    _try('fog', lambda: _component(fog, 'ExponentialHeightFogComponent').SetFogDensity(0.004))

    post = _ensure(world, 'MarcusPostProcess', ue.find_class('PostProcessVolume'))
    post.bUnbound = True

    def exposure():
        s = post.Settings
        for name, value in (('bOverride_AutoExposureMinBrightness', True),
                            ('AutoExposureMinBrightness', 1.0),
                            ('bOverride_AutoExposureMaxBrightness', True),
                            ('AutoExposureMaxBrightness', 1.0)):
            s.set_field(name, value)
        post.Settings = s
    _try('exposure', exposure)

    _ensure(world, 'MarcusPlayerStart', ue.find_class('PlayerStart'), (-330, 115, 100))

    if save:
        ok = EditorLevelLibrary.SaveCurrentLevel()
        ue.log(f'build_marcus_level: saved {ok}')
    return controller
