"""
stage.py - the Unreal actors of one manim scene, moved by its recording.

    Stage.show(chunk)     put every actor where one frame wants it

Solids (cylinder, sphere, cone, cube) and letters are actors of their own,
attached to a root actor that stands for manim's camera; curves are
SplineMeshComponents of one actor. Actors are made when first needed, kept,
and hidden while a frame has no use for them. Only those that changed since
the last frame are touched.

What has no simple actor (surfaces, odd fills) is a mesh from the chunk's .glb.
A PowerRings is one mesh (rings_000.glb, loaded once) that the material
M_ManimRings bends: each frame only its parameters change. A FrozenMesh is
one mesh too (frozen_000.glb, loaded once): each frame only its actor's
transform, opacity and glow change.
"""

from __future__ import annotations

import os
import time
from typing import Dict

import numpy as np

from ue_math import plot_components as pc
from ue_math.manim_render.actors import KINDS, RING_PARAMS

MESHES = {k: f'/Engine/BasicShapes/{k.title()}.{k.title()}'
          for k in ('cylinder', 'sphere', 'cone', 'cube')}
SPLINE_PATH, _, SPLINE_SCALE = pc.SPLINE_MESHES['cylinder']
EMISSIVE = 0.6              # so that lines also show on their unlit side
RINGS_MATERIAL = '/Game/Materials/M_ManimRings.M_ManimRings'
KEEP_CHUNKS = 4
_KEEP_RELATIVE, _AXIS_Z, _CENTER = 0, 2, 1
TEXT_TRIES = 120            # ticks to wait for a letter's mesh to be built


def frame_layers(arrays, k: int) -> Dict[str, tuple]:
    """layer -> (slots, rows) of frame k of a chunk's .npz."""
    out = {}
    for name in arrays:
        if name.endswith('_ends'):
            layer, ends = name[:-5], arrays[name]
            part = slice(int(ends[k - 1]) if k else 0, int(ends[k]))
            out[layer] = (arrays[layer + '_slots'][part], arrays[layer + '_rows'][part])
    return out


class Paint:
    """A component's material; another one only when it becomes translucent."""

    def __init__(self):
        self.mid, self.clear, self.color = None, None, None

    def apply(self, comps, color):
        color = tuple(float(c) for c in color)
        if color == self.color:
            return
        clear = color[3] < 1.0
        if self.mid is None or clear != self.clear:
            self.mid = pc.make_mid(comps[0], 0, color[:3] + (color[3],))
            self.mid.set_material_scalar_parameter('Emissive', EMISSIVE)
            self.clear = clear
            self.cover(comps)
        else:
            pc.set_mid_color(self.mid, color)
            if clear:
                self.mid.set_material_scalar_parameter('Opacity', color[3])
        self.color = color

    def cover(self, comps):
        for c in comps:
            c.set_material(0, self.mid)


class Solid:
    """One StaticMeshActor."""

    def __init__(self, stage, root, kind):
        import unreal_engine as ue
        from unreal_engine.classes import StaticMesh
        self.actor = stage.spawn_mesh_actor(root)
        self.comp = self.actor.StaticMeshComponent
        self.comp.SetStaticMesh(ue.load_object(StaticMesh, MESHES[kind]))
        self.paint = Paint()

    def set(self, row):
        self.comp.set_relative_transform(transform(row))
        self.paint.apply([self.comp], row[9:13])

    def visible(self, on):
        self.comp.SetVisibility(on)


class Curve:
    """One SplineMeshComponent."""

    def __init__(self, stage, root, kind):
        import unreal_engine as ue
        from unreal_engine.classes import SplineMeshComponent, StaticMesh
        from unreal_engine.enums import EComponentMobility
        stage.count += 1
        comp = root.add_actor_component(SplineMeshComponent, f'Curve{stage.count}')
        # see plot_components.spawn_splines
        comp.Mobility = EComponentMobility.Movable
        comp.K2_AttachToComponent(root.StaticMeshComponent, '', _KEEP_RELATIVE,
                                  _KEEP_RELATIVE, _KEEP_RELATIVE, False)
        comp.SetCollisionEnabled(0)
        comp.SetCastShadow(False)
        comp.SetStaticMesh(ue.load_object(StaticMesh, SPLINE_PATH))
        comp.SetForwardAxis(_AXIS_Z, False)
        self.comp, self.paint = comp, Paint()

    def set(self, row):
        from unreal_engine import FVector, FVector2D
        r = row.tolist()
        c = self.comp
        c.SetSplineUpDir(FVector(*r[12:15]), False)
        a, b = r[15] * SPLINE_SCALE, r[16] * SPLINE_SCALE
        c.SetStartScale(FVector2D(a, a), False)
        c.SetEndScale(FVector2D(b, b), False)
        c.SetStartAndEnd(FVector(*r[0:3]), FVector(*r[3:6]),
                         FVector(*r[6:9]), FVector(*r[9:12]), True)
        self.paint.apply([c], r[17:21])

    def visible(self, on):
        self.comp.SetVisibility(on)


class Letter:
    """One actor with a Text3DComponent, stretched to the size manim wants."""

    sizes: Dict[str, tuple] = {}        # character -> (centre, size) at scale 1

    def __init__(self, stage, root, kind):
        from unreal_engine.classes import Actor, Text3DComponent
        from unreal_engine.enums import EComponentMobility
        self.actor = stage.world.actor_spawn(Actor)
        self.text = self.actor.add_actor_root_component(Text3DComponent, 'Letter')
        self.text.Mobility = EComponentMobility.Movable
        self.actor.SetActorEnableCollision(False)
        stage.spawned.append(self.actor)
        self.stage, self.root = stage, root
        self.char, self.row, self.tries = None, None, 0
        self.attached, self.shown = False, True
        self.paint = Paint()

    def glyphs(self):
        return [c for c in (self.text.CharacterMeshes or []) if c is not None]

    def set(self, row):
        self.row = row
        char = chr(int(round(row[13])))
        if char != self.char:
            self.char, self.tries = char, 0
            self.text.Text = char
            self.paint = Paint()
        self._update()

    def _measure(self):
        """The letter's own size, once its mesh is there."""
        if self.char not in Letter.sizes:
            if self.attached:
                self.actor.DetachRootComponentFromParent(False)
                self.attached = False
            from unreal_engine import FRotator, FTransform, FVector
            self.actor.set_actor_transform(FTransform(
                FVector(0, 0, 0), FRotator(0, 0, 0), FVector(1, 1, 1)))
            centre, half = self.actor.get_actor_bounds()
            if half.y < 1e-3 or half.z < 1e-3:
                return None
            Letter.sizes[self.char] = ((centre.x, centre.y, centre.z),
                                       (2 * half.x, 2 * half.y, 2 * half.z))
        return Letter.sizes[self.char]

    def _update(self):
        size, glyphs = self._measure(), self.glyphs()
        if size is None or not glyphs:
            self.tries += 1             # not built yet
            if self.tries < TEXT_TRIES:
                self.stage.later.append(self)
            return
        if not self.attached:
            self.actor.attach_to_actor(self.root, '', _KEEP_RELATIVE, _KEEP_RELATIVE,
                                       _KEEP_RELATIVE, False)
            self.attached = True
        (cx, cy, cz), (sx, sy, sz) = size
        r = self.row.tolist()
        scale = (r[6] / max(sx, 1e-3), r[7] / sy, r[8] / sz)
        row = list(r)
        row[0:3] = [r[0] - cx*scale[0], r[1] - cy*scale[1], r[2] - cz*scale[2]]
        row[6:9] = scale
        self.text.set_relative_transform(transform(row))
        new = self.paint.mid
        self.paint.apply(glyphs, r[9:13])
        if self.paint.mid is not new:
            for c in glyphs:            # front, bevel, side, back
                for slot in range(1, 4):
                    c.set_material(slot, self.paint.mid)

    def visible(self, on):
        self.shown = on
        self.actor.SetActorHiddenInGame(not on)


class Rings:
    """All the rings of a PowerRings: one StaticMeshActor whose mesh never
    changes; M_ManimRings bends it, told how by RING_PARAMS."""

    warned = False

    def __init__(self, stage, root, kind):
        self.stage = stage
        self.actor = stage.spawn_mesh_actor(root)
        self.comp = self.actor.StaticMeshComponent
        self.mesh = self.mid = self.where = None
        self.params: Dict[str, float] = {}
        try:        # translucent, and behind the rest: drawn first
            self.comp.SetTranslucentSortPriority(-1)
        except Exception:
            pass

    def set(self, row):
        r = [float(x) for x in row]
        p = dict(zip(RING_PARAMS, r[9:]))
        mesh = self.stage.ring_mesh(int(r[-1]))
        if mesh is not self.mesh:
            self.comp.SetStaticMesh(mesh)
            # bent, the rings reach out to Limit, past the flat mesh's bounds
            self.comp.SetBoundsScale(min(8.0, max(1.0, p['Limit'] / p['Radius'])))
            self.mid, self.params, self.mesh = self._material(), {}, mesh
        if r[:9] != self.where:
            self.comp.set_relative_transform(transform(row))
            self.where = r[:9]
        for name, value in zip(RING_PARAMS, r[9:]):
            if self.params.get(name) != value:
                self.mid.set_material_scalar_parameter(name, value)
                self.params[name] = value

    def _material(self):
        import unreal_engine as ue
        from unreal_engine.classes import Material
        try:
            mat = ue.load_object(Material, RINGS_MATERIAL)
        except Exception:
            mat = None
        if mat is None:             # plain circles, but something to see
            if not Rings.warned:
                ue.log_warning(f'manim_render: {RINGS_MATERIAL} is missing, so rings '
                               'are not bent; run ue_math.manim_render.'
                               'build_rings_material.build() in the editor')
                Rings.warned = True
            mid = pc.make_mid(self.comp, 0, (1.0, 1.0, 1.0, 0.5))
            mid.set_material_scalar_parameter('Emissive', EMISSIVE)
            return mid
        mid = self.comp.create_material_instance_dynamic(mat)
        self.comp.set_material(0, mid)
        return mid

    def visible(self, on):
        self.comp.SetVisibility(on)


class Frozen:
    """A FrozenMesh: one StaticMeshActor whose mesh never changes, only its
    transform, opacity and glow (M_PlotColor's Emissive)."""

    def __init__(self, stage, root, kind):
        self.stage = stage
        self.actor = stage.spawn_mesh_actor(root)
        self.comp = self.actor.StaticMeshComponent
        self.mesh = self.mid = self.where = self.look = None
        self.clear = None

    def set(self, row):
        r = [float(x) for x in row]
        mesh = self.stage.frozen_mesh(int(r[11]))
        if mesh is not self.mesh:
            self.comp.SetStaticMesh(mesh)
            self.mesh, self.mid, self.look = mesh, None, None
        if r[:9] != self.where:
            self.comp.set_relative_transform(transform(row))
            self.where = r[:9]
        look = (r[9], r[10])
        if look != self.look:
            opacity, glow = look
            clear = opacity < 1.0
            if self.mid is None or clear != self.clear:
                self.mid = pc.make_mid(self.comp, 0, (1.0, 1.0, 1.0, opacity))
                self.clear = clear
            elif clear:
                self.mid.set_material_scalar_parameter('Opacity', opacity)
            self.mid.set_material_scalar_parameter('Emissive', glow)
            self.look = look

    def visible(self, on):
        self.comp.SetVisibility(on)


def transform(row):
    from unreal_engine import FRotator, FTransform, FVector
    r = [float(x) for x in row[:9]]
    rot = FRotator()                    # by name: the argument order varies
    rot.roll, rot.pitch, rot.yaw = r[3:6]
    return FTransform(FVector(*r[0:3]), rot, FVector(*r[6:9]))


CLASSES = {'spline': Curve, 'text': Letter, 'rings': Rings, 'frozen': Frozen}


class Pool:
    """The actors of one kind, by slot, and what they were last told."""

    def __init__(self, make):
        self.make, self.items = make, {}
        self.rows: Dict[int, bytes] = {}        # only of those in use

    def show(self, slots, rows):
        now = dict(zip(slots.tolist(), rows))
        for slot in [s for s in self.rows if s not in now]:
            self.items[slot].visible(False)
            del self.rows[slot]
        for slot, row in now.items():
            raw = row.tobytes()
            old = self.rows.get(slot)
            if old == raw:
                continue
            if slot not in self.items:
                self.items[slot] = self.make()
            self.items[slot].set(row)
            if old is None:
                self.items[slot].visible(True)
            self.rows[slot] = raw


class Stage:
    """Where a scene plays. at(camera) gives a root actor's transform."""

    def __init__(self, world, place):
        self.world, self.place = world, place
        self.spawned, self.later = [], []
        self.count = 0
        self.pools: Dict[str, Pool] = {}
        self.roots: Dict[str, object] = {}
        self.chunks: Dict[int, tuple] = {}      # chunk -> (arrays, asset or None)
        self.mesh_actors: Dict[str, object] = {}
        self.current: Dict[str, object] = {}
        self.meshes: Dict[tuple, object] = {}
        self.directory = None                   # of the scene being shown
        self.ring_meshes: Dict[str, tuple] = {}  # path -> (asset, mesh): rings, frozen
        self.slowest = {'load': 0.0, 'frame': 0.0}      # ms

    def root(self, side):
        if side not in self.roots:
            actor = self.spawn_mesh_actor(None)
            self.place(actor, None)
            self.roots[side] = actor
        return self.roots[side]

    def spawn_mesh_actor(self, parent):
        from unreal_engine.classes import StaticMeshActor
        from unreal_engine.enums import EComponentMobility
        actor = self.world.actor_spawn(StaticMeshActor)
        self.spawned.append(actor)
        actor.StaticMeshComponent.Mobility = EComponentMobility.Movable
        actor.SetActorEnableCollision(False)
        actor.StaticMeshComponent.SetCastShadow(False)
        if parent is not None:
            actor.attach_to_actor(parent, '', _KEEP_RELATIVE, _KEEP_RELATIVE,
                                  _KEEP_RELATIVE, False)
        return actor

    # chunks

    def load(self, i, chunk, directory):
        if i in self.chunks:
            return
        t0 = time.perf_counter()
        with np.load(os.path.join(directory, chunk['file'])) as z:
            arrays = {k: z[k] for k in z.files}
        asset = None
        if chunk['mesh']:
            import unreal_engine as ue
            from unreal_engine.classes import glTFRuntimeFunctionLibrary
            path = os.path.join(directory, chunk['mesh'])
            asset = ue.new_object(glTFRuntimeFunctionLibrary).call_function(
                'glTFLoadAssetFromFilename', path, False)
            if asset is None:
                raise RuntimeError(f'glTFRuntime could not load {path}')
            asset.add_to_root()         # nothing in the level refers to it
        # FrozenMeshes this chunk shows: now, while it is loaded ahead, not
        # all at once in the frame they appear
        for name in arrays:
            if name.endswith('_frozen_rows') and len(arrays[name]):
                for number in np.unique(arrays[name][:, 11]).astype(int):
                    self.frozen_mesh(int(number), directory)
        self.chunks[i] = (arrays, asset)
        self.slowest['load'] = max(self.slowest['load'], 1000 * (time.perf_counter() - t0))
        while len(self.chunks) > KEEP_CHUNKS:
            self._drop(max(self.chunks, key=lambda k: abs(k - i)))

    def ring_mesh(self, number):
        """The mesh of rings_<number>.glb of the scene being shown."""
        return self._kept_mesh(f'rings_{number:03d}.glb')

    def frozen_mesh(self, number, directory=None):
        """The mesh of frozen_<number>.glb of the scene being shown."""
        return self._kept_mesh(f'frozen_{number:03d}.glb', directory)

    def _kept_mesh(self, name, directory=None):
        """A mesh written once for the whole scene, loaded once."""
        path = os.path.join(directory or self.directory, name)
        if path not in self.ring_meshes:
            import unreal_engine as ue
            from unreal_engine.classes import glTFRuntimeFunctionLibrary
            asset = ue.new_object(glTFRuntimeFunctionLibrary).call_function(
                'glTFLoadAssetFromFilename', path, False)
            if asset is None:
                raise RuntimeError(f'glTFRuntime could not load {path}')
            asset.add_to_root()
            mesh = asset.LoadStaticMesh(0)
            if mesh is None:
                raise RuntimeError(f'{path} has no mesh')
            mesh.add_to_root()          # for as long as the stage is there
            self.ring_meshes[path] = (asset, mesh)
        return self.ring_meshes[path][1]

    def _drop(self, i):
        _, asset = self.chunks.pop(i)
        for key in [k for k in self.meshes if k[0] == i]:
            del self.meshes[key]
        if asset is not None:
            try:
                asset.remove_from_root()
            except Exception:
                pass

    # a frame

    def show(self, i, chunk, directory, k, camera):
        self.load(i, chunk, directory)
        self.directory = directory
        t0 = time.perf_counter()
        if camera is not None or 'world' in self.roots:
            self.place(self.root('world'), camera)
        for layer, (slots, rows) in frame_layers(self.chunks[i][0], k).items():
            if layer not in self.pools:
                if not len(slots):
                    continue
                side, kind = layer.split('_')
                root = self.root(side)
                self.pools[layer] = Pool(
                    lambda c=CLASSES.get(kind, Solid), r=root, k=kind: c(self, r, k))
            self.pools[layer].show(slots, rows)
        for layer, pool in self.pools.items():  # kinds this chunk lacks
            if layer + '_ends' not in self.chunks[i][0] and pool.rows:
                pool.show(np.zeros(0, int), [])
        for name, number in (('static', chunk['static']), ('moving', chunk['moving'][k]),
                             ('hud_static', chunk['hud_static']),
                             ('hud_moving', chunk['hud_moving'][k])):
            self._show_mesh(i, chunk, name, number)
        self.slowest['frame'] = max(self.slowest['frame'], 1000 * (time.perf_counter() - t0))

    def _show_mesh(self, i, chunk, name, number):
        want = (i, number) if number >= 0 else None
        if self.current.get(name) == want:
            return
        self.current[name] = want
        if name not in self.mesh_actors:
            self.mesh_actors[name] = self.spawn_mesh_actor(
                self.root('hud' if name.startswith('hud') else 'world'))
        comp = self.mesh_actors[name].StaticMeshComponent
        comp.SetVisibility(want is not None)
        if want is None:
            return
        if want not in self.meshes:
            mesh = self.chunks[i][1].LoadStaticMesh(number)
            if mesh is None:
                raise RuntimeError(f'mesh {number} of chunk {i} is invalid')
            self.meshes[want] = mesh
        comp.SetStaticMesh(self.meshes[want])
        for slot, opacity in enumerate(chunk['opacity'][number]):
            pc.make_mid(comp, slot, (1.0, 1.0, 1.0, float(opacity)))

    def tick(self):
        """Letters whose mesh hadn't been built yet."""
        later, self.later = self.later, []
        for letter in later:
            letter._update()

    def clear(self):
        """Hide everything and forget the chunks."""
        for pool in self.pools.values():
            pool.show(np.zeros(0, int), [])
        for actor in self.mesh_actors.values():
            actor.StaticMeshComponent.SetVisibility(False)
        self.current.clear()
        for i in list(self.chunks):
            self._drop(i)

    def destroy(self):
        for i in list(self.chunks):
            self._drop(i)
        for objects in self.ring_meshes.values():
            for o in objects:
                try:
                    o.remove_from_root()
                except Exception:
                    pass
        self.ring_meshes.clear()
        for actor in reversed(self.spawned):    # roots last
            try:
                actor.actor_destroy()
            except Exception:
                pass
        self.spawned.clear()
        self.later.clear()
        self.pools.clear()
