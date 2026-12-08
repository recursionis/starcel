"""
recorder.py - run a manim Scene and record its frames instead of drawing them.

    record_scene(SceneClass, directory, fps=30)

Needs no OpenGL and no window. In *directory*:

    chunk_000.npz       where every actor is in every frame, see actors.py
    chunk_000.glb       meshes, for what has no simple actor (if there is any)
    rings_000.glb       the mesh of a PowerRings (rings.py), before the first
                        chunk that shows it; rows of kind rings say its number
    frozen_000.glb      the same for a FrozenMesh (frozen.py), rows of kind frozen
    index.jsonl         {"run": ...}, different every time; one line per chunk,
                        as soon as that chunk exists; then {"done": ...} or
                        {"error": ...}

A chunk line:
    file      its .npz
    mesh      its .glb, or null
    start     number of its first frame
    frames    how many
    static    mesh of what doesn't change in this chunk, or -1
    moving    for every frame the mesh of the rest, or -1
    hud_static, hud_moving    the same for fix_in_frame() mobjects
    opacity   for every mesh, that of each of its materials
    camera    for every frame 12 numbers (3x4, row by row), or null when the
              camera stays where it starts throughout the chunk
    bounds    [[x, y, z], [x, y, z]] of everything in it (before the camera), or null

In the .npz, for a layer 'world_sphere' (or hud_..., and every other kind):
world_sphere_rows, world_sphere_slots and world_sphere_ends; frame k is
rows[ends[k - 1]:ends[k]]. A slot is one actor. What an actor stands for stays
in its slot for as long as it exists.
"""

from __future__ import annotations

import heapq
import json
import os
import time
import traceback
import uuid
from typing import Dict, List

import numpy as np

from manimlib.camera.camera import Camera
import manimlib.scene.scene as scene_module

from ue_math.manim_render import actors as act
from ue_math.manim_render import geometry as geo

MAX_FRAMES = 30                 # per chunk
MAX_TRIANGLES = 250_000         # per chunk
MIN_FRAMES = 6                  # shorter animations share a chunk with the next
HEAVY = 600                     # actors moving at once worth a warning
MAX_SECONDS = 600               # of animation, in case a scene never ends


def start_index(directory: str):
    index = open(os.path.join(directory, 'index.jsonl'), 'w', encoding='utf-8')
    index.write(json.dumps(dict(run=uuid.uuid4().hex)) + '\n')
    index.flush()
    return index


class SceneTooLong(Exception):
    pass


class StarcelCamera(Camera):
    """manim's camera without OpenGL; only its frame matters."""

    def init_context(self, ctx=None):
        self.ctx = self.fbo = self.fbo_msaa = None

    def init_shaders(self):
        pass

    def init_textures(self):
        pass

    def refresh_perspective_uniforms(self):
        pass

    def get_pixel_shape(self):
        return self.pixel_width, self.pixel_height

    def clear(self):
        pass

    def capture(self, *mobjects, **kwargs):
        self.mobjects = list(mobjects)

    def set_mobjects_as_static(self, *mobjects):
        pass

    def release_static_mobjects(self):
        pass


class FrameWriter:
    """Stands in for manim's SceneFileWriter."""

    has_progress_display = True         # no progress bars
    recorder = None                     # set by record_scene

    def __init__(self, scene, **kwargs):
        self.scene = scene

    def write_frame(self, camera):
        self.recorder.add(camera.frame, camera.mobjects)

    def begin_animation(self):
        pass

    def end_animation(self):
        self.recorder.end_animation()

    def add_sound(self, *args, **kwargs):
        self.recorder.warn('sounds are not played')

    def finish(self):
        # The last animation's end state: manim only shows it in what follows
        self.recorder.add(self.scene.camera.frame, self.scene.mobjects)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class Slots:
    """Gives things numbers for as long as they are there."""

    def __init__(self):
        self.of, self.free, self.count = {}, [], 0

    def assign(self, keys) -> List[int]:
        now = set(keys)
        for key in [k for k in self.of if k not in now]:
            heapq.heappush(self.free, self.of.pop(key))
        for key in keys:
            if key not in self.of:
                if self.free:
                    self.of[key] = heapq.heappop(self.free)
                else:
                    self.of[key] = self.count
                    self.count += 1
        return [self.of[k] for k in keys]


class Recorder:

    def __init__(self, directory: str, fps: int):
        self.directory, self.fps = directory, fps
        self.cache = geo.PartCache()
        self.pending: List[List[geo.Part]] = []
        self.actors: List[Dict[str, tuple]] = []    # layer -> (slots, rows)
        self.cameras: List[np.ndarray] = []
        self.slots: Dict[str, Slots] = {}
        self.last: Dict[str, dict] = {}
        self.warnings: List[str] = []
        self.n_chunks = self.n_frames = 0
        self.peak = 0                   # actors that move in one frame
        self.bounds = self.chunk_bounds = None
        self.index = start_index(directory)

    def warn(self, message: str):
        if message not in self.warnings:
            self.warnings.append(message)

    def add(self, camera_frame, mobjects):
        if self.n_frames + len(self.pending) >= MAX_SECONDS * self.fps:
            raise SceneTooLong(f'stopped after {MAX_SECONDS} s of animation')
        prims, parts = act.frame_actors(mobjects, camera_frame, self.cache, self.warn)
        for prefix, new in (('rings', self.cache.new_rings), ('frozen', self.cache.new_frozen)):
            for number, part in new:
                data, _ = geo.write_glb([[part]])
                with open(os.path.join(self.directory, f'{prefix}_{number:03d}.glb'), 'wb') as fh:
                    fh.write(data)
            new.clear()
        self.pending.append(parts)
        self._actors(prims)
        self.cameras.append(geo.camera_matrix(camera_frame))
        if len(self.pending) >= MAX_FRAMES or self._triangles() > MAX_TRIANGLES:
            self.flush()

    def _actors(self, prims):
        layers: Dict[str, list] = {}
        for p in prims:
            if p.row is not None and np.isfinite(p.row).all():
                layers.setdefault(f'{"hud" if p.hud else "world"}_{p.kind}', []).append(p)
                self._grow(p)
        frame, moved = {}, 0
        for layer in set(self.slots) | set(layers):
            items = layers.get(layer, [])
            slots = self.slots.setdefault(layer, Slots()).assign([p.key for p in items])
            rows = np.array([p.row for p in items], '<f4').reshape(
                len(items), act.COLUMNS[layer.split('_')[1]])
            now = {s: r.tobytes() for s, r in zip(slots, rows)}
            before = self.last.get(layer, {})
            moved += sum(before.get(s) != r for s, r in now.items())
            self.last[layer] = now
            frame[layer] = (np.array(slots, '<i4'), rows)
        self.peak = max(self.peak, moved)
        self.actors.append(frame)

    def _grow(self, p):
        """Bounds, in manim coordinates."""
        ends = (p.row[0:3], p.row[6:9]) if p.kind == 'spline' else (p.row[0:3],)
        half = 0.0 if p.kind == 'spline' else float(max(p.row[6:9]))
        if p.kind == 'rings':
            # as far as the rings reach (Limit * Unit), within their box
            q = dict(zip(act.RING_PARAMS, p.row[9:]))
            reach = float(q['Limit'] * q['Unit'])
            lo = np.maximum((q['X0'], q['Y0']), -reach) * act.UNIT
            hi = np.minimum((q['X1'], q['Y1']), reach) * act.UNIT
            ends = [p.row[0:3] + act.TO_UE @ (x, y, 0) for x in (lo[0], hi[0])
                    for y in (lo[1], hi[1])]
            half = 0.0
        elif p.kind == 'frozen':
            ends, half = (p.row[12:15], p.row[15:18]), 0.0      # its box
        elif p.kind != 'spline':
            half *= 0.5 if p.kind == 'text' else 50.0
        for e in ends:
            q = np.array(e) @ act.TO_UE / act.UNIT
            r = half / act.UNIT
            lo, hi = self.chunk_bounds or (q - r, q + r)
            self.chunk_bounds = (np.minimum(lo, q - r), np.maximum(hi, q + r))

    def _triangles(self) -> int:
        seen: Dict[str, int] = {}
        for parts in self.pending:
            for p in parts:
                seen[p.key] = len(p.tris)
        return sum(seen.values())

    def end_animation(self):
        if len(self.pending) >= MIN_FRAMES:
            self.flush()

    def _layer(self, frames: List[List[geo.Part]], meshes: List[List[geo.Part]]):
        """(mesh of what all frames share, [mesh of the rest of each frame])"""
        common = set(p.key for p in frames[0])
        for parts in frames[1:]:
            common &= set(p.key for p in parts)
        static = [p for p in frames[0] if p.key in common]
        numbers: Dict[tuple, int] = {}

        def mesh(parts):
            key = tuple(p.key for p in parts)
            if not key:
                return -1
            if key not in numbers:
                numbers[key] = len(meshes)
                meshes.append(parts)
            return numbers[key]
        first = mesh(static)
        rest = []
        for parts in frames:
            moving = [p for p in parts if p.key not in common]
            rest.append(mesh(moving))
        return first, rest

    def flush(self):
        if not self.pending:
            return
        frames, actors, cameras = self.pending, self.actors, self.cameras
        self.pending, self.actors, self.cameras = [], [], []
        meshes: List[List[geo.Part]] = []
        static, moving = self._layer([[p for p in f if not p.hud] for f in frames], meshes)
        hud_static, hud_moving = self._layer([[p for p in f if p.hud] for f in frames], meshes)

        arrays = {}
        for layer in sorted(set().union(*actors)):
            width = act.COLUMNS[layer.split('_')[1]]
            none = (np.zeros(0, '<i4'), np.zeros((0, width), '<f4'))
            per = [f.get(layer, none) for f in actors]
            arrays[layer + '_slots'] = np.concatenate([x[0] for x in per])
            arrays[layer + '_rows'] = np.concatenate([x[1] for x in per])
            arrays[layer + '_ends'] = np.cumsum([len(x[0]) for x in per])
        name = f'chunk_{self.n_chunks:03d}'
        path = os.path.join(self.directory, name)
        with open(path + '.npz', 'wb') as fh:
            np.savez(fh, **arrays)
        opacity = []
        if meshes:
            data, opacity = geo.write_glb(meshes)
            with open(path + '.glb', 'wb') as fh:
                fh.write(data)

        line = dict(chunk=self.n_chunks, file=name + '.npz',
                    mesh=name + '.glb' if meshes else None,
                    start=self.n_frames, frames=len(frames),
                    static=static, moving=moving, opacity=opacity,
                    hud_static=hud_static, hud_moving=hud_moving,
                    camera=None, bounds=self._bounds(meshes))
        if not all(np.allclose(c, geo._IDENTITY, atol=1e-6) for c in cameras):
            line['camera'] = [[round(float(x), 6) for x in c.ravel()] for c in cameras]
        self._write(line)               # after its files: now they can be read
        self.n_chunks += 1
        self.n_frames += len(frames)

    def _bounds(self, meshes):
        boxes = [] if self.chunk_bounds is None else [self.chunk_bounds]
        self.chunk_bounds = None
        for p in (p for parts in meshes for p in parts if len(p.tris)):
            v = p.verts[p.tris.reshape(-1)]
            boxes.append((v.min(axis=0), v.max(axis=0)))
        if not boxes:
            return None
        lo = np.min([b[0] for b in boxes], axis=0)
        hi = np.max([b[1] for b in boxes], axis=0)
        if self.bounds is None:
            self.bounds = (lo, hi)
        else:
            self.bounds = (np.minimum(self.bounds[0], lo), np.maximum(self.bounds[1], hi))
        return [np.round(lo, 4).tolist(), np.round(hi, 4).tolist()]

    def _write(self, line: dict):
        self.index.write(json.dumps(line, separators=(',', ':')) + '\n')
        self.index.flush()

    def finish(self, seconds: float):
        self.flush()
        if self.peak > HEAVY:
            self.warn(f'{self.peak} actors move in one frame; '
                      f'above {HEAVY} playback may stutter')
        bounds = None if self.bounds is None else [np.round(b, 4).tolist() for b in self.bounds]
        self._write(dict(done=True, frames=self.n_frames, fps=self.fps,
                         duration=self.n_frames / self.fps, bounds=bounds,
                         warnings=self.warnings, peak_actors=self.peak,
                         actors={k: s.count for k, s in self.slots.items()},
                         seconds=round(seconds, 2)))
        self.index.close()

    def fail(self, message: str):
        self._write(dict(error=message, warnings=self.warnings))
        self.index.close()


def record_scene(scene_class, directory: str, fps: int = 30) -> bool:
    """Record one scene. Errors end up in the index (and return False)."""
    os.makedirs(directory, exist_ok=True)
    recorder = Recorder(directory, fps)
    t0 = time.perf_counter()
    original = scene_module.SceneFileWriter
    FrameWriter.recorder = recorder
    scene_module.SceneFileWriter = FrameWriter
    try:
        camera = dict(getattr(scene_class, 'CONFIG', {}).get('camera_config', {}))
        camera.update(frame_rate=fps, pixel_width=1920, pixel_height=1080)
        scene = scene_class(preview=False, camera_class=StarcelCamera,
                            camera_config=camera)
        scene.run()
        recorder.finish(time.perf_counter() - t0)
        return True
    except SceneTooLong as e:
        recorder.warn(str(e))
        recorder.finish(time.perf_counter() - t0)
        return True
    except (Exception, SystemExit):
        recorder.fail(traceback.format_exc())
        return False
    finally:
        scene_module.SceneFileWriter = original
        FrameWriter.recorder = None
