"""
worker.py - records manim scenes in a Python process of its own.

Started by client.py with a pipe on stdin; every line is a job:
    {"dir": ..., "path": scene file, "scene": class name or null, "fps": 30}
It ends when the pipe is closed, so it can't outlive Unreal. client.py runs
several (--slot 0, 1, ...), and gives each the next job when it is free.

By hand:
    python worker.py scenes.py MyScene [--out DIR] [--fps 30]
    python worker.py --examples [--out DIR]
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import json
import os
import shutil
import sys
import time
import traceback

SCRIPTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
# Running this file puts its directory first on sys.path; Content/Scripts goes
# last, so that its modules can't hide anything manim imports.
sys.path[:] = [p for p in sys.path if os.path.abspath(p or '.') != HERE]
if SCRIPTS not in sys.path:
    sys.path.append(SCRIPTS)

CACHE_LIMIT = 2 * 1024 ** 3     # bytes of recorded scenes to keep


def cache_root() -> str:
    return os.path.join(os.path.dirname(os.path.dirname(SCRIPTS)), 'Saved', 'Manim')


def log_name(slot: int) -> str:
    """Where client.py sends the output of worker *slot*."""
    return 'worker.log' if slot == 0 else f'worker{slot + 1}.log'


def setup(root: str, slot: int = 0):
    """Imports manim (seconds). Each worker of client.py has its own folder
    for manim's SVG and point files: they are written without a lock."""
    from ue_math.manim_render import compat
    compat.install(os.path.join(root, 'tmp' if slot == 0 else f'tmp{slot + 1}'))


def load_module(path: str):
    name = 'manim_scenes_' + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    folder = os.path.dirname(os.path.abspath(path))
    if folder not in sys.path and folder != HERE:
        sys.path.append(folder)         # so that it can import its neighbours
    spec.loader.exec_module(module)
    return module


def find_scene(module, name=None):
    """The Scene called *name*, or the last one defined in the module."""
    from manimlib.scene.scene import Scene
    scenes = {k: v for k, v in vars(module).items()
              if inspect.isclass(v) and issubclass(v, Scene)
              and v.__module__ == module.__name__}
    if name:
        if name not in scenes:
            raise ValueError(f'no scene {name!r}; there is: {", ".join(scenes) or "none"}')
        return scenes[name]
    if not scenes:
        raise ValueError('no Scene subclass defined')
    return list(scenes.values())[-1]


def _alive(pid: int) -> bool:
    try:
        import psutil
        return psutil.pid_exists(pid)
    except ImportError:
        return False


def claim(directory: str) -> bool:
    """False when another worker is recording into this directory."""
    lock = os.path.join(directory, 'lock')
    try:
        with open(lock) as fh:
            pid = int(fh.read())
        if pid != os.getpid() and _alive(pid):
            return False
    except (OSError, ValueError):
        pass
    os.makedirs(directory, exist_ok=True)
    with open(lock, 'w') as fh:
        fh.write(str(os.getpid()))
    for name in os.listdir(directory):
        if name.startswith(('chunk_', 'index.')):
            os.remove(os.path.join(directory, name))
    return True


def run_job(job: dict) -> bool:
    from ue_math.manim_render.recorder import record_scene, start_index
    directory = job['dir']
    if not claim(directory):
        return True
    try:
        try:
            scene = find_scene(load_module(job['path']), job.get('scene'))
        except (Exception, SystemExit):
            with start_index(directory) as fh:
                fh.write(json.dumps(dict(error=traceback.format_exc(), warnings=[])) + '\n')
            return False
        return record_scene(scene, directory, int(job.get('fps', 30)))
    finally:
        try:
            os.remove(os.path.join(directory, 'lock'))
        except OSError:
            pass


def prune(root: str, limit: int = CACHE_LIMIT):
    """Delete the recordings unused for longest, until *limit* bytes are left.
    Only directories holding an index.jsonl are touched."""
    entries = []
    for name in os.listdir(root):
        d = os.path.join(root, name)
        index = os.path.join(d, 'index.jsonl')
        if os.path.isfile(index) and not os.path.exists(os.path.join(d, 'lock')):
            size = sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d))
            entries.append((os.path.getmtime(index), size, d))
    total = sum(e[1] for e in entries)
    for _, size, d in sorted(entries):
        if total <= limit:
            break
        shutil.rmtree(d, ignore_errors=True)
        total -= size


def serve(slot: int = 0):
    root = cache_root()
    os.makedirs(root, exist_ok=True)
    if slot == 0:                       # one is enough
        try:
            prune(root)
        except OSError as e:
            print('cache not pruned:', e, flush=True)
    setup(root, slot)
    print('ready', flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        job = json.loads(line)
        t0 = time.perf_counter()
        ok = run_job(job)
        print(f'{job.get("scene")}: {"ok" if ok else "FAILED"} '
              f'{time.perf_counter() - t0:.1f}s', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path', nargs='?')
    ap.add_argument('scene', nargs='*')
    ap.add_argument('--out')
    ap.add_argument('--fps', type=int, default=30)
    ap.add_argument('--examples', action='store_true')
    ap.add_argument('--serve', action='store_true')
    ap.add_argument('--slot', type=int, default=0, help='which worker of client.py')
    args = ap.parse_args()
    # manim and its libraries look at sys.argv too
    sys.argv[1:] = []
    if args.serve:
        return serve(args.slot)
    path = os.path.join(HERE, 'examples.py') if args.examples else args.path
    if not path:
        ap.error('a scene file, or --examples')
    names = args.scene if args.path else []
    if args.examples and not names:
        from ue_math.manim_render.client import example_names
        names = example_names()
    out = args.out or os.path.join(cache_root(), 'manual')
    setup(os.path.dirname(os.path.abspath(out)) if args.out else cache_root())
    failed = False
    for name in names or [None]:
        directory = os.path.join(out, name or 'scene')
        ok = run_job(dict(dir=directory, path=path, scene=name, fps=args.fps))
        with open(os.path.join(directory, 'index.jsonl'), encoding='utf-8') as fh:
            last = json.loads(fh.read().splitlines()[-1])
        failed |= not ok
        if ok:
            size = sum(os.path.getsize(os.path.join(directory, f))
                       for f in os.listdir(directory)) / 1e6
            print(f'{name or "scene":22s} {last["duration"]:5.1f}s animation  '
                  f'{sum(last["actors"].values()):5d} actors, '
                  f'{last["peak_actors"]:5d} moving  {size:6.1f} MB  '
                  f'recorded in {last["seconds"]:.1f}s  {"; ".join(last["warnings"])}', flush=True)
        else:
            print(f'{name or "scene":22s} FAILED\n{last["error"]}', flush=True)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
