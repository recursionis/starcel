"""
camera_settings.py - a table of camera settings, one column per camera
=====================================================================

    camera_settings()     in any cell: spawns the table in front of you

Column A names each setting with its range, e.g. "Focal length mm [4, 1000]".
Every other column is a camera: its name in row 1, its values below. Type a
name into the empty column at the right to add a camera (a new empty column
appears once you leave the cell). A blank value means the engine default
(post-process rows: not overridden; Panini: off).

C (bound in main.py) cycles the drone's first-person camera through the
columns. Editing a cell of the active camera applies it at once.

The table is saved to Saved/Tables/camera_settings.zarr after every edit and
loaded at launch (install(), called from main.py). Rows are matched by their
title, so rows added here later are appended to an older saved table.
"""

import math

try:
    import unreal_engine as ue
except (ImportError, SyntaxError):      # offline
    ue = None

FILE = 'camera_settings'


def _log(msg, warn=False):
    msg = f'camera settings: {msg}'
    if ue is None:
        print(msg)
    elif warn:
        ue.log_warning(msg)
    else:
        ue.log(msg)


def _say(msg):
    """Log, and show on screen for a few seconds."""
    _log(msg)
    try:
        ue.add_on_screen_debug_message(0xCA3E, 3.0, msg)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# The settings (rows)
# ---------------------------------------------------------------------------

class Setting:
    def __init__(self, key, title, lo, hi, default, kind='float'):
        self.key, self.title = key, title
        self.lo, self.hi, self.default = lo, hi, default
        self.kind = kind        # 'float', 'int', 'bool'

    @property
    def label(self):
        """Column A text: title and range."""
        return f'{self.title} [{_fmt(self.lo)}, {_fmt(self.hi)}]'

    def parse(self, value):
        """Cell value -> number in range, or None (blank / not a number)."""
        if value is None or value == '':
            return None
        if isinstance(value, str):
            word = value.strip().lower()
            words = {'on': 1, 'true': 1, 'yes': 1, 'off': 0, 'false': 0,
                     'no': 0, 'ortho': 1, 'orthographic': 1,
                     'persp': 0, 'perspective': 0}
            if word in words:
                value = words[word]
            else:
                try:
                    value = float(word)
                except ValueError:
                    raise ValueError(f'{self.title}: {value!r} is not a number')
        value = float(value)
        if math.isnan(value):
            return None
        if not self.lo <= value <= self.hi:
            _log(f'{self.title}: {_fmt(value)} clamped to '
                 f'[{_fmt(self.lo)}, {_fmt(self.hi)}]', warn=True)
            value = min(max(value, self.lo), self.hi)
        if self.kind in ('int', 'bool'):
            value = int(round(value))
        return value


def _fmt(x):
    return str(int(x)) if float(x).is_integer() else f'{x:g}'


SETTINGS = [
    # Lens
    Setting('focal_length',   'Focal length mm',       4, 1000, 35.0),
    Setting('aperture',       'Aperture f-stop',     0.5, 32,   2.8),
    Setting('min_fstop',      'Lens min f-stop',     0.5, 32,   1.2),
    Setting('max_fstop',      'Lens max f-stop',       1, 64,   22.0),
    Setting('blade_count',    'Diaphragm blades',      4, 16,   7, 'int'),
    # Filmback
    Setting('sensor_width',   'Sensor width mm',       1, 100,  24.89),
    Setting('sensor_height',  'Sensor height mm',      1, 100,  18.67),
    # Focus
    Setting('depth_of_field', 'Depth of field 0/1',    0, 1,    1, 'bool'),
    Setting('focus_distance', 'Focus distance cm',     1, 100000, 1000.0),
    # Projection
    Setting('projection',     'Ortho 0/1',             0, 1,    0, 'bool'),
    Setting('ortho_width',    'Ortho width cm',       10, 100000, 2000.0),
    # Panini: console variables, so the whole viewport, while equipped
    Setting('panini_d',       'Panini D',              0, 1,    0.0),
    Setting('panini_s',       'Panini S',             -1, 1,    0.0),
    Setting('screen_percentage', 'Screen percentage', 10, 400,  100.0),
    # Post process (blank = not overridden)
    Setting('exposure_bias',  'Exposure bias EV',    -15, 15,   None),
    Setting('bloom',          'Bloom intensity',       0, 8,    None),
    Setting('vignette',       'Vignette',              0, 1,    None),
    Setting('grain',          'Film grain',            0, 1,    None),
    Setting('motion_blur',    'Motion blur',           0, 1,    None),
    Setting('fringe',         'Chromatic aberration',  0, 5,    None),
]
BY_KEY = {s.key: s for s in SETTINGS}
BY_TITLE = {s.title.lower(): s for s in SETTINGS}

# key -> (bOverride flag, PostProcessSettings field)
POST_PROCESS = {
    'exposure_bias': ('bOverride_AutoExposureBias', 'AutoExposureBias'),
    'bloom':         ('bOverride_BloomIntensity', 'BloomIntensity'),
    'vignette':      ('bOverride_VignetteIntensity', 'VignetteIntensity'),
    'grain':         ('bOverride_GrainIntensity', 'GrainIntensity'),
    'motion_blur':   ('bOverride_MotionBlurAmount', 'MotionBlurAmount'),
    'fringe':        ('bOverride_SceneFringeIntensity', 'SceneFringeIntensity'),
}


def _preset_columns():
    """The starting cameras, from ue_spawn.CAMERA_PRESETS (copied here so
    this works offline)."""
    presets = [
        # 'default' matches the drone's own camera at launch: a plain
        # CameraComponent, 90 deg across (18 mm on a 36 mm sensor), no
        # depth of field (switched off below).
        ('default',    18.0,  5.6,  36.0,  1000.0),
        ('cinematic',  24.0,  2.8,  36.0,  800.0),
        ('portrait',   85.0,  1.4,  36.0,  300.0),
        ('telephoto', 135.0,  1.8,  36.0,  500.0),
        ('macro',      50.0,  0.95, 36.0,  100.0),
        ('panini',     14.0,  8.0,  36.0,  2000.0),
        ('cctv',        6.0, 16.0,  6.4,   3000.0),
        ('anamorphic', 40.0,  2.0,  54.12, 600.0),
    ]
    columns = []
    for name, focal, aperture, width, focus in presets:
        columns.append((name, {
            'focal_length': focal, 'aperture': aperture,
            'min_fstop': min(1.2, aperture), 'max_fstop': 22,
            'blade_count': 7,
            'sensor_width': width, 'sensor_height': round(width * 9 / 16, 3),
            'depth_of_field': 1, 'focus_distance': focus,
            'projection': 0, 'ortho_width': 2000,
            'panini_d': 0, 'panini_s': 0, 'screen_percentage': 100,
        }))
    columns[0][1]['depth_of_field'] = 0
    panini = columns[5][1]
    panini.update(panini_d=0.5, panini_s=0.05, screen_percentage=150)
    columns.append(('orthographic', dict(columns[0][1], projection=1,
                                         depth_of_field=0, ortho_width=3000)))
    return columns


# ---------------------------------------------------------------------------
# The table: (row, column); row 0 is the header, column 0 the setting names
# ---------------------------------------------------------------------------

def _text(code):
    """A cell value shown as text, never evaluated ('max' stays 'max')."""
    from ue_math.nd_table.ndtable import CodeResult
    return CodeResult(code, code)


def default_table():
    from ue_math.nd_table.ndtable import Table
    columns = _preset_columns()
    table = Table(shape=(len(SETTINGS) + 1, len(columns) + 2))
    table[(0, 0)] = _text('Setting [min, max]')
    for r, s in enumerate(SETTINGS, 1):
        table[(r, 0)] = _text(s.label)
    for c, (name, values) in enumerate(columns, 1):
        table[(0, c)] = _text(name)
        for r, s in enumerate(SETTINGS, 1):
            if values.get(s.key) is not None:
                table[(r, c)] = values[s.key]
    return table


def _rows(table):
    return table.axes[0].indices


def _cols(table):
    return table.axes[1].indices


def _code(table, idx):
    try:
        return table.get_code(idx).strip()
    except Exception:
        return ''


def _row_setting(table, row):
    """The Setting of a row, by its column A title (None: unknown row)."""
    text = _code(table, (row, _cols(table)[0]))
    title = text.split('[')[0].strip().lower()
    return BY_TITLE.get(title) or BY_KEY.get(title)


def _column_empty(table, col):
    return not any(_code(table, (r, col)) for r in _rows(table))


def upgrade(table):
    """Append rows for settings the saved table doesn't have yet, and keep
    one empty column at the right for a new camera. True if it changed."""
    changed = False
    known = {_row_setting(table, r) for r in _rows(table)}
    for s in SETTINGS:
        if s not in known:
            table.add_row()
            table[(_rows(table)[-1], _cols(table)[0])] = _text(s.label)
            changed = True
    if not _column_empty(table, _cols(table)[-1]):
        table.add_column()
        changed = True
    return changed


def cameras(table):
    """[(name, column index)] of the columns that hold a camera."""
    out = []
    cols = _cols(table)
    for n, col in enumerate(cols[1:], 1):
        if _column_empty(table, col):
            continue
        name = _code(table, (_rows(table)[0], col))
        if not name:
            from ue_math.nd_table.ndtable import spreadsheet_labels
            name = f'camera {spreadsheet_labels(len(cols))[n]}'
        out.append((name, col))
    return out


def _cell_value(table, idx):
    code = _code(table, idx)
    if not code:
        return None
    try:
        value = table[idx]
    except Exception:
        value = None
    if isinstance(value, (bool, int, float)):
        return value
    return code         # text: parsed by the Setting ('ortho', '35')


def column_values(table, col):
    """{setting key: number or None} of one camera column."""
    values = {}
    for row in _rows(table)[1:]:
        s = _row_setting(table, row)
        if s is None:
            continue
        try:
            values[s.key] = s.parse(_cell_value(table, (row, col)))
        except ValueError as e:
            _log(str(e), warn=True)
            values[s.key] = None
    return values


# ---------------------------------------------------------------------------
# Applying a column to the drone's first-person camera
# ---------------------------------------------------------------------------

_FOCUS_MANUAL, _FOCUS_DISABLE = 1, 3        # ECameraFocusMethod


def apply_to_camera(cam, values):
    """Write *values* to a CineCameraComponent on the drone. Only UFUNCTIONs
    and struct fields written in place: plain setattr on a drone component
    reruns its construction script (see PyPawnDrone.equip_camera)."""
    from unreal_engine.classes import KismetSystemLibrary

    def v(key):
        value = values.get(key)
        return BY_KEY[key].default if value is None else value

    def step(name, fn):
        try:
            fn()
        except Exception as e:
            _log(f'{name}: {e}', warn=True)

    def lens():
        ls = cam.LensSettings
        ls.MinFStop = min(v('min_fstop'), v('aperture'))
        ls.MaxFStop = max(v('max_fstop'), v('aperture'))
        ls.DiaphragmBladeCount = int(v('blade_count'))

    def filmback():
        cam.Filmback.SensorWidth = v('sensor_width')
        cam.Filmback.SensorHeight = v('sensor_height')

    def focus():
        fs = cam.FocusSettings
        fs.FocusMethod = _FOCUS_MANUAL if v('depth_of_field') else _FOCUS_DISABLE
        fs.ManualFocusDistance = v('focus_distance')

    def post_process():
        pp = cam.PostProcessSettings
        for key, (flag, field) in POST_PROCESS.items():
            value = values.get(key)
            setattr(pp, flag, value is not None)
            if value is not None:
                setattr(pp, field, float(value))

    step('lens', lens)
    step('aperture', lambda: KismetSystemLibrary.SetFloatPropertyByName(
        cam, 'CurrentAperture', float(v('aperture'))))
    step('filmback', filmback)
    step('focal length', lambda: cam.SetCurrentFocalLength(float(v('focal_length'))))
    step('focus', focus)
    step('ortho width', lambda: cam.SetOrthoWidth(float(v('ortho_width'))))
    step('projection', lambda: cam.SetProjectionMode(int(v('projection'))))
    step('post process', post_process)


def _exec_console(cmd):
    try:
        from ue_spawn import _exec_console as run
        run(cmd)
    except Exception as e:
        _log(f'{cmd}: {e}', warn=True)


def apply_panini(values):
    """Panini and screen percentage are console variables: the whole viewport."""
    _exec_console(f'r.Upscale.Panini.D {_fmt(values.get("panini_d") or 0)}')
    _exec_console(f'r.Upscale.Panini.S {_fmt(values.get("panini_s") or 0)}')
    _exec_console(f'r.ScreenPercentage {_fmt(values.get("screen_percentage") or 100)}')


# ---------------------------------------------------------------------------
# The controller: owns the table, cycles the cameras, saves
# ---------------------------------------------------------------------------

class CameraSettings:
    """One per game (CONTROLLER). Takes the drone's first-person camera the
    same way a PyActorCamera does (PyPawnDrone.equip_camera)."""

    def __init__(self):
        self.table = None
        self.active = None      # column index of the camera in use
        self._drone = None
        self._cam = None
        self.actor = None       # the spawned table, if any

    # -- table --

    def load(self):
        """The saved table, else the default one."""
        from ue_math.nd_table.ndtable import Table
        try:
            self.table = Table.load(FILE)
            _log(f'loaded {self.table.file}')
        except FileNotFoundError:
            self.table = default_table()
            _log('no saved table, using the default cameras')
        except Exception as e:
            _log(f'saved table not loaded ({e}), using the default cameras',
                 warn=True)
            self.table = default_table()
        upgrade(self.table)
        return self.table

    def ensure_table(self):
        if self.table is None:
            self.load()
        return self.table

    def save(self):
        try:
            renderer = self._renderer()
            if renderer is not None and renderer._last_table is self.table:
                return renderer.save(FILE)      # keeps how it is displayed
            return self.table.save(FILE)
        except Exception as e:
            _log(f'not saved: {e}', warn=True)

    def _renderer(self):
        try:
            return self.actor.get_py_proxy().renderer
        except Exception:
            return None

    def edited(self):
        """A cell was run: re-apply the active camera (the table actor saves)."""
        if self.active is not None and self.active not in _cols(self.table):
            self.active = None
        if self._cam is not None and self.active is not None:
            self._apply()

    # -- cycling --

    def next_camera(self, step=1):
        table = self.ensure_table()
        cams = cameras(table)
        if not cams:
            _say('no cameras in the table')
            return
        cols = [col for _, col in cams]
        if self.active in cols:
            i = (cols.index(self.active) + step) % len(cols)
        else:
            i = 0 if step > 0 else len(cols) - 1
        self.active = cols[i]
        if not self._equip():
            return
        self._apply()
        _say(f'camera: {cams[i][0]} ({i + 1}/{len(cams)})')

    def _find_drone(self):
        try:
            from unreal_engine_tools import get_world
            pawn = get_world().get_player_controller(0).get_pawn()
            py = pawn.get_py_proxy()
        except Exception:
            return None
        return py if hasattr(py, 'equip_camera') else None

    def _equip(self):
        drone = self._find_drone()
        if drone is None:
            _say('cameras: fly the drone to switch cameras (P)')
            return False
        if drone is not self._drone or self._cam is None:
            cam = drone.equip_camera(self)
            if cam is None:
                return False
            self._drone, self._cam = drone, cam
        return True

    def _apply(self):
        values = column_values(self.table, self.active)
        apply_to_camera(self._cam, values)
        if not getattr(self._drone, '_suspended', False):
            apply_panini(values)

    # -- what PyPawnDrone calls on its camera owner --

    def on_unequipped(self):
        """Another camera took over, or the drone's own came back."""
        apply_panini({})
        self._drone = self._cam = None
        self.active = None

    def on_drone_suspended(self, suspended):
        if suspended:
            apply_panini({})
        elif self.active is not None:
            apply_panini(column_values(self.table, self.active))

    def unequip(self):
        if self._drone is not None:
            self._drone.unequip_camera()


CONTROLLER = CameraSettings()


# ---------------------------------------------------------------------------
# The table in the world
# ---------------------------------------------------------------------------

from actors.pyactor_table import PyActorTable                   # noqa: E402


class PyActorCameraSettingsTable(PyActorTable):
    """PyActorTable whose edits are saved and applied to the camera. A cell
    run (Ctrl+Enter, Enter, leaving it, pasting) marks the table changed; the
    tick then saves it and, when the empty column at the right was used,
    adds a new one."""

    SAVE_DELAY = 0.3        # seconds without edits before saving

    def begin_play(self):
        super().begin_play()
        self._changed = None    # seconds since the last edit
        try:
            self.uobject.SetActorTickEnabled(True)
        except Exception as e:
            _log(f'no tick, edits not saved ({e})', warn=True)

    def _render(self):
        super()._render()
        renderer = self.renderer
        if renderer is None:
            return
        run_cell = renderer.run_cell

        def run_and_mark(*args, **kwargs):
            data = run_cell(*args, **kwargs)
            self._changed = 0.0
            try:
                CONTROLLER.edited()
            except Exception as e:
                _log(f'camera not updated: {e}', warn=True)
            return data
        renderer.run_cell = run_and_mark

    def tick(self, dt):
        if self._changed is None:
            return
        self._changed += dt
        if self._changed < self.SAVE_DELAY:
            return
        try:
            from actors.pyactor_global_click import PyActorGlobalClick
            typing = PyActorGlobalClick.is_any_focused()
        except Exception:
            typing = False
        if typing:
            return      # rebuilding now would pull the cell from under the caret
        self._changed = None
        if upgrade(self._table):
            self.rerender()
        CONTROLLER.save()

    def end_play(self, reason):
        if self._changed is not None:
            CONTROLLER.save()
        if self.renderer is not None:
            try:
                self.renderer.clear_rendering()
            except Exception:
                pass


def _spawn_location(distance=2200.0):
    """Top left corner for a table centred in front of the player. Tables
    face -X (they read along +Y), whichever way the player looks."""
    from unreal_engine import FVector
    try:
        from unreal_engine_tools import get_world
        from unreal_engine.classes import KismetMathLibrary
        pcm = get_world().get_player_controller(0).PlayerCameraManager
        loc = pcm.GetCameraLocation()
        fwd = KismetMathLibrary.GetForwardVector(pcm.GetCameraRotation())
        centre = loc + fwd * distance
    except Exception as e:
        _log(f'no player camera ({e})', warn=True)
        centre = FVector(0, 0, 500)
    return FVector(centre.x, centre.y - 1200, centre.z + 600)


def camera_settings(location=None):
    """Spawn the camera settings table (replacing one spawned earlier).
    C cycles the drone through its camera columns."""
    from ue_spawn import spawn_pyactor
    c = CONTROLLER
    c.ensure_table()
    if c.actor is not None:
        try:
            if c._renderer() is not None:
                c.save()
            c.actor.actor_destroy()     # end_play clears its cells
        except Exception:
            pass
        c.actor = None
    actor = spawn_pyactor('camera_settings', 'PyActorCameraSettingsTable',
                          location=location or _spawn_location(),
                          name='CameraSettings')
    if actor is None:
        return 'camera settings: spawn failed'
    actor.get_py_proxy().set_table(c.table)
    c.actor = actor
    n = len(cameras(c.table))
    return f'Camera settings: {n} cameras, C to cycle'


def install(input_manager, unless_typing=lambda fn: fn):
    """At launch (main.py): load the saved table and bind C."""
    CONTROLLER.load()
    input_manager.bind_press('C', unless_typing(lambda *a: CONTROLLER.next_camera()))
