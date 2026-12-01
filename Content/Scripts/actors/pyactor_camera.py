import unreal_engine as ue
from unreal_engine import FVector, FRotator
from unreal_engine.classes import KismetSystemLibrary
from unreal_engine_tools import find_component
from click_helpers import setup_player_controller, is_mouse_down, cursor_hit_actor

# Python component: full camera control
#
# Spawn via spawn_camera_actor(...) in ue_spawn.py — dynamic PyActor, no
# Blueprint placeholder required. A CineCameraComponent is added as root
# after BeginPlay by spawn_pyactor(components=...); ``camera_type`` is
# set on the actor before begin_play selects a preset.
#
# Camera types:
#   'normal'        Standard 35mm full-frame
#   'cinematic'     Wide 24mm f/2.8 cinematic
#   'macro'         Extreme bokeh 50mm f/0.95
#   'bokeh'         Portrait 85mm f/1.4
#   'bokeh_tele'    Telephoto bokeh 135mm f/1.8
#   'panini'        Wide 14mm with Panini projection enabled
#   'cctv'          6mm 1/3" sensor security camera
#   'anamorphic'    40mm anamorphic widescreen
#   'orthographic'  Orthographic projection (no perspective)
#
# Projection modes:
#   set_projection('perspective')   — normal
#   set_projection('orthographic')  — flat/top-down/iso
#
# Panini:
#   enable_panini(d, s, screen_percentage)  — enable via console commands
#   disable_panini()                        — restore defaults
#
# Use on the drone (click to toggle):
#   equip()     — replace the drone's first-person camera with this one
#   unequip()   — give the drone its own first-person camera back
# The player keeps possessing and flying the drone; this actor stays put.

# Import CAMERA_PRESETS and _exec_console from ue_spawn (single source of truth)
try:
    from ue_spawn import CAMERA_PRESETS, _exec_console
except Exception as _e:
    ue.log_warning(f'pyactor_camera: could not import from ue_spawn: {_e}')
    CAMERA_PRESETS = {}
    def _exec_console(cmd):
        ue.log_warning(f'_exec_console stub: {cmd}')

# Map friendly type names → CAMERA_PRESETS keys
_TYPE_TO_PRESET = {
    'normal':        'default',
    'default':       'default',
    'cinematic':     'cinematic',
    'macro':         'bokeh_macro',
    'bokeh':         'bokeh_portrait',
    'bokeh_portrait':'bokeh_portrait',
    'bokeh_tele':    'bokeh_telephoto',
    'bokeh_telephoto':'bokeh_telephoto',
    'panini':        'panini',
    'cctv':          'cctv',
    'anamorphic':    'anamorphic',
}

# Projection mode int values (ECameraProjectionMode)
_PROJ_PERSPECTIVE = 0
_PROJ_ORTHOGRAPHIC = 1


class PyActorCamera:
    """
    Full camera control PyActor component.
    Applies preset lens/DOF settings from ue_spawn.CAMERA_PRESETS and
    provides runtime methods for projection, Panini, and for replacing the
    drone's first-person camera. The actor's own CineCameraComponent holds
    the settings; equip() copies them to a camera on the drone.
    """

    PROXY_SCALE = 0.3

    def begin_play(self):
        self.player_controller = setup_player_controller(self.uobject)
        self._cam = None
        self._click_proxy = None
        self._proxy_configured = False
        self._cam_configured = False
        self._current_type = 'normal'
        self._was_mouse_down = False
        self._drone = None       # PyPawnDrone whose camera this replaces
        self._drone_cam = None   # the CineCameraComponent on it
        self._panini = None      # (d, s, screen_percentage) or None
        # Camera setup is deferred to first tick: the CineCameraComponent
        # (added via spawn_pyactor's components=[...]) and the camera_type
        # attribute (set by spawn_camera_actor after spawn returns) are not
        # visible during begin_play.

    def _configure_camera(self):
        try:
            self._cam = find_component(self.uobject, 'CineCameraComponent')
        except Exception:
            pass
        if self._cam is None:
            try:
                self._cam = find_component(self.uobject, 'CameraComponent')
            except Exception:
                pass

        if self._cam is None:
            ue.log_warning(
                f'PyActorCamera: no CineCameraComponent/CameraComponent found '
                f'on {self.uobject.get_name()}')
        else:
            ue.log(f'PyActorCamera: found camera component on {self.uobject.get_name()}')

        cam_type = getattr(self.uobject, 'camera_type', 'normal') or 'normal'
        self.set_type(cam_type)
        self._cam_configured = True

    # Camera type / preset

    def set_type(self, type_name):
        """
        Apply a named camera type.  type_name is one of the keys in
        _TYPE_TO_PRESET, or 'orthographic' for orthographic projection.
        """
        self._current_type = type_name
        lower = type_name.lower()

        if lower == 'orthographic':
            self.set_projection('orthographic')
            return

        preset_key = _TYPE_TO_PRESET.get(lower)
        if preset_key is None and lower in CAMERA_PRESETS:
            preset_key = lower
        if preset_key is None:
            preset_key = 'default'
        cfg = CAMERA_PRESETS.get(preset_key)
        if cfg is None:
            ue.log_warning(f'PyActorCamera.set_type: unknown type "{type_name}"')
            return

        self._apply_preset(cfg)
        ue.log(f'PyActorCamera: applied type="{type_name}" (preset="{preset_key}")')

    def _apply_preset(self, cfg):
        """Write cfg dict values to the CineCameraComponent."""
        if self._cam is None:
            return

        try:
            self._cam.CurrentFocalLength = cfg.get('focal_length', 35.0)
        except Exception as e:
            ue.log_warning(f'PyActorCamera: CurrentFocalLength: {e}')

        try:
            aperture = cfg.get('aperture', 5.6)
            lens = self._cam.LensSettings   # apertures are clamped to this
            lens.MinFStop = min(lens.MinFStop, aperture)
            self._cam.CurrentAperture = aperture
        except Exception as e:
            ue.log_warning(f'PyActorCamera: CurrentAperture: {e}')

        try:
            sw = cfg.get('sensor_width', 36.0)
            # Not FilmbackSettings: deprecated, 4.27 ignores it.
            self._cam.Filmback.SensorWidth = sw
            self._cam.Filmback.SensorHeight = sw * 9.0 / 16.0
        except Exception as e:
            ue.log_warning(f'PyActorCamera: Filmback: {e}')

        try:
            self._cam.FocusSettings.ManualFocusDistance = cfg.get('focus_distance', 1000.0)
            self._cam.FocusSettings.FocusMethod = 1   # EFocusMethod::Manual
        except Exception as e:
            ue.log_warning(f'PyActorCamera: FocusSettings: {e}')

        try:
            self._cam.post_edit_change()
        except Exception:
            pass

        # Panini affects the whole viewport, so it is only switched on while
        # the drone is looking through this camera (see equip).
        if cfg.get('panini', False):
            self.enable_panini(
                d=cfg.get('panini_d', 0.5),
                s=cfg.get('panini_s', 0.05),
                screen_percentage=cfg.get('screen_percentage', 150),
            )
        else:
            self.disable_panini()

        # Restore perspective if we were in orthographic
        self.set_projection('perspective')

    # Projection mode

    def set_projection(self, mode):
        """
        mode: 'perspective' (default) or 'orthographic'
        Uses integer literals because ECameraProjectionMode is not in enums.py.
        """
        if self._cam is None:
            return
        proj_int = _PROJ_ORTHOGRAPHIC if mode == 'orthographic' else _PROJ_PERSPECTIVE
        try:
            self._cam.SetProjectionMode(proj_int)
            if self.is_equipped:
                self._copy_settings(self._drone_cam)
            ue.log(f'PyActorCamera: projection = {mode}')
        except Exception as e:
            ue.log_warning(f'PyActorCamera.set_projection({mode}): {e}')

    # Panini projection

    def enable_panini(self, d=0.5, s=0.05, screen_percentage=150):
        """Panini for this camera, applied while the drone looks through it
        (console commands, so it affects the entire viewport)."""
        self._panini = (d, s, screen_percentage)
        if self._drone is not None:
            self._apply_panini(True)

    def disable_panini(self):
        if self._drone is not None:
            self._apply_panini(False)
        self._panini = None

    def _apply_panini(self, on):
        """Switch the viewport to this camera's Panini settings, or back to
        none at native screen percentage. Cameras without Panini leave the
        viewport alone."""
        if self._panini is None:
            return
        d, s, pct = self._panini if on else (0, 0, 100)
        _exec_console(f'r.Upscale.Panini.D {d}')
        _exec_console(f'r.Upscale.Panini.S {s}')
        _exec_console(f'r.ScreenPercentage {pct}')

    # Replacing the drone's first-person camera

    def _find_drone(self):
        """The PyPawnDrone the player is flying, or None (e.g. stickman)."""
        try:
            py = self.player_controller.get_pawn().get_py_proxy()
        except Exception:
            return None
        return py if hasattr(py, 'equip_camera') else None

    @property
    def is_equipped(self):
        return self._drone is not None

    def equip(self):
        """Replace the drone's first-person camera with this one."""
        drone = self._find_drone()
        if drone is None or self._cam is None:
            ue.log_warning('PyActorCamera.equip: not flying a drone, or no camera')
            return
        try:
            cam = drone.equip_camera(self)
            if cam is None:
                return
            self._drone, self._drone_cam = drone, cam
            self._copy_settings(cam)
            self._apply_panini(True)
            ue.log(f'PyActorCamera: {self.uobject.get_name()} '
                   f'({self._current_type}) is now the drone camera')
        except Exception as e:
            ue.log_warning(f'PyActorCamera.equip: {e}')

    def unequip(self):
        """Give the drone its own first-person camera back."""
        if self._drone is not None:
            self._drone.unequip_camera()

    def toggle_equip(self):
        if self.is_equipped:
            self.unequip()
        else:
            self.equip()

    def _copy_settings(self, cam):
        """Copy this camera's settings to *cam* on the drone. Plain setattr
        on a drone component is off limits (see PyPawnDrone.equip_camera);
        writing the fields of a struct in place is fine."""
        src = self._cam
        for struct, fields in (
                ('Filmback', ('SensorWidth', 'SensorHeight')),
                ('LensSettings', ('MinFStop',)),
                ('FocusSettings', ('FocusMethod', 'ManualFocusDistance'))):
            to, frm = getattr(cam, struct), getattr(src, struct)
            for field in fields:
                setattr(to, field, getattr(frm, field))
        KismetSystemLibrary.SetFloatPropertyByName(
            cam, 'CurrentAperture', src.CurrentAperture)
        cam.SetCurrentFocalLength(src.CurrentFocalLength)   # updates the FOV
        cam.SetProjectionMode(src.ProjectionMode)

    def on_unequipped(self):
        """Called by the drone: its camera was restored or replaced."""
        self._apply_panini(False)
        self._drone = self._drone_cam = None

    def on_drone_suspended(self, suspended):
        """Called by the drone when the player switches pawns (P)."""
        self._apply_panini(not suspended)

    def end_play(self, reason):
        # Console variables outlive the level, and the drone may be gone.
        try:
            self.unequip()
        except Exception as e:
            ue.log_warning(f'PyActorCamera.end_play: {e}')

    # Click proxy

    def _configure_click_proxy(self):
        try:
            self._click_proxy = find_component(self.uobject, 'ClickProxy')
            k = self.PROXY_SCALE
            self._click_proxy.set_relative_scale(FVector(k, k, k))
        except Exception as e:
            ue.log_warning(f'PyActorCamera: click cube setup failed: {e}')
        self._proxy_configured = True

    # Tick — click to equip, click the same one again to unequip

    def tick(self, dt):
        if not self._cam_configured:
            self._configure_camera()
        if not self._proxy_configured:
            self._configure_click_proxy()

        mouse_down = is_mouse_down(self.player_controller)
        if mouse_down and not self._was_mouse_down:
            hit = cursor_hit_actor(self.uobject, self.player_controller)
            if hit is not None and hit == self.uobject:
                self.toggle_equip()
        self._was_mouse_down = mouse_down

    # Convenience accessors

    def get_focal_length(self):
        if self._cam is None:
            return None
        try:
            return self._cam.CurrentFocalLength
        except Exception:
            return None

    def set_focal_length(self, mm):
        if self._cam is None:
            return
        try:
            self._cam.CurrentFocalLength = float(mm)
            if self.is_equipped:
                self._copy_settings(self._drone_cam)
        except Exception as e:
            ue.log_warning(f'PyActorCamera.set_focal_length: {e}')

    def set_aperture(self, f_stop):
        if self._cam is None:
            return
        try:
            self._cam.CurrentAperture = float(f_stop)
            if self.is_equipped:
                self._copy_settings(self._drone_cam)
        except Exception as e:
            ue.log_warning(f'PyActorCamera.set_aperture: {e}')

    def set_focus_distance(self, ue_units):
        if self._cam is None:
            return
        try:
            self._cam.FocusSettings.ManualFocusDistance = float(ue_units)
            if self.is_equipped:
                self._copy_settings(self._drone_cam)
        except Exception as e:
            ue.log_warning(f'PyActorCamera.set_focus_distance: {e}')
