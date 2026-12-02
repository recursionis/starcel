"""
body.py - Marcus's body: which clip plays when, walking, mouth and eyes

Mind decides and needs no Unreal (tests.py drives it with fake time):

    mind.mode           'idle', 'listen', 'think' or 'talk'
    mind.do(name)       act out a clip or posture of animations.py
    mind.tick(dt)       -> (clip, loop) to start now, or None

Body carries it out on the actor.
"""

import math
import random

from marcus_ai import animations as A
from marcus_ai import gaze as G
from marcus_ai import voice

WALK_SPEED = 110.0          # UU/s at scale 1
TURN_SPEED = 160.0          # degrees/s
PLAYER_GAP = 170.0          # how close he walks to the player
LOOK_SPEED = 8.0            # how fast head and eyes follow, per second
TILT_SIGN = -1.0            # roll that tilts his head up (checked in renders)
# Clips that move his head about too much to look anywhere
NO_LOOK = ('Fly', 'ResultStart', 'StandFlying', 'Warp', 'GoodbyeWarp', 'SofaSleep')
SOFT = (None,) + A.TALK + A.FIDGETS      # gestures that walking cuts short
BLENDED = '/Game/Models/marcus/ABP_marcus.ABP_marcus_C'


class Mind:

    def __init__(self, lengths, rng=random):
        self.lengths, self.rng = lengths, rng       # clip -> seconds
        self.mode = 'idle'
        self.posture = 'Stand'
        self.clip, self.looping, self.left = None, False, 0.0
        self.walking = False
        self._firm = False          # the clip gets him between postures: don't cut it
        self._queue = []            # (clip, firm, posture after it or None)
        self._fidget = self._wait()

    def _wait(self):
        return self.rng.uniform(12, 30)

    def do(self, name, cut=True):
        """Act out clip or posture *name*. *cut*: instead of the gesture that is
        playing. False if there is no such clip."""
        if cut:
            self._queue = [q for q in self._queue if q[1]]
        if name in A.POSTURES:
            self._to(name)
        elif name in A.ALL:
            need = A.NEEDS.get(name, 'Stand')
            if need != self._final_posture():
                if need == 'Stand' and name in A.TALK + ('Listen', 'Interest', 'Question', 'Laugh'):
                    return True             # no need to get up for small talk
                self._to(need)
            self._queue.append((name, False, None))
        else:
            return False
        if cut and not self._firm:
            self.left = 0.0                 # on to the queue
        return True

    def _final_posture(self):
        for _, _, after in reversed(self._queue):
            if after:
                return after
        return self.posture

    def _to(self, name):
        now = self._final_posture()
        if now == name:
            return
        leave, enter = A.POSTURES[now][2], A.POSTURES[name][0]
        if {now, name} == {'Sofa', 'Sleep'}:
            leave = enter = None            # already sitting
        if leave:
            self._queue.append((leave, True, name if not enter else 'Stand'))
        if enter:
            self._queue.append((enter, True, name))
        if not leave and not enter:
            self._queue.append((None, True, name))

    @property
    def busy(self):
        """Doing something other than standing (or sitting) about?"""
        return bool(self._queue) or (self.clip not in SOFT and not self.looping and self.left > 0)

    def base(self):
        """The loop for the mode and posture."""
        if self.posture != 'Stand':
            if self.mode in ('listen', 'think') and self.posture in A.SEATED_LISTEN:
                return A.SEATED_LISTEN[self.posture]
            return A.POSTURES[self.posture][1]
        if self.walking:
            return A.WALK
        return A.LISTEN if self.mode in ('listen', 'think') else A.IDLE

    def tick(self, dt):
        self.left -= dt
        if not self.looping and self.clip is not None:
            if self.left > 0:
                return None
        while self._queue:
            if self.looping or self.left <= 0:
                clip, firm, after = self._queue.pop(0)
                if after:
                    self.posture = after
                if clip:
                    return self._start(clip, False, firm)
        self._firm = False
        if self.walking:
            return self._loop(A.WALK)
        if self.mode == 'talk' and self.posture == 'Stand':
            return self._start(A.talk_clip(self.clip), False)
        if self.mode in ('idle', 'think') and self.posture == 'Stand':
            self._fidget -= dt
            if self._fidget <= 0:
                self._fidget = self._wait()
                return self._start(self.rng.choice(A.FIDGETS), False)
        return self._loop(self.base())

    def _loop(self, clip):
        if self.looping and self.clip == clip:
            return None
        return self._start(clip, True)

    def _start(self, clip, loop, firm=False):
        self.clip, self.looping, self._firm = clip, loop, firm
        # The next clip fades in over the end of this one
        self.left = 0.0 if loop else max(0.2, self.lengths.get(clip, 2.0) - 0.25)
        return clip, loop


class Mouth:
    """Weights of the face's morph targets: speech and blinking."""

    def __init__(self, rng=random):
        self.rng = rng
        self.clip, self.t = None, 0.0
        self.blink_in, self.blink_t = 2.0, None
        self._now = [0.0] * len(voice.SHAPES)

    def speak(self, clip):
        self.clip, self.t = clip, 0.0

    @property
    def speaking(self):
        return self.clip is not None

    def tick(self, dt, asleep=False):
        """{morph target: weight} and whether the speech just ended."""
        want, ended = [0.0] * len(voice.SHAPES), False
        if self.clip is not None:
            self.t += dt
            i = int(self.t * voice.LIP_FPS)
            if i < len(self.clip.lips):
                want = [float(w) for w in self.clip.lips[i]]
            if self.t >= self.clip.seconds + 0.15:
                self.clip, ended = None, True
        k = min(1.0, dt * 25)
        self._now = [a + (b - a) * k for a, b in zip(self._now, want)]
        out = dict(zip(voice.SHAPES, self._now))
        self.blink_in -= dt
        if asleep:
            out['blink'] = 1.0
        else:
            if self.blink_in <= 0:
                self.blink_in, self.blink_t = self.rng.uniform(2, 6), 0.0
            out['blink'] = 0.0
            if self.blink_t is not None:
                self.blink_t += dt
                out['blink'] = max(0.0, 1 - abs(self.blink_t / 0.08 - 1))
                if self.blink_t > 0.16:
                    self.blink_t = None
        return out, ended


def turn(yaw, target, step):
    """*yaw* moved by at most *step* degrees towards *target*, the short way."""
    d = (target - yaw + 180) % 360 - 180
    return yaw + max(-step, min(step, d)), d


class Body:

    def __init__(self, actor, mesh):
        import unreal_engine as ue
        from unreal_engine.classes import AnimSequence
        self.actor, self.mesh = actor, mesh
        self.anims = {}
        for name in A.ALL:
            try:
                anim = ue.load_object(AnimSequence, A.PATH.format(name))
                anim.add_to_root()      # or Unreal collects it: nothing in the level refers to it
                self.anims[name] = anim
            except Exception as e:
                ue.log_warning(f'marcus: no clip {name}: {e}')
        self.mind = Mind({n: a.SequenceLength for n, a in self.anims.items()})
        self.mouth = Mouth()
        self.blends = False
        try:
            mesh.SetAnimClass(ue.load_class(BLENDED))
            self.blends = mesh.GetAnimInstance() is not None
        except Exception as e:
            ue.log_warning(f'marcus: no ABP_marcus, clips will not blend: {e}')
        self.lift = 0.0
        self.target = None              # (x, y, z) he walks to
        self.to_player = False
        self._warp = None               # (seconds left, place)
        self._morphs = {}
        self.face_player = False
        self.gaze = None                # (x, y, z) to look at; None: the player
        self._look = [0.0, 0.0, 0.0, 0.0]   # head side, head up, eyes side, eyes up

    # PLACE

    def _v(self, x, y, z):
        from unreal_engine import FVector
        return FVector(x, y, z)

    def scale(self):
        return self.actor.get_actor_scale().x

    def player(self):
        """Camera location and rotation of the player."""
        cam = self.actor.get_world().get_player_controller(0).PlayerCameraManager
        return cam.GetCameraLocation(), cam.GetCameraRotation()

    def ground(self, x, y, z):
        """Height of the floor near *z*, or *z* when there is none."""
        from unreal_engine.enums import ECollisionChannel
        try:
            hit = self.actor.line_trace_single_by_channel(
                self._v(x, y, z + 60 * self.scale()), self._v(x, y, z - 1000),
                ECollisionChannel.ECC_Visibility)
            if hit is not None and hit.actor is not None and hit.actor != self.actor:
                return hit.impact_point.z
        except Exception:
            pass
        return z

    def go_to(self, place=None, teleport=False):
        """Go to *place* (x, y, z), by default to the player."""
        self.mind.do('Stand')
        self.to_player = place is None
        if teleport:
            self.target = None
            self.mind.do(A.WARP_OUT)
            self._warp = (self.mind.lengths.get(A.WARP_OUT, 3.8) - 0.3, place)
        else:
            self._warp = None
            self.target = place or self._beside_player()

    def _beside_player(self):
        """Where to stand in front of the player, on this floor."""
        here, (loc, rot) = self.actor.get_actor_location(), self.player()
        a, gap = math.radians(rot.yaw), PLAYER_GAP * self.scale()
        x, y = loc.x + gap * math.cos(a), loc.y + gap * math.sin(a)
        return x, y, self.ground(x, y, loc.z if abs(loc.z - here.z) < 400 else here.z)

    # EACH TICK

    def tick(self, dt):
        """True when he just finished a spoken piece."""
        self._move(dt)
        start = self.mind.tick(dt)
        if start:
            self._play(*start)
        morphs, ended = self.mouth.tick(dt, self.mind.clip == 'SofaSleep')
        for name, w in morphs.items():
            if abs(w - self._morphs.get(name, 0.0)) > 0.004:
                self._morphs[name] = w
                self.mesh.SetMorphTarget(name, w, True)
        self._aim(dt)
        want = A.lift(self.mind.clip or A.IDLE)
        if abs(want - self.lift) > 0.5:
            self.lift += (want - self.lift) * min(1.0, dt * 5)
            self.mesh.set_relative_location(self._v(0, 0, self.lift))
        return ended

    def _aim(self, dt):
        """Turn head and eyes (ABP_marcus's HeadTurn and EyeTurn) to self.gaze."""
        if not self.blends:
            return
        want = [0.0, 0.0, 0.0, 0.0]
        clip = self.mind.clip or ''
        if not clip.startswith(NO_LOOK):
            try:
                target = self.gaze or tuple(getattr(self.player()[0], k) for k in 'xyz')
            except Exception:
                target = None
            if target is not None:
                head = self.mesh.GetSocketLocation('Head')
                side, up = G.aim(target[0] - head.x, target[1] - head.y, target[2] - head.z,
                                 self.actor.get_actor_rotation().yaw)
                (hs, hu), (es, eu) = G.share(side, up)
                want = [hs, hu, es, eu]
        k = min(1.0, dt * LOOK_SPEED)
        self._look = [a + (b - a) * k for a, b in zip(self._look, want)]
        hs, hu, es, eu = self._look
        from unreal_engine import FRotator
        inst = self.mesh.GetAnimInstance()
        try:
            inst.HeadTurn = FRotator(TILT_SIGN * hu, 0.0, hs)    # (roll, pitch, yaw)
            inst.EyeTurn = FRotator(TILT_SIGN * eu, 0.0, es)
        except Exception:
            self.blends = self.blends and hasattr(inst, 'HeadTurn')

    def _play(self, clip, loop):
        anim = self.anims.get(clip)
        if anim is None:
            self.mind.left = 0.0
            return
        if self.blends:
            b = A.blend(clip)
            inst = self.mesh.GetAnimInstance()
            inst.PlaySlotAnimationAsDynamicMontage(
                anim, 'DefaultSlot', b, b, 1.0, 100000 if loop else 1, -1.0, 0.0)
        else:
            self.mesh.PlayAnimation(anim, loop)

    def _move(self, dt):
        from unreal_engine import FRotator
        here, rot = self.actor.get_actor_location(), self.actor.get_actor_rotation()
        if self._warp:
            left, place = self._warp
            self._warp = (left - dt, place)
            if left - dt <= 0:
                self._warp = None
                self.actor.set_actor_location(self._v(*(place or self._beside_player())))
                self.mind.do(A.WARP_IN)
            return
        want = None
        if self.target:
            dx, dy = self.target[0] - here.x, self.target[1] - here.y
            far = math.hypot(dx, dy)
            step = WALK_SPEED * self.scale() * dt
            if far <= max(step, 5.0):
                self.target, self.mind.walking, self.face_player = None, False, True
            elif self.mind.posture == 'Stand' and not self.mind.busy:
                self.mind.walking = True
                if not self.mind.looping:
                    self.mind.left = 0.0
                want = math.degrees(math.atan2(dy, dx))
                _, off = turn(rot.yaw, want, 0)
                if abs(off) < 60:
                    x, y = here.x + dx / far * step, here.y + dy / far * step
                    z = self.ground(x, y, here.z)
                    z = here.z + max(-200 * dt, min(200 * dt, z - here.z))
                    self.actor.set_actor_location(self._v(x, y, z))
        elif self.gaze and self.face_player:
            # Turn only as far as the head can't, a little more to be sure
            want = math.degrees(math.atan2(self.gaze[1] - here.y, self.gaze[0] - here.x))
            _, off = turn(rot.yaw, want, 0)
            if abs(off) < G.BODY_TURN:
                want = None
            else:
                want -= math.copysign(G.BODY_TURN - 10.0, off)
        elif self.face_player:
            try:
                loc, _ = self.player()
            except Exception:
                return
            want = math.degrees(math.atan2(loc.y - here.y, loc.x - here.x))
            _, off = turn(rot.yaw, want, 0)
            if abs(off) < 20:
                want = None                 # close enough
            elif abs(off) > 70 and not self.mind.busy and self.mind.posture == 'Stand':
                self.mind.do(A.TURN[1 if off > 0 else -1])
        if want is not None:
            yaw, _ = turn(rot.yaw, want, TURN_SPEED * dt)
            self.actor.set_actor_rotation(FRotator(0, 0, yaw))
