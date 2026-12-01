"""
tools.py - what Gemini may do as Marcus

Looking is free: folders, files, the world. So is moving things about and
making new ones. Anything that can lose work or run code asks the user first:
writing a file, opening one, Python, console commands, and destroying or
rewording what Marcus didn't spawn. Keys and passwords (see blocked()) are out of reach.

File tools run on Gemini's thread; the rest are in game.py, on Unreal's.
Nothing here needs Unreal.
"""

import base64
import os
import re
import shutil
import time

from marcus_ai import config

MAX_CHARS = 40000           # of a file, per read
MAX_IMAGE = 3500000         # bytes
MAX_PDF = 10000000
MAX_LISTED = 300

IMAGES = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
          '.gif': 'image/gif', '.webp': 'image/webp'}
SPAWNABLE = {'.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp', '.mp4', '.mov', '.avi', '.mkv',
             '.webm', '.mp3', '.wav', '.flac', '.ogg', '.m4a', '.glb', '.gltf', '.obj', '.fbx',
             '.stl', '.ply'}


class ToolError(Exception):
    """A message for Gemini."""


# PATHS

_SECRET_DIRS = {'.ssh', '.aws', '.gnupg', '.azure', '.kube', '.docker', 'credentials', 'protect',
                'vault', '1password', 'bitwarden', 'keepass', 'keyrings', 'system32\\config'}
_SECRET_NAMES = re.compile(
    r'^(\.env(\..*)?|.*\.(pem|key|pfx|p12|ppk|kdbx?|keystore|jks|gpg|asc|wallet)|id_(rsa|dsa|ed25519'
    r'|ecdsa).*|\.netrc|_netrc|\.pgpass|\.npmrc|\.pypirc|\.git-credentials|\.?credentials(\.json|'
    r'\.db)?|login data.*|cookies(-journal|\.sqlite.*)?|key[34]\.db|logins\.json|local state|web data'
    r'|wallet\.dat|ntuser\.dat.*|sam|secrets?\.(json|ya?ml|toml|txt))$', re.I)
_SECRET_PARTS = ('\\appdata\\local\\google\\chrome\\user data', '\\user data\\default',
                 '\\mozilla\\firefox\\profiles', '\\microsoft\\edge\\user data',
                 '\\bravesoftware\\', '\\appdata\\roaming\\claude', '\\.claude\\',
                 '\\.config\\anthropic', '\\.gemini\\', '\\.config\\gh\\', '\\github cli\\')


def blocked(path):
    """Is *path* (absolute, resolved) a place for keys and passwords?"""
    low = path.replace('/', '\\').lower().rstrip('\\. ')
    parts = low.split('\\')
    mine = os.path.realpath(config.DIR).replace('/', '\\').lower()
    return (low == mine or low.startswith(mine + '\\')
            or any(p in _SECRET_DIRS for p in parts)
            or any(s in low + '\\' for s in _SECRET_PARTS)
            or bool(_SECRET_NAMES.match(parts[-1])))


def resolve(path):
    """Absolute path of what Gemini calls *path*; ToolError if off limits.
    ~, %VAR% and relative paths (from the home folder) work."""
    if not path or '\0' in path:
        raise ToolError('A path is needed.')
    path = os.path.expandvars(os.path.expanduser(path.strip().strip('"')))
    full = os.path.join(os.path.expanduser('~'), path)
    if full.startswith(('\\\\', '//')):
        raise ToolError('Network and device paths are off limits.')
    if ':' in os.path.splitdrive(full)[1]:
        raise ToolError('That is not a file path.')         # alternate data streams
    full = os.path.realpath(full)
    if full.startswith(('\\\\', '//')):
        raise ToolError('Network and device paths are off limits.')
    if blocked(full):
        raise ToolError('Off limits: that is where keys or passwords are kept.')
    return full


def arg(given, name, kind=str, default=None):
    """given[name], checked. kind: str, int, float, bool or 'vector'."""
    value = given.get(name)
    if value is None:
        if default is None:
            raise ToolError(f'"{name}" is needed.')
        return default
    if kind == 'vector':
        if (isinstance(value, (list, tuple)) and len(value) == 3
                and all(isinstance(v, (int, float)) and abs(v) < 1e7 for v in value)):
            return [float(v) for v in value]
        raise ToolError(f'"{name}" must be three numbers.')
    if kind in (int, float) and isinstance(value, (int, float)) and not isinstance(value, bool):
        return kind(value)
    if not isinstance(value, kind):
        raise ToolError(f'"{name}" must be {kind.__name__}.')
    return value


# FILE TOOLS

def list_directory(given):
    path = resolve(arg(given, 'path', str, '~'))
    try:
        entries = sorted(os.scandir(path), key=lambda e: (not e.is_dir(), e.name.lower()))
    except OSError as e:
        raise ToolError(e.strerror or str(e))
    lines = []
    for e in entries[:MAX_LISTED]:
        try:
            st = e.stat()
            when = time.strftime('%Y-%m-%d %H:%M', time.localtime(st.st_mtime))
            lines.append(f'{e.name}\\' if e.is_dir() else f'{e.name}  {st.st_size} bytes  {when}')
        except OSError:
            lines.append(e.name)
    if len(entries) > MAX_LISTED:
        lines.append(f'(and {len(entries) - MAX_LISTED} more)')
    return f'{path}\n' + ('\n'.join(lines) or '(empty)')


def read_file(given):
    path = resolve(arg(given, 'path'))
    start = max(1, arg(given, 'start_line', int, 1))
    try:
        size = os.path.getsize(path)
        if os.path.isdir(path):
            raise ToolError('That is a folder.')
        ext = os.path.splitext(path)[1].lower()
        if ext in IMAGES or ext == '.pdf':
            kind = 'image' if ext in IMAGES else 'document'
            if size > (MAX_IMAGE if kind == 'image' else MAX_PDF):
                raise ToolError(f'Too big to look at ({size} bytes).')
            with open(path, 'rb') as fh:
                data = base64.b64encode(fh.read()).decode()
            return [{'type': kind, 'source': {'type': 'base64', 'data': data,
                                              'media_type': IMAGES.get(ext, 'application/pdf')}}]
        if size > 50000000:
            raise ToolError(f'Too big to read ({size} bytes).')
        with open(path, 'rb') as fh:
            raw = fh.read()
    except OSError as e:
        raise ToolError(e.strerror or str(e))
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        text = raw.decode('utf-16', 'replace')
    elif b'\0' in raw[:8000]:
        raise ToolError(f'A binary file ({size} bytes).')
    else:
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('cp1252', 'replace')
    lines = text.splitlines(True)
    out, n = [], 0
    for i in range(start - 1, len(lines)):
        if n + len(lines[i]) > MAX_CHARS and out:
            out.append(f'\n(cut; {len(lines)} lines in all, continue with start_line {i + 1})')
            break
        out.append(lines[i][:MAX_CHARS])
        n += len(lines[i])
    return ''.join(out) or '(empty)'


def search_files(given):
    query, limit = arg(given, 'query'), min(100, max(1, arg(given, 'limit', int, 30)))
    folder = resolve(given['folder']) if given.get('folder') else None
    try:
        from system_search.everything_search import EverythingSearch
        with EverythingSearch() as es:
            q = f'"{folder}\\" {query}' if folder else query
            found = [r.full_path for r in es.search(q, limit=limit * 3, metadata=False)]
        found = [p for p in found if p]
        if not found:
            return 'Nothing found.'
    except Exception:
        found = _walk(folder or os.path.expanduser('~'), query, limit * 3)
    found = [p for p in found if not blocked(os.path.realpath(p))][:limit]
    return '\n'.join(found) or 'Nothing found.'


def _walk(folder, query, limit, seconds=8.0):
    """Names under *folder* with all words of *query*, as far as time allows."""
    words, found, end = query.lower().replace('*', ' ').split(), [], time.monotonic() + seconds
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', 'AppData')]
        for name in dirs + files:
            if all(w in name.lower() for w in words):
                found.append(os.path.join(root, name))
        if len(found) >= limit or time.monotonic() > end:
            break
    return found[:limit]


def write_file(given, ask):
    path, text = resolve(arg(given, 'path')), arg(given, 'content', str, '')
    append = arg(given, 'append', bool, False)
    exists = os.path.exists(path)
    if os.path.isdir(path):
        raise ToolError('That is a folder.')
    what = 'Add to' if append and exists else 'Replace' if exists else 'Make'
    if not ask(f'{what} file {path}\n{text}'):
        raise ToolError('Robert said no.')
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        note = ''
        if exists and not append:
            keep = config.path('backups')
            os.makedirs(keep, exist_ok=True)
            keep = os.path.join(keep, time.strftime('%Y%m%d-%H%M%S-') + os.path.basename(path))
            shutil.copy2(path, keep)
            note = ' The old one was backed up.'
        with open(path, 'a' if append else 'w', encoding='utf-8', newline='') as fh:
            fh.write(text)
    except OSError as e:
        raise ToolError(e.strerror or str(e))
    return f'Wrote {path}.{note}'


def open_file(given, ask):
    path = resolve(arg(given, 'path'))
    if not os.path.exists(path):
        raise ToolError('No such file.')
    if not ask(f'Open {path}'):
        raise ToolError('Robert said no.')
    try:
        os.startfile(path)
    except OSError as e:
        raise ToolError(e.strerror or str(e))
    return 'Opened on the desktop.'


# THE LIST

def _spec(name, description, needed=(), /, **props):
    return {'type': 'custom', 'name': name, 'description': description,
            'input_schema': {'type': 'object', 'properties': props, 'required': list(needed)}}


_S, _N, _B = {'type': 'string'}, {'type': 'number'}, {'type': 'boolean'}
_V = {'type': 'array', 'items': {'type': 'number'}, 'description': 'three numbers'}
_AT = dict(_V, description='x, y, z in cm; left out: in front of the player')

SPECS = [
    _spec('list_directory', "Lists a folder of Robert's computer. ~ is the home folder.", path=_S),
    _spec('read_file', "Reads a text file, image or PDF of Robert's computer.", ['path'],
          path=_S, start_line={'type': 'integer'}),
    _spec('search_files', 'Finds files and folders by name, newest first. Words, *.ext and '
          'Everything syntax work.', ['query'], query=_S, folder=_S, limit={'type': 'integer'}),
    _spec('write_file', 'Makes, replaces or (append) adds to a text file. Robert is asked first.',
          ['path', 'content'], path=_S, content=_S, append=_B),
    _spec('open_file', 'Opens a file, folder or program on the desktop. Robert is asked first.',
          ['path'], path=_S),
    _spec('look', 'A picture of what the player sees in the game right now.'),
    _spec('player_info', 'Where the player and you are, the level and the date and time.'),
    _spec('list_actors', 'Names, classes and places of actors in the world, nearest to the player '
          'first. Filter by part of a name or class.', filter=_S, limit={'type': 'integer'}),
    _spec('get_actor', 'Details of one actor: transform, size, components, text.', ['name'], name=_S),
    _spec('move_actor', 'Moves, turns (roll, pitch, yaw) or scales an actor. Give what changes.',
          ['name'], name=_S, location=_V, rotation=_V, scale=_V),
    _spec('color_actor', 'Colors an actor. r, g, b from 0 to 1.', ['name', 'color'],
          name=_S, color=_V),
    _spec('spawn_text', 'Puts 3D text in the world.', ['text'], text=_S, location=_AT, scale=_N),
    _spec('spawn_shape', 'Puts a cube, sphere, cylinder, cone or plane in the world. Size 1 is 1 m.',
          ['shape'], shape={'type': 'string', 'enum': ['cube', 'sphere', 'cylinder', 'cone', 'plane']},
          location=_AT, scale=_V, color=_V),
    _spec('spawn_file', 'Puts an image, video, sound or 3D model file in the world.', ['path'],
          path=_S, location=_AT),
    _spec('set_text', 'Changes the words of a 3D text actor. Robert is asked first unless you '
          'spawned it.', ['name', 'text'], name=_S, text=_S),
    _spec('destroy_actor', 'Removes an actor. Robert is asked first unless you spawned it.',
          ['name'], name=_S),
    _spec('change_background', 'Changes the sky.', ['background'],
          background={'type': 'string', 'enum': ['sky', 'white', 'black', 'stars']}),
    _spec('go_to', 'You walk or teleport, to the player or to a place.', to_player=_B, location=_V,
          teleport=_B),
    _spec('console_command', 'Runs an Unreal console command. Robert is asked first.', ['command'],
          command=_S),
    _spec('run_python', 'Runs Python in the game (UnrealEnginePython; ue and marcus are there) for '
          'what the other tools cannot do. The value of the last line and prints come back. Robert '
          'sees the code and is asked first.', ['code'], code=_S),
]
NAMES = [s['name'] for s in SPECS]


class Toolbox:
    """Runs tools for brain.py, on its thread.

    game(name, given)   runs a game.py tool on Unreal's thread, returns its result
    ask(question)       asks the user, True for yes
    """

    def __init__(self, game, ask):
        self.game, self.ask = game, ask

    def run(self, name, given):
        """(content blocks, is_error). Doesn't raise."""
        try:
            if not isinstance(given, dict) or name not in NAMES:
                raise ToolError(f'No such tool: {name}')
            result = self._run(name, given)
            return (result if isinstance(result, list) else _text(str(result))), False
        except ToolError as e:
            return _text(str(e)), True
        except Exception as e:
            return _text(f'{type(e).__name__}: {e}'), True

    def _run(self, name, given):
        if name in ('list_directory', 'read_file', 'search_files'):
            return globals()[name](given)
        if name in ('write_file', 'open_file'):
            return globals()[name](given, self.ask)
        if name == 'run_python':
            if not self.ask(f'Run this Python\n{arg(given, "code")}'):
                raise ToolError('Robert said no.')
        elif name == 'console_command':
            if not self.ask(f'Run the console command {arg(given, "command")}'):
                raise ToolError('Robert said no.')
        elif name == 'spawn_file':
            path = resolve(arg(given, 'path'))
            if os.path.splitext(path)[1].lower() not in SPAWNABLE or not os.path.isfile(path):
                raise ToolError('Not an image, video, sound or 3D model file.')
            given = dict(given, path=path)
        elif name == 'set_text':
            # It may be a cell whose text the user runs
            if not self.game('spawned_by_marcus', given):
                if not self.ask(f'Change the text of {arg(given, "name")} to\n'
                                f'{arg(given, "text")}'):
                    raise ToolError('Robert said no.')
        elif name == 'destroy_actor':
            if not self.game('spawned_by_marcus', given):
                if not self.ask(f'Remove {arg(given, "name")} from the world'):
                    raise ToolError('Robert said no.')
        return self.game(name, given)


def _text(text):
    return [{'type': 'text', 'text': text[:MAX_CHARS * 2] or '(nothing)'}]
