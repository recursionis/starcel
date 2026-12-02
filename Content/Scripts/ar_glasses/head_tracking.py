"""
head_tracking.py - look around with the AR glasses (the L key)

The head turns the camera, not the pawn: it adds to whatever the pawn's own
rotation is, so the mouse and keys go on working. Where you look when the
glasses are switched on is straight ahead (press L twice to recenter); pitch
and roll come from gravity.

The glasses are a second monitor to Windows; show Starcel's window on them.
"""

import unreal_engine as ue
from unreal_engine import FRotator

from ar_glasses import coords
from ar_glasses.rayneo import RayNeoGlasses

# The camera to turn: the drone's first-person camera (its replacement, see
# PyPawnDrone.equip_camera, is a child of it), or the stickman's. The screen
# with the crosshair hangs on them and comes along.
CAMERAS = ('FirstPersonCameraCenter', 'FollowCamera')

# How far the view turns for each degree the head turns. A whole-number
# YAW_GAIN keeps turning all the way round smooth.
YAW_GAIN = 2.0
PITCH_GAIN = 1.0
# Degrees the view looks up while the glasses are on, with the head level.
PITCH_OFFSET = 30.0


class HeadTracking:

    def __init__(self, get_pawn, glasses=None):
        """get_pawn: returns the possessed pawn."""
        self._get_pawn = get_pawn
        self.glasses = glasses or RayNeoGlasses()
        self.on = False
        self._release()

    def _release(self, restore=False):
        cam = getattr(self, '_cam', None)
        if restore and cam is not None:
            self._set_drone_camera(None)
            if cam.is_valid():
                cam.set_relative_rotation(FRotator(*coords.to_rotator(self._base)))
        self._pawn = self._cam = None
        self._base = coords.IDENTITY      # the camera's own rotation
        self._reference = None            # head yaw that means straight ahead
        self._connection = None
        self._status = None

    # On and off

    def toggle(self):
        """Look around with the AR glasses"""
        if self.on:
            self.stop()
            self._say('AR glasses: off')
        else:
            self.on = True
            self.glasses.start()

    def stop(self):
        self.on = False
        self.glasses.stop()
        try:
            self._release(restore=True)
        except Exception as e:     # the level may be going away
            ue.log_warning(f'AR glasses: {e}')
            self._release()

    # Every frame

    def tick(self):
        if not self.on:
            return
        g = self.glasses
        self._report()
        if not g.connected:
            return                # keep looking where we were
        if g.connections != self._connection:
            self._connection, self._reference = g.connections, None
        q = g.unreal_quaternion
        if q is None or not self._hold_camera():
            return
        if self._reference is None:
            self._reference = coords.yaw_only(q)
        head = coords.amplified(coords.mul(coords.inverse(self._reference), q),
                                YAW_GAIN, PITCH_GAIN, PITCH_OFFSET)
        self._cam.set_relative_rotation(
            FRotator(*coords.to_rotator(coords.mul(self._base, head))))

    def _hold_camera(self):
        """The possessed pawn's camera, also after P or a new pawn."""
        pawn = self._get_pawn()
        if self._cam is not None and pawn == self._pawn and self._cam.is_valid():
            return True
        if self._cam is not None:
            reference, connection, status = (
                self._reference, self._connection, self._status)
            self._release(restore=True)
            self._reference, self._connection, self._status = (
                reference, connection, status)
        if pawn is None or not pawn.is_valid():
            return False
        components = {c.get_name(): c for c in pawn.get_components()}
        cam = next((components[n] for n in CAMERAS if n in components), None)
        if cam is None:
            return False
        r = cam.RelativeRotation
        self._base = coords.from_rotator(r.roll, r.pitch, r.yaw)
        self._pawn, self._cam = pawn, cam
        self._set_drone_camera(cam)
        return True

    def _set_drone_camera(self, cam):
        """The drone flies where the head looks."""
        if self._pawn is not None and self._pawn.is_valid():
            py = self._pawn.get_py_proxy()
            if hasattr(py, 'head_camera'):
                py.head_camera = cam

    def body_rotation(self, pc):
        """Where the pawn itself looks, without the head; None when the head
        isn't turning the camera. Roll dropped."""
        if self._cam is None or not self._cam.is_valid():
            return None
        py = self._pawn.get_py_proxy()
        r = (self._pawn.get_actor_rotation() if hasattr(py, 'head_camera')
             else pc.GetControlRotation())
        return FRotator(0.0, r.pitch, r.yaw)

    # Messages

    def _report(self):
        g = self.glasses
        if g.connected:
            status = 'AR glasses: on'
        elif g.error:
            status = f'AR glasses: {g.error}, waiting for them (L: off)'
        else:
            return                # still looking
        if status != self._status:
            self._status = status
            self._say(status)

    @staticmethod
    def _say(text):
        ue.log(text)
        try:
            ue.add_on_screen_debug_message(0x4152, 4.0, text)
        except Exception:
            pass
