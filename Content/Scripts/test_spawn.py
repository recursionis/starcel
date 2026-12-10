"""
test_spawn.py — Spawn test suite for Starcel9
==============================================
Modeled after test_gizmos() in gizmo.py.

All actors are placed at X=0, spread along the Y axis.  test_spawn_all()
walks the chosen tests in order and gives each one a base_y allocated
sequentially from a running cursor (starting at Y=0), using the per-test
span registered in ``_TEST_Y_SPAN``.  Each test_* function accepts a
``base_y`` kwarg and lays its own actors out within that band.

This means a subset like ``tests=['cameras','earth']`` is packed at the
origin instead of being pushed to the cameras' old fixed Y=2200, and
no two tests ever share a Y band regardless of which subset you pick.

Default Y spans (full-suite layout — see ``_TEST_Y_SPAN``):
  primitives     1500  (5 shapes, stride 200)
  image          1000  (valid + invalid path)
  video          1000
  sound           800
  cameras        4500  (8 presets, stride 500)
  earth          1500  (2 presets, stride 500)
  system_monitor 2800  (multi-line Text3D, long stat lines extend +Y)
  table          1800  (basic + formulas, formulas offset on X)
  desktop_icons  1500
  desktop_icons_cylinder 1000  (D=600, H=1500 cylinder cloud, 20 icons)
  icon            800
  exe_icon        800
  nd_table       6600  (2D through 6D grid)
  nd_table_text  4500  (tabs/newlines/long text, 5 tables along X)
  nd_table_spread 8000 (the 6 spread_engine.py examples)
  plot           4500  (7 plots, stride 600, half-width offset 260)
  math_examples  7500  (all ue_math_examples.py tests, 10-column grid in X/Y)
  swaptube       5400  (swaptube ports, ue_math_examples.py)
  manim          3000  (manim scenes, click the spheres; manim_render/examples.py)
  ga_graph       6800  (the 11 ganja.js examples in ga_graph.py, stride 600)
  latex          2000  (formulas as solid 3D characters, click to edit)
  entity         1600  (Ursina-style Entity: shapes, colours, model file, text)
  change_background 200 (every background mode, then the one before)
  camera_settings 2600 (the camera settings table, C cycles its cameras)
  file_explorer  3500  (21 rows × 120 cell_spacing)
  3d             2000  (drag row/col/layer gridlines)
  3d_object       800  (Duck.glb → GLTFImporter plugin → spawn StaticMeshActor)
  glb_object_runtime 800 (Duck.glb → glTFRuntime plugin → AglTFRuntimeAssetActor)
  text3d_pyactor 1000  (BP_PyActorEmpty + BP_Cell child via spawn_text3d_pyactor)
  text3d_executor 1000 (Ctrl+Enter exec()s the text via spawn_text3d_executor)
  gizmo           800  (interactive — only with uobject+input_manager)
  text3d_click   1500  (interactive — only with uobject+input_manager)

Usage (PIE Python console):
    from test_spawn import test_spawn_all
    results = test_spawn_all()

    # Manual Text3D click investigation:
    from test_spawn import test_text3d_click
    test_text3d_click()

    # Interactive transform gizmo (needs uobject + input_manager):
    from test_spawn import test_gizmo
    target, handles, tick = test_gizmo(uobject, input_manager)

Per-test elapsed time is emitted to the UE Output Log and returned on each
result entry as ``results[name]['elapsed']``.

Prerequisites summary printed to log at start of test_spawn_all().
"""

import math
import os
import sys
import time
import traceback
import unreal_engine as ue
from unreal_engine import FVector, FRotator
from unreal_engine.enums import ECollisionChannel
from unreal_engine_tools import get_world

# Logging — mirrors gizmo.py crash log pattern
# The log is designed to be copy-pasted back to Claude for diagnosis.
# Each test emits:
#   - section banner + start timestamp
#   - inputs used (paths, locations, parameters)
#   - spawned actor introspection (class, name, location, mobility, mesh, material, components)
#   - full Python traceback on any failure
#   - PASS/FAIL line + per-test elapsed time
# Final summary: env info, per-test table, total pass/fail counts.

DESKTOP = os.path.join(os.path.expanduser('~'), 'Desktop')


def _log(msg):
    ue.log(msg)


def _section(title):
    """Emit a clear visual section delimiter in the log."""
    _log('')
    _log('-' * 70)
    _log(f'  {title}')
    _log('-' * 70)


def _log_exception(label, exc):
    """Log a full traceback, not just the exception message.
    Without this, root causes (wrong arg type, missing asset path, UE crash)
    are invisible and Claude can't diagnose failures from the log."""
    _log(f'  {label} EXCEPTION: {type(exc).__name__}: {exc}')
    try:
        tb = traceback.format_exc()
        for line in tb.rstrip().splitlines():
            _log(f'    {line}')
    except Exception:
        pass


def _describe_actor(actor):
    """Return a one-line summary of a spawned actor's observable state.
    Used to tell apart 'returned None' / 'returned wrong class' /
    'spawned but at wrong location' / 'spawned but mesh never assigned'."""
    if actor is None:
        return 'None'
    parts = []
    try:
        parts.append(f'cls={type(actor).__name__}')
    except Exception:
        pass
    try:
        parts.append(f'name={actor.get_name()}')
    except Exception:
        pass
    try:
        parts.append(f'class_path={actor.get_class().get_name()}')
    except Exception:
        pass
    try:
        loc = actor.get_actor_location()
        parts.append(f'loc=({loc.x:.0f},{loc.y:.0f},{loc.z:.0f})')
    except Exception:
        pass
    try:
        s = actor.get_actor_scale()
        parts.append(f'scale=({s.x:.3f},{s.y:.3f},{s.z:.3f})')
    except Exception:
        pass
    try:
        root = actor.RootComponent
        if root is not None:
            try:
                mob = int(root.Mobility)
                parts.append(f'mobility={["Static","Stationary","Movable"][mob]}')
            except Exception:
                pass
    except Exception:
        pass
    # StaticMeshActor-specific introspection — huge tell for spawn issues
    try:
        smc = getattr(actor, 'StaticMeshComponent', None)
        if smc is not None:
            try:
                mesh = smc.StaticMesh
                parts.append(f'mesh={mesh.get_name() if mesh else "None"}')
            except Exception:
                pass
            try:
                mats = smc.GetMaterials() if hasattr(smc, 'GetMaterials') else None
                if mats is not None:
                    parts.append(f'mats={len(mats)}')
            except Exception:
                pass
    except Exception:
        pass
    try:
        comps = actor.get_actor_components()
        parts.append(f'comps={len(comps)}')
    except Exception:
        pass
    try:
        parts.append(f'pending_kill={bool(actor.is_pending_kill())}')
    except Exception:
        pass
    return ' '.join(parts)


def _result(name, actor_or_value, extra='', expected=None, inputs=None,
            elapsed=None):
    """Log a test outcome with rich context:
      - inputs   : what params/paths were passed in
      - expected : what a passing result should look like
      - actor    : full introspection of the returned actor (class/loc/mesh/etc.)
      - elapsed  : seconds the spawn call took (logged + stored on result dict)
      - status   : PASS/FAIL line
    """
    ok = actor_or_value is not None
    status = 'PASS' if ok else 'FAIL'
    if inputs is not None:
        _log(f'  inputs:   {inputs}')
    if expected is not None:
        _log(f'  expected: {expected}')
    if actor_or_value is not None:
        try:
            _log(f'  actor:    {_describe_actor(actor_or_value)}')
        except Exception as e:
            _log(f'  actor:    <introspection failed: {e}>')
    else:
        _log('  actor:    None  (spawner returned nothing)')
    if elapsed is not None:
        _log(f'  elapsed:  {elapsed:.3f}s')
    suffix = f' — {extra}' if extra else ''
    _log(f'[{status}] {name}{suffix}')
    return {name: {'ok': ok, 'actor': actor_or_value, 'elapsed': elapsed}}


def _skip(name, reason=''):
    _log(f'  skip_reason: {reason}' if reason else '  skip_reason: (unspecified)')
    _log(f'[SKIP] {name}{(" — " + reason) if reason else ""}')
    return {name: {'ok': True, 'actor': None, 'elapsed': None}}   # skips are non-failing


def _log_env():
    """Dump environment info so version/path issues are obvious in the log."""
    _log('=== Environment ===')
    _log(f'  Time:       {time.strftime("%Y-%m-%d %H:%M:%S")}')
    try:
        _log(f'  Python:     {sys.version.split()[0]}  ({sys.executable})')
    except Exception:
        pass
    try:
        _log(f'  Platform:   {sys.platform}')
    except Exception:
        pass
    try:
        _log(f'  CWD:        {os.getcwd()}')
    except Exception:
        pass
    try:
        _log(f'  Scripts:    {os.path.dirname(__file__)}')
    except Exception:
        pass
    try:
        eng_ver = ue.get_engine_version() if hasattr(ue, 'get_engine_version') else None
        _log(f'  UE version: {eng_ver}')
    except Exception as e:
        _log(f'  UE version: <err: {e}>')
    try:
        w = get_world()
        _log(f'  World:      {w.get_name() if w else "None"}')
        if w is not None:
            try:
                actors = w.all_actors()
                _log(f'  Actors in world at start: {len(actors)}')
            except Exception:
                pass
    except Exception as e:
        _log(f'  World:      <err: {e}>')


# Prerequisites check — printed at top of test_spawn_all()

def _check_prerequisites():
    """
    Check which assets / plugins / tools are available and log the status.
    Nothing is blocked — this is informational only so you know what to set up.
    """
    _log('')
    _log('=== Prerequisites ===')

    checks = [
        # (label, check_fn, setup_note)
        ('Material M_VideoTexture_Video',
         lambda: bool(ue.load_object(ue.find_class('Material'),
                                     '/Game/Movies/M_VideoTexture_Video')),
         'Material already exists at /Game/Movies/M_VideoTexture_Video'),

        ('Material M_Icon',
         lambda: bool(ue.load_object(ue.find_class('Material'),
                                     '/Game/Materials/M_Icon')),
         'Create a material at /Game/Materials/M_Icon with a '
         'TextureSampleParameter2D named "Texture"'),

        ('Blueprint BP_Cell',
         lambda: bool(ue.load_object(ue.find_class('Blueprint'),
                                     '/Game/Blueprints/Assets/BP_Cell')),
         'Requires Text3D plugin + BP_Cell Blueprint with Text3DComponent'),

        # BP_Icon, BP_SoundSphere, BP_SysMon, BP_PyCamera now use dynamic
        # PyActor spawning — no Blueprint needed.

        ('Blueprint BP_CesiumEarth',
         lambda: bool(ue.load_object(ue.find_class('Blueprint'),
                                     '/Game/Blueprints/Assets/BP_CesiumEarth')),
         'Requires Cesium for Unreal plugin + BP_CesiumEarth Blueprint'),

        ('Plugin glTFRuntime',
         lambda: ue.find_class('glTFRuntimeAssetActor') is not None,
         'Enable glTFRuntime in Starcel9.uproject and rebuild — '
         'test_glb_object_runtime needs it'),

        ('EverythingAPI DLL',
         lambda: _check_everything_dll(),
         'Install Everything (Voidtools), run it, ensure Everything64.dll '
         'is in Scripts/ or on PATH'),

        ('PIL / Pillow',
         lambda: __import__('PIL') is not None,
         'pip install Pillow'),

        ('ffmpeg on PATH',
         lambda: _check_ffmpeg(),
         'Install ffmpeg and add to system PATH (for video conversion)'),
    ]

    needs_setup = []
    for label, check_fn, note in checks:
        try:
            ok = check_fn()
        except Exception:
            ok = False
        status = 'OK  ' if ok else 'MISSING'
        _log(f'  [{status}] {label}')
        if not ok:
            needs_setup.append((label, note))

    if needs_setup:
        _log('')
        _log('--- Setup needed for failing tests ---')
        for label, note in needs_setup:
            _log(f'  {label}:')
            _log(f'    {note}')
    else:
        _log('  All prerequisites met.')
    _log('')


def _check_everything_dll():
    candidates = [
        'Everything64.dll',
        os.path.join(os.path.dirname(os.path.abspath(__file__)), 'system_search', 'Everything64.dll'),
        r'C:\Program Files\Everything\Everything64.dll',
        r'C:\Program Files (x86)\Everything\Everything64.dll',
    ]
    import ctypes
    for path in candidates:
        try:
            ctypes.WinDLL(path)
            return True
        except Exception:
            continue
    return False


def _check_ffmpeg():
    import subprocess
    try:
        subprocess.run(['ffmpeg', '-version'],
                       capture_output=True, timeout=5,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return True
    except Exception:
        return False


# Individual test functions

# Each function returns a dict { test_name: {'ok': bool, 'actor': ...} }
# Actors are kept in the returned dict so Python holds references (prevent GC).

# Per-test Y-span registry (UU along Y).  test_spawn_all() walks this list
# in order and assigns each chosen test a base_y = (running cursor), so a
# subset like tests=['cameras','earth'] is packed sequentially from Y=0
# rather than leaving big gaps.  Each test_* function takes a base_y kwarg
# and lays its own actors out within that band.
#
# Spans are sized with a buffer so even when adjacent tests have content
# that auto-sizes wider than expected (e.g. file_explorer's Name column
# holding long file paths) they don't bleed into the next band.
_TEST_Y_SPAN = {
    'test_primitives':     1500,   # 5 shapes × 200 stride (0..800) + ~100 actor + buffer
    'test_zoom_plot':       700,   # one 300 UU frame at +300
    'test_image':          1000,   # 2 spawns at 0 and +400 (image planes are Y-thin)
    'test_video':          1000,   # 1 spawn at +400
    'test_sound':           800,   # 2 spheres at 0 and +200
    'test_cameras':        4500,   # 8 presets × 500 (0..3500) + cube + buffer
    'test_earth':          1500,   # 2 presets × 500 (earths scaled to ~1 UU)
    'test_system_monitor': 2800,   # multi-line Text3D — long stat lines extend far +Y
    'test_table':          1800,   # basic 3-row at 0 + formula 8-row at +400 (~1200 actual)
    'test_desktop_icons':  1500,   # 3-col grid × 150 spacing (~450 actual)
    'test_desktop_icons_cylinder': 1000,  # D=600 cylinder centered at base_y+350 → Y in [+50,+650]
    'test_icon':            800,   # single sphere
    'test_exe_icon':        800,   # single sphere
    'test_nd_table':       6600,   # 5 rows by measured size, ~5900
    'test_nd_table_text':  4500,   # widest of the 5 tables ~3300
    'test_nd_table_spread': 8000,  # 6 spreads, 300..7530
    'test_plot':           4500,   # 7 plots × 600 stride (each plot ~502 UU wide)
    'test_math_examples':  7500,   # 10 × 600 grid + a wide row (see _MATH_WIDE_Y)
    'test_swaptube':       5400,   # 9 plots × 600 stride, each 400 wide
    'test_manim':          3000,   # 4 columns × 700 stride, each 570 wide + its sphere
    'test_latex':          3000,   # 3 columns x 1000 (5 rows each)
    'test_entity':         1600,   # 6 entities, 2 m apart from +1 m, duck at +10 m
    'test_change_background': 200, # nothing spawned, the sky changes
    'test_camera_settings': 2600,  # the camera settings table, columns along +Y
    'test_coroutines':    14000,   # 8 demos, ~1450 each + 250 gaps (demos.total_width)
    'test_ga_graph':       8000,   # 13 graphs, 600 stride from +300, each +-200 (+-400 at scale=2) -> +7700
    'test_note_graph':     3000,   # vault graph centred at +1500, 95% of notes within 1200
    'test_file_explorer':  3500,   # 21 rows × 120 cell_spacing = 2520 actual
    'test_3d_table_resize': 2000,  # 3x3x3 cells (~300) + axis labels can extend past 1000
    'test_3d_table_5x5x5': 2600,   # 5 × 400 UU cells (~2000) + axis labels
    'test_3d_object':       800,   # single GLB-loaded duck mesh
    'test_glb_object_runtime': 800, # same Duck.glb via glTFRuntime (runtime parse)
    'test_text3d_pyactor': 1000,   # one BP_Cell text actor (~500 wide) + buffer
    'test_text3d_executor':1000,   # one BP_Cell text actor (~500 wide) + buffer
    'test_gizmo':           800,   # cylinder + handles ±200 from center
    'test_text3d_click':    600,   # one BP_Cell text actor (~500 wide) + buffer
}

# Text3D label naming each test's Y band.  Placed at the start of the band,
# raised above the test's own actors.  Kept here so Python holds references.
_TEST_LABEL_Z = 2000
_TEST_LABEL_SCALE = 2.0
_TEST_LABELS = []


def _actor_counts():
    """Counter of world actors by class name, or None if unavailable."""
    try:
        import collections
        counts = collections.Counter()
        for a in get_world().all_actors():
            try:
                counts[a.get_class().get_name()] += 1
            except Exception:
                counts['?'] += 1
        return counts
    except Exception:
        return None


def _spawn_test_label(fn_name, base_y):
    """Spawn a Text3D reading *fn_name* over the test's band at *base_y*."""
    try:
        from ue_spawn import spawn_text3d
        s = _TEST_LABEL_SCALE
        actor = spawn_text3d(text=fn_name,
                             location=FVector(0, base_y, _TEST_LABEL_Z),
                             scale=FVector(s, s, s),
                             generate_overlap_events=False,
                             enable_collision=False)
        if actor is not None:
            _TEST_LABELS.append(actor)
    except Exception as e:
        _log_exception(f'{fn_name} label', e)


_GOOGLE_DRIVE_EXE = r"C:\Users\nicho\Downloads\GoogleDriveSetup.exe"
_BIG_BAD_JOHN_FLAC = r"C:\Users\nicho\Downloads\Big Bad John\Big Bad John.flac"
_DUCK_GLB = os.path.join(
    os.path.abspath(ue.get_content_dir()), 'Models', 'Duck.glb')


def _find_test_image():
    """Find any image for test sizing — Feedback Hub screenshot, Desktop PNG, or generate one."""
    fb_root = os.path.expandvars(
        r'%LOCALAPPDATA%\Packages\Microsoft.WindowsFeedbackHub_8wekyb3d8bbwe'
        r'\LocalState')
    if os.path.isdir(fb_root):
        try:
            for sub in os.listdir(fb_root):
                cand = os.path.join(fb_root, sub, 'Capture0.png')
                if os.path.exists(cand):
                    return cand
        except Exception:
            pass
    try:
        for f in os.listdir(DESKTOP):
            if f.lower().endswith('.png') and not f.startswith('_test_spawn'):
                return os.path.join(DESKTOP, f)
    except Exception:
        pass
    # Generate a small test image
    try:
        from PIL import Image as PILImage
        path = os.path.join(DESKTOP, '_test_spawn_video.png')
        PILImage.new('RGB', (320, 180), color=(30, 30, 30)).save(path)
        return path
    except Exception:
        return None


def test_primitives(base_y=0):
    """Spawn all 5 primitive shapes along Y, starting at *base_y*."""
    from ue_spawn import spawn_primitive
    results = {}
    shapes = ['cube', 'sphere', 'cylinder', 'cone', 'plane']
    for i, shape in enumerate(shapes):
        loc = FVector(0, base_y + i * 200, 100)
        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_primitive(shape, location=loc)
        except Exception as e:
            _log_exception(f'primitive_{shape}', e)
        elapsed = time.monotonic() - t0
        results.update(_result(f'primitive_{shape}', actor, elapsed=elapsed))
    return results


def test_image(base_y=0):
    """
    Spawn from a test image and verify cube matches image pixel dimensions.
    Lays out two spawns at base_y and base_y+400 along Y.

    Priority order for the test image:
      1. User-specified Feedback Hub screenshot
         (C:\\Users\\...\\WindowsFeedbackHub\\LocalState\\{...}\\Capture0.png)
      2. Any PNG on the Desktop
      3. Freshly created 320×180 (16:9) PIL image so the non-uniform
         scale is visually obvious.
    """
    from ue_spawn import spawn_image
    results = {}

    # 1. find an image path
    img_path = None

    # (a) User-specified Feedback Hub screenshot
    fb_root = os.path.expandvars(
        r'%LOCALAPPDATA%\Packages\Microsoft.WindowsFeedbackHub_8wekyb3d8bbwe'
        r'\LocalState')
    if os.path.isdir(fb_root):
        try:
            for sub in os.listdir(fb_root):
                cand = os.path.join(fb_root, sub, 'Capture0.png')
                if os.path.exists(cand):
                    img_path = cand
                    _log(f'  image_valid: using Feedback Hub screenshot {cand}')
                    break
        except Exception:
            pass

    # (b) Any PNG on the Desktop
    if img_path is None:
        try:
            for f in os.listdir(DESKTOP):
                if f.lower().endswith('.png') and not f.startswith('_test_spawn'):
                    img_path = os.path.join(DESKTOP, f)
                    _log(f'  image_valid: using Desktop PNG {img_path}')
                    break
        except Exception:
            pass

    # (c) Generate a 320x180 (16:9) test image so the rectangle shape is
    #     obvious if the scaling works.
    if img_path is None:
        img_path = os.path.join(DESKTOP, '_test_spawn_img.png')
        try:
            from PIL import Image as PILImage, ImageDraw
            img = PILImage.new('RGB', (320, 180), color=(30, 30, 30))
            d = ImageDraw.Draw(img)
            # red border so we can see the aspect ratio instantly in-world
            d.rectangle([0, 0, 319, 179],      outline=(255, 0, 0), width=6)
            d.rectangle([20, 20, 299, 159],    outline=(0, 255, 0), width=3)
            d.line([(0, 0), (319, 179)],       fill=(0, 180, 255), width=2)
            d.line([(0, 179), (319, 0)],       fill=(0, 180, 255), width=2)
            img.save(img_path)
            _log(f'  image_valid: generated 320x180 test image {img_path}')
        except Exception as e:
            results.update(_skip('image_valid', f'PIL unavailable: {e}'))
            img_path = None

    # 2. log expected cube dimensions
    if img_path and os.path.exists(img_path):
        try:
            from PIL import Image as PILImage
            with PILImage.open(img_path) as probe:
                pw, ph = probe.width, probe.height
            # spawn_image default scale: FVector(w/100, 0.05, h/100)
            # cube is 100 UU per side, so final size = (w, 5, h) UU
            _log(f'  image_valid: src pixels = {pw}×{ph}  '
                 f'→ expected world = {pw}×5×{ph} UU  '
                 f'(scale={pw/100:.2f}, 0.05, {ph/100:.2f})')
        except Exception as e:
            _log(f'  image_valid: could not probe size: {e}')

        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_image(img_path, location=FVector(0, base_y, 100))
            if actor is not None:
                # Verify the scale UE actually applied
                try:
                    s = actor.get_actor_scale()
                    _log(f'  image_valid: actor scale = '
                         f'({s.x:.3f}, {s.y:.3f}, {s.z:.3f})')
                except Exception as e:
                    _log(f'  image_valid: could not read actor scale: {e}')
        except Exception as e:
            _log_exception('image_valid', e)
        results.update(_result('image_valid', actor,
                               elapsed=time.monotonic() - t0))

    # 3. invalid path — None is the correct result
    bad = None
    t0 = time.monotonic()
    try:
        bad = spawn_image('C:/nonexistent_path/bad.png',
                          location=FVector(0, base_y + 400, 100))
    except Exception:
        pass
    elapsed = time.monotonic() - t0
    results['image_invalid_path'] = {'ok': bad is None, 'actor': bad,
                                     'elapsed': elapsed}
    _log(f'  elapsed: {elapsed:.3f}s')
    _log(f'[{"PASS" if bad is None else "FAIL"}] image_invalid_path')
    return results


def test_video(base_y=0):
    """
    Spawn the loading_screen.mp4 as a vertical picture-frame video plane
    using MP_VideoTexture_Video_Mat, plus run the legacy Desktop-MP4 scan.
    """
    from ue_spawn import spawn_video
    results = {}

    # video cube: plays loading_screen.mp4 via MediaPlayer
    loading_mp4 = (r'C:\Users\nicho\Documents\Unreal Projects\Starcel9\Content\Movies\loading_screen.mp4')
    if os.path.exists(loading_mp4):
        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_video(
                loading_mp4,
                location=FVector(0, base_y + 400, 100),
            )
        except Exception as e:
            _log_exception('video_cube', e)
        results.update(_result('video_cube', actor,
                               extra='cube playing loading_screen.mp4',
                               elapsed=time.monotonic() - t0))
    else:
        results.update(_skip('video_cube', f'not found: {loading_mp4}'))

    return results


def test_sound(base_y=0):
    """Exercise ue_spawn.spawn_sound with a filesystem audio file, in both
    world-playback and actor-hosted modes."""
    from ue_spawn import spawn_sound
    results = {}

    if os.path.isfile(_BIG_BAD_JOHN_FLAC):
        sw = None
        t0 = time.monotonic()
        try:
            sw = spawn_sound(_BIG_BAD_JOHN_FLAC,
                             location=FVector(0, base_y, 100))
        except Exception as e:
            _log_exception('sound_file_flac', e)
        results.update(_result('sound_file_flac', sw,
                               inputs={'path': _BIG_BAD_JOHN_FLAC},
                               extra='decoded via ffmpeg -> SoundWaveProcedural',
                               elapsed=time.monotonic() - t0))

        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_sound(_BIG_BAD_JOHN_FLAC,
                                location=FVector(0, base_y + 200, 100),
                                as_actor=True)
        except Exception as e:
            _log_exception('sound_file_flac_as_actor', e)
        results.update(_result('sound_file_flac_as_actor', actor,
                               inputs={'path': _BIG_BAD_JOHN_FLAC,
                                       'as_actor': True},
                               extra='click sphere to play (SoundSphere host)',
                               elapsed=time.monotonic() - t0))
    else:
        results.update(_skip('sound_file_flac',
                             f'not found: {_BIG_BAD_JOHN_FLAC}'))
        results.update(_skip('sound_file_flac_as_actor',
                             f'not found: {_BIG_BAD_JOHN_FLAC}'))
    return results


def test_cameras(base_y=0):
    """Spawn each camera preset along Y. Click a cube to replace the drone's
    first-person camera with it (you keep flying the drone); click the same
    one again to get the drone's own camera back."""
    from ue_spawn import spawn_camera_actor, CAMERA_PRESETS
    results = {}
    for i, preset_name in enumerate(CAMERA_PRESETS):
        loc = FVector(0, base_y + i * 500, 300)
        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_camera_actor(location=loc, camera_type=preset_name)
        except Exception as e:
            _log_exception(f'camera_{preset_name}', e)
        results.update(_result(f'camera_{preset_name}', actor,
                               elapsed=time.monotonic() - t0))
    return results


def test_earth(base_y=0):
    """Spawn Cesium Earth with satellite and night presets."""
    from ue_spawn import spawn_earth
    results = {}
    for i, preset in enumerate(['satellite', 'night']):
        loc = FVector(0, base_y + i * 500, 0)
        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_earth(location=loc, preset=preset,
                                scale=FVector(0.00001, 0.00001, 0.00001))
        except Exception as e:
            _log_exception(f'earth_{preset}', e)
        results.update(_result(f'earth_{preset}', actor,
                               elapsed=time.monotonic() - t0))
    return results


def test_system_monitor(base_y=0):
    """Spawn a PyActorSysmon dynamically (no Blueprint placeholder).

    Spawned at Z=2500 because the Text3D component renders multi-line stats
    output, with each new line stepping down in -Z; lower spawn heights
    left most rows near the floor or occluded by other test geometry.
    """
    from ue_spawn import spawn_system_monitor
    actor = None
    t0 = time.monotonic()
    try:
        actor = spawn_system_monitor(location=FVector(0, base_y, 2500))
    except Exception as e:
        _log_exception('system_monitor', e)
    return _result('system_monitor', actor, elapsed=time.monotonic() - t0)


def test_table(base_y=0):
    """Spawn two nd_tables: a basic 3×4 file listing and an advanced formula
    spreadsheet that exercises in-cell Python, spreadsheet labels (A–C, AA, AB),
    named cells, and cross-cell dependencies."""
    from ue_spawn import spawn_table
    results = {}

    # Basic table (unchanged)
    renderer = None
    t0 = time.monotonic()
    try:
        from ue_math.nd_table.ndtable import Table
        t = Table(shape=(3, 4))
        t[(0, 0)] = 'Name';    t[(0, 1)] = 'Size';    t[(0, 2)] = 'Date';    t[(0, 3)] = 'Type'
        t[(1, 0)] = 'file.py'; t[(1, 1)] = '10 KB';   t[(1, 2)] = '2024-01'; t[(1, 3)] = '.py'
        t[(2, 0)] = 'readme';  t[(2, 1)] = '1 KB';    t[(2, 2)] = '2024-01'; t[(2, 3)] = '.md'
        renderer = spawn_table(t, location=FVector(0, base_y, 500))
    except Exception as e:
        _log_exception('table', e)
    n_cells = len(renderer.cell_actors) if renderer and hasattr(renderer, 'cell_actors') else 0
    results.update(_result('table', renderer, extra=f'{n_cells} cells',
                           elapsed=time.monotonic() - t0))

    # Advanced formula spreadsheet
    #  Uses spreadsheet labels A–C and extended AA, AB.
    #  Row 0: headers
    #  Rows 1-5: numeric data + formulas referencing other cells
    adv_renderer = None
    t0 = time.monotonic()
    try:
        from ue_math.nd_table.ndtable import Table
        adv = Table(shape=(8, 28), lazy_eval=True)  # 8 rows, 28 cols (A..AB)

        # Headers in row 0
        adv['A1'] = 'Item'
        adv['B1'] = 'Qty'
        adv['C1'] = 'Price'
        # Column D = total per row (Qty * Price)
        adv[(0, 3)] = 'Total'
        # Column E = running sum
        adv[(0, 4)] = 'RunSum'
        # Extended label columns
        adv[(0, 26)] = 'AA:Sum'     # col 26 = AA
        adv[(0, 27)] = 'AB:Avg'     # col 27 = AB

        # Data rows  (A=0, B=1, C=2)
        items = [
            ('Widget',   5,  12.50),
            ('Gadget',   3,  27.00),
            ('Bracket', 10,   4.75),
            ('Washer',  50,   0.30),
            ('Bolt',    20,   1.10),
        ]
        for i, (name, qty, price) in enumerate(items, start=2):
            row = i - 1   # row index (0-based)
            adv[(row, 0)] = name
            adv[(row, 1)] = qty
            adv[(row, 2)] = price
            # D = Qty * Price  (formula using spreadsheet labels)
            adv[(row, 3)] = f'=B{i} * C{i}'

        # Running sum in column E  (cumulative formula chain)
        adv[(1, 4)] = '=D2'
        for i in range(3, 7):
            adv[(i - 1, 4)] = f'=E{i - 1} + D{i}'

        # Named cell for grand total
        try:
            adv.name_cell('E6', 'grand_total')
        except Exception:
            pass

        # AA column (col 26): sum of all totals via formula
        adv[(1, 26)] = '=D2 + D3 + D4 + D5 + D6'
        # AB column (col 27): average using Python math in formula
        adv[(1, 27)] = '=(D2 + D3 + D4 + D5 + D6) / 5'

        # Row 7: summary using math functions (use builtins explicitly)
        adv[(6, 0)] = 'sqrt(sum)'
        adv[(6, 3)] = '=math.sqrt(D2 + D3 + D4 + D5 + D6)'
        adv[(6, 4)] = '=max(D2, D3, D4, D5, D6)'

        # Force evaluation to verify formulas work
        formula_ok = True
        try:
            val_d2 = adv['D2']  # should be 5 * 12.50 = 62.50
            val_aa = adv[(1, 26)]  # sum
            val_ab = adv[(1, 27)]  # average
            _log(f'  adv_table formulas: D2={val_d2}, AA2={val_aa}, AB2={val_ab}')
        except Exception as e:
            _log(f'  adv_table formula eval failed: {e}')
            formula_ok = False

        adv_renderer = spawn_table(
            adv, location=FVector(500, base_y + 400, 500))
        if formula_ok:
            _log(f'  adv_table: formulas evaluated successfully')
    except Exception as e:
        _log_exception('adv_table', e)

    n_adv = len(adv_renderer.cell_actors) if adv_renderer and hasattr(adv_renderer, 'cell_actors') else 0
    results.update(_result('table_formulas', adv_renderer,
                           extra=f'{n_adv} cells, labels A-C + AA + AB',
                           elapsed=time.monotonic() - t0))

    return results


def test_desktop_icons(base_y=0):
    """Spawn first 5 desktop shell icons as BP_Icon actors."""
    from ue_spawn import spawn_desktop_icons
    actors = []
    t0 = time.monotonic()
    try:
        actors = spawn_desktop_icons(
            location=FVector(0, base_y, 100),
            max_icons=5,
        )
    except Exception as e:
        _log_exception('desktop_icons', e)

    first = actors[0] if actors else None
    return _result('desktop_icons', first, extra=f'{len(actors)} spawned',
                   elapsed=time.monotonic() - t0)


def _cylinder_point_cloud(diameter, height, n_points,
                          center_z=False, seed=None):
    """Uniform random point cloud inside a Z-axis cylinder.

    Cross-section uniformity needs r = R*sqrt(u) (not R*u — that biases
    toward the axis). Returns a list of (x, y, z) tuples in cylinder-local
    coords; the caller adds the world-space offset.
    """
    import numpy as np
    rng = np.random.default_rng(seed)
    R = diameter / 2.0
    r = R * np.sqrt(rng.random(n_points))
    theta = rng.uniform(0.0, 2.0 * np.pi, n_points)
    x = r * np.cos(theta)
    y = r * np.sin(theta)
    if center_z:
        z = rng.uniform(-height / 2.0, height / 2.0, n_points)
    else:
        z = rng.uniform(0.0, height, n_points)
    return list(zip(x.tolist(), y.tolist(), z.tolist()))


def test_desktop_icons_cylinder(base_y=0):
    """Spawn desktop icons positioned in a uniform cylindrical point cloud.

    UE scaling notes:
      • Icons are ~150 UU spheres (BP_Icon default), so a 600 UU diameter
        gives ~4 icon-widths across — enough to read as a column, not a
        wall. Height 1500 UU (~15 m) makes the cylinder visibly taller
        than wide.
      • 20 points in a ~4.2e8 UU³ volume → ~270 UU mean nearest-neighbour
        spacing, comfortably more than icon diameter.
      • Cylinder axis sits at (X=0, Y=base_y+350, Z=200+H/2) so the whole
        cloud fits inside the test's allocated Y band [base_y, base_y+1000]
        and Z stays clear of the ground.
    """
    from system_tools.icon_to_image import get_folder_icons
    from ue_spawn import spawn_icon

    DIAMETER = 600.0
    HEIGHT   = 1500.0
    N_POINTS = 20
    Z_BASE   = 200.0
    Y_CENTER = base_y + 350.0
    SEED     = 42

    actors = []
    t0 = time.monotonic()
    folder = os.path.join(os.path.expanduser('~'), 'Desktop')
    try:
        icons = get_folder_icons(folder)
    except Exception as e:
        _log_exception('desktop_icons_cylinder.scan', e)
        icons = {}

    paths = list(icons.items())[:N_POINTS]
    if not paths:
        _log(f'  desktop_icons_cylinder: no icons found in "{folder}"')
        return _result('desktop_icons_cylinder', None,
                       extra='0 icons (empty folder)',
                       elapsed=time.monotonic() - t0)

    try:
        cloud = _cylinder_point_cloud(
            diameter=DIAMETER, height=HEIGHT,
            n_points=len(paths), seed=SEED)
    except Exception as e:
        _log_exception('desktop_icons_cylinder.cloud', e)
        return _result('desktop_icons_cylinder', None,
                       extra='cloud generation failed',
                       elapsed=time.monotonic() - t0)

    for (path, pil_img), (cx, cy, cz) in zip(paths, cloud):
        loc = FVector(cx, Y_CENTER + cy, Z_BASE + cz)
        try:
            actor = spawn_icon(pil_img, location=loc, source_path=path)
            if actor:
                actors.append(actor)
        except Exception as e:
            ue.log_warning(
                f'desktop_icons_cylinder: spawn_icon failed for "{path}": {e}')

    first = actors[0] if actors else None
    return _result(
        'desktop_icons_cylinder', first,
        extra=f'{len(actors)} spawned in D={DIAMETER:.0f}/H={HEIGHT:.0f} cylinder',
        elapsed=time.monotonic() - t0)


def test_icon(base_y=0):
    """Spawn a BP_Icon from a plain PIL image."""
    from ue_spawn import spawn_icon
    actor = None
    t0 = time.monotonic()
    try:
        from PIL import Image as PILImage
        img = PILImage.new('RGBA', (256, 256), (0, 200, 50, 255))
        actor = spawn_icon(img, location=FVector(0, base_y, 100))
        if actor:
            try:
                actor.get_actor_component('Sphere').SetSimulatePhysics(True)
            except Exception as phys_e:
                _log(f'  icon physics: {phys_e}')
    except Exception as e:
        _log_exception('icon_from_pil', e)
    return _result('icon_from_pil', actor, elapsed=time.monotonic() - t0)


def test_exe_icon(base_y=0):
    """Spawn a BP_Icon from GoogleDriveSetup.exe (shell icon + clickable source_path).

    Uses ue_spawn.spawn_icon_from_path, which wraps extract_icon + spawn_icon
    and attaches the .exe path so pyactor_icon.IconSphere.on_clicked can open
    it in Chrome.
    """
    from ue_spawn import spawn_icon_from_path
    actor = None
    t0 = time.monotonic()
    try:
        actor = spawn_icon_from_path(
            _GOOGLE_DRIVE_EXE,
            location=FVector(0, base_y, 400))
    except Exception as e:
        _log_exception('exe_icon', e)
    return _result('exe_icon', actor, elapsed=time.monotonic() - t0)


# File explorer test — Spawns a FileExplorer PyActor that builds a
# Name/Size/Date/Type table and a leftmost column of BP_Icons.  BP_Icon's
# IconSphere handles clicks (opens the file with the OS default handler —
# Windows Explorer behavior).

def test_file_explorer(base_y=0):
    """Spawn a FileExplorer PyActor populated via EverythingAPI.

    Spawned at Z=1500 because the wall_table renderer steps each row down
    in -Z; in practice Everything returns ~5-10 files for the default folder
    (~1200 UU tall), so the table sits comfortably above ground. With the
    full MAX_FILES=20 the lowest rows can clip the floor — acceptable
    tradeoff for keeping the visible top close to other tests' altitude.

    Requires Everything (Voidtools) running and Everything64.dll reachable.
    PASS = PyActor spawned; table + icons are rendered asynchronously in
    the component's begin_play and logged to UE output."""
    from ue_spawn import spawn_file_explorer
    actor = None
    t0 = time.monotonic()
    try:
        actor = spawn_file_explorer(
            location=FVector(0, base_y, 1500),
            initial_path=os.path.dirname(
                os.path.abspath(ue.get_content_dir())))
    except Exception as e:
        _log_exception('file_explorer', e)
    return _result('file_explorer', actor,
                   extra='needs Everything daemon + Everything64.dll',
                   elapsed=time.monotonic() - t0)


def test_nd_table(base_y=0):
    """Spawn the comprehensive nD table grid (2D through 6D, including
    negative indices, tabs/newlines and callable cells)."""
    from ue_spawn import spawn_nd_table
    renderers = []
    t0 = time.monotonic()
    try:
        renderers = spawn_nd_table(location=FVector(0, base_y, 700),
                                   cube_cells=True)
    except Exception as e:
        _log_exception('nd_table', e)
    ok = bool(renderers) and all(r.cell_actors and r.gridline_actors
                                 for r in renderers)
    overlaps = 0
    boxes = [r.get_bounds() for r in renderers] if ok else []
    for i, (lo, hi) in enumerate(boxes):
        for lo2, hi2 in boxes[:i]:
            overlaps += (lo.x < hi2.x and lo2.x < hi.x and
                         lo.y < hi2.y and lo2.y < hi.y and
                         lo.z < hi2.z and lo2.z < hi.z)
    n_cells = sum(len(r.cell_actors) for r in renderers)
    n_lines = sum(r.gridline_count for r in renderers)
    errors = []     # cells showing #ERROR
    for r in renderers:
        for idx in r._last_table.cells:
            try:
                r._last_table[idx]
            except Exception as e:
                errors.append(f'{r._last_table.ndim}D cell {idx}: {e}')
    return _result('nd_table', renderers if ok and not overlaps and not errors else None,
                   extra='; '.join(errors + [
                       f'{len(renderers)} tables, {n_cells} cells, '
                       f'{n_lines} gridlines, {overlaps} overlaps']),
                   elapsed=time.monotonic() - t0)


def test_nd_table_text(base_y=0):
    """Spawn nd_table's text sizing example: tabs, newlines, long text."""
    renderers = []
    t0 = time.monotonic()
    try:
        from ue_math.nd_table import example_text_sizing_test
        renderers = example_text_sizing_test(FVector(0, base_y + 200, 900))
    except Exception as e:
        _log_exception('nd_table_text', e)
    ok = bool(renderers) and all(r.cell_actors for r in renderers)
    n_cells = sum(len(r.cell_actors) for r in renderers)
    return _result('nd_table_text', renderers if ok else None,
                   extra=f'{len(renderers)} tables, {n_cells} cells',
                   elapsed=time.monotonic() - t0)


def test_nd_table_spread(base_y=0):
    """Spawn the spread_engine examples side by side along Y.

    Each copy of the table is drawn as its one filled cell. A spread's x, y are
    drawn along +Y, +Z and scaled until no two copies overlap.
    """
    from ue_spawn import spawn_table
    from ue_math.nd_table.spread_engine import spread_examples

    results = {}
    left = base_y + 300
    for name, copies in spread_examples():
        renderers, problems = [], []
        t0 = time.monotonic()
        pts = [(float(p[0]), float(p[1])) for _, p in copies]
        nearest = min(math.hypot(a[0] - b[0], a[1] - b[1])
                      for i, a in enumerate(pts) for b in pts[:i])
        scale = 160.0 / nearest          # a (cube) cell is about 114 UU
        min_x, min_y = (min(p[k] for p in pts) for k in (0, 1))
        for (table, _), (x, y) in zip(copies, pts):
            try:
                r = spawn_table(table, render_gridlines=False, cube_cells=True,
                                location=FVector(0, left + (x - min_x) * scale,
                                                 300 + (y - min_y) * scale))
                if not r.cell_actors:
                    problems.append('a copy spawned no cells')
                renderers.append(r)
            except Exception as e:
                _log_exception(f'nd_spread_{name}', e)
                problems.append(repr(e))
        left += (max(p[0] for p in pts) - min_x) * scale + 400
        results.update(_result(
            f'nd_spread_{name}', None if problems else renderers,
            extra='; '.join(problems) or f'{len(renderers)} copies',
            elapsed=time.monotonic() - t0))
    return results


# 3D resizable table test
# Uses spawn_table_actor so the renderer's gridline resize controller is
# ticked by a PyActor — LMB-drag on any gridline resizes that row (axis 0),
# column (axis 1), or layer (axis 2).

def test_3d_table_resize(base_y=0):
    """Spawn a 3x3x3 resizable table for trying out row/col/layer drag-resize.

    Hover a gridline, then LMB-drag to resize the adjacent row (axis 0),
    column (axis 1), or layer (axis 2). The cursor changes to
    ResizeUpDown / ResizeLeftRight / CardinalCross to indicate the axis.
    """
    from ue_spawn import spawn_table_actor
    actor = None
    t0 = time.monotonic()
    try:
        from ue_math.nd_table.ndtable import Table
        t = Table(shape=(3, 3, 3))
        for i in range(3):
            for j in range(3):
                for k in range(3):
                    t[i, j, k] = f'r{i}c{j}l{k}'
        actor = spawn_table_actor(
            t,
            location=FVector(0, base_y, 500),
            enable_resize=True,
        )
    except Exception as e:
        _log_exception('3d_table_resize', e)
    extra = 'drag gridlines: row/col/layer resize'
    try:
        if actor is not None:
            proxy = actor.get_py_proxy()
            if proxy is not None and proxy.renderer is not None:
                n_cells = len(proxy.renderer.cell_actors)
                n_lines = proxy.renderer.gridline_count
                extra = f'{n_cells} cells, {n_lines} gridlines (drag to resize row/col/layer)'
    except Exception:
        pass
    return _result('3d_table_resize', actor, extra=extra, elapsed=time.monotonic() - t0)


def test_3d_table_5x5x5(base_y=0):
    """Spawn a 5x5x5 resizable table with every row/col/layer forced to
    400 UU so the grid is a true cube (restored from the old
    test_text3d_click prototype). LMB-drag gridlines to resize.
    """
    from ue_spawn import spawn_table_actor
    CELL_SIZE = 400.0
    GRID_N = 5
    actor = None
    t0 = time.monotonic()
    try:
        from ue_math.nd_table.ndtable import Table
        t = Table(shape=(GRID_N, GRID_N, GRID_N))
        for i in range(GRID_N):
            for j in range(GRID_N):
                for k in range(GRID_N):
                    t[(i, j, k)] = f'r{i}c{j}l{k}'
        t[(0, 0, 0)] = 'Col A'; t[(0, 1, 0)] = 'Col B'; t[(0, 2, 0)] = 'Col C'
        t[(1, 0, 0)] = 'Hello'; t[(1, 1, 0)] = 'World'; t[(1, 2, 0)] = '123'
        t[(2, 0, 0)] = 'Click'; t[(2, 1, 0)] = 'Me';    t[(2, 2, 0)] = '!'
        actor = spawn_table_actor(
            t,
            location=FVector(0, base_y, 500),
            enable_resize=True,
        )
    except Exception as e:
        _log_exception('3d_table_5x5x5', e)
    extra = f'{GRID_N}x{GRID_N}x{GRID_N} @ {CELL_SIZE:.0f} UU'
    try:
        if actor is not None:
            proxy = actor.get_py_proxy()
            if proxy is not None and proxy.renderer is not None:
                for axis in (0, 1, 2):
                    for idx in range(GRID_N):
                        proxy.renderer.set_user_size(axis, idx, CELL_SIZE)
                proxy.renderer.recompute_layout()
                extra = (f'{len(proxy.renderer.cell_actors)} cells, '
                         f'{GRID_N}x{GRID_N}x{GRID_N} @ {CELL_SIZE:.0f} UU')
    except Exception as e:
        _log_exception('3d_table_5x5x5 sizing', e)
    return _result('3d_table_5x5x5', actor, extra=extra, elapsed=time.monotonic() - t0)


# Dynamic 3D object test — runtime GLB import via the GLTFImporter plugin
# (enabled in Starcel9.uproject), then StaticMeshActor + SetStaticMesh.
#
# Why not ue.import_asset(_DUCK_GLB, '/Game/Models')?  AssetTools' ImportAssets
# hardcodes bAutomated=false (UE 4.27 AssetTools.cpp:1298), so GLTFImportFactory
# pops a modal "glTF Import Options" SWindow during PIE.  In gameplay that
# dialog is invisible / unfocusable, so the import never completes and the
# duck never spawns.  Workaround: instantiate UGLTFImportFactory ourselves,
# attach a UAssetImportTask with bAutomated=True, then call
# factory_import_object — IsAutomatedImport() returns true and the modal is
# skipped (defaults: ImportScale=100, bGenerateLightmapUVs=false).
#
# Why not ue_spawn.spawn_obj?  spawn_obj routes GLB through trimesh → FBX →
# PyFbxFactory, but trimesh has no FBX exporter (its exchange formats are
# OBJ/PLY/STL/GLB/GLTF/DAE/3MF — no FBX), so that path returns None even
# with `pip install trimesh`.  The Blender fallback works only if Blender
# is on PATH.

def test_3d_object(base_y=0):
    """Spawn Content/Models/Duck.glb dynamically via the GLTFImporter plugin.

    Pipeline:
      1. ue.load_object('/Game/Models/Duck') if already imported.
      2. Otherwise: GLTFImportFactory + AssetImportTask(bAutomated=True) →
         factory_import_object — bypasses the modal options dialog that
         AssetTools.ImportAssets would otherwise show.
      3. world.actor_spawn(StaticMeshActor) + Mobility=Movable BEFORE
         SetStaticMesh (see feedback_movable_mobility memory).
    """
    from unreal_engine.classes import StaticMesh, StaticMeshActor
    from unreal_engine.enums import EComponentMobility

    if not os.path.isfile(_DUCK_GLB):
        return _skip('3d_object', f'not found: {_DUCK_GLB}')

    t0 = time.monotonic()
    dest_folder = '/Game/Models'
    # GLTFImportFactory writes the mesh under /Game/Models/Duck/<glTF mesh name>.
    # For Duck.glb the mesh name is "LOD3spShape" (prefixed "0_" by the factory).
    # Probe that path FIRST so re-runs hit the cached .uasset and skip the
    # 5-second distance-field rebuild that re-import triggers — and the
    # bare /Game/Models/Duck paths (which always miss for this glTF) never
    # get reached, eliminating their LogLinker miss warnings on every run.
    asset_candidates = [
        '/Game/Models/Duck/0_LOD3spShape',
        '/Game/Models/Duck',
        '/Game/Models/Duck/Duck',
    ]

    def _load_first():
        for p in asset_candidates:
            try:
                obj = ue.load_object(StaticMesh, p)
                if obj is not None:
                    return obj
            except Exception:
                continue
        return None

    def _scan_dest_for_static_mesh():
        """Scan dest_folder via AssetRegistry for any StaticMesh — used after
        factory_import_object returns the outer rather than the mesh itself."""
        try:
            from unreal_engine.classes import AssetRegistryHelpers
            registry = AssetRegistryHelpers.GetAssetRegistry()
        except Exception:
            return None
        assets = None
        for method in ('get_assets_by_path', 'GetAssetsByPath'):
            fn = getattr(registry, method, None)
            if fn is None:
                continue
            try:
                assets = fn(dest_folder, True)
                break
            except Exception:
                continue
        if not assets:
            return None
        for data in assets:
            try:
                loaded = data.get_asset() if hasattr(data, 'get_asset') else None
                if loaded is not None and _is_static_mesh(loaded):
                    return loaded
            except Exception:
                continue
        return None

    def _is_static_mesh(obj):
        try:
            return obj is not None and obj.get_class().get_name() == 'StaticMesh'
        except Exception:
            return False

    # Step 1: load if already imported.
    mesh = _load_first()

    # Step 2: import via UGLTFImportFactory with bAutomated=True so the
    # plugin's options dialog is skipped (see header comment).
    if mesh is None:
        try:
            factory_class = ue.find_class('GLTFImportFactory')
            task_class = ue.find_class('AssetImportTask')
            if factory_class is None or task_class is None:
                raise Exception(
                    'GLTFImportFactory / AssetImportTask class not found — '
                    'is the GLTFImporter plugin enabled in Starcel9.uproject?')
            factory = ue.new_object(factory_class)
            task = ue.new_object(task_class)
            task.bAutomated = True
            task.bReplaceExisting = True
            task.bSave = False
            task.Filename = _DUCK_GLB
            task.DestinationPath = dest_folder
            factory.AssetImportTask = task
            asset = factory.factory_import_object(_DUCK_GLB, dest_folder)
            if _is_static_mesh(asset):
                mesh = asset
            else:
                # factory_import_object can return the package's outer for
                # multi-mesh glTF; fall back to canonical asset paths, then
                # scan the dest folder for any StaticMesh.
                mesh = _load_first() or _scan_dest_for_static_mesh()
        except Exception as e:
            _log_exception('3d_object/factory_import', e)
            mesh = _load_first() or _scan_dest_for_static_mesh()

    if mesh is None:
        return _result('3d_object', None,
                       inputs={'path': _DUCK_GLB, 'dest': dest_folder},
                       extra='import failed — is GLTFImporter plugin enabled?',
                       elapsed=time.monotonic() - t0)

    # Step 3: spawn StaticMeshActor.  Mobility must be Movable BEFORE
    # SetStaticMesh on respawn (project memory: feedback_movable_mobility).
    actor = None
    try:
        world = get_world()
        actor = world.actor_spawn(StaticMeshActor)
        smc = actor.StaticMeshComponent
        smc.Mobility = EComponentMobility.Movable
        smc.SetStaticMesh(mesh)
        actor.set_actor_location(FVector(0, base_y, 100))
        actor.set_actor_scale(FVector(0.01, 0.01, 0.01))
    except Exception as e:
        _log_exception('3d_object/spawn', e)

    return _result('3d_object', actor,
                   inputs={'path': _DUCK_GLB, 'dest': dest_folder},
                   extra=f'mesh={mesh.get_name()} via GLTFImporter',
                   elapsed=time.monotonic() - t0)


# Same Duck.glb, different pipeline:
#   • test_3d_object         → editor-import path. UGLTFImportFactory +
#                              AssetImportTask(bAutomated=True) writes a
#                              .uasset to /Game/Models, then a StaticMeshActor
#                              points at it.
#   • test_glb_object_runtime → ue_spawn.spawn_gltf_runtime. Calls
#                              UglTFRuntimeFunctionLibrary::glTFLoadAssetFromFilename
#                              and spawns AglTFRuntimeAssetActor with Asset as
#                              an ExposeOnSpawn kwarg (must land before BeginPlay
#                              — that's where the plugin walks scenes/nodes to
#                              build the component tree). No .uasset on disk.

def test_glb_object_runtime(base_y=0):
    """Spawn Content/Models/Duck.glb at runtime via the glTFRuntime plugin.

    Side-by-side with test_3d_object so the duck shows up twice in the same
    suite — easy visual confirmation that both pipelines work and produce a
    matching mesh. The glTFRuntime version is the only one that survives in
    a packaged build (editor importers are stripped).
    """
    from ue_spawn import spawn_gltf_runtime

    if not os.path.isfile(_DUCK_GLB):
        return _skip('glb_object_runtime', f'not found: {_DUCK_GLB}')
    if ue.find_class('glTFRuntimeAssetActor') is None:
        return _skip(
            'glb_object_runtime',
            'glTFRuntime plugin not loaded — enable in Starcel9.uproject + rebuild')

    t0 = time.monotonic()
    actor = None
    try:
        actor = spawn_gltf_runtime(
            _DUCK_GLB,
            location=FVector(0, base_y, 100),
            scale=FVector(0.1, 0.1, 0.1))
    except Exception as e:
        _log_exception('glb_object_runtime/spawn', e)

    return _result('glb_object_runtime', actor,
                   inputs={'path': _DUCK_GLB, 'spawner': 'spawn_gltf_runtime'},
                   extra='via glTFRuntime plugin (runtime parse, no .uasset)',
                   elapsed=time.monotonic() - t0)


def test_text3d_executor(base_y=0):
    """Spawn a Ctrl+Enter Python executor Text3D.

    Exercises ue_spawn.spawn_text3d_executor — the convenience wrapper
    around spawn_text3d_pyactor that hardcodes the
    pyactor_text3d_executor.PyActorText3DExecutor proxy.

    Click the spawned text to focus it (requires test_text3d_click typing
    setup), edit the code, then press Ctrl+Enter to exec(). The default
    payload is a one-line ue.log call so a smoke test is visible in the
    Output Log.
    """
    from ue_spawn import spawn_text3d_executor
    actor = None
    t0 = time.monotonic()
    try:
        actor = spawn_text3d_executor(
            text='ue.log("hello from Ctrl+Enter")',
            location=FVector(0, base_y, 200),
        )
    except Exception as e:
        _log_exception('text3d_executor', e)

    child = None
    try:
        child = getattr(actor, 'text3d_actor', None) if actor else None
    except Exception:
        pass
    extra = (f'child={child.get_name()} (Ctrl+Enter to run)'
             if child else 'no child attached')
    return _result('text3d_executor', actor, extra=extra,
                   elapsed=time.monotonic() - t0)


def test_gizmo(uobject=None, input_manager=None, location=None, base_y=0):
    """
    Spawn the interactive transform gizmo (target cylinder + move arrows,
    rotate rings, scale handles, plane squares) and wire up drag interaction.
    Returns (target, handles, pyactor).

    Delegates to ue_spawn.spawn_gizmo so the GizmoController is hosted on a
    BP_PyActorEmpty (the canonical spawn_pyactor default). Omitting uobject
    /input_manager spawns the gizmo statically (no drag / no PyActor).
    """
    from ue_spawn import spawn_gizmo

    if location is None:
        # Z=250 keeps the scale handles (which extend ±175 UU around the
        # target) from sitting underground.
        location = FVector(0, base_y, 250)

    _log('--- test_gizmo ---')
    _log(f'Spawning gizmo target at {location}')

    t0 = time.monotonic()
    try:
        target, handles, pyactor = spawn_gizmo(
            location=location,
            uobject=uobject,
            input_manager=input_manager,
        )
    except Exception as e:
        _log(f'test_gizmo: spawn failed: {e}')
        _result('gizmo', None, extra=str(e),
                elapsed=time.monotonic() - t0)
        return None, None, None

    if handles is not None:
        _log(f'test_gizmo: spawned target + {len(handles)} handles')

    if uobject is not None and input_manager is not None:
        if pyactor is not None:
            _log('test_gizmo: GizmoController PyActor spawned + wired '
                 '(drag LMB on any handle)')
        else:
            _log('test_gizmo: GizmoController setup failed')
    else:
        _log('test_gizmo: WARNING — no uobject/input_manager; '
             'gizmo will be static (no drag). Pass self.uobject and '
             'self.input from Main.begin_play to enable interaction.')

    _result('gizmo', target,
            extra=f'{len(handles) if handles else 0} handles',
            elapsed=time.monotonic() - t0)
    return target, handles, pyactor


def test_plot(base_y=0):
    """
    Seven plot tests spread along Y from *base_y*. Each plot's x_range=(-π,π)
    × units_per_uu=80 makes it ~502 UU wide, so origins are stepped by 600
    and shifted by +260 so the leftmost edge of plot 0 sits at ~base_y
    (instead of bleeding −251 UU into the previous test's band):
      base_y +  260 — colormap surface, spheres
      base_y +  860 — colormap surface, sphere_lines
      base_y + 1460 — spherical ripple sphere_lines
      base_y + 2060 — 2D tan(x) curve
      base_y + 2660 — glb surface, colour function atan2(y,x)
      base_y + 3260 — heatmap
      base_y + 3860 — domain colouring of (z²-1)/(z²+1)

    The surfaces, heatmap and domain plot register with
    plot_color_controls.CONTROLS, so their colours can be changed live
    ([ ] C Backslash, or CONTROLS.set('sin(x)*y', 'plasma')).

    Uses spawn_plot() — a dynamic PyActorPlotter spawned via spawn_pyactor.
    Falls back to create_plotter() directly if spawn_plot errors out.
    """
    import math
    results = {}

    PLOT_HALF_WIDTH = 260   # ≈ π × units_per_uu (80) — covers ±251 UU plot extent
    PLOT_STRIDE     = 600   # one full plot width (~502) + small gutter

    variants = [
        dict(name='plot_spheres',        func='sin(x)+cos(y)',
             plot_type='surface',   mesh_mode='spheres',      orientation='ground_table',
             location=FVector(0, base_y + PLOT_HALF_WIDTH + 0 * PLOT_STRIDE, 0)),
        dict(name='plot_sphere_lines',   func='sin(x)+cos(y)',
             plot_type='surface',   mesh_mode='sphere_lines', orientation='ground_table',
             location=FVector(0, base_y + PLOT_HALF_WIDTH + 1 * PLOT_STRIDE, 0)),
        dict(name='plot_ripple_sphere_lines', func='sin(sqrt(x**2+y**2))',
             plot_type='surface',   mesh_mode='sphere_lines', orientation='ground_table',
             location=FVector(0, base_y + PLOT_HALF_WIDTH + 2 * PLOT_STRIDE, 0)),
        dict(name='plot_color_function', func='sin(x)+cos(y)',
             plot_type='surface',   mesh_mode='glb',          orientation='ground_table',
             location=FVector(0, base_y + PLOT_HALF_WIDTH + 4 * PLOT_STRIDE, 0),
             colormap='phase', color_function='angle'),
        dict(name='plot_heatmap',        func='sin(x)*cos(y)',
             plot_type='heatmap',   mesh_mode='glb',          orientation='ground_table',
             location=FVector(0, base_y + PLOT_HALF_WIDTH + 5 * PLOT_STRIDE, 0),
             colormap='inferno'),
    ]

    from ue_math.plot_color_controls import CONTROLS

    for v in variants:
        actor = None
        name = v['name']
        t0 = time.monotonic()

        # Primary path: PyActorPlotter via spawn_plot
        try:
            from ue_spawn import spawn_plot
            actor = spawn_plot(
                function_expr = v['func'],
                plot_type = v['plot_type'],
                orientation = v['orientation'],
                resolution = 32,
                location = v['location'],
                mesh_mode = v.get('mesh_mode', 'triangles'),
                colormap = v.get('colormap', 'viridis'),
                color_function = v.get('color_function'),
            )
            if actor is not None:
                CONTROLS.add(actor.get_py_proxy())
        except Exception as e:
            _log(f'  {name}: spawn_plot failed ({e}), trying direct plotter...')

        # fallback: create_plotter directly (debug=True shows mesh errors)
        if actor is None:
            try:
                from ue_math.ue_math_plotter import create_plotter
                p = create_plotter(
                    world = get_world(),
                    origin = v['location'],
                    x_range = (-3.14159, 3.14159),
                    y_range = (-3.14159, 3.14159),
                    z_range = (-2.0,  2.0),
                    units_per_uu = 80.0,
                    orientation = v['orientation'],
                    debug = True,
                )
                p.mesh_mode = v.get('mesh_mode', 'triangles')
                if 'point_mesh' in v:
                    p.point_mesh = v['point_mesh']
                p.labs(title=v['func'], x='x', y='y', z='z')
                p.grid(True, mode='3d')
                fn_expr = v['func']
                fn = lambda x, y, _e=fn_expr: float(eval(
                    compile(_e, '<test>', 'eval'), {"__builtins__": {}},
                    dict(sin=math.sin, cos=math.cos, sqrt=math.sqrt,
                         pi=math.pi, e=math.e, abs=abs, x=x, y=y)))
                cmap = v.get('colormap', 'viridis')
                if v['plot_type'] == 'heatmap':
                    p.heatmap(fn, resolution=32, colormap=cmap)
                elif v['plot_type'] == 'wireframe':
                    p.wireframe(fn, resolution=32)
                else:
                    p.colormap_surface(fn, resolution=32, colormap=cmap)
                p.show()
                if v.get('color_function'):
                    p.recolor(v['color_function'])
                CONTROLS.add(p)
                actor = p
            except Exception as e2:
                _log(f'  {name} direct plotter also failed: {e2}')

        results.update(_result(name, actor, elapsed=time.monotonic() - t0))

    # 2D curve: tan(x) with asymptote breaks
    plot_2d = None
    t0 = time.monotonic()
    try:
        from ue_math.ue_math_plotter import create_plotter

        def _tan_safe(x):
            """Return NaN near asymptotes so the curve breaks cleanly."""
            v = math.tan(x)
            if abs(v) > 5.0:
                return float('nan')
            return v

        p = create_plotter(
            world = get_world(),
            origin = FVector(0, base_y + PLOT_HALF_WIDTH + 3 * PLOT_STRIDE, 0),
            x_range = (-3.14159, 3.14159),
            y_range = (-5.0, 5.0),
            z_range = (-5.0, 5.0),
            units_per_uu = 80.0,
            orientation = 'wall_table',
            debug = True,
        )
        p.mesh_mode = 'glb'   # per-triangle actors would need ~90k for this curve
        p.labs(title='tan(x)', x='x', y='y')
        p.grid(True)
        p.plot(_tan_safe, n=256)
        p.show()
        if p.render_errors:
            raise RuntimeError('; '.join(p.render_errors))
        plot_2d = p
    except Exception as e:
        _log(f'  plot_tan_2d failed: {e}')
    results.update(_result('plot_tan_2d', plot_2d, extra='2D tan(x)',
                           elapsed=time.monotonic() - t0))

    # Domain colouring: hue = arg f, lightness = |f|
    domain = None
    t0 = time.monotonic()
    try:
        from ue_math.ue_math_plotter import create_plotter
        p = create_plotter(
            world = get_world(),
            origin = FVector(0, base_y + PLOT_HALF_WIDTH + 6 * PLOT_STRIDE, 250),
            x_range = (-3.0, 3.0),
            y_range = (-3.0, 3.0),
            z_range = (-3.0, 3.0),
            units_per_uu = 80.0,
            orientation = 'wall_graph',
        )
        p.domain_color(lambda z: (z**2 - 1) / (z**2 + 1), resolution=256)
        p.show()
        if p.render_errors:
            raise RuntimeError('; '.join(p.render_errors))
        CONTROLS.add(p)
        domain = p
    except Exception as e:
        _log(f'  plot_domain_color failed: {e}')
    results.update(_result('plot_domain_color', domain,
                           extra='(z^2-1)/(z^2+1)',
                           elapsed=time.monotonic() - t0))

    return results


# Math plotter examples: every test in ue_math_examples.py, spawned for real.
# Run standalone they are offline (world=None), so create_plotter is swapped
# for one that supplies the world, a grid slot and the batched 'glb' mesh
# mode. The default 'triangles' mode would need ~5.4 million actors here;
# 'glb' needs ~1,150.

_MATH_UU     = 40.0    # UU per math unit: a -5..5 plot is 400 UU wide
_MATH_STRIDE = 600     # grid cell size
_MATH_COLS   = 10
_MATH_WIDE_X = 3900    # row for the plots that overflow a grid cell
_MATH_WIDE_Y = {       # fn name -> Y offset (from measured extents)
    'test_explicit_2d': 1500,   # tan(x) reaches Y +-1462
    'test_debug_off':   3300,   # x**2 reaches Y +1000
    'test_spread_4d':   4700,
    'test_spread_5d':   5700,
    'test_ga_spread':   7100,
}


def test_math_examples(base_y=0):
    """Run every ue_math_examples test in the world, one plot per grid slot.

    A test passes if it raises nothing, its plotters report no render errors
    and every plotter spawned at least one actor. Plots with coloured
    surfaces or images register with plot_color_controls.CONTROLS.
    """
    from ue_math.plot_color_controls import CONTROLS
    try:
        import ue_math.ue_math_examples as ex
    except (Exception, SystemExit) as e:   # it sys.exit()s on missing deps
        _log_exception('math_examples/import', e)
        return _result('math_examples', None, extra=f'import failed: {e!r}')

    results = {}
    world = get_world()
    original = ex.create_plotter
    plotters = []
    slot = 0

    def make_plotter(fn_name, args, kwargs):
        nonlocal slot
        if fn_name in _MATH_WIDE_Y:
            x, y = _MATH_WIDE_X, _MATH_WIDE_Y[fn_name]
        else:
            x = (slot // _MATH_COLS) * _MATH_STRIDE
            y = (slot % _MATH_COLS + 0.5) * _MATH_STRIDE
            slot += 1
        kwargs.update(world=world, origin=FVector(x, base_y + y, 300),
                      units_per_uu=_MATH_UU, debug=False, advanced_debug=False)
        p = original(*args, **kwargs)
        p.mesh_mode = 'glb'
        plotters.append(p)
        return p

    try:
        for label, fn in ex.ALL_TESTS:
            name = 'math_' + fn.__name__[len('test_'):]
            if fn.__name__ == 'test_sympy_expressions' and not ex.SYMPY_OK:
                results.update(_skip(name, 'sympy not installed'))
                continue
            if fn.__name__ == 'test_ga_with_kingdon' and not ex.KINGDON_OK:
                results.update(_skip(name, 'kingdon not installed'))
                continue

            plotters = []
            ex.create_plotter = (
                lambda *a, _n=fn.__name__, **k: make_plotter(_n, a, k))
            problems = []
            t0 = time.monotonic()
            try:
                fn()
            except Exception as e:
                _log_exception(name, e)
                problems.append(repr(e))
            for p in plotters:
                problems += p.render_errors
                if p._paints:
                    CONTROLS.add(p)
                if not p.factory._spawned:
                    problems.append('a plotter spawned no actors')
            n_actors = sum(len(p.factory._spawned) for p in plotters)
            results.update(_result(
                name, None if problems else (plotters or True),
                extra=f'{label}: ' + ('; '.join(problems) or f'{n_actors} actors'),
                elapsed=time.monotonic() - t0))
    finally:
        ex.create_plotter = original
    return results


# ganja.js style graphs of kingdon multivectors. Most are live: drag the
# labelled points with the mouse. Offline checks are in test_ga_graph.py.

def test_ga_graph(base_y=0):
    """Draw every ga_graph example, one per 600 UU along Y. The animated ones
    are still until the sphere at their lower left is clicked (green ready,
    yellow playing, blue paused); a click while one plays pauses it, the next
    resumes it. Reflections resumes with the next reflection."""
    try:
        import ue_math.ga_graph as ex
    except Exception as e:
        _log_exception('ga_graph/import', e)
        return _result('ga_graph', None, extra=f'import failed: {e!r}')

    # Graphs are centred 600 apart from +300 and reach about 200 either side.
    needed = 300 + (len(ex.EXAMPLES) - 1) * 600 + 200
    if needed > _TEST_Y_SPAN['test_ga_graph']:
        _log(f'WARNING: {len(ex.EXAMPLES)} ga_graph examples reach +{needed}, past '
             f"_TEST_Y_SPAN['test_ga_graph'] = {_TEST_Y_SPAN['test_ga_graph']}; "
             'raise it or they overlap the next test')

    results = {}
    for i, name in enumerate(ex.EXAMPLES):
        g, problems = None, []
        t0 = time.monotonic()
        try:
            g = ex.show(name, location=FVector(0, base_y + 300 + i * 600, 300))
            problems = g.errors + g.warnings
        except Exception as e:
            _log_exception(f'ga_{name}', e)
            problems.append(repr(e))
        results.update(_result(
            f'ga_{name}', None if problems else g,
            extra='; '.join(problems) or f'{len(g.factory._spawned)} actors',
            elapsed=time.monotonic() - t0))
    return results


# The Recursion Obsidian vault as a 3D node graph, like Obsidian's graph view.
# Offline checks are in system_tools/test_note_graph.py.

def test_note_graph(base_y=0):
    """A sphere per note (#ED7E48, bigger the more links), a grey cylinder
    per link, the note's name under its sphere. Drag a sphere to move it,
    double click it to open the note in notepad. Skipped if the vault isn't on
    this machine."""
    from system_tools import note_graph as ng
    if not os.path.isdir(ng.VAULT):
        return _skip('note_graph', f'no vault at {ng.VAULT}')
    t0 = time.monotonic()
    g, problems = None, []
    try:
        size = 1200
        g = ng.spawn_note_graph(location=FVector(0, base_y + 1500, size + 200),
                                size=size)
        if g is None:
            problems.append('vault has no notes')
        else:
            problems += g.errors
    except Exception as e:
        _log_exception('note_graph', e)
        problems.append(repr(e))
    extra = '; '.join(problems[:5]) or (
        f'{len(g.vault)} notes, {len(g.vault.edges)} links, '
        f'{sum(a is not None for a in g.label_actors)} labels')
    return _result('note_graph', None if problems else g, extra=extra,
                   inputs={'vault': ng.VAULT}, elapsed=time.monotonic() - t0)


# Examples ported from swaptube (fractals, double pendulum, surfaces). Their
# colours can be changed live like the other plots' (plot_color_controls).

def test_swaptube(base_y=0):
    """Spawn every SWAPTUBE_EXAMPLES plot in a row along Y."""
    from ue_math.plot_color_controls import CONTROLS
    try:
        from ue_math.ue_math_examples import SWAPTUBE_EXAMPLES, plotter_factory
    except (Exception, SystemExit) as e:   # it sys.exit()s on missing deps
        _log_exception('swaptube/import', e)
        return _result('swaptube', None, extra=f'import failed: {e!r}')

    results = {}
    for i, (name, fn) in enumerate(SWAPTUBE_EXAMPLES):
        origin = FVector(0, base_y + 300 + i * 600, 300)
        problems = []
        p = None
        t0 = time.monotonic()
        try:
            p = fn(plotter_factory(get_world(), origin))
            problems += p.render_errors
            if not p.factory._spawned:
                problems.append('no actors spawned')
            if p._paints:
                CONTROLS.add(p)
        except Exception as e:
            _log_exception(f'swaptube_{name}', e)
            problems.append(repr(e))
        results.update(_result(
            f'swaptube_{name}', None if problems else p,
            extra='; '.join(problems) or f'{len(p.factory._spawned)} actors',
            elapsed=time.monotonic() - t0))
    return results


# Mandelbrot set on the GPU: point at it and scroll.
# Checked in ue_math/test_zoom_render.py, offline in ue_math/test_plot_view.py.

def test_zoom_plot(base_y=0):
    from ue_spawn import spawn_zoom_plot
    t0 = time.monotonic()
    try:
        actor = spawn_zoom_plot(location=FVector(0, base_y + 300, 250))
    except Exception as e:
        _log_exception('zoom_plot', e)
        actor = None
    return _result('zoom_plot', actor, elapsed=time.monotonic() - t0)


# manim scenes, recorded by a background process and played as geometry.
# Offline checks are in ue_math/manim_render/test_manim_render.py.

def test_manim(base_y=0):
    """Hang the manim_render examples as a wall, 4 wide and 3 high.

    Click the sphere at the lower left of a scene to play it. Colours: grey
    being recorded (the first time only), green ready, yellow playing, blue
    paused, red failed.

    Recording takes a minute or two the first time, so PASS means that the
    scene was set up; a scene that can't be recorded turns red and logs why.
    """
    from ue_spawn import spawn_manim
    from ue_math.manim_render.client import example_names

    results = {}
    for i, scene in enumerate(example_names()):
        row, column = divmod(i, 4)
        loc = FVector(0, base_y + 400 + column * 700, 1000 - row * 400)
        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_manim(scene, location=loc)
        except Exception as e:
            _log_exception(f'manim_{scene}', e)
        results.update(_result(f'manim_{scene}', actor, elapsed=time.monotonic() - t0))
    return results


# LaTeX as solid 3D characters.

def test_latex(base_y=0):
    """Formulas as solid 3D characters (spawn_latex), 5 per column.

    Click one to edit its source, Ctrl+Enter or Escape when done. Offline checks
    are in ue_math/latex/test_latex.py.
    """
    from ue_spawn import spawn_latex

    results = {}
    for i, (name, source) in enumerate(LATEX_EXAMPLES):
        column, row = divmod(i, 5)
        loc = FVector(0, base_y + 100 + column * 1000, 1200 - row * 270)
        actor = None
        t0 = time.monotonic()
        try:
            actor = spawn_latex(source, location=loc)
            errors = actor.get_py_proxy().errors if actor else []
        except Exception as e:
            _log_exception(f'latex_{name}', e)
            errors = []
        results.update(_result(f'latex_{name}', actor, extra='; '.join(errors),
                               elapsed=time.monotonic() - t0))
    return results


LATEX_EXAMPLES = [
    ('gauss', r'\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}'),
    ('basel', r'\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}'),
    ('quadratic', r'x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}'),
    ('matrix', r'\begin{pmatrix} \cos\theta & -\sin\theta \\ '
               r'\sin\theta & \cos\theta \end{pmatrix}'
               r'\begin{bmatrix} x \\ y \end{bmatrix}'),
    ('cases', r'|x| = \begin{cases} \textcolor{skyblue}{x} & \text{if } x \ge 0 \\ '
              r'\textcolor{orange}{-x} & \text{otherwise} \end{cases}'),
    ('maxwell', r'\begin{aligned} \nabla\cdot\vec{E} &= \frac{\rho}{\varepsilon_0} \\ '
                r'\nabla\times\vec{B} &= \mu_0\vec{J} + \mu_0\varepsilon_0'
                r'\frac{\partial\vec{E}}{\partial t} \end{aligned}'),
    ('einstein', r'R_{\mu\nu} - \tfrac12 R\,g_{\mu\nu} + \Lambda g_{\mu\nu} = '
                 r'\frac{8\pi G}{c^4} T_{\mu\nu}'),
    ('schrodinger', r'i\hbar\,\frac{\partial}{\partial t}\left|\psi\right\rangle = '
                    r'\hat{H}\left|\psi\right\rangle'),
    ('text', r'Let $f:\mathbb{C}\to\mathbb{C}$ be \textbf{entire} and bounded.'
             '\n' r'Then $f$ is constant. \LaTeX'),
    ('braces', r'\boxed{\underbrace{1+\tfrac12+\tfrac14+\cdots}_{=2} < '
               r'\overbrace{e}^{\approx 2.718}}'),
    ('rotation', r'\begin{aligned} x &\longrightarrow x\cos(\theta) - y\sin(\theta) \\ '
                 r'y &\longrightarrow x\sin(\theta) + y\cos(\theta) \end{aligned}'),
]


# Entity: Ursina-style spawning (entity.py). Its x is Unreal's Y in metres,
# so base_y / 100 is the start of the band; y is up, z is forward.

def test_entity(base_y=0):
    """Spawn entities the Ursina way and change them after they spawn:
    shapes with colours, origin and colliders, a translucent sphere, a 3D
    model file and 3D text, then move and repaint one."""
    from entity import Entity, color

    x0 = base_y / 100 + 1           # metres, the start of this test's band
    results = {}

    def spawn(name, **kwargs):
        e, t0 = None, time.monotonic()
        try:
            e = Entity(**kwargs)
        except Exception as ex:
            _log_exception(f'entity_{name}', ex)
        results.update(_result(f'entity_{name}', e.actor if e else None,
                               inputs=kwargs, elapsed=time.monotonic() - t0))
        return e

    spawn('cube', model='cube', color=color.magenta, x=x0, y=1,
          origin=(0, -.5), collider='box')
    spawn('sphere', model='sphere', color=color.azure.with_alpha(.4),
          x=x0 + 2, y=1.5)
    spawn('cylinder', model='cylinder', color=color.hsv(30, .8, 1),
          x=x0 + 4, y=1, scale=(.5, 2, .5))
    spawn('text3d', model='text3d', text='Entity', x=x0 + 6, y=2)
    if os.path.isfile(_DUCK_GLB):
        spawn('glb', model=_DUCK_GLB, x=x0 + 9, y=1, scale=.1)
    else:
        results.update(_skip('entity_glb', f'not found: {_DUCK_GLB}'))

    # Every argument is also an attribute
    e = spawn('changed', model='cube', color='red', x=x0 + 12, y=1)
    if e is not None:
        ok = None
        try:
            e.y += 1
            e.rotation_y = 45
            e.scale = .5
            e.color = '#ff8000'
            if abs(e.y - 2) < 1e-3 and abs(e.rotation_y - 45) < 1e-3:
                ok = e.actor
            else:
                _log(f'  entity_changed: y={e.y}, rotation_y={e.rotation_y}')
        except Exception as ex:
            _log_exception('entity_changed/set', ex)
        results.update(_result('entity_attributes', ok,
                               expected='y == 2 and rotation_y == 45'))
    return results


# change_background (unreal_engine_tools.py), then back to the one before

def test_change_background(base_y=0):
    """Switch through the backgrounds, then go back to the one that was set.
    Each one is applied at once, so this mostly checks that every mode finds
    its actors; watch the sky flicker while it runs."""
    import unreal_engine_tools as tools
    from unreal_engine_tools import change_background, find_actor

    if find_actor('SkyLight5') is None:
        return _skip('change_background', 'this map has no background actors')

    before = tools._background_before_transparent
    modes = [('white', 'file://'), ('black', 'file://'),
             ('white_no_bloom', 'file://'), ('stars', 'file://'),
             ('sky', 'file://'), ('sky_no_time', 'file://')]
    picture = os.path.abspath(os.path.join(
        ue.get_content_dir(), '..', 'Images', 'starball.png'))
    if os.path.isfile(picture):
        modes.append(('image', picture))

    results = {}
    try:
        for background, path in modes:
            t0, ok = time.monotonic(), None
            try:
                change_background(background, path=path)
                if tools._background_before_transparent[0] == background:
                    ok = background
            except Exception as e:
                _log_exception(f'background_{background}', e)
            results.update(_result(f'background_{background}', ok,
                                   inputs={'path': path},
                                   elapsed=time.monotonic() - t0))
    finally:
        change_background(*before)
        _log(f'  background restored to {before[0]}')
    return results


# camera_settings (camera_settings.py)

def test_camera_settings(base_y=0):
    """Spawn the camera settings table: a column per camera, C cycles them.
    Replaces a camera settings table spawned before."""
    from camera_settings import camera_settings, cameras, CONTROLLER

    t0, actor, extra = time.monotonic(), None, ''
    try:
        extra = camera_settings(location=FVector(0, base_y + 100, 1400))
        actor = CONTROLLER.actor
        names = [name for name, _ in cameras(CONTROLLER.table)]
        _log(f'  cameras: {names}')
        if not names:
            actor, extra = None, 'the table has no cameras'
    except Exception as e:
        _log_exception('camera_settings', e)
    return _result('camera_settings', actor, extra=extra,
                   expected='a table with at least one camera column',
                   elapsed=time.monotonic() - t0)


# Verse-style coroutines (unreal_coroutines): block, sync, race, rush, branch,
# defer and <suspends>, one demo each. Code in a Text3D executor on the left,
# a play sphere, then balls that the code drops. Offline checks are in
# unreal_coroutines/test_demos.py.

def test_coroutines(base_y=0):
    """Spawn every unreal_coroutines demo side by side. Click a demo's sphere
    to run its code (edit the code first if you like); Ctrl+Enter in the code
    restarts it."""
    try:
        from unreal_coroutines import demos
    except Exception as e:
        _log_exception('coroutines/import', e)
        return _result('coroutines', None, extra=f'import failed: {e!r}')

    needed = demos.total_width()
    if needed > _TEST_Y_SPAN['test_coroutines']:
        _log(f'WARNING: coroutine demos reach +{needed:.0f}, past '
             f"_TEST_Y_SPAN['test_coroutines'] = {_TEST_Y_SPAN['test_coroutines']}")
    for d in demos._demos:          # from an earlier run
        d.forget()
    demos._demos.clear()
    results = {}
    y = base_y
    for name, code in demos.DEMOS:
        t0, demo, problems = time.monotonic(), None, []
        try:
            demo = demos.spawn_demo(name, code, y)
            demos._demos.append(demo)
            if demo.button is None:
                problems.append('no play sphere')
            if demo.code_actor is None:
                problems.append('no code Text3D')
            if any(b.actor is None for b in demo.balls + [demo.next]):
                problems.append('a ball did not spawn')
        except Exception as e:
            _log_exception(f'coroutines_{name}', e)
            problems.append(repr(e))
        results.update(_result(
            f'coroutines_{name}', None if problems else demo,
            extra='; '.join(problems) or 'click the sphere to run',
            elapsed=time.monotonic() - t0))
        y += demos.demo_width(code) + demos.GAP
    demos._ensure_ticking()
    return results


# Aggregator

def test_spawn_all(uobject=None, input_manager=None, tests=None):
    """
    Run all spawn tests.  Modeled after test_gizmos().

    Actors are placed at X=0 and spread along Y.  Each chosen test gets a
    base_y allocated sequentially from a running cursor (starting at Y=0)
    using its registered span in ``_TEST_Y_SPAN`` — so a subset like
    ``tests=['cameras','earth']`` is packed at the origin instead of being
    pushed out to the cameras' fixed Y=2200 like the old layout did, and
    independent tests never share a Y band.

    Runs a prerequisites check first so you know exactly what to set up.

    Parameters
    ----------
    uobject       : PyActor UObject (self.uobject from Main). When provided
                    together with input_manager, the interactive tests
                    test_gizmo and test_text3d_click are also run (they
                    spawn PyActors that own their own ticks — Main.tick
                    does not need to forward anything).
    input_manager : HotkeyManager instance (self.input from Main).
    tests         : Optional iterable of test names to run. Names may be
                    given with or without the ``test_`` prefix
                    (e.g. ``['video']`` or ``['test_video']``). A single
                    string is also accepted. ``None`` (default) runs every
                    test. Unknown names are logged and ignored.

    Returns
    -------
    dict: { test_name: {'ok': bool, 'actor': actor_or_None,
                        'elapsed': seconds_or_None} }

    Call from PIE Python console:
        from test_spawn import test_spawn_all
        results = test_spawn_all()

    Call from Main.begin_play (to also run the interactive tests):
        test_spawn_all(uobject=self.uobject, input_manager=self.input)

    Run only one test:
        test_spawn_all(tests=['video'])

    PASS/FAIL report is written to the UE Output Log.
    """
    run_t0 = time.monotonic()

    _log('=' * 70)
    _log('test_spawn_all')
    _log('=' * 70)

    _log_env()
    _check_prerequisites()

    # TODO: No dict
    # (fn_name, callable_taking_base_y) pairs — order = layout order.
    non_interactive = [
        ('test_primitives',     test_primitives),
        ('test_image',          test_image),
        ('test_video',          test_video),
        ('test_sound',          test_sound),
        ('test_cameras',        test_cameras),
        ('test_earth',          test_earth),
        ('test_system_monitor', test_system_monitor),
        ('test_table',          test_table),
        ('test_desktop_icons',  test_desktop_icons),
        ('test_desktop_icons_cylinder', test_desktop_icons_cylinder),
        ('test_icon',           test_icon),
        ('test_exe_icon',       test_exe_icon),
        ('test_nd_table',       test_nd_table),
        ('test_nd_table_text',  test_nd_table_text),
        ('test_nd_table_spread', test_nd_table_spread),
        ('test_plot',           test_plot),
        ('test_math_examples',  test_math_examples),
        ('test_swaptube',       test_swaptube),
        ('test_manim',          test_manim),
        ('test_ga_graph',       test_ga_graph),
        ('test_note_graph',     test_note_graph),
        ('test_zoom_plot',      test_zoom_plot),
        ('test_latex',          test_latex),
        ('test_entity',         test_entity),
        ('test_change_background', test_change_background),
        ('test_camera_settings', test_camera_settings),
        ('test_coroutines',     test_coroutines),
        ('test_file_explorer',  test_file_explorer),
        ('test_3d_table_resize', test_3d_table_resize),
        ('test_3d_table_5x5x5', test_3d_table_5x5x5),
        ('test_3d_object',      test_3d_object),
        ('test_glb_object_runtime', test_glb_object_runtime),
        ('test_text3d_executor', test_text3d_executor),
    ]
    interactive = [
        ('test_gizmo',
         lambda by: test_gizmo(uobject=uobject,
                               input_manager=input_manager,
                               base_y=by)),
        ('test_text3d_click',
         lambda by: test_text3d_click(uobject=uobject,
                                      input_manager=input_manager,
                                      base_y=by)),
    ]

    if tests is not None:
        if isinstance(tests, str):
            tests = [tests]
        selected = {t if t.startswith('test_') else f'test_{t}' for t in tests}
        known = {n for n, _ in non_interactive} | {n for n, _ in interactive}
        unknown = selected - known
        if unknown:
            _log(f'WARNING: unknown test names ignored: {sorted(unknown)}')
        non_interactive = [(n, fn) for (n, fn) in non_interactive if n in selected]
        interactive = [(n, c)  for (n, c)  in interactive    if n in selected]

    from ue_math.plot_color_controls import CONTROLS
    CONTROLS.clear()    # plots from an earlier run are gone
    _TEST_LABELS.clear()

    results = {}
    timings = {}   # fn_name -> seconds (whole-fn wall time)
    layout = {}   # fn_name -> base_y allocated
    errors = {}   # fn_name -> top-level exception if the whole fn blew up
    added = {}    # fn_name -> Counter of actors it added, by class
    y_cursor = 0    # next available Y (sequential allocation)

    def _run(fn_name, fn_call):
        nonlocal y_cursor
        base_y = y_cursor
        layout[fn_name] = base_y
        span = _TEST_Y_SPAN.get(fn_name, 1000)
        _section(f'{fn_name}  (base_y={base_y}, span={span})')
        before = _actor_counts()
        _spawn_test_label(fn_name, base_y)
        t0 = time.monotonic()
        try:
            out = fn_call(base_y)
            if isinstance(out, dict):
                results.update(out)
        except Exception as e:
            errors[fn_name] = e
            _log_exception(fn_name, e)
        timings[fn_name] = time.monotonic() - t0
        _log(f'  total elapsed: {timings[fn_name]:.2f}s')
        after = _actor_counts()
        if before is not None and after is not None:
            diff = after - before
            added[fn_name] = diff
            top = ', '.join(f'{c} {k}' for k, c in diff.most_common(4))
            _log(f'  actors added: {sum(diff.values())}  ({top})')
        y_cursor += span

    for fn_name, fn in non_interactive:
        _run(fn_name, fn)

    # Interactive tests — need uobject + input_manager from Main. Their own
    # PyActors own the per-frame tick, so Main.tick does not forward anything.
    if uobject is not None and input_manager is not None:
        for fn_name, fn_call in interactive:
            _run(fn_name, fn_call)

    if CONTROLS.targets and input_manager is not None:
        try:
            CONTROLS.bind(input_manager)
        except Exception as e:
            _log_exception('plot_color_controls', e)

    passed = sum(1 for v in results.values() if v['ok'])
    failed = len(results) - passed

    _log('')
    _log('=' * 70)
    _log(f'RESULTS: {passed} PASS / {failed} FAIL  (total {len(results)})')
    _log(f'Total elapsed: {time.monotonic() - run_t0:.2f}s')
    _log('=' * 70)

    # Per-test table — fast scan of what passed/failed, class returned, time taken
    _log('')
    _log('Per-test summary:')
    _log(f'  {"status":<6} {"test":<40} {"elapsed":>8}  {"class":<30}')
    _log(f'  {"-"*6} {"-"*40} {"-"*8}  {"-"*30}')
    for name in sorted(results.keys()):
        r = results[name]
        status = 'PASS' if r['ok'] else 'FAIL'
        cls_str = ''
        if r.get('actor') is not None:
            try:
                cls_str = type(r['actor']).__name__
            except Exception:
                cls_str = '<?>'
        else:
            cls_str = '—'
        secs = r.get('elapsed')
        elapsed_str = f'{secs:7.3f}s' if secs is not None else '       —'
        _log(f'  {status:<6} {name:<40} {elapsed_str}  {cls_str:<30}')

    # Fail-only list — makes it easy to paste only failing tests back
    failing = [n for n, r in results.items() if not r['ok']]
    if failing:
        _log('')
        _log(f'FAILING TESTS ({len(failing)}): ' + ', '.join(failing))

    # Per-fn elapsed times (spot hangs/slow tests) + base_y allocation
    _log('')
    _log('Per-fn timings + Y-band layout + actors added:')
    _log(f'  {"elapsed":>8}  {"base_y":>7}  {"span":>5}  {"actors":>6}  '
         f'{"meshes":>6}  test')
    _log(f'  {"-"*8}  {"-"*7}  {"-"*5}  {"-"*6}  {"-"*6}  {"-"*40}')
    for name, secs in timings.items():
        marker = '  (fn-level error)' if name in errors else ''
        by = layout.get(name, 0)
        sp = _TEST_Y_SPAN.get(name, 0)
        d = added.get(name)
        n_all = f'{sum(d.values()):6d}' if d is not None else '     ?'
        n_sm = f'{d["StaticMeshActor"]:6d}' if d is not None else '     ?'
        _log(f'  {secs:7.2f}s  {by:>7}  {sp:>5}  {n_all}  {n_sm}  {name}{marker}')

    _log_slowest(timings, results, errors)

    return results


def _log_slowest(timings, results, errors=(), top=15):
    """Log the test functions and the single spawns, slowest first, each
    with its share of the total, to find what takes longest to load."""
    total = sum(timings.values()) or 1e-9
    _log('')
    _log('Slowest test functions (whole fn wall time):')
    _log(f'  {"elapsed":>8}  {"share":>6}  test')
    _log(f'  {"-"*8}  {"-"*6}  {"-"*40}')
    for name, secs in sorted(timings.items(), key=lambda kv: -kv[1]):
        marker = '  (fn-level error)' if name in errors else ''
        _log(f'  {secs:7.2f}s  {100 * secs / total:5.1f}%  {name}{marker}')

    timed = [(n, r['elapsed']) for n, r in results.items()
             if r.get('elapsed') is not None]
    if not timed:
        return
    timed.sort(key=lambda kv: -kv[1])
    _log('')
    _log(f'Slowest single spawns (top {min(top, len(timed))} of {len(timed)}):')
    _log(f'  {"elapsed":>8}  {"share":>6}  spawn')
    _log(f'  {"-"*8}  {"-"*6}  {"-"*40}')
    for name, secs in timed[:top]:
        _log(f'  {secs:7.3f}s  {100 * secs / total:5.1f}%  {name}')


def test_text3d_click(uobject=None, input_manager=None, location=None, base_y=0):
    """
    Spawn one Text3D actor with the known string "ABCDEFGHIJ" so the
    PyActorText3D click + typing system has a target to focus.  The
    typing/selection state machine itself lives on PyActorText3D
    (class-level) — this function just spawns the actor and registers
    it.  The previous closure-based prototype here, plus its 5x5x5
    test table, was absorbed into pyactor_text3d.PyActorText3D.

    uobject       — kept for back-compat with the test_spawn_all
                    dispatch signature; no longer used.
    input_manager — same; mouse polling is now Win32 (VK_LBUTTON), so
                    no HotkeyManager dependency.
    location      — FVector spawn position. Defaults to FVector(400, base_y, 450).
    base_y        — used only when *location* is None.

    Re-call from PIE console at any position:
        from test_spawn import test_text3d_click
        from unreal_engine import FVector
        a = test_text3d_click(location=FVector(500, 200, 150))

    BP_Cell requirements:
      - Text3DComponent -> Generate Hit Events = ON
      - Collision response to WorldDynamic = Block
    """
    from ue_spawn import spawn_blueprint
    from actors.pyactor_text3d import PyActorText3D

    if location is None:
        location = FVector(400, base_y, 450)

    _log('--- test_text3d_click ---')
    _log(f'Spawning at {location}')
    _log('BP_Cell requirement: Text3DComponent -> Generate Hit Events = ON')

    actor = None
    try:
        actor = spawn_blueprint(
            '/Game/Blueprints/Assets/BP_Cell.BP_Cell',
            location=location,
        )
        if actor is not None:
            t3d = actor.get_actor_component('Text3DComponent')
            if t3d:
                t3d.Text = 'ABCDEFGHIJ'
                try:
                    t3d.SetGenerateOverlapEvents(True)
                except Exception:
                    pass
                try:
                    t3d.bGenerateOverlapEvents = True
                except Exception:
                    pass
                _log('text3d_click: spawned single actor "ABCDEFGHIJ"')
            else:
                _log('text3d_click: WARNING - no Text3DComponent on BP_Cell')
            try:
                actor.SetActorEnableCollision(True)
            except Exception:
                pass
            # Ensure registration even when BP_Cell lacks the PyActorText3D
            # PythonComponent (begin_play wouldn't have fired).  Both calls
            # are idempotent.
            PyActorText3D.register_actor(actor)
            PyActorText3D._ensure_global_typing()
    except Exception as e:
        _log(f'text3d_click: spawn failed: {e}')

    return actor
