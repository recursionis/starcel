"""
ue_spawn.py — Universal spawn() utility for UnrealEnginePython
Runtime-only (editor-only paths are stubbed with pass + comment).

Dependencies:
  - UnrealEnginePython plugin
  - PIL / Pillow          (spawn_image, spawn_video, spawn_icon)
  - trimesh               (3-D format conversion: pip install trimesh)
  - ffmpeg on PATH        (video format conversion)
  - ue_components.py      (SoundSphereActor, IconHoverComponent — kept separate)

Blueprint requirements:
  BP_SoundSphere  (/Game/Blueprints/BP_SoundSphere):
    • StaticMeshComponent (sphere), Generate Overlap Events ON
    • Mouse Button Clicked enabled in Project Settings > Input
    • Public variable 'Sound' (SoundBase)
    • Python component pointing to ue_components.SoundSphereActor

  BP_Icon  (/Game/Blueprints/BP_Icon):
    • StaticMeshComponent (sphere or any mesh)
    • Python component pointing to ue_components.IconHoverComponent
    • Public variable 'IconTexture' (Texture2D) — optional, set via Python
"""

import math
import os
import subprocess
import tempfile
from PIL import Image
import numpy as np
import unreal_engine as ue
from unreal_engine import FVector, FRotator, FTransform
from unreal_engine.classes import (
    StaticMeshActor, StaticMesh, Material, Blueprint, SkeletalMesh,
    KismetMathLibrary,
)
from unreal_engine.enums import EComponentMobility, EPixelFormat
from unreal_engine_tools import pil_image_to_texture, get_world, find_component, load_blueprint_class
from system_tools.icon_to_image import extract_icon, get_folder_icons

# Helpers

def _get_world():
    try:
        return get_world()
    except Exception as e:
        print("Can't find world", e)


def _set_transform(actor, location, rotation, scale):
    loc = location if location is not None else FVector(0, 0, 0)
    rot = rotation if rotation is not None else FRotator(0, 0, 0)
    scl = scale    if scale    is not None else FVector(1, 1, 1)
    # actor.set_actor_location(loc)
    # actor.set_actor_rotation(rot)
    # actor.set_actor_scale(scl)
    transform = FTransform(loc, rot, scl)
    actor.set_actor_transform(transform)


def spawn_pyactor(python_module, python_class,
                  location=None, rotation=None, scale=None,
                  components=None,
                  bp_path='/Game/Blueprints/Assets/BP_PyActorEmpty.BP_PyActorEmpty',
                  source_path=None,
                  name=None):
    """
    Spawn a PyActor dynamically with the given Python module/class attached.

    *components* is an optional list of dicts, each with:
        class_name      : str  — UE component class (e.g. 'StaticMeshComponent')
        name            : str  — component name
        mesh            : str  — optional StaticMesh asset path -> SetStaticMesh
        skeletal_mesh   : str  — optional SkeletalMesh asset path -> SetSkeletalMesh
        rotation        : FRotator — optional component-relative rotation
        hidden_in_game  : bool — if True, hide visually (collision still active)
        root            : bool — if True, use add_actor_root_component

    *bp_path* — host Blueprint to spawn (default BP_PyActorEmpty).
    *source_path* — optional file path attached as ``actor.source_path``
    so click handlers (e.g. pyactor_icon) can open it.
    *name* — optional editor label (set via set_actor_label). Defaults to
    ``python_class`` so each spawned actor gets a readable outliner name.

    Returns the spawned actor.
    """
    world = _get_world()
    loc = location if location is not None else FVector(0, 0, 0)
    rot = rotation if rotation is not None else FRotator(0, 0, 0)

    bp_pyactor = load_blueprint_class(bp_path)
    # kwargs route UEP through SpawnActorDeferred -> set props -> FinishSpawning,
    # so PythonModule/PythonClass are bound before BeginPlay fires.
    actor = world.actor_spawn(
        bp_pyactor, loc, rot,
        PythonModule=python_module,
        PythonClass=python_class,
    )

    if scale is not None:
        actor.set_actor_transform(FTransform(loc, rot, scale))

    # Components are added after BeginPlay — not visible in begin_play,
    # accessible from first tick onward.
    replaced_root = False
    root_comp = None
    if components:
        # Add roots first so non-root components can be parented to them in a
        # single SetupAttachment call (UEPython's add_actor_component(cls, name,
        # parent) wires SetupAttachment before RegisterComponent — without it,
        # SceneComponents stay unparented and ignore the actor's transform).
        ordered = sorted(components, key=lambda c: 0 if c.get('root') else 1)
        for comp in ordered:
            cls = ue.find_class(comp['class_name'])
            if comp.get('root', False):
                c = actor.add_actor_root_component(cls, comp['name'])
                replaced_root = True
                root_comp = c
            else:
                parent = root_comp
                if parent is None:
                    try:
                        parent = actor.get_actor_root_component()
                    except Exception:
                        parent = None
                try:
                    c = (actor.add_actor_component(cls, comp['name'], parent)
                         if parent is not None
                         else actor.add_actor_component(cls, comp['name']))
                except Exception as e:
                    ue.log_warning(
                        f'spawn_pyactor: add_actor_component({comp["name"]}, parent=...) '
                        f'failed: {e}; retrying without parent')
                    c = actor.add_actor_component(cls, comp['name'])
            # Mobility must be Movable before SetStaticMesh and before any
            # set_actor_transform reapply — a Static root rejects transforms
            # silently, leaving all spawns stacked at (0,0,0).
            try:
                c.Mobility = EComponentMobility.Movable
            except Exception:
                pass
            if comp.get('mesh'):
                mesh_obj = ue.load_object(StaticMesh, comp['mesh'])
                c.SetStaticMesh(mesh_obj)
            if comp.get('skeletal_mesh'):
                skel_obj = ue.load_object(SkeletalMesh, comp['skeletal_mesh'])
                try:
                    c.SetSkeletalMesh(skel_obj)
                except Exception as e:
                    ue.log_warning(
                        f'spawn_pyactor: SetSkeletalMesh({comp["skeletal_mesh"]}) '
                        f'failed: {e}')
            comp_rot = comp.get('rotation')
            if comp_rot is not None:
                try:
                    c.set_relative_rotation(comp_rot)
                except Exception as e:
                    ue.log_warning(
                        f'spawn_pyactor: set_relative_rotation on '
                        f'{comp["name"]} failed: {e}')
            if comp.get('hidden_in_game'):
                try:
                    c.SetHiddenInGame(True)
                except Exception as e:
                    ue.log_warning(
                        f'spawn_pyactor: SetHiddenInGame on '
                        f'{comp["name"]} failed: {e}')

    # add_actor_root_component swaps the root SceneComponent and resets the
    # actor's world transform to identity, undoing the loc/rot passed to
    # actor_spawn. Re-apply it so e.g. spawn_camera_actor's per-preset Y
    # offset survives.
    if replaced_root:
        scl = scale if scale is not None else FVector(1, 1, 1)
        actor.set_actor_transform(FTransform(loc, rot, scl))

    if actor is not None and source_path is not None:
        try:
            actor.source_path = source_path
        except Exception as e:
            ue.log_warning(f'spawn_pyactor: could not attach source_path: {e}')

    if actor is not None:
        try:
            actor.set_actor_label(name if name else python_class)
        except Exception:
            pass

    return actor


def _exec_console(cmd):
    """Run a console command. (PlayerController.ConsoleCommand is not a
    UFUNCTION, so it can't be called from Python.)"""
    try:
        from unreal_engine.classes import KismetSystemLibrary
        KismetSystemLibrary.ExecuteConsoleCommand(_get_world(), cmd)
    except Exception as e:
        ue.log_warning(f'_exec_console: failed to run "{cmd}": {e}')


# Format conversion utilities

# Remote media (http/https URLs to image / video files)

URL_MEDIA_CACHE = os.path.join(tempfile.gettempdir(), 'starcel_url_media')
_URL_USER_AGENT = 'Starcel/1.0 (Unreal Engine media fetch)'


def _is_url(s):
    return isinstance(s, str) and s.strip().lower().startswith(
        ('http://', 'https://', 'www.'))


def _url_ext(url):
    """Lower-case file extension of a URL's path ('' if none); ignores
    ?query and #fragment, e.g. '.../cat.jpg?w=500' -> '.jpg'."""
    from urllib.parse import urlsplit, unquote
    u = url.strip()
    if '://' not in u:
        u = 'https://' + u
    return os.path.splitext(unquote(urlsplit(u).path))[1].lower()


def _download_url(url):
    """Download *url* into URL_MEDIA_CACHE (keeps the URL's extension) and
    return the local path. Repeat calls for the same URL reuse the file.
    Returns *url* unchanged (and logs) if the download fails."""
    import hashlib
    import shutil
    import urllib.request
    url = url.strip()
    if '://' not in url:
        url = 'https://' + url
    os.makedirs(URL_MEDIA_CACHE, exist_ok=True)
    name = hashlib.sha1(url.encode('utf-8')).hexdigest()[:16] + _url_ext(url)
    dest = os.path.join(URL_MEDIA_CACHE, name)
    if os.path.isfile(dest) and os.path.getsize(dest) > 0:
        return dest
    part = dest + '.part'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': _URL_USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp, open(part, 'wb') as f:
            shutil.copyfileobj(resp, f, 1 << 20)
        os.replace(part, dest)
        ue.log(f'_download_url: {url} -> {dest} ({os.path.getsize(dest)} bytes)')
        return dest
    except Exception as e:
        ue.log_warning(f'_download_url: failed to download "{url}": {e}')
        try:
            os.remove(part)
        except OSError:
            pass
        return url


# Image conversion

IMAGE_NATIVE = {'.png', '.jpg', '.jpeg', '.bmp', '.tga', '.tiff', '.exr', '.hdr'}
IMAGE_CONVERT = {'.webp', '.ico', '.gif', '.psd', '.svg'}  # -> PNG via Pillow

def _ensure_image(path):
    """
    Return *path* unchanged if natively supported by UE.
    Otherwise convert to a temp PNG via Pillow and return that path.
    http(s) URLs are downloaded first.
    """
    if _is_url(path):
        path = _download_url(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in IMAGE_NATIVE:
        return path
    try:
        from PIL import Image as PILImage
        tmp = tempfile.mktemp(suffix='.png')
        with PILImage.open(path) as im:
            im.convert('RGBA').save(tmp)
        ue.log(f'_ensure_image: converted "{ext}" -> PNG ({tmp})')
        return tmp
    except ImportError:
        ue.log_warning('_ensure_image: Pillow not installed. pip install Pillow')
    except Exception as e:
        ue.log_warning(f'_ensure_image: conversion failed for "{path}": {e}')
    return path


# Video conversion

VIDEO_NATIVE = {'.mp4', '.avi'}
VIDEO_CONVERT = {'.mov', '.mkv', '.wmv', '.webm', '.flv', '.ts', '.m4v'}

def _ensure_video(path):
    """
    Return *path* unchanged if natively supported.
    Otherwise convert to a temp MP4 via ffmpeg.
    http(s) URLs are downloaded first.
    """
    if _is_url(path):
        path = _download_url(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in VIDEO_NATIVE:
        return path
    tmp = tempfile.mktemp(suffix='.mp4')
    try:
        result = subprocess.run(
            ['ffmpeg', '-y', '-i', path,
             '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
             '-c:a', 'aac', tmp],
            capture_output=True, text=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        if result.returncode == 0:
            ue.log(f'_ensure_video: converted "{ext}" -> MP4 ({tmp})')
            return tmp
        ue.log_warning(f'_ensure_video: ffmpeg error:\n{result.stderr}')
    except FileNotFoundError:
        ue.log_warning('_ensure_video: ffmpeg not found on PATH. '
                       'Install ffmpeg to auto-convert video formats.')
    return path


# 3-D format conversion

OBJ_NATIVE = {'.fbx'}
OBJ_TRIMESH = {'.obj', '.ply', '.stl', '.off', '.dae', '.gltf', '.glb'}
OBJ_BLENDER = {'.blend', '.3ds', '.dxf', '.x3d', '.wrl'}

_BLENDER_IMPORT_OPS = {
    '.obj':  'bpy.ops.import_scene.obj(filepath=r"{p}")',
    '.dae':  'bpy.ops.wm.collada_import(filepath=r"{p}")',
    '.gltf': 'bpy.ops.import_scene.gltf(filepath=r"{p}")',
    '.glb':  'bpy.ops.import_scene.gltf(filepath=r"{p}")',
    '.stl':  'bpy.ops.import_mesh.stl(filepath=r"{p}")',
    '.ply':  'bpy.ops.import_mesh.ply(filepath=r"{p}")',
    '.3ds':  'bpy.ops.import_scene.autodesk_3ds(filepath=r"{p}")',
    '.dxf':  'bpy.ops.import_scene.dxf(filepath=r"{p}")',
    '.x3d':  'bpy.ops.import_scene.x3d(filepath=r"{p}")',
    '.wrl':  'bpy.ops.import_scene.x3d(filepath=r"{p}")',
    '.blend':'pass  # .blend is opened directly',
}

def _convert_via_blender(path, tmp_fbx):
    """Try to convert *path* to FBX using Blender CLI. Returns True on success."""
    ext = os.path.splitext(path)[1].lower()
    import_op = _BLENDER_IMPORT_OPS.get(ext, f'# unknown ext {ext}')
    import_op = import_op.format(p=path)

    script = (
        "import bpy\n"
        "bpy.ops.object.select_all(action='SELECT')\n"
        "bpy.ops.object.delete()\n"
        f"{import_op}\n"
        f"bpy.ops.export_scene.fbx(filepath=r'{tmp_fbx}', use_selection=False)\n"
    )
    script_tmp = tempfile.mktemp(suffix='.py')
    with open(script_tmp, 'w') as f:
        f.write(script)

    candidates = [
        'blender', 'blender.exe',
        r'C:\Program Files\Blender Foundation\Blender 4.0\blender.exe',
        r'C:\Program Files\Blender Foundation\Blender 3.6\blender.exe',
        '/usr/bin/blender',
        '/Applications/Blender.app/Contents/MacOS/Blender',
    ]
    for exe in candidates:
        try:
            result = subprocess.run(
                [exe, '--background', '--python', script_tmp],
                capture_output=True, text=True, timeout=120,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            if result.returncode == 0 and os.path.exists(tmp_fbx):
                ue.log(f'_ensure_fbx: converted via Blender ({tmp_fbx})')
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return False


def _ensure_fbx(path):
    """
    Return *path* if already FBX.
    Otherwise convert to a temp FBX using:
      1. trimesh  (OBJ, PLY, STL, DAE, GLB/glTF)
      2. Blender CLI fallback (all formats including .blend, .3ds, .dxf)
    Returns None if all conversion attempts fail.
    """
    ext = os.path.splitext(path)[1].lower()
    if ext in OBJ_NATIVE:
        return path

    tmp_fbx = tempfile.mktemp(suffix='.fbx')

    # trimesh (fast, no external app needed)
    if ext in OBJ_TRIMESH:
        try:
            import trimesh
            scene = trimesh.load(path, force='scene')
            scene.export(tmp_fbx)
            ue.log(f'_ensure_fbx: converted "{ext}" -> FBX via trimesh ({tmp_fbx})')
            return tmp_fbx
        except ImportError:
            ue.log_warning('_ensure_fbx: trimesh not installed (pip install trimesh). '
                           'Trying Blender fallback...')
        except Exception as e:
            ue.log_warning(f'_ensure_fbx: trimesh failed: {e}. Trying Blender fallback...')

    # Blender CLI fallback
    if ext in OBJ_TRIMESH or ext in OBJ_BLENDER:
        if _convert_via_blender(path, tmp_fbx):
            return tmp_fbx

    ue.log_warning(
        f'_ensure_fbx: could not convert "{ext}" to FBX. '
        'Install trimesh (pip install trimesh) or Blender (ensure it is on PATH).'
    )
    return None


# spawn_image

def spawn_image(path, location=None, rotation=None, scale=None,
                material_path='/Game/Materials/M_TexturePicture',
                param_name='Texture'):
    """
    Spawn a vertical cube textured with the image at *path* (picture frame).

    Uses M_TexturePicture as a MID with a pil_image_to_texture-generated
    texture — no UE asset import required.  The cube is oriented vertically:
    width on X, thin on Y, height on Z, sized to match the image's pixel
    dimensions (1 px = 1 UU).

    Unsupported formats are auto-converted to PNG via PIL.
    """
    from PIL import Image as PILImage
    from unreal_engine_tools import pil_image_to_texture

    world = _get_world()
    path = _ensure_image(path)

    # load and size the image
    try:
        pil_img = PILImage.open(path).convert('RGBA')
    except Exception as e:
        ue.log_warning(f'spawn_image: cannot open "{path}": {e}')
        return None

    img_w, img_h = float(pil_img.width), float(pil_img.height)

    # spawn cube actor (no location; transform set after)
    actor = world.actor_spawn(StaticMeshActor)
    smc = actor.StaticMeshComponent
    cube = ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube.Cube')
    smc.Mobility = EComponentMobility.Movable
    smc.SetStaticMesh(cube)

    # apply M_TexturePicture as MID, set texture parameter
    mat = ue.load_object(Material, material_path + '.' + material_path.split('/')[-1])
    if mat is None:
        mat = ue.load_object(Material, material_path)
    if mat:
        try:
            mid = smc.create_material_instance_dynamic(mat)
            tex = pil_image_to_texture(pil_img)
            if tex:
                mid.set_material_texture_parameter(param_name, tex)
            smc.set_material(0, mid)
        except Exception as e:
            ue.log_warning(f'spawn_image: material/texture setup failed: {e}')
    else:
        ue.log_warning(f'spawn_image: could not load material at "{material_path}"')

    # vertical picture-frame scaling: 1 px → 1 UU
    # Default cube is 100×100×100 UU, so divide by 100 for unit scale.
    # X = width, Z = height (vertical), Y = thin frame depth.
    if scale is None:
        scale = FVector(img_w / 100.0, 0.05, img_h / 100.0)
    ue.log(f'spawn_image: "{os.path.basename(path)}" {int(img_w)}x{int(img_h)} px '
           f'→ scale=({scale.x:.3f}, {scale.y:.3f}, {scale.z:.3f})  '
           f'world size = {int(img_w)}x{int(scale.y*100)}x{int(img_h)} UU')
    if rotation is None:
        rotation = FRotator(0, 0, 90)  # 90° clockwise around Z (yaw)
    _set_transform(actor, location, rotation, scale)
    # Verify UE actually applied the non-uniform scale
    try:
        s = actor.get_actor_scale()
        ue.log(f'spawn_image: actor scale readback = '
               f'({s.x:.3f}, {s.y:.3f}, {s.z:.3f})')
    except Exception:
        pass
    return actor


def spawn_video(video_path, location=None, rotation=None, scale=None,
                     material_path='/Game/Movies/M_VideoTexture_Video',
                     media_player_path='/Game/Movies/MP_VideoTexture',
                     autoplay=True):
    """
    Spawn a thin cube with M_VideoTexture_Video applied directly, and call
    OpenUrl on the MediaPlayer so the material's existing MediaTexture →
    MediaPlayer wiring plays the given video file. With autoplay=False the
    file is opened but not started.
    """
    from unreal_engine.classes import MediaPlayer, FileMediaSource

    world = _get_world()
    video_path = _ensure_video(video_path)

    # read video dimensions for aspect-ratio scale
    vid_w, vid_h = 1920.0, 1080.0
    try:
        result = subprocess.run(
            ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
             '-show_entries', 'stream=width,height', '-of', 'csv=p=0', video_path],
            capture_output=True, text=True,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        parts = result.stdout.strip().split(',')
        if len(parts) == 2:
            vid_w, vid_h = float(parts[0]), float(parts[1])
    except Exception:
        pass

    actor = world.actor_spawn(StaticMeshActor)
    smc = actor.StaticMeshComponent
    smc.Mobility = EComponentMobility.Movable
    smc.SetStaticMesh(ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube.Cube'))
    smc.set_material(0, ue.load_object(Material, material_path))

    if scale is None:
        scale = FVector(vid_w / 100.0, 0.05, vid_h / 100.0)
    if rotation is None:
        rotation = FRotator(0, 0, 90)  # 90° clockwise around Z (yaw)
    _set_transform(actor, location, rotation, scale)

    try:
        mp = ue.load_object(MediaPlayer, media_player_path)
        media_source = ue.new_object(FileMediaSource)
        media_source.call_function('SetFilePath', os.path.abspath(video_path))
        mp.PlayOnOpen = autoplay
        mp.call_function('OpenSource', media_source)
        if autoplay:
            mp.call_function('Play')
    except Exception as e:
        ue.log_warning(f'spawn_video: media setup failed: {e}')
    return actor


# spawn_video_plane — uses BP_VideoSkySphere's SetVideoBackground pattern
#
# NOTE ON VIDEO IN THIS PROJECT:
# The working video path is BP_VideoSkySphere.call_function("SetVideoBackground",
# "file://" + abs_path).  That Blueprint wires MediaPlayer → MediaTexture →
# FileMediaSource → Material internally via its Blueprint graph.  Trying to
# create those objects from Python via ue.new_object() and wire them manually
# does NOT produce a playable result in UE4.27+UEP — the MediaTexture never
# receives frames because the Blueprint event graph (ReceiveTick, OnMediaOpened)
# is what pumps the texture each frame.
#
# spawn_video_plane therefore spawns BP_VideoSkySphere and calls
# SetVideoBackground, then repositions and rescales the actor to act as a
# flat video picture frame instead of a sky sphere.

# def spawn_video_plane(path, location=None, rotation=None, scale=None,
#                       bp_path='/Game/Blueprints/Assets/BP_VideoSkySphere.BP_VideoSkySphere'):
#     """
#     Spawn a BP_VideoSkySphere and call ``SetVideoBackground("file://..." + path)``
#     to play a video — the same proven method used by ``change_background("video", ...)``
#     for the rainbow space sky background.
#
#     The actor is repositioned to *location* and optionally rescaled to *scale*.
#     If *scale* is None, it is left at the Blueprint's default scale (sky sphere
#     sized).  Pass a small scale like ``FVector(0.01, 0.01, 0.01)`` to use it as
#     a room-scale video screen.
#
#     Parameters
#     ----------
#     path    : absolute filesystem path to an MP4 video
#     location: FVector world position (default origin)
#     rotation: FRotator (default identity)
#     scale   : FVector  (default None = Blueprint default)
#     bp_path : package path to the video-capable Blueprint
#
#     Returns
#     -------
#     actor   : the spawned BP_VideoSkySphere actor (holds MediaPlayer internally)
#     """
#     world = _get_world()
#     path  = _ensure_video(path)
#
#     # spawn the Blueprint
#     try:
#         bp = ue.load_object(Blueprint, bp_path)
#     except Exception as e:
#         ue.log_warning(f'spawn_video_plane: could not load "{bp_path}": {e}')
#         return None
#     if bp is None:
#         ue.log_warning(f'spawn_video_plane: Blueprint not found at "{bp_path}"')
#         return None
#
#     try:
#         actor = world.actor_spawn(bp.GeneratedClass)
#     except Exception as e:
#         ue.log_warning(f'spawn_video_plane: actor_spawn failed: {e}')
#         return None
#
#     # position / scale
#     _set_transform(actor, location, rotation, scale)
#
#     # play the video (same call as change_background("video", path))
#     ue_path = "file://" + os.path.abspath(path)
#     try:
#         actor.call_function("SetVideoBackground", ue_path)
#         ue.log(f'spawn_video_plane: SetVideoBackground("{os.path.basename(path)}") '
#                f'on {actor.get_name()}')
#     except Exception as e:
#         ue.log_warning(f'spawn_video_plane: SetVideoBackground failed: {e}')
#
#     return actor


# spawn_video
#
# def spawn_video(path, location=None, rotation=None, scale=None,
#                 material_path='/Game/Movies/M_VideoTexture_Video',
#                 param_name='MediaTexture',
#                 autoplay=True):
#     """
#     Spawn a thin cube (like image plane, scaled to video resolution) and
#     drive it with a MediaPlayer + MediaTexture at runtime.
#
#     Unsupported video formats (.mov, .mkv, .webm, etc.) are auto-converted
#     to MP4 via ffmpeg.
#
#     The material at *material_path* must have a TextureSampleParameter2D
#     named *param_name* wired to a MediaTexture.
#
#     Returns (actor, media_player, media_texture) so callers can pause/seek.
#     """
#     from unreal_engine.classes import MediaPlayer, MediaTexture, FileMediaSource
#
#     world = _get_world()
#     path = _ensure_video(path)
#
#     # Read video dimensions for aspect-ratio scale (via ffprobe)
#     vid_w, vid_h = 192.0, 108.0  # default 16:9 fallback
#     try:
#         result = subprocess.run(
#             ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
#              '-show_entries', 'stream=width,height', '-of', 'csv=p=0', path],
#             capture_output=True, text=True,
#             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
#         )
#         parts = result.stdout.strip().split(',')
#         if len(parts) == 2:
#             vid_w, vid_h = float(parts[0]), float(parts[1])
#     except Exception:
#         pass
#
#     actor = world.actor_spawn(StaticMeshActor)
#     smc = actor.StaticMeshComponent
#     smc.SetStaticMesh(ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube'))
#     smc.Mobility = EComponentMobility.Movable
#
#     # Create runtime media objects
#     media_player  = ue.new_object(MediaPlayer)
#     media_texture = ue.new_object(MediaTexture)
#     media_source  = ue.new_object(FileMediaSource)
#
#     media_texture.set_media_player(media_player)
#     media_source.set_file_path(path)
#
#     # Bind MediaTexture to material
#     mat = ue.load_object(Material, material_path)
#     if mat:
#         try:
#             dmi = smc.CreateAndSetMaterialInstanceDynamic(0)
#             dmi.SetTextureParameterValue(param_name, media_texture)
#         except Exception as e:
#             ue.log_warning(f'spawn_video: material setup failed: {e}')
#     else:
#         ue.log_warning(
#             f'spawn_video: material not found at "{material_path}". '
#             f'Create a material with a TextureSampleParameter2D named "{param_name}".'
#         )
#
#     if autoplay:
#         media_player.open_source(media_source)
#         media_player.play()
#
#     vid_scale = scale if scale is not None else FVector(vid_w / 100.0, vid_h / 100.0, 0.01)
#     _set_transform(actor, location, rotation, vid_scale)
#     return actor, media_player, media_texture


# Audio decode (arbitrary files -> s16le PCM via ffmpeg)

AUDIO_FILE_EXTS = {'.wav', '.flac', '.mp3', '.ogg', '.m4a',
                   '.aac', '.opus', '.wma', '.aif', '.aiff'}

# Keep-alive registry: USoundWaveProcedural is garbage-collected the moment
# no Python ref survives, which cuts playback mid-stream.
_procedural_sounds = []


def _decode_audio_to_pcm(path, target_rate=44100, target_channels=2):
    """Decode any audio file to interleaved 16-bit signed PCM via ffmpeg.

    Returns (pcm_bytes, sample_rate, num_channels) or (None, None, None).
    Uses the same ffmpeg dependency as _ensure_video; no extra pip install.
    """
    if not os.path.isfile(path):
        return None, None, None
    try:
        result = subprocess.run(
            ['ffmpeg', '-hide_banner', '-loglevel', 'error',
             '-i', path,
             '-f', 's16le', '-acodec', 'pcm_s16le',
             '-ar', str(target_rate), '-ac', str(target_channels),
             '-'],
            capture_output=True, timeout=180,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
    except FileNotFoundError:
        ue.log_warning('_decode_audio_to_pcm: ffmpeg not found on PATH.')
        return None, None, None
    except subprocess.TimeoutExpired:
        ue.log_warning(f'_decode_audio_to_pcm: ffmpeg timeout on {path}')
        return None, None, None
    if result.returncode != 0:
        ue.log_warning('_decode_audio_to_pcm: ffmpeg error:\n' +
                       result.stderr.decode(errors='replace')[:500])
        return None, None, None
    return result.stdout, target_rate, target_channels


def _build_procedural_wave(path):
    """Decode *path* to PCM and create a fresh USoundWaveProcedural.
    Returns (sound_wave, pcm_bytes, duration_sec) or (None, None, 0).

    The PCM is NOT queued on the wave — callers must call
    ``sw.queue_audio(pcm)`` immediately before ``play_sound_at_location``.
    Pre-queueing at decode time and playing later doesn't work: the audio
    engine pulls from the queue only while a source is actively rendering,
    and by the time a delayed play starts the queue state isn't what we
    queued.  Queue-then-play back-to-back is the only reliable pattern.
    """
    from unreal_engine.classes import SoundWaveProcedural
    pcm, rate, channels = _decode_audio_to_pcm(path)
    if not pcm:
        return None, None, 0
    frames = len(pcm) // (2 * channels)          # 2 bytes per s16 sample
    duration = frames / float(rate)

    sw = ue.new_object(SoundWaveProcedural)
    sw.SampleRate = rate
    sw.NumChannels = channels
    sw.Duration = duration + 1.0                # small safety margin
    sw.SoundGroup = 0                             # SOUNDGROUP_Default
    sw.bLooping = False
    ue.log(f'_build_procedural_wave: prepared {duration:.2f}s '
           f'({len(pcm)} bytes, {rate}Hz x{channels}) from {path}')
    return sw, pcm, duration


def _play_audio_file(world, path, location, volume, pitch):
    """Decode *path* and play it through a transient USoundWaveProcedural.
    Returns the sound wave (held in _procedural_sounds so playback survives)."""
    sw, pcm, _ = _build_procedural_wave(path)
    if sw is None:
        return None
    sw.queue_audio(pcm)
    world.play_sound_at_location(sw, location, volume, pitch, 0.0)
    _procedural_sounds.append(sw)
    return sw


def _play_audio_file_as_actor(path, location, volume, pitch):
    """Decode *path* and bind the resulting USoundWaveProcedural to a clickable
    SoundSphere actor.  Click the sphere to play; nothing plays on spawn.

    The wave AND the raw PCM are attached to the actor:
      - ``actor.sound``      : the USoundWaveProcedural
      - ``actor.sound_pcm``  : the decoded PCM bytes

    SoundSphere._play() re-queues ``sound_pcm`` onto the wave immediately
    before each play_sound_at_location call.  See _build_procedural_wave
    for why pre-queueing at decode time doesn't work."""
    sw, pcm, _ = _build_procedural_wave(path)
    if sw is None:
        return None

    actor = spawn_pyactor(
        'actors.pyactor_sound', 'SoundSphere',
        location=location,
        components=[dict(class_name='StaticMeshComponent',
                         name='Sphere', root=True,
                         mesh='/Engine/BasicShapes/Sphere.Sphere')],
        name=os.path.basename(path),
        source_path=path)
    if actor is None:
        sw.queue_audio(pcm)
        _procedural_sounds.append(sw)
        ue.log_warning('_play_audio_file_as_actor: spawn_pyactor returned None; '
                       'falling back to world playback.')
        _get_world().play_sound_at_location(sw, location, volume, pitch, 0.0)
        return None

    # spawn_pyactor's root=True component replaces BP_PyActorEmpty's default
    # root post-spawn, which resets the actor transform to identity.  Restore
    # the requested location here so the sphere lands where the caller asked.
    try:
        actor.set_actor_location(location)
    except Exception:
        pass

    # Bind the wave + PCM + playback params to the actor.  SoundSphere reads
    # these on each click and re-queues sound_pcm onto sound right before
    # play_sound_at_location.
    try:
        actor.sound = sw
        actor.sound_pcm = pcm
        actor.volume = float(volume)
        actor.pitch = float(pitch)
    except Exception as e:
        ue.log_warning(f'_play_audio_file_as_actor: attr bind failed ({e}); '
                       'falling back to world playback.')
        sw.queue_audio(pcm)
        _procedural_sounds.append(sw)
        _get_world().play_sound_at_location(sw, location, volume, pitch, 0.0)
    return actor


# spawn_sound

def spawn_sound(path, location=None, volume=1.0, pitch=1.0,
                start_time=0.0, as_actor=False):
    """
    Play a sound immediately, or spawn a clickable sphere that plays on click.

    *path*:
      • UE asset path  ('/Game/Sounds/MySound') -> resolved via load_object
      • Filesystem file (.wav/.flac/.mp3/.ogg/.m4a/...) -> decoded via ffmpeg
        into a USoundWaveProcedural and played in place.

    *as_actor=True*:
      Spawns a SoundSphere that plays the sound on click via
      play_sound_at_location.  Nothing plays on spawn.  Works for both UE
      assets and filesystem audio files (the latter decoded via ffmpeg into
      a transient USoundWaveProcedural, kept alive by the actor's lifetime).
      *volume* and *pitch* are forwarded to play_sound_at_location at click
      time (see pyactor_sound.SoundSphere._play).
    """
    world = _get_world()
    loc = location if location is not None else FVector(0, 0, 0)

    # Filesystem audio file: decode and play via SoundWaveProcedural.
    ext = os.path.splitext(path)[1].lower()
    if ext in AUDIO_FILE_EXTS and os.path.isfile(path):
        if as_actor:
            actor = _play_audio_file_as_actor(path, loc, volume, pitch)
            if actor is not None:
                try:
                    actor.start_time = float(start_time)
                except Exception:
                    pass
            return actor
        return _play_audio_file(world, path, loc, volume, pitch)

    sound = None
    try:
        sound = ue.load_object(ue.find_class('SoundBase'), path)
    except Exception:
        pass
    if sound is None:
        try:
            sound = ue.find_object(os.path.basename(path).split('.')[0])
        except Exception:
            pass

    if as_actor:
        try:
            actor = spawn_pyactor(
                'actors.pyactor_sound', 'SoundSphere',
                location=loc,
                components=[dict(class_name='StaticMeshComponent',
                                 name='Sphere', root=True,
                                 mesh='/Engine/BasicShapes/Sphere.Sphere')],
                name=os.path.basename(path) if path else 'SoundSphere',
                source_path=path)
            if sound:
                actor.sound = sound
            actor.volume = float(volume)
            actor.pitch = float(pitch)
            actor.start_time = float(start_time)
            return actor
        except Exception as e:
            ue.log_warning(f'spawn_sound as_actor failed: {e}. Falling back to play_at_location.')

    if sound:
        world.play_sound_at_location(sound, loc, volume, pitch, start_time)
    else:
        ue.log_warning(f'spawn_sound: could not resolve sound at "{path}"')
    return None


# spawn_obj

def spawn_obj(path, location=None, rotation=None, scale=None,
              import_path='/Game/ImportedMeshes'):
    """
    Import any 3-D format and spawn as a StaticMeshActor.

    Conversion pipeline (auto, no user action needed):
      .fbx                   → imported directly
      .obj .ply .stl .dae
      .gltf .glb             → trimesh → FBX, then imported
                               (pip install trimesh)
      .blend .3ds .dxf .wrl
      .x3d                   → Blender CLI → FBX, then imported
    """
    from unreal_engine.classes import PyFbxFactory
    from unreal_engine.enums import EFBXImportType

    world = _get_world()
    fbx_path = _ensure_fbx(path)
    if fbx_path is None:
        return None

    asset_name = os.path.splitext(os.path.basename(path))[0]
    dest = f'{import_path}/{asset_name}'

    fbx_factory = PyFbxFactory()
    fbx_factory.ImportUI.MeshTypeToImport = EFBXImportType.FBXIT_StaticMesh
    fbx_factory.ImportUI.bCreatePhysicsAsset = False
    fbx_factory.ImportUI.bImportMaterials = True
    fbx_factory.ImportUI.bImportTextures = True
    fbx_factory.ImportUI.bImportAnimations = False
    fbx_factory.ImportUI.StaticMeshImportData.bCombineMeshes = True
    fbx_factory.ImportUI.StaticMeshImportData.bConvertScene = True

    mesh_asset = fbx_factory.factory_import_object(fbx_path, dest)
    if mesh_asset is None:
        ue.log_warning(f'spawn_obj: FBX import failed for "{path}"')
        return None

    actor = world.actor_spawn(StaticMeshActor)
    smc = actor.StaticMeshComponent
    smc.Mobility = EComponentMobility.Movable  # before SetStaticMesh
    smc.SetStaticMesh(mesh_asset)
    _set_transform(actor, location, rotation, scale)
    return actor


# spawn_gltf_runtime — runtime glTF loading via the glTFRuntime plugin

def spawn_gltf_runtime(path, location=None, rotation=None, scale=None,
                       path_relative_to_content=False,
                       allow_animations=True,
                       allow_cameras=True,
                       allow_lights=True,
                       collision=False):
    """
    Spawn a glTF/glb file at runtime via the glTFRuntime plugin.

    Unlike spawn_obj — which routes glTF through trimesh→FBX→PyFbxFactory or
    GLTFImportFactory→AssetImportTask (both editor-import paths) — this
    parses the file purely at runtime: no asset import, no DDC entry, no
    .uasset on disk. Best fit for shipped builds and for user-supplied .glb
    files at runtime.

    *path*: filesystem path. Absolute is used as-is; relative is resolved
    relative to cwd unless *path_relative_to_content* is True, in which case
    the plugin resolves it under the project Content directory.

    *collision*: make the static meshes solid, in their exact shape.

    Asset is ExposeOnSpawn on AglTFRuntimeAssetActor and BeginPlay walks the
    scenes/nodes to build the component hierarchy — so it must land before
    BeginPlay. world.actor_spawn(...kwargs) routes through SpawnActorDeferred
    → set props → FinishSpawning, which satisfies that.
    """
    # Lazy import: top-level would break ue_spawn for anyone running before
    # the plugin gets built. Rebuilding emits these into unreal_engine.classes.
    try:
        from unreal_engine.classes import (
            glTFRuntimeFunctionLibrary, glTFRuntimeAssetActor,
        )
    except ImportError as e:
        ue.log_warning(
            f'spawn_gltf_runtime: glTFRuntime classes unavailable ({e}) — '
            'enable glTFRuntime in Starcel9.uproject and rebuild.')
        return None

    world = _get_world()

    file_path = path
    if file_path and not path_relative_to_content and not os.path.isabs(file_path):
        file_path = os.path.abspath(file_path)
    if not path_relative_to_content and file_path and not os.path.isfile(file_path):
        ue.log_warning(f'spawn_gltf_runtime: file not found: "{file_path}"')
        return None

    lib = ue.new_object(glTFRuntimeFunctionLibrary)
    try:
        # FglTFRuntimeConfig has AutoCreateRefTerm — UEPython default-constructs
        # it when omitted (SceneScale=100, TransformBaseType=Default, etc.).
        asset = lib.call_function(
            'glTFLoadAssetFromFilename', file_path, path_relative_to_content)
    except Exception as e:
        ue.log_warning(f'spawn_gltf_runtime: load failed: {e}')
        return None

    if asset is None:
        ue.log_warning(
            f'spawn_gltf_runtime: glTFLoadAssetFromFilename returned None for '
            f'"{file_path}" — invalid/unsupported glTF?')
        return None

    loc = location if location is not None else FVector(0, 0, 0)
    rot = rotation if rotation is not None else FRotator(0, 0, 0)

    extra = {}
    if collision:
        from unreal_engine.structs import glTFRuntimeStaticMeshConfig
        config = glTFRuntimeStaticMeshConfig()
        config.bBuildComplexCollision = True
        config.CollisionComplexity = 3      # CTF_UseComplexAsSimple
        extra['StaticMeshConfig'] = config

    actor = world.actor_spawn(
        glTFRuntimeAssetActor, loc, rot,
        Asset=asset,
        **extra,
        bAllowNodeAnimations=allow_animations,
        bAllowSkeletalAnimations=allow_animations,
        bAllowPoseAnimations=allow_animations,
        bAllowCameras=allow_cameras,
        bAllowLights=allow_lights,
    )
    if actor is None:
        ue.log_warning('spawn_gltf_runtime: actor_spawn failed.')
        return None

    if scale is not None:
        actor.set_actor_transform(FTransform(loc, rot, scale))

    try:
        actor.set_actor_label(
            os.path.basename(path) if path else 'glTFRuntimeAsset')
    except Exception:
        pass

    return actor


# spawn_fbx_runtime — runtime FBX loading via the glTFRuntimeFBX plugin

def spawn_fbx_runtime(path, location=None, rotation=None, scale=None,
                      collision=False, quiet=False):
    """
    Spawn an .fbx file at runtime via the glTFRuntimeFBX plugin (ufbx parser:
    static + skeletal meshes, hierarchy, animations, morph targets).

    The plugin needs glTFRuntime 20240427 or newer and a C++ rebuild. Until
    its classes exist this returns None (logged unless *quiet*), and
    spawn_mesh_file falls back to the assimp → .glb → glTFRuntime path.

    The file is loaded in glTFRuntime's 'Blob' mode (no glTF parsing) and the
    asset handed to AglTFRuntimeFBXAssetActor before BeginPlay, which builds
    the components and plays the default animation.
    """
    def _warn(msg):
        if not quiet:
            ue.log_warning(f'spawn_fbx_runtime: {msg}')

    try:
        from unreal_engine.classes import (
            glTFRuntimeFunctionLibrary, glTFRuntimeFBXAssetActor,
        )
        from unreal_engine.structs import glTFRuntimeConfig
    except ImportError as e:
        _warn(f'glTFRuntimeFBX classes unavailable ({e}) — the plugin is not '
              'built (it needs glTFRuntime 20240427+).')
        return None

    file_path = os.path.abspath(path)
    if not os.path.isfile(file_path):
        _warn(f'file not found: "{file_path}"')
        return None

    config = glTFRuntimeConfig()
    config.bAsBlob = True
    lib = ue.new_object(glTFRuntimeFunctionLibrary)
    try:
        asset = lib.call_function(
            'glTFLoadAssetFromFilename', file_path, False, config)
    except Exception as e:
        _warn(f'load failed: {e}')
        return None
    if asset is None:
        _warn(f'glTFLoadAssetFromFilename returned None for "{file_path}"')
        return None

    loc = location if location is not None else FVector(0, 0, 0)
    rot = rotation if rotation is not None else FRotator(0, 0, 0)
    extra = {}
    if collision:
        from unreal_engine.structs import glTFRuntimeStaticMeshConfig
        mesh_config = glTFRuntimeStaticMeshConfig()
        mesh_config.bBuildComplexCollision = True
        mesh_config.CollisionComplexity = 3      # CTF_UseComplexAsSimple
        extra['StaticMeshConfig'] = mesh_config

    actor = _get_world().actor_spawn(
        glTFRuntimeFBXAssetActor, loc, rot, Asset=asset, **extra)
    if actor is None:
        _warn('actor_spawn failed.')
        return None
    if scale is not None:
        actor.set_actor_transform(FTransform(loc, rot, scale))
    try:
        actor.set_actor_label(os.path.basename(path))
    except Exception:
        pass
    return actor


# spawn_mesh_file — any 3-D model file at runtime (what spawn() uses)

def spawn_mesh_file(path, location=None, rotation=None, scale=None,
                    collision=False):
    """
    Spawn a 3-D model file at runtime — no editor import, no .uasset.

      .glb .gltf      → glTFRuntime directly
      .fbx            → glTFRuntimeFBX plugin when it is built, else as below
      .fbx .obj .dae .3ds .ply .stl .blend .dxf .x3d .off
                      → assimp (RuntimeMeshLoader) → cached .glb → glTFRuntime

    Returns the actor, or None (reason in the log).
    """
    import mesh_convert

    if os.path.splitext(path)[1].lower() == '.fbx':
        actor = spawn_fbx_runtime(path, location, rotation, scale,
                                  collision=collision, quiet=True)
        if actor is not None:
            return actor

    try:
        glb = mesh_convert.to_glb(path)
    except Exception as e:
        ue.log_warning(f'spawn_mesh_file: cannot convert "{path}": {e}')
        return None
    actor = spawn_gltf_runtime(glb, location, rotation, scale,
                               collision=collision)
    if actor is not None:
        try:
            actor.set_actor_label(os.path.basename(path))
        except Exception:
            pass
    return actor


# spawn_primitive

def spawn_primitive(primitive_type, location=None, rotation=None, scale=None):
    """Spawn a basic UE shape: 'cube' | 'sphere' | 'cylinder' | 'cone' | 'plane'"""
    MESH_MAP = {
        'cube':     '/Engine/BasicShapes/Cube',
        'sphere':   '/Engine/BasicShapes/Sphere',
        'cylinder': '/Engine/BasicShapes/Cylinder',
        'cone':     '/Engine/BasicShapes/Cone',
        'plane':    '/Engine/BasicShapes/Plane',
    }
    world = _get_world()
    mesh_path = MESH_MAP.get(primitive_type.lower())
    if mesh_path is None:
        ue.log_warning(f'spawn_primitive: unknown type "{primitive_type}". '
                       f'Choose from: {list(MESH_MAP.keys())}')
        return None
    actor = world.actor_spawn(StaticMeshActor)
    smc = actor.StaticMeshComponent
    # Movable first: Unreal ignores SetStaticMesh on a static component in play
    smc.Mobility = EComponentMobility.Movable
    smc.SetStaticMesh(ue.load_object(StaticMesh, mesh_path))
    _set_transform(actor, location, rotation, scale)
    return actor


# Camera presets

CAMERA_PRESETS = {
    # Standard / safe default
    'default': {
        'focal_length': 35.0,
        'aperture': 5.6,
        'sensor_width': 36.0,
        'focus_distance': 1000.0,
        'panini': False,
    },
    # Classic cinematic wide angle
    'cinematic': {
        'focal_length': 24.0,
        'aperture': 2.8,
        'sensor_width': 36.0,
        'focus_distance': 800.0,
        'panini': False,
    },
    # Shallow DOF portrait — creamy subject isolation
    'bokeh_portrait': {
        'focal_length': 85.0,
        'aperture': 1.4,
        'sensor_width': 36.0,
        'focus_distance': 300.0,
        'panini': False,
    },
    # Medium telephoto bokeh — compressed background blur
    'bokeh_telephoto': {
        'focal_length': 135.0,
        'aperture': 1.8,
        'sensor_width': 36.0,
        'focus_distance': 500.0,
        'panini': False,
    },
    # Extreme macro bokeh — background nearly invisible
    'bokeh_macro': {
        'focal_length': 50.0,
        'aperture': 0.95,
        'sensor_width': 36.0,
        'focus_distance': 100.0,
        'panini': False,
    },
    # Panini projection — wide angle without barrel distortion
    # r.Upscale.Panini.D controls the D warp (0=off, 0.5=moderate, 1=full)
    # r.Upscale.Panini.S controls the vertical screen-fit compression
    # r.ScreenPercentage controls super-sampling (100=native, 150=1.5x)
    'panini': {
        'focal_length': 14.0,
        'aperture': 8.0,
        'sensor_width': 36.0,
        'focus_distance': 2000.0,
        'panini': True,
        'panini_d': 0.5,         # r.Upscale.Panini.D
        'panini_s': 0.05,        # r.Upscale.Panini.S
        'screen_percentage': 150,  # r.ScreenPercentage
    },
    # CCTV / security camera look
    'cctv': {
        'focal_length': 6.0,
        'aperture': 16.0,
        'sensor_width': 6.4,     # 1/3" CCTV sensor
        'focus_distance': 3000.0,
        'panini': False,
    },
    # Anamorphic-style widescreen
    'anamorphic': {
        'focal_length': 40.0,
        'aperture': 2.0,
        'sensor_width': 54.12,   # 2x anamorphic squeeze on full-frame
        'focus_distance': 600.0,
        'panini': False,
    },
}

# TODO: SetProjectionMode ECameraProjectionMode::Perspective/Orthographic
def spawn_camera(location=None, rotation=None,
                 camera_type='cine',
                 preset=None,
                 focal_length=None,
                 aperture=None,
                 sensor_width=None,
                 focus_distance=None,
                 panini=False,
                 panini_d=0.5,
                 panini_s=0.05,
                 screen_percentage=150,
                 min_focal_length=None,
                 max_focal_length=None,
                 min_aperture=None,
                 max_aperture=None,
                 dof_blade_count=None,
                 set_view_target=True,
                 view_blend_time=0.0):
    """
    Spawn a CineCameraActor or CameraActor with full lens / DOF / Panini control.

    Parameters
    ----------
    camera_type    : 'cine' (CineCameraActor) | 'standard' (CameraActor)
    preset         : str — one of CAMERA_PRESETS keys (see above)
                     Manual overrides below always take precedence.
    focal_length   : float  mm
    aperture       : float  f-stop (lower = more background blur / bokeh)
    sensor_width   : float  mm  (36 = full-frame, 23.6 = APS-C, 6.4 = CCTV)
    focus_distance : float  UE units (~cm)
    panini            : bool  enable Panini projection via console commands
    panini_d          : float r.Upscale.Panini.D  (0=off, 0.5=moderate, 1=full)
    panini_s          : float r.Upscale.Panini.S  (0=off, 0.05=slight compression)
    screen_percentage : int   r.ScreenPercentage  (100=native, 150=super-sampled)
    min/max_focal_length, min/max_aperture : float  lens range limits
    dof_blade_count   : int   diaphragm blades (affects bokeh shape)
    set_view_target   : bool  automatically view through this camera after spawn
    view_blend_time   : float seconds for SetViewTargetWithBlend (0 = instant)

    Notes on Panini
    ---------------
    Three console commands are issued when panini=True:
        r.Upscale.Panini.D <d>
        r.Upscale.Panini.S <s>
        r.ScreenPercentage <pct>
    This affects the entire viewport. After spawning, set the camera as the
    view target to take effect:
        get_world().get_player_controller(0).SetViewTarget(cam)
    Call disable_panini() to revert (D=0, S=0, ScreenPercentage=100).

    Returns
    -------
    actor (CineCameraActor | CameraActor)
    """
    world = _get_world()

    # Build config from preset + manual overrides
    cfg = dict(CAMERA_PRESETS.get('default'))
    if preset and preset in CAMERA_PRESETS:
        cfg.update(CAMERA_PRESETS[preset])
    if focal_length    is not None: cfg['focal_length'] = focal_length
    if aperture        is not None: cfg['aperture'] = aperture
    if sensor_width    is not None: cfg['sensor_width'] = sensor_width
    if focus_distance  is not None: cfg['focus_distance'] = focus_distance
    if panini:                      cfg['panini'] = True
    if panini_d        != 0.5:      cfg['panini_d'] = panini_d
    if panini_s        != 0.05:     cfg['panini_s'] = panini_s
    if screen_percentage != 150:    cfg['screen_percentage'] = screen_percentage

    actor = None

    # CineCameraActor
    if camera_type == 'cine':
        try:
            from unreal_engine.classes import CineCameraActor
            actor = world.actor_spawn(CineCameraActor)
            cam = actor.CameraComponent  # CineCameraComponent

            cam.CurrentFocalLength = cfg['focal_length']
            cam.CurrentAperture = cfg['aperture']

            try:
                cam.Filmback.SensorWidth = cfg['sensor_width']
                cam.Filmback.SensorHeight = cfg['sensor_width'] * 9.0 / 16.0
            except Exception:
                pass

            try:
                cam.FocusSettings.ManualFocusDistance = cfg['focus_distance']
                cam.FocusSettings.FocusMethod = 1  # EFocusMethod::Manual
            except Exception:
                pass

            if min_focal_length is not None:
                try: cam.LensSettings.MinFocalLength = min_focal_length
                except Exception: pass
            if max_focal_length is not None:
                try: cam.LensSettings.MaxFocalLength = max_focal_length
                except Exception: pass
            if min_aperture is not None:
                try: cam.LensSettings.MinFStop = min_aperture
                except Exception: pass
            if max_aperture is not None:
                try: cam.LensSettings.MaxFStop = max_aperture
                except Exception: pass
            if dof_blade_count is not None:
                try: cam.LensSettings.DiaphragmBladeCount = dof_blade_count
                except Exception: pass

            try: cam.post_edit_change()
            except Exception: pass

        except Exception as e:
            ue.log_warning(f'spawn_camera (cine): {e}. Trying standard CameraActor...')
            camera_type = 'standard'

    # Standard CameraActor
    if camera_type == 'standard' or actor is None:
        try:
            from unreal_engine.classes import CameraActor
            actor = world.actor_spawn(CameraActor)
        except Exception as e:
            ue.log_warning(f'spawn_camera (standard): {e}')
            # NOTE: CameraActor spawn may fail at runtime in some UE configurations.
            pass  # editor-only fallback
            return None

    _set_transform(actor, location, rotation, FVector(1, 1, 1))

    # Panini projection
    if cfg.get('panini', False):
        d = cfg.get('panini_d', 0.5)
        s = cfg.get('panini_s', 0.05)
        pct = cfg.get('screen_percentage', 150)
        _exec_console(f'r.Upscale.Panini.D {d}')
        _exec_console(f'r.Upscale.Panini.S {s}')
        _exec_console(f'r.ScreenPercentage {pct}')
        ue.log(f'spawn_camera: Panini ON (D={d}, S={s}, ScreenPercentage={pct}). '
               'Set this camera as view target: '
               'get_world().get_player_controller(0).SetViewTarget(cam)')
    else:
        _exec_console('r.Upscale.Panini.D 0')
        _exec_console('r.Upscale.Panini.S 0')
        _exec_console('r.ScreenPercentage 100')

    # View through the camera
    if set_view_target:
        try:
            pc = _get_world().get_player_controller(0)
            pc.SetViewTargetWithBlend(actor, max(view_blend_time, 0.0))
        except Exception as e:
            ue.log_warning(f'spawn_camera: SetViewTarget failed: {e}')

    return actor


def disable_panini():
    """Disable Panini projection and restore native screen percentage."""
    _exec_console('r.Upscale.Panini.D 0')
    _exec_console('r.Upscale.Panini.S 0')
    _exec_console('r.ScreenPercentage 100')


# spawn_camera_pawn — DefaultPawn + CineCameraComponent (possessable, flyable)

def spawn_camera_pawn(location=None, rotation=None,
                      preset=None,
                      focal_length=None,
                      aperture=None,
                      sensor_width=None,
                      focus_distance=None,
                      min_focal_length=None,
                      max_focal_length=None,
                      min_aperture=None,
                      max_aperture=None,
                      dof_blade_count=None,
                      possess=True,
                      max_speed=1200.0):
    """
    Spawn a DefaultPawn with a CineCameraComponent attached — possessable
    and flyable with standard WASD + mouse-look input.

    Unlike spawn_camera (which spawns a CineCameraActor that can only be a
    ViewTarget), this returns a Pawn that PlayerController.Possess() accepts.
    DefaultPawn ships with a DefaultPawnMovementComponent that provides
    noclip-style flight out of the box.

    Parameters
    ----------
    preset        : str  — one of CAMERA_PRESETS keys
    possess       : bool — auto-possess with player controller 0 after spawn
    max_speed     : float — DefaultPawnMovementComponent MaxSpeed (UE units/sec)
    (remaining lens/DOF params match spawn_camera)

    Returns
    -------
    pawn (DefaultPawn with CineCameraComponent)
    """
    world = _get_world()

    # Build config from preset + manual overrides (mirrors spawn_camera)
    cfg = dict(CAMERA_PRESETS.get('default'))
    if preset and preset in CAMERA_PRESETS:
        cfg.update(CAMERA_PRESETS[preset])
    if focal_length   is not None: cfg['focal_length'] = focal_length
    if aperture       is not None: cfg['aperture'] = aperture
    if sensor_width   is not None: cfg['sensor_width'] = sensor_width
    if focus_distance is not None: cfg['focus_distance'] = focus_distance

    try:
        from unreal_engine.classes import DefaultPawn, CineCameraComponent
    except Exception as e:
        ue.log_warning(f'spawn_camera_pawn: cannot import classes: {e}')
        return None

    try:
        pawn = world.actor_spawn(DefaultPawn)
    except Exception as e:
        ue.log_warning(f'spawn_camera_pawn: actor_spawn(DefaultPawn) failed: {e}')
        return None

    _set_transform(pawn, location, rotation, FVector(1, 1, 1))

    # Attach CineCameraComponent. When the pawn is possessed, the player
    # controller uses this component as the view (bFindCameraComponentWhenViewTarget).
    try:
        cam = pawn.add_actor_component(CineCameraComponent, 'CineCameraComponent')
        cam.CurrentFocalLength = cfg['focal_length']
        cam.CurrentAperture = cfg['aperture']

        try:
            cam.Filmback.SensorWidth = cfg['sensor_width']
            cam.Filmback.SensorHeight = cfg['sensor_width'] * 9.0 / 16.0
        except Exception:
            pass

        try:
            cam.FocusSettings.ManualFocusDistance = cfg['focus_distance']
            cam.FocusSettings.FocusMethod = 1  # EFocusMethod::Manual
        except Exception:
            pass

        if min_focal_length is not None:
            try: cam.LensSettings.MinFocalLength = min_focal_length
            except Exception: pass
        if max_focal_length is not None:
            try: cam.LensSettings.MaxFocalLength = max_focal_length
            except Exception: pass
        if min_aperture is not None:
            try: cam.LensSettings.MinFStop = min_aperture
            except Exception: pass
        if max_aperture is not None:
            try: cam.LensSettings.MaxFStop = max_aperture
            except Exception: pass
        if dof_blade_count is not None:
            try: cam.LensSettings.DiaphragmBladeCount = dof_blade_count
            except Exception: pass

        try: cam.post_edit_change()
        except Exception: pass
    except Exception as e:
        ue.log_warning(f'spawn_camera_pawn: attach CineCameraComponent failed: {e}')

    # Tune flight speed on the built-in movement component
    try:
        mc = pawn.get_actor_component_by_type(
            ue.find_class('DefaultPawnMovementComponent'))
        if mc is not None:
            mc.MaxSpeed = max_speed
    except Exception:
        pass

    # Possess with player controller 0 — this auto-sets view target to the pawn
    if possess:
        try:
            pc = world.get_player_controller(0)
            try: pc.UnPossess()
            except Exception: pass
            pc.Possess(pawn)
        except Exception as e:
            ue.log_warning(f'spawn_camera_pawn: Possess failed: {e}')

    return pawn


# spawn_class / spawn_blueprint

def spawn_class(uclass, location=None, rotation=None, scale=None):
    """Spawn an arbitrary UClass."""
    world = _get_world()
    actor = world.actor_spawn(uclass)
    _set_transform(actor, location, rotation, scale)
    return actor


def spawn_blueprint(bp_path, location=None, rotation=None, scale=None):
    """
    Spawn an actor from a Blueprint asset path.
    Example: spawn_blueprint('/Game/Blueprints/BP_MyActor', FVector(0,0,100))
    """
    world = _get_world()
    bp = load_blueprint_class(bp_path)
    actor = world.actor_spawn(bp)
    _set_transform(actor, location, rotation, scale)
    return actor


# spawn_earth — Cesium globe with tile overlay presets

# Ion Asset IDs for CesiumIonRasterOverlay
EARTH_PRESETS = {
    'satellite':        2,     # Bing Maps Aerial (satellite imagery)
    'satellite_labels': 3,     # Bing Maps Aerial with Labels
    'map':              4,     # Bing Maps Road (street map)
    'night':            3812,  # Earth at Night
}

def spawn_earth(location=None, rotation=None, scale=FVector(0.00001, 0.00001, 0.00001),
                preset='satellite',
                asset_id=None,
                bp_path='/Game/Blueprints/Assets/BP_CesiumEarth'):
    """
    Spawn a BP_CesiumEarth actor and configure its raster overlay.

    Requires the Cesium for Unreal plugin and a BP_CesiumEarth blueprint
    that wraps a Cesium3DTileset with a CesiumIonRasterOverlay component.

    Parameters
    ----------
    preset    : str  — one of 'satellite', 'satellite_labels', 'map', 'night'
    asset_id  : int  — override preset with a specific Cesium Ion Asset ID
    bp_path   : str  — UE content path to BP_CesiumEarth

    Cesium Ion Asset IDs
    --------------------
    2    Bing Maps Aerial (satellite)
    3    Bing Maps Aerial with Labels
    4    Bing Maps Road (street map)
    3812 Earth at Night
    Any other public/private Cesium Ion asset ID is accepted via asset_id=.

    Returns
    -------
    actor
    """
    world = _get_world()
    if scale is None:
        scale = FVector(0.00001, 0.00001, 0.00001)

    resolved_id = asset_id
    if resolved_id is None:
        resolved_id = EARTH_PRESETS.get(preset)
        if resolved_id is None:
            ue.log_warning(
                f'spawn_earth: unknown preset "{preset}". '
                f'Choose from: {list(EARTH_PRESETS.keys())} or pass asset_id=.')
            return None

    try:
        bp = load_blueprint_class(bp_path)
        actor = world.actor_spawn(bp)
    except Exception as e:
        ue.log_warning(f'spawn_earth: could not load BP_CesiumEarth at "{bp_path}": {e}')
        return None

    # Set the raster overlay Ion Asset ID
    try:
        overlay = actor.get_actor_component('CesiumIonRasterOverlay')
        overlay.IonAssetID = resolved_id
        ue.log(f'spawn_earth: set CesiumIonRasterOverlay.IonAssetID = {resolved_id} '
               f'(preset="{preset}")')
    except Exception as e:
        ue.log_warning(
            f'spawn_earth: could not set IonAssetID ({e}). '
            'Make sure BP_CesiumEarth has a CesiumIonRasterOverlay component '
            'named "CesiumIonRasterOverlay".')

    _set_transform(actor, location, rotation, scale)
    return actor


# spawn_table — render an nd_table.Table as Text3D actors
# TODO: use instanced static meshes for the gridlines, add the holes in the block cheese
def spawn_table(table, location=None, world_location=None,
                orientation='wall_table', render_gridlines=True,
                render_text=True, cell_spacing=100.0, auto_size=True,
                editable=True, cube_cells=False):
    """
    Render an nd_table.Table as Text3D actors in the world.

    Parameters
    ----------
    table           : nd_table.ndtable.Table, or the file of a saved one
    location        : FVector | None  (world origin; alias for world_location)
    orientation     : 'wall_table' | 'ground_table'
    render_gridlines: bool
    render_text     : bool
    cell_spacing    : float  UE units between cells
    auto_size       : bool   when True, the table refits its row/column
                             extents after a Text3D edit (via
                             ``renderer.recompute_layout()``); when False
                             the table keeps its current cell sizes.
    editable        : bool   click a cell to type in it, Ctrl+Enter to run it
                             (results land in ``cell_actor.cell_data``).
    cube_cells      : bool   every cell the same square / cube (the size of
                             the biggest row, column or layer).

    Returns
    -------
    UnrealTableRenderer instance  (holds .cell_actors, .gridline_actors)
    """
    from ue_math.nd_table.unreal_integration import UnrealTableRenderer
    if isinstance(table, str):
        from ue_math.nd_table.ndtable import Table
        table = Table.load(table)
    loc = world_location or location or FVector(0, 0, 0)
    renderer = UnrealTableRenderer(
        world=_get_world(),
        cell_spacing=cell_spacing,
        orientation_preset=orientation,
        text_mode='3d',
        auto_size=auto_size,
        editable=editable,
        cube_cells=cube_cells,
    )
    renderer.render_table(table, world_location=loc,
                          render_gridlines=render_gridlines,
                          render_text=render_text)
    return renderer


# spawn_table_actor — PyActor-hosted table with per-frame resize tick

def spawn_table_actor(table=None, location=None, rotation=None,
                      orientation='wall_table', cell_spacing=100.0,
                      render_gridlines=True, render_text=True,
                      enable_resize=True, auto_size=True, name=None,
                      editable=True):
    """
    Spawn a PyActorTable that owns an UnrealTableRenderer and ticks its
    gridline-resize controller every frame — no Main.tick forwarding.

    If *table* (a Table, or the file of a saved one) is supplied it is
    rendered immediately. Otherwise call
    ``actor.get_py_proxy().set_table(t)`` once the Table is ready.

    Returns the PyActor. Access the underlying renderer via
    ``actor.get_py_proxy().renderer`` or the convenience proxies
    ``cell_actors`` / ``gridline_actors``.
    """
    actor = spawn_pyactor(
        'actors.pyactor_table', 'PyActorTable',
        location=location, rotation=rotation,
        name=name if name else 'Table')
    if actor is None:
        return None
    try:
        proxy = actor.get_py_proxy()
        if proxy is not None:
            proxy.orientation = orientation
            proxy.cell_spacing = cell_spacing
            proxy.render_gridlines = render_gridlines
            proxy.render_text = render_text
            proxy.enable_resize = enable_resize
            proxy.auto_size = auto_size
            proxy.editable = editable
            # A named table is reachable from formulas: =prices.A1
            proxy.table_name = name
            if isinstance(table, str):
                proxy.load(table)
            elif table is not None:
                proxy.set_table(table)
    except Exception as e:
        ue.log_warning(f'spawn_table_actor: configure failed: {e}')
    return actor


# spawn_nd_table — comprehensive nD table grid (2D 10x10 through 7D)

def spawn_nd_table(location=None, rotation=None, scale=None,
                   source_path=None, cube_cells=False):
    """
    Spawn the comprehensive nD table grid (2D through 7D).

    Wraps ``nd_table.test_nd_table_grid``.  Mirrors spawn_icon-style
    inputs for consistency (location/rotation/scale ignored beyond
    *location* — the grid lays itself out internally; the renderers are
    returned so callers can post-transform if needed).

    Parameters
    ----------
    location    : FVector  — base location for the grid (default (0, 0, 700))
    source_path : str      — optional path attached to the renderers for
                             downstream identification.

    Returns
    -------
    list of UnrealTableRenderer, one per table (each holds .cell_actors,
    .gridline_actors)
    """
    from ue_math.nd_table import test_nd_table_grid

    if location is None:
        location = FVector(0, 0, 700)

    renderers = test_nd_table_grid(base_location=location,
                                   cube_cells=cube_cells)

    if source_path is not None:
        for renderer in renderers:
            renderer.source_path = source_path
    return renderers


# spawn_text3d — Text3D actor (BP_Cell) with arbitrary text

def spawn_text3d(text='', location=None, rotation=None, scale=None,
                 bp_path='/Game/Blueprints/Assets/BP_Cell.BP_Cell',
                 component_name='Text3DComponent',
                 source_path=None,
                 generate_overlap_events=True,
                 enable_collision=True):
    """
    Spawn a BP_Cell actor and set its Text3DComponent text.

    Mirrors the spawn_icon parameter style: payload (text) + location/rotation
    /scale + bp_path + component_name + source_path.

    Parameters
    ----------
    text                    : str  — content for Text3DComponent.Text
    bp_path                 : str  — Blueprint path (default BP_Cell)
    component_name          : str  — Text3D component to find on the actor
    source_path             : str  — optional file path attached as
                                     ``actor.source_path`` for click handlers
    generate_overlap_events : bool — enable overlap events on the Text3D
                                     component (needed for click traces)
    enable_collision        : bool — enable actor collision so the Text3D
                                     bounds can be hit-traced

    Returns
    -------
    actor or None
    """
    actor = spawn_blueprint(bp_path, location, rotation, scale)
    if actor is None:
        ue.log_warning(f'spawn_text3d: spawn_blueprint failed for "{bp_path}"')
        return None

    # Set Text3D content + collision
    try:
        t3d = actor.get_actor_component(component_name)
    except Exception as e:
        ue.log_warning(f'spawn_text3d: get_actor_component("{component_name}") failed: {e}')
        t3d = None

    if t3d is not None:
        # White or black (display_settings.dark_mode); before the text, so
        # the glyphs are built with it
        import display_settings
        display_settings.paint_text(t3d)
        try:
            t3d.Text = text
        except Exception as e:
            ue.log_warning(f'spawn_text3d: setting Text failed: {e}')
        if generate_overlap_events:
            try:
                t3d.SetGenerateOverlapEvents(True)
            except Exception:
                pass
            try:
                t3d.bGenerateOverlapEvents = True
            except Exception:
                pass
    else:
        ue.log_warning(
            f'spawn_text3d: no "{component_name}" component on "{bp_path}"')

    if enable_collision:
        try:
            actor.SetActorEnableCollision(True)
        except Exception:
            pass

    if source_path is not None:
        try:
            actor.source_path = source_path
        except Exception as e:
            ue.log_warning(f'spawn_text3d: could not attach source_path: {e}')

    return actor


# spawn_text3d_pyactor — BP_PyActorEmpty (Python host) + BP_Cell (Text3D child)
#
# Returns the BP_PyActorEmpty parent. The spawned BP_Cell is attached to it and
# stored as ``parent.text3d_actor`` for the Python proxy to consume on first
# tick (see project_pyactor_attr_after_spawn memory — attrs set after
# spawn_pyactor are not visible in begin_play).

def spawn_text3d_pyactor(python_module, python_class,
                         text='', location=None, rotation=None, scale=None,
                         pyactor_bp_path='/Game/Blueprints/Assets/BP_PyActorEmpty.BP_PyActorEmpty',
                         text3d_bp_path='/Game/Blueprints/Assets/BP_Cell.BP_Cell',
                         component_name='Text3DComponent',
                         source_path=None,
                         generate_overlap_events=True,
                         enable_collision=True,
                         name=None):
    """
    Spawn a BP_PyActorEmpty hosting *python_module.python_class* and attach a
    BP_Cell Text3D actor to it.

    Same end result as spawn_text3d (a Text3D actor with *text* set), but the
    actor is parented under a BP_PyActorEmpty so a Python proxy can run
    alongside it. The Text3D child is stored as ``parent.text3d_actor`` and
    the Python proxy reads it on first tick.

    Parameters
    ----------
    python_module, python_class : str — Python proxy on the BP_PyActorEmpty
    text                        : str — Text3DComponent.Text on the child
    pyactor_bp_path             : str — host Blueprint (default BP_PyActorEmpty)
    text3d_bp_path              : str — Text3D Blueprint  (default BP_Cell)
    component_name              : str — Text3D component name on the child
    source_path                 : str — attached as ``parent.source_path`` AND
                                        ``child.source_path``
    generate_overlap_events,
    enable_collision            : bool — forwarded to spawn_text3d for the
                                         child BP_Cell

    Returns
    -------
    parent BP_PyActorEmpty actor (or None on failure)
    """
    parent = spawn_pyactor(python_module, python_class,
                           location=location, rotation=rotation, scale=scale,
                           bp_path=pyactor_bp_path,
                           source_path=source_path,
                           name=name or python_class)
    if parent is None:
        ue.log_warning(
            f'spawn_text3d_pyactor: spawn_pyactor failed for '
            f'"{python_module}.{python_class}"')
        return None

    text3d_actor = spawn_text3d(text=text,
                                location=location, rotation=rotation, scale=scale,
                                bp_path=text3d_bp_path,
                                component_name=component_name,
                                source_path=source_path,
                                generate_overlap_events=generate_overlap_events,
                                enable_collision=enable_collision)
    if text3d_actor is None:
        ue.log_warning('spawn_text3d_pyactor: spawn_text3d for child returned None')
        return parent

    # Attach child -> parent so the Text3D follows the BP_PyActorEmpty.
    # Default attach rules (SnapLoc/KeepRot/SnapScale per
    # attach_to_component_snap_defaults memory) zero the relative location;
    # parent and child were spawned at the same world transform so the child
    # stays put.
    try:
        text3d_actor.attach_to_actor(parent)
    except Exception as e:
        ue.log_warning(f'spawn_text3d_pyactor: attach_to_actor failed: {e}')

    # Hand the child to the Python proxy. attr is set AFTER spawn_pyactor's
    # actor_spawn finished BeginPlay, so the proxy must read it on first tick
    # (project_pyactor_attr_after_spawn memory).
    try:
        parent.text3d_actor = text3d_actor
    except Exception as e:
        ue.log_warning(
            f'spawn_text3d_pyactor: could not attach text3d_actor attr: {e}')

    return parent


# spawn_text3d_executor — Text3D pyactor that runs its text as Python on Ctrl+Enter

def spawn_text3d_executor(text='', location=None, rotation=None, scale=None,
                          pyactor_bp_path='/Game/Blueprints/Assets/BP_PyActorEmpty.BP_PyActorEmpty',
                          text3d_bp_path='/Game/Blueprints/Assets/BP_Cell.BP_Cell',
                          component_name='Text3DComponent',
                          source_path=None,
                          name=None):
    """
    Spawn a Text3D pyactor whose Text3DComponent.Text is executed as Python
    when the user presses Ctrl+Enter.

    Hosted on BP_PyActorEmpty with a BP_Cell Text3D child — same structure as
    spawn_text3d_pyactor, with the Python proxy fixed to
    pyactor_text3d_executor.PyActorText3DExecutor.

    Returns the BP_PyActorEmpty parent (the Text3D child is at
    ``actor.text3d_actor``).
    """
    return spawn_text3d_pyactor(
        'actors.pyactor_text3d_executor', 'PyActorText3DExecutor',
        text=text, location=location, rotation=rotation, scale=scale,
        pyactor_bp_path=pyactor_bp_path,
        text3d_bp_path=text3d_bp_path,
        component_name=component_name,
        source_path=source_path,
        name=name or 'Text3DExecutor')


_focus_tickers = []  # UEP GCs tickers with no live reference


def spawn_focused_text3d_executor(text='', distance=700.0, focus_delay=0.1,
                                  screen_x=0.92, screen_y=0.85):
    """
    Spawn a Text3D executor in front of the player camera (upright, facing
    the camera) and give it keyboard focus with the caret at the end of
    *text*, so the user can start typing immediately.

    It sits *distance* cm away, offset toward the top-left of the view:
    *screen_x* / *screen_y* are fractions (0 = centre, 1 = edge) of the
    visible half-width / half-height to shift left / up.

    Focus is applied after *focus_delay* seconds so Text3D has built its
    glyph geometry (the caret placement reads it).

    Returns the BP_PyActorEmpty parent (child at ``.text3d_actor``).
    """
    from actors.pyactor_text3d import PyActorText3D

    location, rotation = FVector(0, 0, 200), FRotator(0, 0, 0)
    try:
        # ue.get_player_controller doesn't exist at module level (it's a
        # UObject method), so go through the world like the rest of this file.
        pcm = _get_world().get_player_controller(0).PlayerCameraManager
        cam_loc = pcm.GetCameraLocation()
        cam_rot = pcm.GetCameraRotation()
        fwd = KismetMathLibrary.GetForwardVector(cam_rot)
        right = KismetMathLibrary.GetRightVector(cam_rot)
        up = KismetMathLibrary.GetUpVector(cam_rot)
        # Park it in the top-left of the view: offset by a fraction of the
        # visible half-width/height at this distance (16:9 assumed).
        try:
            fov = float(pcm.GetFOVAngle())
        except Exception:
            fov = 90.0
        half_w = distance * math.tan(math.radians(fov) / 2.0)
        half_h = half_w * 9.0 / 16.0
        location = (cam_loc + fwd * distance
                    - right * (half_w * screen_x)
                    + up * (half_h * screen_y))
        # Text3D reads left→right along +Y when viewed looking down +X, so
        # matching the camera's yaw makes it face the viewer. Keep it upright.
        rotation = FRotator(0, 0, 0)
        rotation.yaw = cam_rot.yaw
    except Exception as e:
        ue.log_warning(f'spawn_focused_text3d_executor: camera lookup failed ({e})')

    parent = spawn_text3d_executor(text=text, location=location, rotation=rotation)
    child = getattr(parent, 'text3d_actor', None) if parent is not None else None
    if child is None:
        ue.log_warning('spawn_focused_text3d_executor: no Text3D child spawned')
        return parent

    # Register for typing now (the executor would only do it on its first
    # tick) so focus can be set right away.
    PyActorText3D.register_actor(child)
    PyActorText3D._ensure_global_typing()
    # The key that triggered this spawn may still be held; mark every
    # currently-down key as already seen so it isn't typed into the new cell.
    PyActorText3D._mark_held_keys_seen()

    def _focus(_dt):
        try:
            t3d = child.get_actor_component(PyActorText3D.TEXT_COMPONENT_NAME)
            cur = str(t3d.Text or '') if t3d is not None else ''
            PyActorText3D._set_focused_actor(child)
            n = len(cur)
            PyActorText3D._string_idx = n
            PyActorText3D._anchor = n
            PyActorText3D._hide_highlights()
            if not PyActorText3D.show_cursor_at(
                    child, PyActorText3D._string_idx_to_glyph(cur, n),
                    string_idx=n, text=cur):
                # Empty text has no glyph geometry — park the caret at the
                # actor's origin instead.
                proxy = PyActorText3D._get_or_spawn_cursor(child)
                if proxy is not None:
                    proxy.move_to(child.get_actor_location(),
                                  FVector(0.01, 0.04, 0.5),
                                  child.get_actor_rotation())
            ue.log('Text3D executor spawned + focused (Ctrl+Enter to run)')
        except Exception as e:
            ue.log_warning(f'spawn_focused_text3d_executor: focus failed: {e}')
        return False

    _focus_tickers.append(ue.add_ticker(_focus, focus_delay))
    del _focus_tickers[:-8]
    return parent


# spawn_latex — Text3D executor that typesets its text as LaTeX, in solid 3D

def spawn_latex(source='', location=None, rotation=None, scale=None, size=None,
                depth=None, color=None, anchor='bottom', edit=False,
                source_path=None, name=None):
    r"""
    Show LaTeX as solid 3D characters. Click them to edit the source below them,
    Ctrl+Enter or Escape when done. Doesn't need LaTeX installed, see
    ue_math/latex.

    source    math: r'\frac{a}{b}', r'a &= b \\ c &= d', environments, or text
              with math in it: r'Let $x>0$. Then $$x^2>0$$'
    size      UU per em (default: about like Text3D's text)
    depth     UU from front to back (default: 0.18 em)
    color     linear RGB (default: black, like Text3D's text); also \color{..} and \textcolor{..}{..} in the source
    anchor    what is at *location*: 'bottom' the lower left corner, 'baseline'
              the left end of the first baseline, 'center' the middle. The
              viewer looks along +X
    edit      start editing at once

    Returns the BP_PyActorEmpty parent (Text3D child at ``.text3d_actor``);
    actor.get_py_proxy() has set_source(), source, errors, edit() and finish().
    """
    parent = spawn_text3d_pyactor(
        'actors.pyactor_latex', 'PyActorLatex', text=source, location=location,
        rotation=rotation, scale=scale, source_path=source_path,
        name=name or 'LaTeX')
    if parent is None or getattr(parent, 'text3d_actor', None) is None:
        ue.log_warning('spawn_latex: no Text3D child spawned')
        return parent
    try:
        proxy = parent.get_py_proxy()
        proxy.setup(source, size, depth, color, anchor, FTransform(
            location or FVector(0, 0, 0), rotation or FRotator(0, 0, 0),
            scale or FVector(1, 1, 1)))
        if edit:
            proxy.edit()
    except Exception as e:
        ue.log_warning(f'spawn_latex: {e!r}')
        parent.text3d_actor.actor_destroy()
        parent.actor_destroy()
        return None
    return parent


def spawn_focused_latex(source='', distance=400.0):
    """spawn_latex() in front of the player camera, ready for typing."""
    location, rotation = FVector(0, 0, 200), FRotator(0, 0, 0)
    try:
        pcm = _get_world().get_player_controller(0).PlayerCameraManager
        cam_rot = pcm.GetCameraRotation()
        location = (pcm.GetCameraLocation()
                    + KismetMathLibrary.GetForwardVector(cam_rot) * distance)
        rotation.yaw = cam_rot.yaw
    except Exception as e:
        ue.log_warning(f'spawn_focused_latex: camera lookup failed ({e})')
    return spawn_latex(source, location, rotation, edit=True)


# spawn_focused_shell_executor — Text3D command line (Enter runs it as a shell
# command) placed at a given spot and focused for typing

def focus_text3d(child, focus_delay=0.1, log_msg='Text3D focused'):
    """Give the Text3D actor *child* keyboard focus with the caret at the
    end of its text, after *focus_delay* seconds (glyphs must exist first).
    Same steps spawn_focused_text3d_executor uses."""
    from actors.pyactor_text3d import PyActorText3D

    PyActorText3D.register_actor(child)
    PyActorText3D._ensure_global_typing()
    PyActorText3D._mark_held_keys_seen()

    def _focus(_dt):
        try:
            t3d = child.get_actor_component(PyActorText3D.TEXT_COMPONENT_NAME)
            cur = str(t3d.Text or '') if t3d is not None else ''
            PyActorText3D._set_focused_actor(child)
            n = len(cur)
            PyActorText3D._string_idx = n
            PyActorText3D._anchor = n
            PyActorText3D._hide_highlights()
            if not PyActorText3D.show_cursor_at(
                    child, PyActorText3D._string_idx_to_glyph(cur, n),
                    string_idx=n, text=cur):
                proxy = PyActorText3D._get_or_spawn_cursor(child)
                if proxy is not None:
                    s = child.get_actor_scale()
                    proxy.move_to(child.get_actor_location(),
                                  FVector(0.01, 0.04 * s.y, 0.5 * s.z),
                                  child.get_actor_rotation())
            ue.log(log_msg)
        except Exception as e:
            ue.log_warning(f'focus_text3d: focus failed: {e}')
        return False

    _focus_tickers.append(ue.add_ticker(_focus, focus_delay))
    del _focus_tickers[:-8]


def spawn_focused_shell_executor(text='', location=None, rotation=None, scale=None,
                                 shell=None, focus=True, focus_delay=0.1,
                                 name='ShellExecutor'):
    """
    Spawn a Text3D shell prompt (actors.pyactor_shell_executor) at
    *location* and focus it so typing goes straight in. Enter runs the line.

    *shell*: optional object with ``run(cmd)`` that receives each command
    (attached as ``parent.shell``; without it commands run in PowerShell and
    print to the log).

    Returns the BP_PyActorEmpty parent (Text3D child at ``.text3d_actor``).
    """
    parent = spawn_text3d_pyactor(
        'actors.pyactor_shell_executor', 'PyActorShellExecutor',
        text=text, location=location, rotation=rotation, scale=scale, name=name)
    if parent is None:
        return None
    if shell is not None:
        try:
            parent.shell = shell
        except Exception as e:
            ue.log_warning(f'spawn_focused_shell_executor: could not attach shell: {e}')
    child = getattr(parent, 'text3d_actor', None)
    if child is None:
        ue.log_warning('spawn_focused_shell_executor: no Text3D child spawned')
        return parent
    if focus:
        focus_text3d(child, focus_delay, 'Shell executor spawned + focused (Enter to run)')
    return parent


# spawn_desktop_icons — grid of BP_Icon actors from a folder's shell icons

def spawn_desktop_icons(location=None, desktop_path=None, spacing=150,
                        max_icons=50):
    """
    Scan a folder (default: Windows Desktop) for files, extract their Windows
    shell icons via system_tools.icon_to_image, and spawn a grid of BP_Icon actors.

    Parameters
    ----------
    location     : FVector  — world origin of the grid bottom-left icon
    desktop_path : str | None  — folder to scan; defaults to user Desktop
    spacing      : float  — UE units between icon centres (default 150)
    max_icons    : int    — cap on number of icons spawned

    Returns
    -------
    list of spawned icon actors
    """
    import math
    from system_tools.icon_to_image import get_folder_icons

    loc = location or FVector(0, 0, 0)
    folder = desktop_path or os.path.join(os.path.expanduser('~'), 'Desktop')

    try:
        icons = get_folder_icons(folder)   # {path: PIL Image}
    except Exception as e:
        ue.log_warning(f'spawn_desktop_icons: could not scan "{folder}": {e}')
        return []

    paths = list(icons.items())[:max_icons]
    cols = max(1, int(math.ceil(math.sqrt(len(paths)))))
    actors = []

    for i, (path, pil_img) in enumerate(paths):
        col = i % cols
        row = i // cols
        icon_loc = FVector(
            loc.x,
            loc.y + col * spacing,
            loc.z + row * spacing,
        )
        try:
            actor = spawn_icon(pil_img, location=icon_loc, source_path=path)
            if actor:
                actors.append(actor)
        except Exception as e:
            ue.log_warning(f'spawn_desktop_icons: spawn_icon failed for "{path}": {e}')

    ue.log(f'spawn_desktop_icons: spawned {len(actors)} icons from "{folder}"')
    return actors


# spawn_system_monitor — dynamic PyActor hosting a live sysinfo ticker

def spawn_system_monitor(location=None, rotation=None, scale=None,
                         name='SysMon'):
    """
    Spawn a system monitor PyActor with Text3DComponent.
    The Python component updates its text every 2 seconds automatically.

    Requires:
      - sysinfo.py in Scripts/system_tools/
      - activity_tracker.py daemon running (optional; gracefully skipped)
    """
    actor = spawn_pyactor(
        'actors.pyactor_sysmon', 'PyActorSysmon',
        location=location, rotation=rotation, scale=scale,
        components=[dict(class_name='Text3DComponent',
                         name='Text3DComponent', root=True)],
        name=name)
    # Set default text while waiting for first update
    try:
        t3d = find_component(actor, 'Text3DComponent')
        if t3d:
            t3d.Text = 'Loading...'
    except Exception:
        pass
    return actor


# spawn_camera_actor — dynamic PyActor hosting a CineCameraComponent

def spawn_camera_actor(location=None, rotation=None,
                       camera_type='normal', name=None):
    """
    Spawn a camera PyActor: a cube that, when clicked, replaces the drone's
    first-person camera with this camera_type (click again to undo).

    camera_type options:
      'normal'        Standard 35mm full-frame
      'cinematic'     Wide 24mm f/2.8
      'macro'         Extreme bokeh 50mm f/0.95
      'bokeh'         Portrait 85mm f/1.4
      'bokeh_tele'    Telephoto 135mm f/1.8
      'panini'        14mm + Panini projection
      'cctv'          6mm 1/3" sensor
      'anamorphic'    40mm anamorphic
      'orthographic'  Orthographic projection

    Returns the spawned actor; its Python component (PyActorCamera) handles
    lens/DOF settings automatically in begin_play.
    """
    actor = spawn_pyactor(
        'actors.pyactor_camera', 'PyActorCamera',
        location=location, rotation=rotation,
        components=[
            dict(class_name='CineCameraComponent',
                 name='CineCameraComponent', root=True),
            # The cube to click: puts this camera on the drone.
            dict(class_name='StaticMeshComponent',
                 name='ClickProxy',
                 mesh='/Engine/BasicShapes/Cube.Cube'),
        ],
        name=name if name else f'Camera_{camera_type}')
    if actor is None:
        return None
    try:
        actor.camera_type = camera_type
    except Exception:
        pass
    return actor


# spawn_web_browser — BP_WebBrowser (WidgetComponent hosting W_WebBrowser)
# Clicking / typing / scrolling into it: actors/pyactor_web_browser_input.py

WEB_BROWSER_BP_PATH = '/Game/Blueprints/Assets/BP_WebBrowser.BP_WebBrowser'
WEB_BROWSER_DEFAULT_URL = 'https://www.google.com'


def _normalize_url(url):
    url = (url or '').strip()
    if url and '://' not in url and not url.startswith(('about:', 'file:')):
        url = 'https://' + url
    return url


def web_browser_load_url(actor, url):
    """Point a spawned BP_WebBrowser at *url*. Returns True on success."""
    from actors.pyactor_web_browser_input import browser_widget
    url = _normalize_url(url)
    try:
        browser = browser_widget(actor)
        if browser is None:
            return False
        browser.LoadURL(url)
        return True
    except Exception as e:
        ue.log_warning(f'web_browser_load_url: {e}')
        return False


def spawn_web_browser(url=None, location=None, rotation=None, scale=None,
                      draw_size=None, bp_path=WEB_BROWSER_BP_PATH,
                      load_delay=0.25, interactive=True):
    """Spawn BP_WebBrowser (a 3D WidgetComponent showing W_WebBrowser) and
    open *url* in it ('www.x.com' gets https:// added).

    The URL is set as the widget's InitialURL straight away, and LoadURL is
    called again after *load_delay* seconds, because the Slate browser
    only exists once the WidgetComponent has drawn the widget.

    interactive: click the page to focus it (then type / scroll into it);
                 click elsewhere or press Esc to let go.
    draw_size:   optional (width, height) in pixels for the WidgetComponent.
    """
    from actors import pyactor_web_browser_input as web_input
    url = _normalize_url(url or WEB_BROWSER_DEFAULT_URL)
    actor = spawn_blueprint(bp_path, location, rotation, scale)
    if actor is None:
        ue.log_warning(f'spawn_web_browser: could not spawn {bp_path}')
        return None

    if draw_size is not None:
        try:
            from unreal_engine import FVector2D
            comp = find_component(actor, web_input.WIDGET_COMPONENT)
            comp.SetDrawSize(FVector2D(float(draw_size[0]),
                                       float(draw_size[1])))
        except Exception as e:
            ue.log_warning(f'spawn_web_browser: SetDrawSize failed: {e}')

    def _set_initial(browser):
        try:
            browser.set_property('InitialURL', url)
            return True
        except Exception as e:
            ue.log_warning(f'spawn_web_browser: InitialURL not set: {e}')
            return False

    browser = web_input.browser_widget(actor)
    state = {'initial': browser is not None and _set_initial(browser),
             'stale': None, 'tries': 0, 'sent': -999,
             'found': 0, 'loads': 0, 'last': None, 'why': ''}

    def _why_missing():
        try:
            comp = actor.get_actor_component(web_input.WIDGET_COMPONENT)
            if comp is None:
                return f'no component {web_input.WIDGET_COMPONENT!r}'
            uw = comp.GetUserWidgetObject()
            if uw is None:
                return 'component has no user widget yet'
            return (f'{uw.get_name()} has no widget '
                    f'{web_input.BROWSER_WIDGET!r}')
        except Exception as e:
            return f'lookup error: {e}'
    target = url.rstrip('/').lower()

    # A LoadURL sent before the CEF browser window exists is dropped, and
    # the widget then shows its own InitialURL (the designer default).
    # So keep sending it each tick until the page has left the default.
    def _load(_dt):
        state['tries'] += 1
        if state['tries'] > max(1, int(10.0 / max(load_delay, 0.05))):
            ue.log_warning(
                f'spawn_web_browser: gave up loading {url}: '
                f'widget found on {state["found"]}/{state["tries"] - 1} ticks'
                f'{" (" + state["why"] + ")" if state["why"] else ""}, '
                f'LoadURL sent {state["loads"]}x, InitialURL set='
                f'{state["initial"]}, last GetUrl={state["last"]!r}')
            return False
        try:
            browser = web_input.browser_widget(actor)
            if browser is None:
                state['why'] = _why_missing()
                return True
            state['found'] += 1
            if not state['initial']:
                state['initial'] = _set_initial(browser)
            current = str(browser.GetUrl() or '').rstrip('/').lower()
            state['last'] = current
            if current == target:
                ue.log(f'spawn_web_browser: loaded {url}')
                return False
            if current:
                if state['stale'] is None:
                    state['stale'] = current      # the default page
                elif current != state['stale']:
                    return False                  # navigated (redirect ok)
                # page is live: give a sent LoadURL ~1.5 s to commit
                if state['tries'] - state['sent'] < max(1, int(1.5 / max(load_delay, 0.05))):
                    return True
            state['sent'] = state['tries']
            state['loads'] += 1
            browser.LoadURL(url)
        except Exception as e:
            ue.log_warning(f'spawn_web_browser: LoadURL failed: {e}')
        return True

    _focus_tickers.append(ue.add_ticker(_load, load_delay))
    del _focus_tickers[:-8]

    if interactive:
        try:
            web_input.register(actor)
        except Exception as e:
            ue.log_warning(f'spawn_web_browser: input not set up: {e}')
    return actor


# spawn_file_explorer — dynamic PyActor hosting the FileExplorer component

def spawn_file_explorer(location=None, rotation=None,
                        initial_path=None, name=None):
    """Spawn a FileExplorer PyActor that renders a file browser table.

    The Python component populates a Name/Size/Date/Type table via
    EverythingAPI + UnrealTableRenderer, then spawns one BP_Icon in the
    leftmost column per file row.  BP_Icon's IconSphere handles clicks
    and opens the file with the OS default handler.

    Requires:
      - Everything (Voidtools) running in background
      - Everything64.dll next to system_search/everything_api.py
      - BP_Icon at /Game/Blueprints/Assets/BP_Icon.BP_Icon
    """
    if name is None:
        if initial_path:
            leaf = os.path.basename(initial_path.rstrip('\\/')) or initial_path
            name = f'FileExplorer_{leaf}'
        else:
            name = 'FileExplorer'
    actor = spawn_pyactor(
        'actors.pyactor_file_explorer', 'FileExplorer',
        location=location, rotation=rotation, name=name)
    if actor is None:
        return None
    if initial_path is not None:
        try:
            actor.initial_path = initial_path
        except Exception:
            pass
    return actor


# spawn_plot — dynamic PyActor hosting pyactor_plotter.PyActorPlotter

def spawn_plot(function_expr='sin(x)+cos(y)',
               plot_type='surface',
               mesh_mode='mesh_section',
               orientation='ground_table',
               resolution=32,
               x_range=(-3.14159, 3.14159),
               y_range=(-3.14159, 3.14159),
               z_range=(-2.0, 2.0),
               units_per_uu=100.0,
               show_grid=True,
               location=None,
               rotation=None,
               name=None,
               colormap='viridis',
               color_function=None,
               curve_mode='tube'):
    """
    Spawn a PyActorPlotter dynamically and render *function_expr* as a 3D plot.
    No Blueprint placeholder required — uses BP_PyActorEmpty via spawn_pyactor.

    Parameters
    ----------
    function_expr : str
        Math expression of x and y, e.g. 'sin(x)+cos(y)', 'x**2-y**2',
        'sin(sqrt(x**2+y**2))'.  Supports sin/cos/tan/sqrt/log/exp/abs/pi/e.
    plot_type : str
        'surface'   — z=f(x,y) colormap mesh  (default)
        'heatmap'   — flat coloured panel
        'contour'   — contour lines
        'wireframe' — wireframe mesh
    mesh_mode : str
        'mesh_section' — one ProceduralMeshComponent section (default)
        'triangles'    — per-triangle tilted Plane actors
        'spheres'      — sphere at each vertex
        'sphere_lines' — spheres + cylinder edges
        'glb'          — one glTFRuntime actor
    orientation : str
        'ground_table' — horizontal, z rises up  (default)
        'wall_table'   — vertical panel, y down
        'wall_graph'   — vertical panel, y up
    resolution : int
        Grid samples per axis. 32 is fast; 64 is detailed.
    x_range / y_range / z_range : (float, float)
        Math-space axis limits.
    units_per_uu : float
        How many math units fit in 100 UE units (scale).
    show_grid : bool
        Draw axis grid lines.
    location / rotation : FVector / FRotator
        World transform.
    name : str
        Optional editor label. Defaults to ``Plot_<function_expr>``.
    colormap : str
        Colours for 'surface' and 'heatmap'; see ue_math_color.COLORMAPS.
    color_function : str | callable
        Colour by this f(x, y, z) instead of by height, e.g. 'atan2(y,x)'.
    curve_mode : str
        'tube' (default) or 'spline', the lines of 'contour' and 'wireframe' as
        SplineComponents with SplineMeshComponents.

    Returns
    -------
    actor | None
    """
    # PyActorPlotter.begin_play calls render() with whatever attributes are
    # set on the instance. Attributes are best applied before the tick — so
    # we patch the proxy immediately after spawn and re-render to guarantee
    # the requested params take effect (begin_play may have already fired
    # with defaults by the time we reach here).
    actor = spawn_pyactor(
        'actors.pyactor_plotter', 'PyActorPlotter',
        location=location, rotation=rotation,
        name=name if name else f'Plot_{function_expr}')
    if actor is None:
        return None

    try:
        proxy = actor.get_py_proxy()
        if proxy is not None:
            proxy.function_expr = function_expr
            proxy.plot_type = plot_type
            proxy.mesh_mode = mesh_mode
            proxy.curve_mode = curve_mode
            proxy.orientation = orientation
            proxy.resolution = resolution
            proxy.x_range = x_range
            proxy.y_range = y_range
            proxy.z_range = z_range
            proxy.units_per_uu = units_per_uu
            proxy.show_grid = show_grid
            proxy.colormap = colormap
            proxy.color_function = color_function
            proxy.render()
    except Exception as e:
        ue.log_warning(f'spawn_plot: could not configure PyActorPlotter: {e}')

    return actor


# spawn_zoom_plot — dynamic PyActor hosting pyactor_zoom_plot.PyActorZoomPlot

def spawn_zoom_plot(location=None, orientation='wall_graph', size=300.0,
                    x_range=(-2.2, 0.8), y_range=(-1.5, 1.5), colormap=None,
                    pixels=1024, name='ZoomPlot'):
    """
    Spawn a Mandelbrot set to point at and scroll. It is computed on the GPU;
    see actors/pyactor_zoom_plot.py.

    location    centre of the frame
    orientation 'wall_graph' or 'ground_table'
    size        width of the frame in UU
    x_range / y_range   what it shows first; also give the frame its shape
    colormap    name or list of '#rrggbb', see ue_math_color
    pixels      resolution of the images, along both sides

    Returns the actor | None. Its proxy has zoom_at, reset_view, set_colormap.
    """
    from actors.pyactor_zoom_plot import ORIENTATIONS, PLANE
    if orientation not in ORIENTATIONS:
        raise ValueError(f"unknown orientation '{orientation}'. "
                         f"Use one of: {', '.join(ORIENTATIONS)}")
    aspect = (y_range[1] - y_range[0]) / (x_range[1] - x_range[0])
    w = size / PLANE
    actor = spawn_pyactor(
        'actors.pyactor_zoom_plot', 'PyActorZoomPlot', location=location,
        rotation=FRotator(*ORIENTATIONS[orientation]),
        scale=FVector(w, w * aspect, 1.0), name=name,
        components=[{'class_name': 'StaticMeshComponent', 'name': 'Plane',
                     'mesh': '/Engine/BasicShapes/Plane.Plane', 'root': True}])
    if actor is None:
        return None
    try:
        proxy = actor.get_py_proxy()
        proxy.x_range, proxy.y_range, proxy.pixels = x_range, y_range, pixels
        if colormap is not None:
            proxy.colormap = colormap
        proxy.setup()
    except Exception as e:
        ue.log_warning(f'spawn_zoom_plot: {e} (materials missing? run '
                       'materials.build_zoom_materials.build() in the editor)')
        actor.actor_destroy()
        return None
    return actor


# spawn_manim — a manim scene as geometry in the world

def spawn_manim(scene=None, path=None, code=None, location=None,
                uu=40.0, fps=30, autoplay=False, panel=False, name=None):
    """
    Show a manim (manimgl) scene; click the sphere at its lower left to play,
    pause and resume it. It is recorded by a Python process in the background
    the first time (see ue_math/manim_render) and cached in Saved/Manim.

    scene     class name. Without path or code: one of
              ue_math/manim_render/examples.py. With them it may be None, for
              the last Scene in the file.
    path      .py file with the scene
    code      its source instead, e.g. from a Text3D code cell:
                  spawn_manim(code='from manimlib import *\\n'
                                   'class A(Scene):\\n'
                                   '    def construct(self):\\n'
                                   '        self.play(ShowCreation(Circle()))')
    location  centre of manim's frame; the viewer looks along +X
    uu        size of a manim unit (the frame is 14.2 x 8 of them)
    autoplay  start without a click
    panel     dark rectangle behind the scene (off by default)

    Returns the actor; actor.get_py_proxy().player has click() and state.
    """
    actor = spawn_pyactor('actors.pyactor_manim', 'PyActorManim', location=location,
                          name=name if name else f'Manim_{scene or "scene"}')
    if actor is None:
        return None
    try:
        actor.get_py_proxy().setup(scene, path, code, uu, fps, autoplay, panel)
    except Exception as e:
        ue.log_warning(f'spawn_manim: {e!r}')
        actor.actor_destroy()
        return None
    return actor


# spawn_gizmo — interactive transform gizmo (target + handles)
#
# The per-frame drag/hover tick now lives on a pyactor_gizmo.GizmoController
# PyActor, so no Main.tick forwarding is required.

def spawn_gizmo(location=None, rotation=None, scale=None,
                uobject=None, input_manager=None,
                source_path=None, name=None):
    """
    Spawn the interactive transform gizmo (target cylinder + move/rotate/
    scale/plane handles) and optionally wire up drag interaction.

    Mirrors spawn_icon-style inputs (location/rotation/scale + source_path).
    The gizmo's geometry pieces are built in code via primitives in
    ``gizmo.py``; the interaction tick is hosted by a GizmoController
    PyActor spawned via spawn_pyactor.

    Parameters
    ----------
    location      : FVector  — target spawn position (default (0, 0, 100))
    rotation      : FRotator — applied to the target after spawn
    scale         : FVector  — applied to the target after spawn
    uobject       : PyActor UObject — required for interactivity (cursor traces)
    input_manager : InputManager   — required for interactivity (LMB binds)
    source_path   : str            — optional path attached to ``target``
    name          : str            — optional editor label on the controller

    Returns
    -------
    (target_actor, handles_dict, gizmo_controller_actor_or_None)
      — the third value is the spawned GizmoController PyActor when
        uobject + input_manager were supplied, else None (static gizmo).
    """
    from gizmo import test_gizmos, _piece_off, _bbox_dynamic

    if location is None:
        location = FVector(0, 0, 100)

    target, gizmo_root, handles = test_gizmos(location=location)

    if rotation is not None or scale is not None:
        try:
            _set_transform(target, location, rotation, scale)
        except Exception as e:
            ue.log_warning(f'spawn_gizmo: post-spawn transform failed: {e}')

    if source_path is not None and target is not None:
        try:
            target.source_path = source_path
        except Exception as e:
            ue.log_warning(f'spawn_gizmo: could not attach source_path: {e}')

    pyactor = None
    if uobject is not None and input_manager is not None:
        try:
            pyactor = spawn_pyactor(
                'actors.pyactor_gizmo', 'GizmoController',
                location=location,
                name=name if name else 'GizmoController')
            proxy = pyactor.get_py_proxy()
            proxy.setup(
                uobject=uobject,
                input_manager=input_manager,
                target=target,
                handles=handles,
                # Snapshots — the module dicts also hold pieces of any
                # gizmo built later by gizmo_edit_mode.
                piece_offsets=dict(_piece_off),
                bbox_dynamic=dict(_bbox_dynamic),
            )
        except Exception as e:
            ue.log_warning(f'spawn_gizmo: GizmoController setup failed: {e}')

    return target, handles, pyactor


# File-type detection — extended with new types

TABLE_KEYWORDS = {'table', 'nd_table', 'ndtable'}
SYSMON_KEYWORDS = {'sysmon', 'system_monitor', 'systemmonitor', 'monitor'}
DESKTOP_KEYWORDS = {'desktop', 'desktop_icons', 'desktopicons'}
PLOT_KEYWORDS = {'plot', 'math_plot', 'mathplot', 'heatmap', 'surface', 'chart', 'graph'}
GIZMO_KEYWORDS = {'gizmo', 'transform_gizmo', 'transformgizmo'}
TEXT3D_KEYWORDS = {'text3d', 'text_3d', 'cell', 'bp_cell'}
NDTABLE_KEYWORDS = {'nd_table_grid', 'ndtablegrid', 'nd_grid'}
PYACTOR_KEYWORDS = {'pyactor', 'py_actor', 'pyactorempty'}
FILE_EXPLORER_KEYWORDS = {'file_explorer', 'fileexplorer', 'explorer', 'files'}
SHELL_KEYWORDS = {'shell', 'terminal', 'shell_executor'}
LATEX_KEYWORDS = {'latex', 'tex', 'formula', 'equation'}
BROWSER_KEYWORDS = {'browser', 'web_browser', 'webbrowser', 'internet_browser',
                    'internetbrowser', 'web'}
URL_PREFIXES = ('http://', 'https://', 'www.')

def spawn_icon(pil_image, location=None, rotation=None, scale=None,
               material_path='/Game/Materials/M_Icon.M_Icon',
               param_name='Texture',
               bp_path='/Game/Blueprints/Assets/BP_Icon.BP_Icon',
               component_name = 'Sphere',
               source_path=None):
    """
    Spawn a BP_Icon actor and apply *pil_image* as *param_name* texture.

    BP_Icon should have:
      • A StaticMeshComponent (sphere or any mesh)
      • A Python component pointing to pyactor_icon.IconSphere
        (hover-shrink + click-to-open handled there)

    Requires Pillow and a material at *material_path* with a
    TextureSampleParameter2D named *param_name*.

    Parameters
    ----------
    source_path : str or None
        Filesystem path the icon represents (e.g. the .exe or .png the
        PIL image was extracted from).  If provided, the path is attached
        to the spawned actor as ``actor.source_path`` so that
        ``pyactor_icon.IconSphere`` can open it on click using the OS
        default handler (``os.startfile`` on Windows — same as a Windows
        Explorer double-click).
    """
    if location is None:
        location = FVector(0, 0, 0)
    if rotation is None:
        rotation = FRotator(0, 0, 0)
    if scale is None:
        scale = FVector(1, 1, 1)
    world = _get_world()

    actor = None

    # Spawn BP_Icon (hover/click/physics configured in Blueprint)
    try:
        bp = load_blueprint_class(bp_path)
        # Spawn AT the location so the physics body is created there.
        # set_actor_transform alone doesn't teleport the body; if the
        # caller enables physics this frame, it snaps back to (0,0,0).
        actor = world.actor_spawn(bp, location, rotation)
        actor.set_actor_transform(FTransform(location, rotation, scale))
        target_comp = find_component(actor, component_name)
    except Exception as e:
        ue.log_warning(f'spawn_icon: could not load BP_Icon at "{bp_path}": {e}')
        return None

    # Attach the source path to the actor.  Note: world.actor_spawn()
    # already ran BP_Icon's BeginPlay (and therefore IconSphere.begin_play)
    # synchronously, so this assignment happens AFTER begin_play has
    # finished.  That's fine — IconSphere reads source_path lazily via
    # _get_source_path() every time the user clicks, so it picks up the
    # value whenever it arrives.
    if source_path is not None:
        try:
            actor.source_path = source_path
        except Exception as e:
            ue.log_warning(f'spawn_icon: could not attach source_path: {e}')

    try:
        tex = pil_image_to_texture(pil_image)
    except Exception as e:
        ue.log_warning(f'spawn_icon: could not convert that pil_image to texture: {e}')
        return None


    if tex:
        mat = ue.load_object(Material, "/Game/Materials/M_Icon.M_Icon")
        if not mat:
            ue.log_warning(f"Material not found: {material_path}")

        mid = target_comp.create_material_instance_dynamic(mat)

        mid.set_material_texture_parameter(param_name, tex)
        target_comp.set_material(0, mid)
    else:
        ue.log_warning(f"Could not load texture for param: {param_name}")

    # tmp_path = os.path.join(tempfile.gettempdir(), 'ue_icon_tmp.png')
    # pil_image.save(tmp_path)
    #
    # texture = None
    # try:
    #     from unreal_engine.classes import TextureFactory
    #     tex_name = 'IconTex_' + str(abs(hash(tmp_path)))[:8]
    #     texture = TextureFactory().factory_import_object(
    #         tmp_path, f'/Game/IconTextures/{tex_name}')
    # except Exception as e:
    #     ue.log_warning(f'spawn_icon: texture import failed: {e}')

    # Apply material + texture via dynamic material instance
    # mat = ue.load_object(Material, material_path)
    # if mat and texture:
    #     try:
    #         smc = actor.StaticMeshComponent
    #         dmi = smc.CreateAndSetMaterialInstanceDynamic(0)
    #         dmi.SetTextureParameterValue(param_name, texture)
    #     except Exception as e:
    #         ue.log_warning(f'spawn_icon: texture param failed: {e}')
    _set_transform(actor, location, rotation, scale)
    return actor


def spawn_icon_from_path(path, location=None, rotation=None, scale=None,
                         material_path='/Game/Materials/M_Icon.M_Icon',
                         param_name='Texture',
                         bp_path='/Game/Blueprints/Assets/BP_Icon.BP_Icon',
                         component_name='Sphere',
                         source_path=None,
                         simulate_physics=True):
    """Extract the Windows shell icon from *path* and spawn a BP_Icon for it.

    Wraps ``extract_icon + spawn_icon``.  All spawn_icon-style parameters
    (material_path, param_name, bp_path, component_name) are forwarded so
    callers can swap the host Blueprint or its texture parameter.

    The spawned actor gets ``source_path`` attached (defaults to *path*) so
    pyactor_icon.IconSphere can open the file with the OS default handler
    on click (same as a Windows Explorer double-click).

    Parameters
    ----------
    path             : str       filesystem path (e.g. an .exe)
    simulate_physics : bool      enable physics on the *component_name*
                                 component.  Note: enabling this can break
                                 click/hover detection in some BPs.
    source_path      : str|None  override what gets attached as
                                 ``actor.source_path`` (defaults to *path*).
    """
    from system_tools.icon_to_image import extract_icon
    info = extract_icon(path, preview=True, return_info=True)
    actor = spawn_icon(info["image"],
                       location=location, rotation=rotation, scale=scale,
                       material_path=material_path,
                       param_name=param_name,
                       bp_path=bp_path,
                       component_name=component_name,
                       source_path=source_path if source_path is not None else path)
    if actor and simulate_physics:
        try:
            actor.get_actor_component(component_name).SetSimulatePhysics(True)
        except Exception as e:
            ue.log_warning(
                f'spawn_icon_from_path: SetSimulatePhysics failed: {e}')
    return actor


# File-type detection

IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.bmp', '.tga', '.tiff', '.exr',
               '.hdr', '.webp', '.ico', '.gif', '.psd'}
VIDEO_EXTS = {'.mp4', '.avi', '.mov', '.mkv', '.wmv', '.webm', '.flv',
               '.ts', '.m4v'}
SOUND_EXTS = {'.wav', '.mp3', '.ogg', '.flac', '.aif', '.aiff'}
OBJ_EXTS = {'.fbx', '.obj', '.dae', '.collada', '.3ds', '.ply', '.stl',
               '.gltf', '.glb', '.blend', '.dxf', '.x3d', '.wrl', '.off'}
TABLE_EXTS = ('.zarr', '.zarr.zip')
PRIMITIVE_NAMES = {'cube', 'sphere', 'cylinder', 'cone', 'plane'}
CAMERA_KEYWORDS = {'camera', 'cam', 'cine', 'cinecamera'}
CAMERA_PAWN_KEYWORDS = {'camera_pawn', 'campawn', 'flycam', 'flycamera',
                        'pawn_camera', 'possessable_camera'}
EARTH_KEYWORDS = {'earth', 'globe', 'cesium', 'cesiumearth'}


def _detect_type(path_or_name):
    lower = path_or_name.lower()
    if lower in PRIMITIVE_NAMES:  return 'primitive'
    if lower in CAMERA_PAWN_KEYWORDS: return 'camera_pawn'
    if lower in CAMERA_KEYWORDS:  return 'camera'
    if lower in EARTH_KEYWORDS:   return 'earth'
    if lower in NDTABLE_KEYWORDS: return 'nd_table'
    if lower in TABLE_KEYWORDS:   return 'table'
    if lower in SYSMON_KEYWORDS:  return 'sysmon'
    if lower in DESKTOP_KEYWORDS: return 'desktop'
    if lower in GIZMO_KEYWORDS:   return 'gizmo'
    if lower in TEXT3D_KEYWORDS:  return 'text3d'
    if lower in PYACTOR_KEYWORDS: return 'pyactor'
    if lower in PLOT_KEYWORDS:    return 'plot'
    if lower in FILE_EXPLORER_KEYWORDS: return 'file_explorer'
    if lower in SHELL_KEYWORDS:   return 'shell'
    if lower in LATEX_KEYWORDS:   return 'latex'
    if lower in BROWSER_KEYWORDS: return 'browser'
    if lower.startswith(URL_PREFIXES):
        # a link to an image / video file spawns that media, else a browser
        url_ext = _url_ext(lower)
        if url_ext in IMAGE_EXTS: return 'image'
        if url_ext in VIDEO_EXTS: return 'video'
        return 'browser'
    if lower.endswith(TABLE_EXTS): return 'table'
    ext = os.path.splitext(lower)[1]
    if ext in IMAGE_EXTS:         return 'image'
    if ext in VIDEO_EXTS:         return 'video'
    if ext in SOUND_EXTS:         return 'sound'
    if ext in OBJ_EXTS:           return 'obj'
    if lower.startswith('/game/') or lower.startswith('/engine/'):
        return 'blueprint'
    return None


# Main spawn()

def spawn(
    path_or_type,
    location=None,
    rotation=None,
    scale=None,
    # Explicit type override
    type=None,
    # Sound options
    volume=1.0,
    pitch=1.0,
    start_time=0.0,
    as_sound_actor=False,
    # Image / Video material (param_name is for images only)
    material_path=None,
    param_name='Texture',
    # Video
    autoplay=True,
    # 3-D import destination
    import_path='/Game/ImportedMeshes',
    # Class spawn
    uclass=None,
    # Primitive shape override
    primitive_type=None,
    # Camera options (all forwarded to spawn_camera)
    camera_type='cine',
    camera_preset=None,
    focal_length=None,
    aperture=None,
    sensor_width=None,
    focus_distance=None,
    panini=False,
    panini_d=0.5,
    panini_s=0.05,
    screen_percentage=150,
    min_focal_length=None,
    max_focal_length=None,
    min_aperture=None,
    max_aperture=None,
    dof_blade_count=None,
    # Earth / Cesium options
    earth_preset='satellite',
    earth_asset_id=None,
    earth_bp_path='/Game/Blueprints/Assets/BP_CesiumEarth',
    # Table options
    table_data=None,
    orientation='wall_table',
    render_gridlines=True,
    render_text=True,
    cell_spacing=100.0,
    # Desktop icon options
    desktop_path=None,
    icon_spacing=150,
    max_icons=50,
    # Text3D / BP_Cell
    text='',
    text3d_bp_path='/Game/Blueprints/Assets/BP_Cell.BP_Cell',
    text3d_component_name='Text3DComponent',
    # PyActor
    python_module=None,
    python_class=None,
    pyactor_components=None,
    pyactor_bp_path='/Game/Blueprints/Assets/BP_PyActorEmpty.BP_PyActorEmpty',
    # Gizmo
    gizmo_uobject=None,
    gizmo_input_manager=None,
    # Web browser (BP_WebBrowser)
    url=None,
    draw_size=None,
    # Common — applies to spawn_icon-style functions
    component_name=None,
    source_path=None,
    name=None,
):
    """
    Universal spawn function for UnrealEnginePython.

    Auto-detects type from extension/keyword, or pass type= explicitly.

    Type detection
    --------------
    image       .png .jpg .tga .exr .webp .gif .psd …  (auto-converts to PNG)
    video       .mp4 .avi .mov .mkv .webm …             (auto-converts to MP4)
                Either may be an http(s) URL to the file; it is downloaded
                (cached in %TEMP%/starcel_url_media) and spawned.
    sound       .wav .mp3 .ogg  or  UE asset path
    obj         .fbx .obj .glb .gltf .dae .ply .stl .blend .3ds …
                (loaded at runtime by spawn_mesh_file; editor import via
                 spawn_obj only if that fails)
    primitive   'cube' 'sphere' 'cylinder' 'cone' 'plane'
    camera      'camera' 'cam' 'cine'       (CineCameraActor — view target only)
    camera_pawn 'camera_pawn' 'flycam'      (DefaultPawn + CineCameraComponent,
                                             possessable and flyable)
    earth       'earth' 'globe' 'cesium'  (Cesium globe via BP_CesiumEarth)
    browser     'browser' 'web_browser' 'internet_browser' 'web', or any
                'http(s)://…' / 'www.…' string that isn't an image/video
                file link  (BP_WebBrowser; url=)
    table       an nd_table Table object, a .zarr / .zarr.zip file, or
                'table' with table_data=  (PyActorTable; name= registers it
                for formulas, e.g. =name.A1)
    blueprint   '/Game/…' UE content path
    class       pass uclass= parameter

    Camera presets (camera_preset=)
    --------------------------------
    'default'         35mm f/5.6 full-frame
    'cinematic'       24mm f/2.8
    'bokeh_portrait'  85mm f/1.4  — shallow DOF subject isolation
    'bokeh_telephoto' 135mm f/1.8 — compressed background blur
    'bokeh_macro'     50mm f/0.95 — extreme bokeh
    'panini'          14mm + Panini ON (D=0.5, S=0.05, ScreenPercentage=150)
    'cctv'            6mm 1/3" sensor
    'anamorphic'      40mm f/2.0 anamorphic sensor

    Earth presets (earth_preset=)
    ------------------------------
    'satellite'        Ion ID 2  — Bing Maps Aerial
    'satellite_labels' Ion ID 3  — Bing Maps Aerial with Labels
    'map'              Ion ID 4  — Bing Maps Road
    'night'            Ion ID 3812 — Earth at Night

    Returns
    -------
    actor
    None                                  for immediate sound playback
    """
    if not isinstance(path_or_type, str):
        # spawn(table): an nd_table Table object, e.g. constants.combinator_table()
        from ue_math.nd_table.ndtable import Table
        if isinstance(path_or_type, Table):
            table_data, path_or_type = path_or_type, 'table'
            type = type or 'table'

    if location is None:
        # Run from a Text3D cell: spawn at that cell (None elsewhere)
        import cell_context
        location = cell_context.spawn_location()

    detected = type if type else _detect_type(path_or_type)

    if detected is None:
        ue.log_warning(
            f'spawn: cannot detect type for "{path_or_type}". '
            'Pass type= explicitly. '
            'Supported: image, video, sound, obj, primitive, camera, earth, '
            'table, sysmon, desktop, browser, class, blueprint.'
        )
        return None

    if detected == 'image':
        kw = {'param_name': param_name}
        if material_path: kw['material_path'] = material_path
        return spawn_image(path_or_type, location, rotation, scale, **kw)

    elif detected == 'video':
        kw = {'autoplay': autoplay}
        if material_path: kw['material_path'] = material_path
        return spawn_video(path_or_type, location, rotation, scale, **kw)

    elif detected == 'sound':
        return spawn_sound(
            path_or_type, location,
            volume=volume, pitch=pitch, start_time=start_time,
            as_actor=as_sound_actor,
        )

    elif detected == 'obj':
        actor = spawn_mesh_file(path_or_type, location, rotation, scale)
        if actor is None:
            # Editor-only fallback: import as a .uasset under import_path
            ue.log(f'spawn: runtime load failed for "{path_or_type}", '
                   'trying editor import (spawn_obj)')
            try:
                actor = spawn_obj(path_or_type, location, rotation, scale,
                                  import_path=import_path)
            except Exception as e:
                ue.log_warning(f'spawn: spawn_obj failed: {e}')
        return actor

    elif detected == 'primitive':
        ptype = primitive_type or path_or_type.lower()
        return spawn_primitive(ptype, location, rotation, scale)

    elif detected == 'camera':
        return spawn_camera(
            location=location, rotation=rotation,
            camera_type=camera_type,
            preset=camera_preset,
            focal_length=focal_length,
            aperture=aperture,
            sensor_width=sensor_width,
            focus_distance=focus_distance,
            panini=panini,
            panini_d=panini_d,
            panini_s=panini_s,
            screen_percentage=screen_percentage,
            min_focal_length=min_focal_length,
            max_focal_length=max_focal_length,
            min_aperture=min_aperture,
            max_aperture=max_aperture,
            dof_blade_count=dof_blade_count,
        )

    elif detected == 'camera_pawn':
        return spawn_camera_pawn(
            location=location, rotation=rotation,
            preset=camera_preset,
            focal_length=focal_length,
            aperture=aperture,
            sensor_width=sensor_width,
            focus_distance=focus_distance,
            min_focal_length=min_focal_length,
            max_focal_length=max_focal_length,
            min_aperture=min_aperture,
            max_aperture=max_aperture,
            dof_blade_count=dof_blade_count,
        )

    elif detected == 'earth':
        return spawn_earth(
            location=location, rotation=rotation, scale=scale,
            preset=earth_preset,
            asset_id=earth_asset_id,
            bp_path=earth_bp_path,
        )

    elif detected == 'table':
        if table_data is None and path_or_type.lower().endswith(TABLE_EXTS):
            table_data = path_or_type
        if table_data is None:
            ue.log_warning('spawn: type="table" requires table_data= parameter.')
            return None
        return spawn_table_actor(table_data, location=location,
                                 rotation=rotation,
                                 orientation=orientation,
                                 render_gridlines=render_gridlines,
                                 render_text=render_text,
                                 cell_spacing=cell_spacing,
                                 name=name)

    elif detected == 'sysmon':
        return spawn_system_monitor(location, rotation, scale)

    elif detected == 'plot':
        return spawn_plot(location=location, rotation=rotation)

    elif detected == 'file_explorer':
        return spawn_file_explorer(location=location, rotation=rotation)

    elif detected == 'shell':
        return spawn_focused_shell_executor(location=location, rotation=rotation,
                                            scale=scale)

    elif detected == 'browser':
        page = url
        if page is None and path_or_type.lower().startswith(URL_PREFIXES):
            page = path_or_type
        return spawn_web_browser(page, location, rotation, scale,
                                 draw_size=draw_size)

    elif detected == 'latex':
        return spawn_latex(text, location, rotation, scale,
                           source_path=source_path, name=name)

    elif detected == 'desktop':
        return spawn_desktop_icons(location, desktop_path=desktop_path,
                                   spacing=icon_spacing, max_icons=max_icons)

    elif detected == 'class':
        if uclass is None:
            ue.log_warning('spawn: type="class" requires uclass= parameter.')
            return None
        return spawn_class(uclass, location, rotation, scale)

    elif detected == 'blueprint':
        return spawn_blueprint(path_or_type, location, rotation, scale)

    elif detected == 'gizmo':
        return spawn_gizmo(location=location, rotation=rotation, scale=scale,
                           uobject=gizmo_uobject,
                           input_manager=gizmo_input_manager,
                           source_path=source_path)

    elif detected == 'text3d':
        return spawn_text3d(text=text,
                            location=location, rotation=rotation, scale=scale,
                            bp_path=text3d_bp_path,
                            component_name=component_name or text3d_component_name,
                            source_path=source_path)

    elif detected == 'pyactor':
        if python_module is None or python_class is None:
            ue.log_warning(
                'spawn: type="pyactor" requires python_module= and python_class= parameters.')
            return None
        return spawn_pyactor(python_module, python_class,
                             location=location, rotation=rotation, scale=scale,
                             components=pyactor_components,
                             bp_path=pyactor_bp_path,
                             source_path=source_path,
                             name=name)

    elif detected == 'nd_table':
        return spawn_nd_table(location=location, rotation=rotation, scale=scale,
                              source_path=source_path)

    else:
        ue.log_warning(f'spawn: unknown type "{detected}".')
        return None


# Usage examples
#
# from ue_spawn import spawn, spawn_icon, spawn_earth, disable_panini
# from ue_spawn import CAMERA_PRESETS, EARTH_PRESETS
# from unreal_engine import FVector, FRotator
#
# # Image plane (JPEG, auto aspect-ratio)
# actor = spawn('C:/photos/sunset.jpg', location=FVector(0, 0, 100))
#
# # Image plane (WebP → auto-converted to PNG)
# actor = spawn('C:/photos/icon.webp', location=FVector(200, 0, 100))
#
# # Video plane (MP4, autoplay)
# actor, player, tex = spawn('C:/videos/clip.mp4', location=FVector(400, 0, 100))
# # Later: player.call('Pause')  /  player.call('Play')
#
# # Video (MOV → auto-converted to MP4 via ffmpeg)
# actor, player, tex = spawn('C:/videos/intro.mov', location=FVector(0, 200, 100))
#
# # 3-D mesh (GLB → auto-converted to FBX via trimesh)
# mesh = spawn('C:/models/chair.glb', location=FVector(0, 0, 0))
#
# # 3-D mesh (GLB → runtime parsing via glTFRuntime, no asset import)
# import os, unreal_engine as ue
# from ue_spawn import spawn_gltf_runtime
# duck = spawn_gltf_runtime(
#     os.path.join(os.path.abspath(ue.get_content_dir()), 'Models', 'Duck.glb'),
#     location=FVector(0, 0, 100))
#
# # 3-D mesh (Blender file → Blender CLI conversion)
# mesh = spawn('C:/models/scene.blend', location=FVector(100, 0, 0))
#
# # Sound (immediate playback)
# spawn('/Game/Sounds/Explosion', type='sound', location=FVector(0, 0, 0))
#
# # Sound (clickable sphere actor)
# snd = spawn('/Game/Sounds/Ambient', type='sound',
#             as_sound_actor=True, location=FVector(500, 0, 50))
#
# # Primitive
# cyl = spawn('cylinder', scale=FVector(0.5, 0.5, 3.0), location=FVector(0, 300, 0))
#
# # Camera — bokeh portrait preset
# cam = spawn('camera', camera_preset='bokeh_portrait',
#             location=FVector(-500, 0, 200))
#
# # Camera — extreme bokeh with manual override
# cam = spawn('camera', camera_preset='bokeh_macro',
#             aperture=0.7, focus_distance=80.0)
#
# # Camera — Panini projection (D=0.5, S=0.05, ScreenPercentage=150)
# cam = spawn('camera', camera_preset='panini', location=FVector(0, 0, 100))
# get_world().get_player_controller(0).SetViewTarget(cam)  # activate Panini
#
# # Camera — Panini with custom values
# cam = spawn('camera', panini=True, panini_d=0.5, panini_s=0.0,
#             screen_percentage=100, location=FVector(0, 0, 100))
#
# # Disable Panini
# disable_panini()
#
# # Camera — standard (non-cine) actor
# cam = spawn('camera', camera_type='standard', location=FVector(-200, 0, 150))
#
# # Earth — satellite imagery (default)
# earth = spawn('earth', location=FVector(0, 0, 0))
#
# # Earth — night preset
# earth = spawn('earth', earth_preset='night')
#
# # Earth — explicit Cesium Ion asset ID
# earth = spawn('earth', earth_asset_id=2)
#
# # Earth — via spawn_earth directly with preset string
# earth = spawn_earth(preset='satellite_labels', location=FVector(0, 0, 0))
#
# # Web browser (BP_WebBrowser)
# web = spawn('browser', url='https://starcel.net', location=FVector(0, 0, 200))
# web = spawn('https://www.wikipedia.org')       # URL string -> browser
# img = spawn('https://upload.wikimedia.org/.../cat.jpg')  # image URL -> picture
# vid = spawn('https://example.com/clip.mp4')    # video URL -> video plane
# web_browser_load_url(web, 'news.ycombinator.com')
#
# # Blueprint
# bp_actor = spawn('/Game/Blueprints/BP_Cell', location=FVector(300, 0, 0))
#
# # Icon (BP_Icon + PIL image, hover effect from BP's Python component)
# from PIL import Image
# img = Image.open('icon.png')
# icon_actor = spawn_icon(img, location=FVector(0, 0, 200))
#
# # Print available presets
# print('Camera presets:', list(CAMERA_PRESETS.keys()))
# print('Earth presets: ', list(EARTH_PRESETS.keys()))
