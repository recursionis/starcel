"""
entity.py - spawn actors by describing them

    from entity import Entity, color

    ground = Entity(
        model = 'cube',
        color = color.magenta,
        z = -.1,
        y = -3,
        origin = (0, .5),
        scale = (50, 1, 10),
        collider = 'box',
        )
    ground.y += 1               # every argument is also an attribute
    ground.color = '#ff8000'
    ground.actor                # the Unreal actor; its methods also work on
    ground.destroy()            # the entity itself

model
    'cube' 'sphere' 'cylinder' 'cone' 'plane', 'earth', 'camera', 'camera_pawn',
    'text3d', 'plot', 'table', 'gizmo', 'file_explorer', 'sysmon', 'desktop', ...
                        everything ue_spawn.spawn() knows by name, and X for
                        every other ue_spawn.spawn_X ('zoom_plot', 'manim', ...)
    'C:/pictures/a.png', 'b.mp4', 'c.wav', 'd.zarr', ...
                        a file. Relative paths are looked up in the current
                        folder, Content, Content/Models and Content/Scripts
    'e.fbx' 'e.obj' 'e.glb' 'e.gltf' (.dae .stl .ply .3ds .blend ...)
                        a 3-D model, loaded while playing; needs no import
    '/Game/...'         a StaticMesh or Blueprint asset
    a StaticMesh, a UClass, or None for an empty actor

Arguments the model's spawn function takes can be added:
    Entity(model='camera', preset='cinematic')      spawn_camera(preset=)
    Entity(model='text3d', text='hello')            spawn_text3d(text=)
    Entity(model='earth', preset='night')           spawn_earth(preset=)

Space
    x is right, y is up, z is forward. One unit is one metre (100 UU), which
    is also the size of a cube with scale 1. Seen from above, positive
    rotation_y turns right; positive rotation_x looks down. FVector and
    FRotator values are Unreal's instead (cm, z up):
        Entity(model='cube', position=FVector(0, 0, 300))
    axes='ue' uses Unreal's axes and centimetres for plain numbers too, with
    rotation=(roll, pitch, yaw). Entity.axes = 'ue' makes that the default.

position (x, y, z), rotation (rotation_x, ...), scale (scale_x, ...)
    scale may be one number. It multiplies the size the model spawns with,
    1 UU per pixel for pictures and videos.
origin
    the point of the model put at position, in sizes of the model from its
    pivot: (0, .5) hangs a cube below position, (0, -.5) stands it on it.
color
    see color.py. An alpha below 1 is translucent. Also tints a material that
    has a 'Color' parameter, a picture, or a 3-D model's own materials.
material
    'M_ShinyGold' (in /Game/Materials), '/Game/...' path, or a material object
collider
    'box' 'sphere' 'capsule' fitted to the model, 'mesh' for its exact shape,
    None for none. When not given the model keeps what it spawns with (shapes
    and pictures can be hit, 3-D model files can't).
visible, name
"""

import inspect
import os

import unreal_engine as ue
from unreal_engine import FLinearColor, FRotator, FTransform, FVector
from unreal_engine.classes import (
    Actor, KismetMathLibrary, MaterialInstanceDynamic, MaterialInterface,
    MeshComponent, SceneComponent, StaticMesh, StaticMeshActor,
)
from unreal_engine.enums import EComponentMobility

import color
import mesh_convert
import ue_spawn

__all__ = ['Entity', 'color']

UNIT = 100.0            # UU
MATERIAL_DIR = '/Game/Materials/'
M_COLOR = '/Game/Materials/M_Color.M_Color'
M_COLOR_TRANSLUCENT = '/Game/Materials/M_Color_Translucent.M_Color_Translucent'
M_PICTURE = '/Game/Materials/M_TexturePicture.M_TexturePicture'
GLTF_COLOR = 'baseColorFactor'      # parameter of glTFRuntime's materials

_UNSET = object()

# What spawn function makes a kind of model, and which of its arguments gets
# the model string.
_SPAWNERS = {
    'primitive':     ('spawn_primitive', 'primitive_type'),
    'image':         ('spawn_image', 'path'),
    'video':         ('spawn_video', 'video_path'),
    'sound':         ('spawn_sound', 'path'),
    'mesh_file':     ('spawn_gltf_runtime', 'path'),
    'blueprint':     ('spawn_blueprint', 'bp_path'),
    'class':         ('spawn_class', 'uclass'),
    'earth':         ('spawn_earth', None),
    'camera':        ('spawn_camera', None),
    'camera_pawn':   ('spawn_camera_pawn', None),
    'text3d':        ('spawn_text3d', None),
    'table':         ('spawn_table_actor', 'table'),
    'nd_table':      ('spawn_nd_table', None),
    'sysmon':        ('spawn_system_monitor', None),
    'plot':          ('spawn_plot', None),
    'file_explorer': ('spawn_file_explorer', None),
    'shell':         ('spawn_focused_shell_executor', None),
    'desktop':       ('spawn_desktop_icons', None),
    'gizmo':         ('spawn_gizmo', None),
    'pyactor':       ('spawn_pyactor', None),
}

# Moved after they are spawned. The others place their parts as they spawn, so
# their spawn function gets the transform.
_MOVED = {'primitive', 'image', 'video', 'mesh_file', 'asset', 'blueprint',
          'class', 'empty', 'earth', 'camera', 'camera_pawn', 'text3d'}

# Shapes whose own collision is exactly this collider
_OWN_COLLIDER = {'cube': 'box', 'sphere': 'sphere'}
_COLLIDERS = ('box', 'sphere', 'capsule', 'mesh')


def _numbers(value, fill, what):
    """3 floats from a number, or from 2 or 3 of them."""
    if isinstance(value, (int, float)):
        raise TypeError(f'{what} needs 2 or 3 numbers, got {value!r}')
    v = [float(n) for n in value]
    if len(v) == 2:
        v.append(fill)
    if len(v) != 3:
        raise ValueError(f'{what} needs 2 or 3 numbers, got {value!r}')
    return v


def _resolve(path):
    """Full path of a model file, or None."""
    if os.path.isabs(path):
        return path if os.path.exists(path) else None
    content = os.path.abspath(ue.get_content_dir())
    for folder in (os.getcwd(), content, os.path.join(content, 'Models'),
                   os.path.join(content, 'Scripts')):
        full = os.path.join(folder, path)
        if os.path.exists(full):
            return os.path.abspath(full)
    return None


def _load(cls, path):
    """The asset at *path* ('/Game/A' or '/Game/A.A'), or None."""
    name = path.rsplit('/', 1)[-1]
    if '.' not in name:
        path = f'{path}.{name}'
    try:
        return ue.load_object(cls, path)
    except Exception:
        return None


def _is_a(obj, cls):
    try:
        return bool(obj.is_a(cls))
    except Exception:
        return False


def load_material(material):
    if not isinstance(material, str):
        if not _is_a(material, MaterialInterface):
            raise TypeError(f'material must be a name, a path or a material, '
                            f'got {material!r}')
        return material
    path = material if material.startswith('/') else MATERIAL_DIR + material
    found = _load(MaterialInterface, path)
    if found is None:
        raise ValueError(f'material not found: "{path}"')
    return found


class Entity:
    axes = 'y_up'       # or 'ue', see the top of this file

    def __init__(self, model=None, *, color=None, material=None,
                 position=None, x=None, y=None, z=None,
                 rotation=None, rotation_x=None, rotation_y=None, rotation_z=None,
                 scale=None, scale_x=None, scale_y=None, scale_z=None,
                 origin=None, collider=_UNSET, visible=True, name=None,
                 axes=None, **options):
        self._actor = None
        if axes is not None:
            self.axes = axes
        if self.axes not in ('y_up', 'ue'):
            raise ValueError(f"axes must be 'y_up' or 'ue', not {self.axes!r}")
        self.model = model
        self._collider = collider
        self._collider_comp = None
        self._colliders_made = 0
        self._color = self._material = None
        self._visible = True
        self._spawned_color = False
        self._replaced = False      # the model's own materials are gone

        # In Unreal's axes and units. rotation is (roll, pitch, yaw).
        self._position = (0.0, 0.0, 0.0)
        self._rotation = (0.0, 0.0, 0.0)
        self._scale = (1.0, 1.0, 1.0)
        self._origin = (0.0, 0.0, 0.0)
        # What the spawn function gave the actor
        self._base_rotation = FRotator(0, 0, 0)
        self._base_scale = (1.0, 1.0, 1.0)
        self._center = self._size = (0.0, 0.0, 0.0)
        self._applied = None

        # Check everything before something is spawned
        if color is not None:
            color = _to_color(color)
        if material is not None:
            material = load_material(material)
        if collider is not _UNSET:
            self._check_collider(collider)
        for attr, value, parts in (
                ('position', position, (x, y, z)),
                ('rotation', rotation, (rotation_x, rotation_y, rotation_z)),
                ('scale', scale, (scale_x, scale_y, scale_z))):
            if value is not None:
                setattr(self, attr, value)
            if any(p is not None for p in parts):
                old = getattr(self, attr)
                setattr(self, attr, [o if p is None else p
                                     for o, p in zip(old, parts)])
        if origin is not None:
            self.origin = origin

        def given(*values):
            return any(v is not None for v in values)

        self.result = None
        self._color, self._material = color, material
        try:
            self._spawn(options, name, {
                'location': given(position, x, y, z),
                'rotation': given(rotation, rotation_x, rotation_y, rotation_z),
                'scale': given(scale, scale_x, scale_y, scale_z)})
            if self._color is not None or self._material is not None:
                self._paint()
            if collider is not _UNSET:
                self._make_collider()
            if not visible:
                self.visible = False
        except Exception:
            self.destroy()      # not half an entity
            raise

    # MODEL

    def _kind(self, model):
        """(kind, what the spawn function gets for the model)"""
        if model is None:
            return 'empty', None
        if not isinstance(model, str):
            if _is_a(model, StaticMesh):
                return 'asset', model
            if hasattr(model, 'get_name'):
                return 'class', model
            raise TypeError(f'cannot spawn {model!r}')
        if model.lower().startswith(('/game/', '/engine/')):
            mesh = _load(StaticMesh, model)
            return ('asset', mesh) if mesh is not None else ('blueprint', model)

        ext = os.path.splitext(model)[1].lower()
        if ext in mesh_convert.GLTF_EXTS | mesh_convert.CONVERT_EXTS:
            kind = 'mesh_file'
        else:
            kind = ue_spawn._detect_type(model)
        if kind in ('mesh_file', 'image', 'video', 'sound') or (
                kind == 'table' and ext):
            path = _resolve(model)
            if path is None:
                raise FileNotFoundError(f'model file not found: "{model}"')
            return kind, path
        if kind == 'primitive':
            return kind, model.lower()
        if kind in _SPAWNERS:
            return kind, None
        function = 'spawn_' + (kind or model.lower())
        if callable(getattr(ue_spawn, function, None)):
            return function, None
        raise ValueError(
            f'unknown model "{model}". Use a file, a "/Game/..." path or one of '
            + ', '.join(sorted(ue_spawn.PRIMITIVE_NAMES | set(_SPAWNERS)
                               - {'primitive', 'mesh_file', 'class', 'image',
                                  'video', 'sound', 'blueprint'})))

    def _spawn(self, options, name, set_transform):
        kind, target = self._kind(self.model)
        self.kind = kind
        moved = kind in _MOVED
        if not moved and any(self._origin):
            raise ValueError(f'"{self.model}" has no origin')

        if kind in ('empty', 'asset'):
            if options:
                raise TypeError(f'unknown arguments: {", ".join(options)}')
            self.result = (self._spawn_empty() if kind == 'empty'
                           else self._spawn_mesh(target))
        else:
            function, lead = _SPAWNERS.get(kind, (kind, None))
            spawner = getattr(ue_spawn, function)
            accepted = inspect.signature(spawner).parameters
            unknown = [o for o in options if o not in accepted]
            if unknown:
                raise TypeError(
                    f'unknown arguments for model "{self.model}": '
                    f'{", ".join(unknown)}. {function} takes: '
                    f'{", ".join(accepted)}')
            kwargs = dict(options)
            if lead and target is not None:
                kwargs[lead] = target
            if kind == 'mesh_file':
                kwargs['path'] = mesh_convert.to_glb(target)
                if self._collider == 'mesh':
                    kwargs['collision'] = True
            if kind == 'sound':
                kwargs.setdefault('as_actor', True)
            if name is not None and 'name' in accepted:
                kwargs['name'] = name
            if not moved:
                for key, value in (('location', FVector(*self._position)),
                                   ('rotation', FRotator(*self._rotation)),
                                   ('scale', FVector(*self._scale))):
                    if set_transform[key] and key in accepted:
                        kwargs[key] = value
                        set_transform[key] = False
            if self._color is not None and 'color' in accepted:
                # the spawn function colors it, with a linear color
                kwargs['color'] = color.to_linear(self._color)[:3]
                self._spawned_color = True
            self.result = spawner(**kwargs)

        result = self.result
        if isinstance(result, tuple) and result and _is_a(result[0], Actor):
            result = result[0]
        if _is_a(result, Actor):
            self._actor = result
        elif kind in _MOVED:
            raise RuntimeError(f'could not spawn "{self.model}", see the log')

        if self._actor is None:
            if any(set_transform.values()):
                ue.log_warning(f'Entity: "{self.model}" is not one actor, its '
                               + ', '.join(k for k, v in set_transform.items() if v)
                               + ' cannot be set')
            return
        if moved:
            self._measure()
        if moved or any(set_transform.values()):
            self._apply()
        else:
            self._applied = self._read()
        if name is None and isinstance(self.model, str):
            name = os.path.basename(self.model)
        if name is not None and (moved or 'name' not in accepted):
            self.name = name

    def _spawn_empty(self):
        actor = ue_spawn._get_world().actor_spawn(Actor)
        root = actor.add_actor_root_component(SceneComponent, 'Root')
        root.Mobility = EComponentMobility.Movable
        return actor

    def _spawn_mesh(self, mesh):
        actor = ue_spawn._get_world().actor_spawn(StaticMeshActor)
        comp = actor.StaticMeshComponent
        comp.Mobility = EComponentMobility.Movable
        comp.SetStaticMesh(mesh)
        return actor

    # TRANSFORM

    def _to_ue(self, v):
        return (v[2], v[0], v[1]) if self.axes == 'y_up' else tuple(v)

    def _from_ue(self, v):
        return (v[1], v[2], v[0]) if self.axes == 'y_up' else tuple(v)

    def _measure(self):
        """Note the transform the actor spawned with, and its bounds."""
        rot, scale = self._actor.get_actor_rotation(), self._actor.get_actor_scale()
        self._base_rotation = rot
        self._base_scale = (scale.x, scale.y, scale.z)
        self._actor.set_actor_location(FVector(0, 0, 0))
        try:
            center, extent = self._actor.get_actor_bounds()
        except Exception:
            return
        self._center = (center.x, center.y, center.z)
        self._size = (2 * extent.x, 2 * extent.y, 2 * extent.z)

    def _pivot(self, rotation):
        """From position to where the actor is, in the world."""
        offset = FVector(*(-o * n * s for o, n, s in
                           zip(self._origin, self._size, self._scale)))
        return KismetMathLibrary.GreaterGreater_VectorRotator(offset, rotation)

    def _apply(self):
        if self._actor is None:
            return
        rot = FRotator(*self._rotation)
        place = FVector(*self._position)
        if any(self._origin):
            place = place + self._pivot(rot)
        # Scale along the world's axes becomes scale along the model's own
        k = self._base_scale
        along = self._in_model(self._scale)
        total = KismetMathLibrary.ComposeRotators(self._base_rotation, rot)
        self._actor.set_actor_transform(FTransform(
            place, total, FVector(*(a * b for a, b in zip(k, along)))))
        self._applied = self._read()

    def _in_model(self, v):
        """Sizes along the entity's axes as sizes along the model's. The base
        rotation only ever turns by quarters."""
        out = []
        for axis in (FVector(1, 0, 0), FVector(0, 1, 0), FVector(0, 0, 1)):
            d = KismetMathLibrary.GreaterGreater_VectorRotator(
                axis, self._base_rotation)
            d = (abs(d.x), abs(d.y), abs(d.z))
            out.append(v[d.index(max(d))])
        return tuple(out)

    def _read(self):
        a = self._actor
        p, r, s = a.get_actor_location(), a.get_actor_rotation(), a.get_actor_scale()
        return ((p.x, p.y, p.z), (r.roll, r.pitch, r.yaw), (s.x, s.y, s.z))

    def _sync(self):
        """Follow what else moved the actor: physics, the gizmo, code."""
        if self._actor is None or self._applied is None:
            return
        if not self._actor.is_valid():
            return
        now, old = self._read(), self._applied
        if now == old:
            return
        self._applied = now
        if now[2] != old[2]:
            ratio = [n / b if b else 1.0 for n, b in zip(now[2], self._base_scale)]
            # _in_model is a permutation; undo it
            order = self._in_model((0, 1, 2))
            scale = [0.0] * 3
            for value, axis in zip(ratio, order):
                scale[axis] = value
            self._scale = tuple(scale)
        if now[1] != old[1]:
            r = KismetMathLibrary.ComposeRotators(
                KismetMathLibrary.NegateRotator(self._base_rotation),
                FRotator(*now[1]))
            self._rotation = (r.roll, r.pitch, r.yaw)
        pivot = (self._pivot(FRotator(*self._rotation)) if any(self._origin)
                 else FVector(0, 0, 0))
        self._position = (now[0][0] - pivot.x, now[0][1] - pivot.y,
                          now[0][2] - pivot.z)

    @property
    def position(self):
        self._sync()
        k = UNIT if self.axes == 'y_up' else 1.0
        return tuple(n / k for n in self._from_ue(self._position))

    @position.setter
    def position(self, value):
        self._sync()
        if isinstance(value, FVector):
            self._position = (value.x, value.y, value.z)
        else:
            k = UNIT if self.axes == 'y_up' else 1.0
            self._position = tuple(
                n * k for n in self._to_ue(_numbers(value, 0.0, 'position')))
        self._apply()

    @property
    def rotation(self):
        self._sync()
        roll, pitch, yaw = self._rotation
        return (-pitch, yaw, roll) if self.axes == 'y_up' else (roll, pitch, yaw)

    @rotation.setter
    def rotation(self, value):
        self._sync()
        if isinstance(value, FRotator):
            self._rotation = (value.roll, value.pitch, value.yaw)
        else:
            a, b, c = _numbers(value, 0.0, 'rotation')
            self._rotation = (c, -a, b) if self.axes == 'y_up' else (a, b, c)
        self._apply()

    @property
    def scale(self):
        self._sync()
        return self._from_ue(self._scale)

    @scale.setter
    def scale(self, value):
        self._sync()
        if isinstance(value, FVector):
            self._scale = (value.x, value.y, value.z)
        elif isinstance(value, (int, float)):
            self._scale = (float(value),) * 3
        else:
            self._scale = self._to_ue(_numbers(value, 1.0, 'scale'))
        self._apply()

    @property
    def origin(self):
        return self._from_ue(self._origin)

    @origin.setter
    def origin(self, value):
        self._sync()
        if isinstance(value, FVector):
            self._origin = (value.x, value.y, value.z)
        else:
            self._origin = self._to_ue(_numbers(value, 0.0, 'origin'))
        self._apply()

    # LOOKS

    @property
    def color(self):
        return self._color

    @color.setter
    def color(self, value):
        self._color = None if value is None else _to_color(value)
        self._paint()

    @property
    def material(self):
        return self._material

    @material.setter
    def material(self, value):
        self._material = None if value is None else load_material(value)
        self._paint()

    def _meshes(self):
        return [c for c in self._actor.get_actor_components()
                if _is_a(c, MeshComponent)]

    def _paint(self):
        if self._actor is None:
            ue.log_warning(f'Entity: "{self.model}" is not one actor, it has no '
                           'color or material')
            return
        if self._color is None and self._material is None:
            return
        if self._spawned_color:
            self._spawned_color = False
            if self._material is None:
                return
        text = next((c for c in self._actor.get_actor_components()
                     if c.get_class().get_name() == 'Text3DComponent'), None)
        if text is not None:
            self._paint_text(text)
        elif self.kind == 'image':
            self._paint_picture()
        elif self.kind == 'video' and self._material is None:
            ue.log_warning('Entity: a video has no color')
        else:
            meshes = self._meshes()
            if not meshes:
                ue.log_warning(f'Entity: "{self.model}" has no mesh to color')
            for comp in meshes:
                for slot in range(max(1, comp.GetNumMaterials())):
                    self._paint_slot(comp, slot)

    def _base_material(self):
        """The material to use when the model's own is replaced."""
        if self._material is not None:
            return self._material
        return load_material(M_COLOR_TRANSLUCENT if self._color.a < 1 else M_COLOR)

    def _paint_slot(self, comp, slot):
        if self._color is None:
            self._replaced = True
            comp.set_material(slot, self._material)
            return
        linear = color.to_linear(self._color)
        if (self.kind == 'mesh_file' and self._material is None
                and self._color.a >= 1 and not self._replaced):
            # keep the file's textures
            own = comp.GetMaterial(slot)
            if own is not None and _is_a(own, MaterialInstanceDynamic):
                own.set_material_vector_parameter(GLTF_COLOR, FLinearColor(*linear))
                return
        self._replaced = True
        comp.set_material(slot, self._instance(comp, self._base_material(), linear))

    def _instance(self, owner, material, linear):
        mid = owner.create_material_instance_dynamic(material)
        mid.set_material_vector_parameter('Color', FLinearColor(*linear))
        mid.set_material_scalar_parameter('Opacity', linear[3])
        return mid

    def _paint_text(self, comp):
        from unreal_engine_tools import apply_text3d_material
        base = self._base_material()
        params = {}
        if self._color is not None:
            linear = color.to_linear(self._color)
            params = {'Color': linear[:3], 'Opacity': linear[3]}
        apply_text3d_material(actor=self._actor, component=comp, params=params,
                              material_path=base.get_path_name())

    def _paint_picture(self):
        from PIL import Image, ImageChops
        from unreal_engine_tools import pil_image_to_texture
        comp = self._actor.StaticMeshComponent
        picture = Image.open(ue_spawn._ensure_image(
            _resolve(self.model))).convert('RGBA')
        if self._color is not None:
            picture = ImageChops.multiply(picture, Image.new(
                'RGBA', picture.size, tuple(int(round(255 * min(max(v, 0), 1)))
                                            for v in self._color)))
        mid = comp.create_material_instance_dynamic(
            self._material if self._material is not None
            else load_material(M_PICTURE))
        mid.set_material_texture_parameter('Texture', pil_image_to_texture(picture))
        if self._color is not None:
            mid.set_material_vector_parameter(
                'Color', FLinearColor(*color.to_linear(self._color)))
        comp.set_material(0, mid)

    @property
    def visible(self):
        return self._visible

    @visible.setter
    def visible(self, value):
        self._visible = bool(value)
        self._need_actor().set_actor_hidden_in_game(not self._visible)

    @property
    def name(self):
        return self._need_actor().get_actor_label()

    @name.setter
    def name(self, value):
        try:
            self._need_actor().set_actor_label(str(value))
        except AttributeError:
            pass                # only editor builds have labels

    # COLLIDER

    @staticmethod
    def _check_collider(value):
        if value is not None and value not in _COLLIDERS:
            raise ValueError(f'collider must be None or one of '
                             f'{", ".join(_COLLIDERS)}, not {value!r}')

    @property
    def collider(self):
        return None if self._collider is _UNSET else self._collider

    @collider.setter
    def collider(self, value):
        self._check_collider(value)
        self._collider = value
        self._make_collider()

    def _make_collider(self):
        actor = self._need_actor()
        if self._collider_comp is not None:
            actor.destroy_actor_component(self._collider_comp)
            self._collider_comp = None
        actor.SetActorEnableCollision(self._collider is not None)
        if self._collider is None:
            return
        own = (self._collider == 'mesh' or self.kind == 'primitive'
               and _OWN_COLLIDER.get(self.model.lower()) == self._collider)
        for comp in self._meshes():
            if own:
                comp.SetCollisionProfileName('BlockAll')
            else:
                comp.SetCollisionEnabled(0)
        if not own:
            self._collider_comp = self._add_shape(self._collider)

    def _add_shape(self, shape):
        if not any(self._size):
            raise ValueError(f'"{self.model}" has no size to fit a collider to')
        actor = self._actor
        base = self._base_scale
        # The bounds were measured with the base transform on
        size = [n / abs(k) if k else n
                for n, k in zip(self._in_model(self._size), base)]
        c = KismetMathLibrary.LessLess_VectorRotator(
            FVector(*self._center), self._base_rotation)
        center = FVector(*(n / k if k else n
                           for n, k in zip((c.x, c.y, c.z), base)))
        cls = ue.find_class({'box': 'BoxComponent', 'sphere': 'SphereComponent',
                             'capsule': 'CapsuleComponent'}[shape])
        # A name used again crashes Unreal, even after the first is destroyed
        self._colliders_made += 1
        comp = actor.add_actor_component(
            cls, f'EntityCollider{self._colliders_made}',
            actor.get_actor_root_component())
        if shape == 'box':
            comp.SetBoxExtent(FVector(*(max(n / 2, 0.5) for n in size)), True)
        elif shape == 'sphere':
            comp.SetSphereRadius(max(size) / 2, True)
        else:
            radius = max(size[0], size[1]) / 2
            comp.SetCapsuleSize(radius, max(size[2] / 2, radius), True)
        comp.set_relative_location(center)
        comp.SetCollisionProfileName('BlockAll')
        return comp

    # ACTOR

    @property
    def actor(self):
        return self._actor

    def _need_actor(self):
        if self._actor is None:
            raise RuntimeError(f'"{self.model}" is not one actor')
        return self._actor

    def destroy(self):
        actors = self.result if isinstance(self.result, list) else [self._actor]
        for actor in actors:
            try:
                if actor is not None and actor.is_valid():
                    actor.actor_destroy()
            except Exception as e:
                ue.log_warning(f'Entity: could not destroy {actor}: {e}')
        self._actor = self._collider_comp = self._applied = None

    def __getattr__(self, attr):
        # Only called for what Entity doesn't have
        actor = None if attr.startswith('_') else self.__dict__.get('_actor')
        if actor is None:
            raise AttributeError(f'Entity has no attribute {attr!r}')
        return getattr(actor, attr)

    def __repr__(self):
        return f'Entity(model={self.model!r}, position={self.position})'


_to_color = color.to_color


def _component(of, i, doc):
    def get(self):
        return getattr(self, of)[i]

    def set_(self, value):
        v = list(getattr(self, of))
        v[i] = value
        setattr(self, of, v)

    return property(get, set_, doc=doc)


for _i, _axis in enumerate('xyz'):
    setattr(Entity, _axis, _component('position', _i, f'position[{_i}]'))
    for _of in ('rotation', 'scale'):
        setattr(Entity, f'{_of}_{_axis}', _component(_of, _i, f'{_of}[{_i}]'))
