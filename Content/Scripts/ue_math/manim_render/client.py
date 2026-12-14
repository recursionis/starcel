"""
client.py - the Unreal side: have scenes recorded, play them, click to start.

    ManimPlayer(location, job)      one scene in the world, with its sphere
    make_job(scene, path, code)     what to record, and where it is cached
    WORKER                          the Python processes that record (WORKERS at once)

Nothing here imports manim. Imports of Unreal are inside functions, so the
playback logic can be tested without it.

A recording is split into chunks (see recorder.py). Playing one means telling
the actors of stage.py where to be.
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from typing import Dict, List, Optional

import numpy as np

from system_tools.sphere_buttons import COLORS  # state -> colour of the sphere
from ue_math.manim_render import worker as _worker
from ue_math.manim_render.actors import TO_UE, matrix_rotator

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES_PATH = os.path.join(HERE, 'examples.py')
RENDERER_VERSION = 5            # bump with any change to what is recorded
FRAME_W, FRAME_H = 128 / 9, 8.0 # manim's frame
POLL = 0.25                     # seconds between looks at the index
WORKERS = max(1, min(4, (os.cpu_count() or 2) // 3))  # recording at once


def _log(message: str, warning: bool = False):
    try:
        import unreal_engine as ue
        (ue.log_warning if warning else ue.log)(f'manim: {message}')
    except (ImportError, SyntaxError, AttributeError):
        print(f'manim: {message}')


# JOBS

def example_names() -> List[str]:
    """EXAMPLES of examples.py, without importing manim."""
    with open(EXAMPLES_PATH, encoding='utf-8') as fh:
        tree = ast.parse(fh.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'EXAMPLES':
            return list(ast.literal_eval(node.value))
    return []


_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def scene_source(source: bytes, scene: Optional[str]) -> bytes:
    """What of *source* the recording of *scene* depends on: its class, the
    functions and classes that it or the module's other statements name (and
    those name, ...), and those statements. Not the other scenes, EXAMPLES,
    docstrings of the module or comments: adding or editing one example
    doesn't record the others again. The whole source when it doesn't parse
    or *scene* isn't defined at the top of it."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return source
    defs: Dict[str, list] = {}
    for node in tree.body:
        if isinstance(node, _DEFS):
            defs.setdefault(node.name, []).append(node)
    if not scene or scene not in defs:
        return source

    def ignored(i, node):
        if i == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            return True                         # the module's docstring
        return (isinstance(node, ast.Assign) and len(node.targets) == 1
                and getattr(node.targets[0], 'id', None) == 'EXAMPLES')

    shared = [n for i, n in enumerate(tree.body)
              if not isinstance(n, _DEFS) and not ignored(i, n)]
    used, todo = {scene}, shared + defs[scene]
    while todo:
        for n in ast.walk(todo.pop()):
            if isinstance(n, ast.Name) and n.id in defs and n.id not in used:
                used.add(n.id)
                todo += defs[n.id]
    keep = {id(n) for n in shared}
    return '\n'.join(ast.dump(n) for n in tree.body
                     if id(n) in keep or getattr(n, 'name', None) in used).encode()


def make_job(scene: str = None, path: str = None, code: str = None,
             fps: int = 30, root: str = None) -> dict:
    """What to record. Without path or code, *scene* is one of the examples."""
    root = root or _worker.cache_root()
    if code is not None:
        source = code.encode('utf-8')
    else:
        path = os.path.abspath(path) if path else EXAMPLES_PATH
        with open(path, 'rb') as fh:
            source = fh.read()
    key = hashlib.sha1(b'|'.join([
        scene_source(source, scene), (scene or '').encode(), str(fps).encode(),
        str(RENDERER_VERSION).encode()])).hexdigest()[:16]
    directory = os.path.join(root, f'{scene or "scene"}_{key}')
    if code is not None:
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, 'scene.py')
        with open(path, 'wb') as fh:
            fh.write(source)
    return dict(dir=directory, path=path, scene=scene, fps=fps)


def is_example(job: dict) -> bool:
    """Is *job* one of examples.py's scenes?"""
    return os.path.normcase(os.path.abspath(job['path'])) == \
        os.path.normcase(os.path.abspath(EXAMPLES_PATH))


class Recording:
    """What is known so far about a job's output."""

    def __init__(self, directory: str):
        self.directory = directory
        self.path = os.path.join(directory, 'index.jsonl')
        self.ignored_run = None
        self._stamp = None
        self.clear()

    def clear(self):
        self.run = None
        self.chunks: List[dict] = []
        self.done: Optional[dict] = None
        self.error: Optional[str] = None
        self.n_frames = 0

    def ignore_current(self):
        """Not interested in what is there now: it is about to be replaced."""
        if not os.path.exists(os.path.join(self.directory, 'lock')):
            self.ignored_run = self.run
        self.clear()

    def poll(self) -> bool:
        """Read the index if it changed. True when a new run began."""
        try:
            st = os.stat(self.path)
            stamp = (st.st_mtime_ns, st.st_size)
            if stamp == self._stamp:
                return False
            with open(self.path, encoding='utf-8') as fh:
                text = fh.read()
        except OSError:
            return False
        self._stamp = stamp
        lines = []
        for line in text.split('\n')[:-1]:      # the last may be incomplete
            try:
                lines.append(json.loads(line))
            except ValueError:
                break
        run = lines[0].get('run') if lines else None
        if run is None or run == self.ignored_run:
            return False
        new = self.run is not None and run != self.run
        self.clear()
        self.run = run
        for line in lines[1:]:
            if 'chunk' in line:
                self.chunks.append(line)
                self.n_frames = line['start'] + line['frames']
            elif 'done' in line:
                self.done = line
            elif 'error' in line:
                self.error = line['error']
        return new

    def chunk_of(self, frame: int) -> Optional[int]:
        for i, c in enumerate(self.chunks):
            if c['start'] <= frame < c['start'] + c['frames']:
                return i
        return None

    def depth(self) -> float:
        """How far behind z = 0 anything gets, as seen by the viewer."""
        lowest = 0.0
        for c in self.chunks:
            if not c['bounds']:
                continue
            lo, hi = np.array(c['bounds'])
            corners = np.array([[x, y, z] for x in (lo[0], hi[0])
                                for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            for cam in (c['camera'] or [None]):
                z = corners[:, 2]
                if cam is not None:
                    m = np.array(cam).reshape(3, 4)
                    z = corners @ m[2, :3] + m[2, 3]
                lowest = min(lowest, float(z.min()))
        return -lowest


# WORKER PROCESS

def find_python() -> Optional[str]:
    """An external Python; inside Unreal sys.executable is the editor."""
    try:
        from actors.pyactor_sysmon import _find_python
        return _find_python()
    except (ImportError, SyntaxError):
        return sys.executable


def launch(slot: int):
    """Start worker.py --serve; slot 0 logs to worker.log, slot 1 to worker2.log, ..."""
    python = find_python()
    if python is None:
        raise RuntimeError('no external Python found (see pyactor_sysmon)')
    root = _worker.cache_root()
    os.makedirs(root, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    with open(os.path.join(root, _worker.log_name(slot)), 'w', encoding='utf-8') as log:
        proc = subprocess.Popen(
            [python, '-W', 'ignore', os.path.join(HERE, 'worker.py'), '--serve',
             '--slot', str(slot)],
            cwd=root, env=env, stdin=subprocess.PIPE, stdout=log, stderr=log,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    _log(f'worker {slot + 1} started (PID {proc.pid})')
    return proc


class _Slot:
    """One worker process and the job it was last given."""

    def __init__(self, n: int):
        self.n = n
        self.proc = None
        self.dir = None             # that job's directory; None when it is free
        self.users = set()          # players waiting for that job

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None


class Worker:
    """
    Up to *size* worker processes, each recording one scene at a time. Jobs
    wait here until a process is free, not in the stdin of a busy one, so a
    short scene isn't stuck behind a long one. Players that want the same
    directory share a job.
    """

    def __init__(self, size: int = None, launch=launch):
        self.launch = launch
        self.slots = [_Slot(n) for n in range(size or WORKERS)]
        self.queue: List[list] = []     # [job, set of players], oldest first
        self.retired = []               # processes told to end, maybe still busy

    @property
    def users(self) -> set:
        """Players that still need a process."""
        return set().union(*(s.users for s in self.slots), *(u for _, u in self.queue))

    def running(self, user=None) -> bool:
        """Is *user*'s job waiting, or being recorded by a living process?
        Without *user*: is any process alive."""
        if user is None:
            return any(s.running() for s in self.slots)
        if any(user in users for _, users in self.queue):
            return True
        return any(s.running() for s in self.slots if user in s.users)

    def submit(self, job: dict, user):
        """Have *job* recorded for *user*; RuntimeError when no process can
        be started."""
        self.release(user)              # one job at a time
        for s in self.slots:
            if s.dir == job['dir'] and s.running():
                s.users.add(user)
                return
        for queued, users in self.queue:
            if queued['dir'] == job['dir']:
                users.add(user)
                return
        # A scene someone asked for (cell code, their own file) goes ahead of
        # the examples a map queues at startup; otherwise oldest first
        at = len(self.queue)
        if not is_example(job):
            at = next((i for i, (queued, _) in enumerate(self.queue)
                       if is_example(queued)), at)
        self.queue.insert(at, [job, {user}])
        error = self._dispatch()
        if error is not None:
            raise RuntimeError(error)

    def _dispatch(self) -> Optional[str]:
        """Give waiting jobs to free processes, starting them as needed. When
        none can be started and none is running, empties the queue (whose
        players then see that nothing is running) and says why."""
        error = None
        for s in self.slots:
            if not self.queue:
                break
            if s.dir is not None:
                continue
            if not s.running():
                s.proc = None
                try:
                    s.proc = self.launch(s.n)
                except Exception as e:
                    error = repr(e)
                    continue
            job, s.users = self.queue.pop(0)
            s.dir = job['dir']
            try:
                s.proc.stdin.write((json.dumps(job) + '\n').encode())
                s.proc.stdin.flush()
            except OSError:                     # it died: its players will see
                pass
        if error is None or not self.queue or self.running():
            return None
        self.queue = []
        return error

    def release(self, user, closing: bool = False):
        """*user* needs nothing more. A process left with nothing to do ends
        when it has finished; at once when the last player is closing (the
        level is going away)."""
        for entry in list(self.queue):
            entry[1].discard(user)
            if not entry[1]:
                self.queue.remove(entry)
        for s in self.slots:
            if user in s.users:
                s.users.discard(user)
                if not s.users:
                    s.dir = None
        self._dispatch()
        for s in self.slots:
            if s.dir is None and s.proc is not None:
                proc, s.proc = s.proc, None
                self.retired.append(proc)
                try:
                    proc.stdin.close()
                except OSError:
                    pass
        if closing and not self.users:
            for proc in self.retired:
                try:
                    proc.terminate()
                except OSError:
                    pass
        self.retired = [p for p in self.retired if p.poll() is None]


WORKER = Worker()


# GEOMETRY OF THE WORLD

def rotator_matrix(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """What FRotator does (FRotationMatrix), columns are the turned axes."""
    sr, sp, sy = (math.sin(math.radians(a)) for a in (roll, pitch, yaw))
    cr, cp, cy = (math.cos(math.radians(a)) for a in (roll, pitch, yaw))
    return np.array([
        [cp*cy, sr*sp*cy - cr*sy, -(cr*sp*cy + sr*sy)],
        [cp*sy, sr*sp*sy + cr*cy, cy*sr - cr*sp*sy],
        [sp, -sr*cp, cr*cp]])


def camera_transform(camera, uu: float):
    """(offset in UU, (roll, pitch, yaw), scale) for a 3x4 camera matrix."""
    if camera is None:
        return np.zeros(3), (0.0, 0.0, 0.0), uu / 100.0
    m = np.array(camera, float).reshape(3, 4)
    k = np.linalg.norm(m[:, 0])
    R = TO_UE @ (m[:, :3] / k) @ TO_UE.T
    return TO_UE @ m[:, 3] * uu, matrix_rotator(R), float(k) * uu / 100.0


# THE PLAYER

class ManimPlayer:
    """
    One scene in the world. The centre of manim's frame is at *location*; the
    viewer looks along +X, with y up. uu is the size of a manim unit in UU.
    """

    def __init__(self, location, job: dict, uu: float = 40.0,
                 autoplay: bool = False, panel: bool = False, view=None):
        self.job, self.uu = job, uu
        self.view_logs = view is None       # not for a test's fake view
        self.label = job.get('scene') or 'scene'
        self.recording = Recording(job['dir'])
        self.view = view if view is not None else UnrealView(location, uu, self.label,
                                                             self.click, panel)
        self.state = 'baking'
        self.wants_play = autoplay
        self.time = 0.0
        self.shown: Optional[int] = None
        self._poll = 0.0
        self._submitted = False
        self._ticker = None
        self.recording.poll()
        if self.recording.done is None:
            self._submit()
        else:
            try:
                os.utime(self.recording.path)       # used: keep it in the cache
            except OSError:
                pass
        self._look()

    # recording

    def _submit(self):
        self.recording.ignore_current()
        self.view.unload()
        self.shown = None
        try:
            WORKER.submit(self.job, self)
            self._submitted = True
        except (OSError, RuntimeError) as e:
            self._fail(f'cannot start the worker: {e}')
            return
        self._set('baking')

    def _look(self):
        """Take in what has been recorded since."""
        if self.recording.poll():               # somebody recorded it anew
            self.view.unload()
            self.shown = None
        r = self.recording
        if self.state in ('baking', 'playing') and r.error:
            self._submitted = False
            WORKER.release(self)
            self._fail(r.error)
        elif r.done and self._submitted:
            self._submitted = False
            WORKER.release(self)
            for w in r.done['warnings']:
                _log(f'{self.label}: {w}', warning=True)
            _log(f'{self.label}: recorded {r.done["duration"]:.1f} s '
                 f'in {r.done["seconds"]:.1f} s')
        elif self._submitted and not r.done and not WORKER.running(self):
            WORKER.release(self)
            self._submitted = False
            if not os.path.exists(os.path.join(r.directory, 'lock')):
                self._fail('the worker stopped; see Saved/Manim/worker*.log')
        if self.state == 'baking':
            if self.wants_play and r.chunks:
                self._play()
            elif r.done:
                self._set('ready')
                self._show(r.n_frames - 1)      # a still, until it is clicked
                self.view.place_panel(r.depth())

    def _fail(self, message: str):
        self._set('error')
        _log(f'{self.label}: {message}', warning=True)

    # control

    def click(self):
        if self.state == 'baking':
            self.wants_play = True
            self._look()
        elif self.state == 'ready':
            self._play()
        elif self.state == 'playing':
            self._set('paused')
        elif self.state == 'paused':
            self._set('playing')
        elif self.state == 'error':
            self.wants_play = True
            self._submit()

    def _play(self):
        self.wants_play = False
        self.time = 0.0
        self._set('playing')
        self._show(0)

    def _set(self, state: str):
        if self.view_logs:
            _log(f'{self.label}: {self.state} -> {state}, frame {self.shown}')
        self.state = state
        self.view.set_color(COLORS[state])

    def tick(self, dt: float):
        self._poll += dt
        if self._poll >= POLL and (self._submitted or not self.recording.done):
            self._poll = 0.0
            self._look()
        if self.state == 'playing':
            self._advance(dt)
        self.view.tick(dt)

    def _advance(self, dt: float):
        r = self.recording
        self.time += min(dt, 0.25)              # a hitch isn't a jump
        frame = int(self.time * self.job['fps'] + 1e-6)
        if frame < r.n_frames:
            self._show(frame)
        elif r.done:
            self._show(r.n_frames - 1)
            self._set('ready')
            self.view.place_panel(r.depth())
        else:                                   # the worker is behind: wait
            self._show(r.n_frames - 1)
            self.time = max(0, r.n_frames - 1) / self.job['fps']

    def _show(self, frame: int):
        if frame == self.shown or frame < 0:
            return
        i = self.recording.chunk_of(frame)
        if i is None:
            return
        c = self.recording.chunks[i]
        k = frame - c['start']
        camera = c['camera'][k] if c['camera'] else None
        try:
            self.view.show(i, c, self.recording.directory, k, camera)
            self.shown = frame
            # Load the next chunk when halfway, not when it is due
            if k >= c['frames'] // 2 and i + 1 < len(self.recording.chunks):
                self.view.load(i + 1, self.recording.chunks[i + 1], self.recording.directory)
        except Exception as e:
            self._fail(f'cannot show frame {frame}: {e!r}')

    # ticking

    def start(self):
        """Tick every frame, until close()."""
        import unreal_engine as ue
        from unreal_engine_tools import tickers
        self._ticker = ue.add_ticker(self._on_tick, 0.0)
        tickers.append(self._ticker)        # removed by Main.end_play

    def _on_tick(self, dt):
        if self._ticker is None:
            return False
        try:
            self.tick(dt)
            return True
        except Exception:
            import traceback
            _log(f'{self.label} stopped: {traceback.format_exc()}', warning=True)
            self._ticker = None             # returning False ends it
            self._fail('stopped')
            return False

    def _stop(self):
        ticker, self._ticker = self._ticker, None
        if ticker is None:
            return
        import unreal_engine as ue
        from unreal_engine_tools import tickers
        if ticker in tickers:               # else Main.end_play removed it
            tickers.remove(ticker)
            ue.remove_ticker(ticker)

    def close(self):
        self._stop()
        WORKER.release(self, closing=True)
        self.view.close()


class UnrealView:
    """The sphere, the panel and the stage of one player."""

    def __init__(self, location, uu, label, on_click, panel=False):
        from system_tools.sphere_buttons import SphereButton
        from ue_math.manim_render.stage import Stage
        from ue_math.ue_math_plotter import UnrealActorFactory
        from unreal_engine_tools import get_world
        self._origin, self.uu, self.label = location, uu, label
        self.world = get_world()
        self.stage = Stage(self.world, self._place)
        # an actor for the sphere: a SphereButton, which its mid recolours
        self.factory = UnrealActorFactory(self.world, location, instanced=False)
        self.load, self.show, self.unload = (
            self.stage.load, self.stage.show, self.stage.clear)
        r = max(0.35 * uu, 12.0)
        self._sphere_at = self._at((-FRAME_W / 2 - 0.6, -FRAME_H / 2 + 0.5, 0.3))
        sphere = self.factory.spawn_sphere(self._sphere_at, r, COLORS['baking'])
        if sphere is None:
            raise RuntimeError('could not spawn the sphere')
        self.sphere = sphere
        self.button = SphereButton(sphere, f'manim {label}', on_click,
                                   self.factory._last_mid)
        self.panel = None
        if panel:
            self._make_panel()

    @property
    def origin(self):
        """Centre of manim's frame, now. Origin rebasing (WORLD TRANSLATION in
        the log) moves every actor at once, so a location remembered from spawn
        time goes stale: the scene would jump away when it starts to play.
        The sphere is moved only by that, so it says where the frame is."""
        sphere = getattr(self, 'sphere', None)
        if sphere is not None:
            try:
                from unreal_engine import FVector
                p, d = sphere.get_actor_location(), self._sphere_at
                return FVector(p.x - d.x, p.y - d.y, p.z - d.z)
            except Exception:                   # gone (level change)
                pass
        return self._origin

    def _at(self, p):
        """Manim coordinates -> FVector relative to the origin."""
        from unreal_engine import FVector
        return FVector(*(float(x) for x in TO_UE @ np.array(p, float) * self.uu))

    def set_color(self, color):
        self.button.set_color(color)

    def _place(self, actor, camera):
        from unreal_engine import FRotator, FTransform, FVector
        offset, (roll, pitch, yaw), scale = camera_transform(camera, self.uu)
        rot = FRotator()                # by name: the argument order varies
        rot.roll, rot.pitch, rot.yaw = roll, pitch, yaw
        o = self.origin
        actor.set_actor_transform(FTransform(
            FVector(*(float(a) for a in (o.x + offset[0], o.y + offset[1], o.z + offset[2]))),
            rot, FVector(scale, scale, scale)))

    # panel

    def _make_panel(self):
        """A dark cube behind the scene: bright things on a bright sky can't
        be seen."""
        import unreal_engine as ue
        from unreal_engine.classes import StaticMesh
        from ue_math.plot_components import make_mid
        self.panel = self.stage.spawn_mesh_actor(None)
        comp = self.panel.StaticMeshComponent
        comp.SetStaticMesh(ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube.Cube'))
        make_mid(comp, 0, (0.004, 0.004, 0.006, 1.0))
        self.place_panel(0.0)

    def place_panel(self, depth):
        if self.panel is None:
            return
        from unreal_engine import FRotator, FTransform, FVector
        p, o, k = self._at((0, 0, -depth - 0.15)), self.origin, self.uu / 100.0
        self.panel.set_actor_transform(FTransform(
            FVector(o.x + p.x, o.y + p.y, o.z + p.z), FRotator(0, 0, 0),
            FVector(0.05 * k, (FRAME_W + 0.1) * k, (FRAME_H + 0.1) * k)))

    # every frame

    def tick(self, dt):
        self.button.tick(dt)
        self.stage.tick()

    def close(self):
        self.button.destroy()
        self.stage.destroy()
