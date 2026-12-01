"""
fusion.py - head rotation from gyro and accelerometer (no UE imports)

Does what XRSDK.dll did with the same reports: integrate the gyro, and pull
the result towards gravity so that pitch and roll don't drift. There is no
magnetometer in it, so yaw is only as steady as the gyro bias; the bias is
measured whenever the glasses lie still for three seconds.

The sensor axes are right-handed: x right, y up, z backward.
"""

import math
from collections import deque

GRAVITY = 9.8
DEFAULT_DT = 0.002          # the glasses report at 500 Hz
MAX_DT = 0.25               # a longer gap says nothing about the movement

PROPORTIONAL_GAIN = 0.5     # tilt correction
INTEGRAL_GAIN = 0.0125      # tilt error -> gyro offset
SNAP_SAMPLES = 5            # first samples: go straight to the measured tilt
TILT_WINDOW = 100           # samples the tilt error is averaged over
TILT_SPIKE = 0.004          # rad above that average: the head is moving
GRAVITY_TOLERANCE = 0.0143  # |a| this far from 1 g: not only gravity

STILL_SAMPLES = 1500
STILL_LIMIT = 0.008         # rad/s around the mean


class GyroBias:
    """Mean gyro reading over a stretch of not moving."""

    def __init__(self):
        self.bias = (0.0, 0.0, 0.0)
        self.measured = False
        self._restart()

    def _restart(self):
        self._n, self._sum = 0, (0.0, 0.0, 0.0)

    def add(self, g):
        n, (sx, sy, sz) = self._n, self._sum
        if n and not (abs(g[0] - sx / n) < STILL_LIMIT and
                      abs(g[1] - sy / n) < STILL_LIMIT and
                      abs(g[2] - sz / n) < STILL_LIMIT):
            self._restart()
            return
        n += 1
        s = (sx + g[0], sy + g[1], sz + g[2])
        self._n, self._sum = n, s
        if n > STILL_SAMPLES:
            self.bias = (s[0] / n, s[1] / n, s[2] / n)
            self.measured = True
            self._n, self._sum = 1, self.bias     # goes on from here


class HeadFusion:

    def __init__(self):
        self.gyro_bias = GyroBias()
        self.reset()

    def reset(self):
        """Forget the rotation, but not the gyro bias."""
        self.q = (0.0, 0.0, 0.0, 1.0)
        self._offset = (0.0, 0.0, 0.0)
        self._count = 0
        self._last_time = None
        self._tilts = deque()
        self._tilt_sum = 0.0

    @property
    def settled(self):
        """The first samples have put the horizon where it belongs."""
        return self._count > SNAP_SAMPLES

    def update(self, gyro, accel, time_s):
        """gyro in rad/s, accel in m/s^2 (up when still), time in seconds."""
        last, self._last_time = self._last_time, time_s
        dt = DEFAULT_DT if last is None else time_s - last
        if not 0.0 < dt <= MAX_DT:
            dt = DEFAULT_DT

        self.gyro_bias.add(gyro)
        bx, by, bz = self.gyro_bias.bias
        ox, oy, oz = self._offset
        gx, gy, gz = gyro[0] - bx - ox, gyro[1] - by - oy, gyro[2] - bz - oz
        self._count += 1

        ax, ay, az = accel
        alen = math.sqrt(ax * ax + ay * ay + az * az)
        if alen > 1e-6:
            # Up as the sensor should see it: (0, 1, 0) turned by q^-1.
            x, y, z, w = self.q
            ux = 2.0 * (x * y + w * z)
            uy = 1.0 - 2.0 * (x * x + z * z)
            uz = 2.0 * (y * z - w * x)
            ex, ey, ez = ax / alen, ay / alen, az / alen
            dot = ex * ux + ey * uy + ez * uz
            k = math.sqrt(2.0 / (1.0 + max(-1.0, dot) + 1e-5))
            cx = k * (ey * uz - ez * uy)
            cy = k * (ez * ux - ex * uz)
            cz = k * (ex * uy - ey * ux)

            prop, integ = PROPORTIONAL_GAIN, INTEGRAL_GAIN
            if self._count > SNAP_SAMPLES:
                tilt = math.acos(max(-1.0, min(1.0, dot)))
                if tilt > self._mean_tilt(tilt) + TILT_SPIKE:
                    prop = integ = 0.0
                if abs(alen / GRAVITY - 1.0) > GRAVITY_TOLERANCE:
                    integ = 0.0
            else:
                prop, integ = 1.0 / dt, 0.0

            gx += cx * prop
            gy += cy * prop
            gz += cz * prop
            i = integ * dt
            self._offset = (ox - cx * i, oy - cy * i, oz - cz * i)

        rate = math.sqrt(gx * gx + gy * gy + gz * gz)
        angle = rate * dt
        if angle > 0.0:
            s = math.sin(angle / 2.0) / rate
            bx, by, bz, bw = gx * s, gy * s, gz * s, math.cos(angle / 2.0)
            x, y, z, w = self.q
            x, y, z, w = (w * bx + x * bw + y * bz - z * by,
                          w * by - x * bz + y * bw + z * bx,
                          w * bz + x * by - y * bx + z * bw,
                          w * bw - x * bx - y * by - z * bz)
            n = math.sqrt(x * x + y * y + z * z + w * w)
            self.q = (x / n, y / n, z / n, w / n)

    def _mean_tilt(self, tilt):
        tilts = self._tilts
        tilts.append(tilt)
        self._tilt_sum += tilt
        if len(tilts) > TILT_WINDOW:
            self._tilt_sum -= tilts.popleft()
        return self._tilt_sum / len(tilts)

    @property
    def unity_quaternion(self):
        """What XRSDK.dll's GetArSensor returned as Quat: (x, y, z, w) in
        Unity's axes. Mirrored along z: right-handed to left-handed."""
        x, y, z, w = self.q
        return (-x, -y, z, w)
