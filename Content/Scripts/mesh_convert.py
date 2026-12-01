"""
mesh_convert.py - 3-D model files as .glb, for the glTFRuntime plugin

    to_glb('C:/models/chair.fbx')  ->  path of a .glb in the temp folder

Unlike ue_spawn.spawn_obj this needs neither the editor nor any pip package or
Blender: it uses the assimp that ships with the RuntimeMeshLoader plugin.
assimp.exe is used when it is there; a packaged game only has the dll.
Results are cached until the file changes. No Unreal imports.
"""

import ctypes
import hashlib
import json
import mimetypes
import os
import struct
import subprocess
import tempfile
from urllib.parse import unquote

GLTF_EXTS = {'.gltf', '.glb'}
CONVERT_EXTS = {'.fbx', '.obj', '.dae', '.3ds', '.ply', '.stl', '.blend',
                '.dxf', '.x3d', '.off'}

ASSIMP_DIR = os.path.abspath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Plugins',
    'RuntimeMeshLoader', 'ThirdParty', 'assimp', 'bin'))

_VERSION = 1            # change when the output changes, to drop the cache
# aiProcess_ JoinIdenticalVertices, Triangulate, GenSmoothNormals, SortByPType
_FLAGS = 0x2 | 0x8 | 0x40 | 0x8000
_EXE_FLAGS = ['-jiv', '-tri', '-gsn', '-sbpt']


def to_glb(path):
    """*path* itself for .glb / .gltf, else a converted copy. Raises
    RuntimeError when it can't be converted."""
    path = os.path.abspath(path)
    ext = os.path.splitext(path)[1].lower()
    if ext in GLTF_EXTS:
        return path
    if ext not in CONVERT_EXTS:
        raise RuntimeError(f'cannot convert "{ext}" files to glb')
    folder = os.path.join(tempfile.gettempdir(), 'starcel_glb')
    os.makedirs(folder, exist_ok=True)
    stamp = os.stat(path)
    key = f'{_VERSION}|{path}|{stamp.st_mtime_ns}|{stamp.st_size}'
    out = os.path.join(folder, '%s_%s.glb' % (
        os.path.splitext(os.path.basename(path))[0],
        hashlib.md5(key.encode('utf8')).hexdigest()[:12]))
    if os.path.isfile(out):
        return out

    handle, raw = tempfile.mkstemp(suffix='.glb', dir=folder)
    os.close(handle)
    try:
        exe = os.path.join(ASSIMP_DIR, 'assimp.exe')
        if os.path.isfile(exe):
            _convert_exe(exe, path, raw)
        else:
            _convert_dll(os.path.join(ASSIMP_DIR, 'assimp-vc142-mt.dll'), path, raw)
        _finish(raw, os.path.dirname(path),
                fbx_unit(path) if ext == '.fbx' else 1.0)
        os.replace(raw, out)
    finally:
        if os.path.exists(raw):
            os.remove(raw)
    return out


def _convert_exe(exe, path, out):
    result = subprocess.run(
        [exe, 'export', path, out, '-fglb2'] + _EXE_FLAGS,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL, timeout=300,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode != 0 or not os.path.getsize(out):
        raise RuntimeError(f'assimp could not convert "{path}":\n'
                           + result.stdout.decode('utf8', 'replace').strip())


def _convert_dll(dll, path, out):
    if not os.path.isfile(dll):
        raise RuntimeError(f'assimp not found in "{ASSIMP_DIR}" '
                           '(RuntimeMeshLoader plugin)')
    lib = ctypes.CDLL(dll)
    lib.aiImportFile.restype = ctypes.c_void_p
    lib.aiImportFile.argtypes = [ctypes.c_char_p, ctypes.c_uint]
    lib.aiGetErrorString.restype = ctypes.c_char_p
    lib.aiExportScene.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                  ctypes.c_char_p, ctypes.c_uint]
    lib.aiReleaseImport.argtypes = [ctypes.c_void_p]
    lib.aiReleaseImport.restype = None
    scene = lib.aiImportFile(path.encode('utf8'), _FLAGS)
    try:
        if not scene or lib.aiExportScene(scene, b'glb2', out.encode('utf8'), 0):
            error = (lib.aiGetErrorString() or b'').decode('utf8', 'replace')
            raise RuntimeError(f'assimp could not convert "{path}": {error}')
    finally:
        if scene:
            lib.aiReleaseImport(scene)


def fbx_unit(path):
    """Metres per unit of an .fbx file; assimp leaves its numbers as they are."""
    with open(path, 'rb') as f:
        data = f.read()
    key = b'UnitScaleFactor'
    i = data.find(key)
    while i > 0 and data[i - 8:i] == b'Original':
        i = data.find(key, i + 1)
    if i < 0:
        return 0.01                             # the default: centimetres
    if data.startswith(b'Kaydara FBX Binary'):
        # key, S 'double', S 'Number', S flags, D value
        flags = data.find(b'Number', i) + len(b'Number')
        size = struct.unpack_from('<I', data, flags + 1)[0]
        cm = struct.unpack_from('<d', data, flags + 5 + size + 1)[0]
    else:
        cm = float(data[i:].split(b'\n', 1)[0].split(b',')[-1])
    return (cm if cm > 0 else 1.0) * 0.01


def _read_glb(path):
    with open(path, 'rb') as f:
        data = f.read()
    if data[:4] != b'glTF':
        raise RuntimeError(f'"{path}" is not a glb file')
    doc, binary, i = {}, b'', 12
    while i + 8 <= len(data):
        size, kind = struct.unpack_from('<I4s', data, i)
        chunk = data[i + 8:i + 8 + size]
        if kind == b'JSON':
            doc = json.loads(chunk.rstrip(b'\x00 ').decode('utf8', 'replace'))
        elif kind == b'BIN\x00':
            binary = chunk
        i += 8 + size
    return doc, binary


def _write_glb(path, doc, binary):
    text = json.dumps(doc).encode('utf8')
    text += b' ' * (-len(text) % 4)
    binary = bytes(binary) + b'\x00' * (-len(binary) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(binary)))
        f.write(struct.pack('<I4s', len(text), b'JSON') + text)
        f.write(struct.pack('<I4s', len(binary), b'BIN\x00') + binary)


def _finish(path, source_dir, unit):
    """Put the textures inside the glb, which is in another folder than the
    model, and scale it to metres."""
    doc, binary = _read_glb(path)
    binary = bytearray(binary)
    views = doc.setdefault('bufferViews', [])
    for image in doc.get('images', []):
        uri = image.get('uri')
        if not uri or uri.startswith('data:'):
            continue
        found = _find_texture(uri, source_dir)
        if found is None:
            continue
        with open(found, 'rb') as f:
            data = f.read()
        binary += b'\x00' * (-len(binary) % 4)
        views.append({'buffer': 0, 'byteOffset': len(binary),
                      'byteLength': len(data)})
        binary += data
        del image['uri']
        image['bufferView'] = len(views) - 1
        image['mimeType'] = mimetypes.guess_type(found)[0] or 'image/png'
    if doc.get('buffers'):
        doc['buffers'][0]['byteLength'] = len(binary)
        doc['buffers'][0].pop('uri', None)
    if unit != 1.0:
        nodes = doc.setdefault('nodes', [])
        for scene in doc.get('scenes', []):
            nodes.append({'name': 'units', 'scale': [unit] * 3,
                          'children': scene.get('nodes', [])})
            scene['nodes'] = [len(nodes) - 1]
    _write_glb(path, doc, binary)


def _find_texture(uri, source_dir):
    """Models often name textures by a path on somebody else's computer."""
    uri = unquote(uri).replace('\\', '/')
    name = uri.rsplit('/', 1)[-1]
    for candidate in (os.path.join(source_dir, uri),
                      os.path.join(source_dir, name),
                      os.path.join(source_dir, 'textures', name)):
        if os.path.isfile(candidate):
            return candidate
    return None
