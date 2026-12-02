"""
Tests for the AR glasses code; need neither the glasses nor Unreal.

    cd Content/Scripts
    python -m unittest ar_glasses.test_ar_glasses -v

The last test compares the fusion with the DLL it replaces. It runs only when
the environment variable XRSDK_DLL is the path of XRSDK.dll (Dec 16 2022).
"""

import ctypes
import math
import os
import random
import struct
import threading
import time
import unittest

from ar_glasses import coords, rayneo
from ar_glasses.fusion import HeadFusion

DEG = math.pi / 180.0


def axis_angle(axis, degrees):
    s = math.sin(degrees * DEG / 2)
    return tuple(c * s for c in axis) + (math.cos(degrees * DEG / 2),)


def degrees_between(a, b):
    d = min(math.dist(a, b), math.dist(a, [-c for c in b]))
    return 2 * math.degrees(math.asin(min(1.0, d)))     # close enough


def report(gyro_deg, accel, ticks, proximity=20000.0):
    data = bytearray(rayneo.REPORT_SIZE)
    data[1], data[2] = rayneo.FROM_GLASSES, rayneo.SENSOR_DATA
    struct.pack_into('<6f', data, 5, *accel, *gyro_deg)
    struct.pack_into('<If', data, 41, ticks & 0xFFFFFFFF, proximity)
    return bytes(data)


class Motion:
    """Reports of a head turning by gyro(t) rad/s in the sensor's axes."""

    def __init__(self, gyro, start=coords.IDENTITY, seed=None, bias=0.0):
        self.gyro, self.q, self.bias = gyro, start, bias
        self.noise = random.Random(seed) if seed is not None else None

    def reports(self, n, ticks=1000):
        for i in range(n):
            g = self.gyro(i * 0.002)
            rate = math.sqrt(sum(c * c for c in g))
            if rate:
                s = math.sin(rate * 0.001) / rate
                dq = (g[0] * s, g[1] * s, g[2] * s, math.cos(rate * 0.001))
                self.q = coords.normalized(coords.mul(self.q, dq))
            a = coords.rotate(coords.inverse(self.q), (0.0, 9.8, 0.0))
            gd = [c / DEG for c in g]
            gd[1] += self.bias
            if self.noise:
                a = [c + self.noise.gauss(0, 0.05) for c in a]
                gd = [c + self.noise.gauss(0, 0.02) for c in gd]
            yield report(gd, a, ticks + 20 * (i + 1))


class Coords(unittest.TestCase):

    def test_axes(self):
        v = coords.unity_to_unreal_vector
        self.assertEqual(v((0, 0, 1)), (1, 0, 0))     # forward
        self.assertEqual(v((1, 0, 0)), (0, 1, 0))     # right
        self.assertEqual(v((0, 1, 0)), (0, 0, 1))     # up

    def test_same_rotation_in_both(self):
        """Converting the rotation and then rotating is the same as rotating
        and then converting, for any rotation and vector."""
        r = random.Random(1)
        for _ in range(200):
            q = coords.normalized([r.gauss(0, 1) for _ in range(4)])
            v = [r.gauss(0, 1) for _ in range(3)]
            a = coords.rotate(coords.unity_to_unreal(q),
                              coords.unity_to_unreal_vector(v))
            b = coords.unity_to_unreal_vector(coords.rotate(q, v))
            self.assertLess(math.dist(a, b), 1e-12)
            self.assertEqual(coords.unreal_to_unity(coords.unity_to_unreal(q)),
                             tuple(q))

    def test_products(self):
        r = random.Random(2)
        for _ in range(50):
            a, b = (coords.normalized([r.gauss(0, 1) for _ in range(4)])
                    for _ in range(2))
            c = coords.unity_to_unreal
            self.assertLess(math.dist(c(coords.mul(a, b)),
                                      coords.mul(c(a), c(b))), 1e-12)

    def test_head_movements(self):
        """Unity's Euler angles against Unreal's: yaw right is + in both,
        looking down is +x in Unity and -pitch in Unreal, tilting the head to
        the left is +z in Unity and -roll in Unreal."""
        for axis, expected in (((0, 1, 0), (0, 0, 30)),
                               ((1, 0, 0), (0, -30, 0)),
                               ((0, 0, 1), (-30, 0, 0))):
            rot = coords.to_rotator(coords.unity_to_unreal(axis_angle(axis, 30)))
            for got, want in zip(rot, expected):
                self.assertAlmostEqual(got, want, places=9)

    def test_rotator_round_trip(self):
        r = random.Random(3)
        for _ in range(500):
            q = coords.normalized([r.gauss(0, 1) for _ in range(4)])
            self.assertLess(degrees_between(
                coords.from_rotator(*coords.to_rotator(q)), q), 1e-5)
        for pitch in (90.0, -90.0):
            for yaw in (-120.0, 0.0, 75.0):
                q = coords.from_rotator(20.0, pitch, yaw)
                self.assertLess(degrees_between(
                    coords.from_rotator(*coords.to_rotator(q)), q), 1e-2)

    def test_amplified(self):
        def view(roll, pitch, yaw):
            return coords.to_rotator(coords.amplified(
                coords.from_rotator(roll, pitch, yaw), 2.0, 1.0, 30.0))
        for head, want in (((0, 0, 0), (0, 30, 0)),            # level: up 30
                           ((0, 0, -90), (0, 30, -180)),       # left 90: 180
                           ((10, -20, 45), (10, 10, 90)),
                           ((0, 70, 0), (0, 90, 0))):          # clamped
            got = view(*head)
            self.assertLess(degrees_between(coords.from_rotator(*got),
                                            coords.from_rotator(*want)), 1e-6)
        # turning past behind you doesn't jump
        a, b = view(0, 0, 179.9), view(0, 0, -179.9)
        self.assertLess(degrees_between(coords.from_rotator(*a),
                                        coords.from_rotator(*b)), 0.5)

    def test_yaw_only(self):
        q = coords.from_rotator(25.0, -40.0, 130.0)
        self.assertLess(degrees_between(
            coords.yaw_only(q), coords.from_rotator(0, 0, 130.0)), 1e-9)
        for pitch in (-89.99, 89.99):
            self.assertLess(degrees_between(
                coords.yaw_only(coords.from_rotator(0, pitch, 130.0)),
                coords.from_rotator(0, 0, 130.0)), 1e-6)


class Reports(unittest.TestCase):

    def test_parse(self):
        s = rayneo.parse_report(report((180.0, 0, 0), (1, 2, 3), 7))
        self.assertEqual(s.accel, (1, 2, 3))
        self.assertAlmostEqual(s.gyro[0], math.pi)
        self.assertEqual((s.ticks, s.worn), (7, True))

    def test_others_are_ignored(self):
        good = bytearray(report((0, 0, 0), (0, 9.8, 0), 1))
        for i, value in ((1, 0x66), (2, 0xC8)):
            bad = bytearray(good)
            bad[i] = value
            self.assertIsNone(rayneo.parse_report(bytes(bad)))
        self.assertIsNone(rayneo.parse_report(bytes(good[:40])))
        self.assertIsNone(rayneo.parse_report(
            report((math.nan, 0, 0), (0, 9.8, 0), 1)))

    def test_clock_wraps(self):
        t = rayneo.Tracker()
        m = Motion(lambda s: (0.0, 1.0, 0.0))
        for data in m.reports(500, ticks=0xFFFFFFFF - 5000):
            self.assertTrue(t.feed(data))
        # turned left by 1 radian (minus the first sample, which has no dt)
        yaw = coords.to_rotator(coords.unity_to_unreal(t.unity_quaternion))[2]
        self.assertAlmostEqual(yaw, -1.0 / DEG, delta=0.3)


class Fusion(unittest.TestCase):

    def track(self, motion, n):
        t = rayneo.Tracker()
        for data in motion.reports(n):
            t.feed(data)
        return t

    def rotator(self, gyro, n=500, **more):
        t = self.track(Motion(gyro, **more), n)
        return coords.to_rotator(coords.unity_to_unreal(t.unity_quaternion))

    def test_directions(self):
        """The sensor's axes are x right, y up, z backward, right-handed."""
        k = 30 * DEG          # for one second
        for gyro, expected in (((k, 0, 0), (0, 30, 0)),        # look up
                               ((0, -k, 0), (0, 0, 30)),       # turn right
                               ((0, 0, -k), (30, 0, 0))):      # tilt right
            for got, want in zip(self.rotator(lambda t: gyro), expected):
                self.assertAlmostEqual(got, want, delta=0.2)

    def test_starts_level_with_gravity(self):
        start = coords.mul(axis_angle((1, 0, 0), 20), axis_angle((0, 0, 1), 10))
        rot = self.rotator(lambda t: (0, 0, 0), n=10, start=start)
        truth = coords.to_rotator(coords.unity_to_unreal(
            (-start[0], -start[1], start[2], start[3])))
        self.assertAlmostEqual(rot[0], truth[0], delta=1.0)
        self.assertAlmostEqual(rot[1], truth[1], delta=1.0)

    def test_gyro_bias_is_learned(self):
        t = self.track(Motion(lambda s: (0, 0, 0), seed=4, bias=0.6), 4000)
        self.assertTrue(t.fusion.gyro_bias.measured)
        self.assertAlmostEqual(t.fusion.gyro_bias.bias[1] / DEG, 0.6, places=2)

    def test_follows_a_moving_head(self):
        def gyro(t):
            return (0.4 * math.sin(2 * t), 1.5 * math.cos(1.3 * t),
                    0.3 * math.sin(0.7 * t))
        m = Motion(gyro, seed=5)
        t = self.track(m, 10000)
        x, y, z, w = m.q
        self.assertLess(degrees_between(t.unity_quaternion, (-x, -y, z, w)), 1.5)

    @unittest.skipUnless(os.environ.get('XRSDK_DLL'), 'XRSDK_DLL not set')
    def test_same_as_the_dll(self):
        dll = ctypes.WinDLL(os.environ['XRSDK_DLL'])
        dll.GetArSensor.restype = ctypes.c_void_p
        # The function its reading thread calls with every report.
        on_report = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint)(
            dll._handle + 0x59E0)
        t = rayneo.Tracker()
        motions = (lambda s: (0, 0, 0),
                   lambda s: (1.2 * math.sin(2 * s), 0.9 * math.cos(1.3 * s),
                              0.5 * math.sin(0.7 * s)))
        ticks = 1000
        for seed, gyro in enumerate(motions):
            dll.Reset()
            t.fusion.reset()
            t._ticks = None
            for data in Motion(gyro, seed=seed, bias=0.6).reports(8000, ticks):
                buffer = ctypes.create_string_buffer(data, len(data))
                on_report(ctypes.addressof(buffer), len(data))
                t.feed(data)
                q = struct.unpack('<4f', ctypes.string_at(
                    dll.GetArSensor() + 0x2C, 16))
                if t.unity_quaternion is not None:
                    self.assertLess(degrees_between(q, t.fusion.unity_quaternion), 0.02)
            ticks += 20 * 8000


@unittest.skipUnless(os.name == 'nt', 'Windows only')
class Hid(unittest.TestCase):
    """The HID code against a named pipe, which opens, reads and writes the
    same way, and against this PC's real HID devices for finding them."""

    def test_finds_hid_devices(self):
        paths = rayneo.hid_paths()
        self.assertTrue(all(p.lower().startswith('\\\\?\\hid') for p in paths), paths)
        self.assertIsInstance(rayneo.find_devices(), list)

    def test_no_glasses(self):
        g = rayneo.RayNeoGlasses(find=lambda: [])
        g.start()
        time.sleep(0.2)
        self.assertEqual((g.connected, g.error), (False, 'not plugged in'))
        self.assertIsNone(g.unreal_quaternion)
        t = time.time()
        g.stop()
        self.assertLess(time.time() - t, 1.0)

    def test_session(self):
        import win32file
        import win32pipe
        name = r'\\.\pipe\starcel-ar-glasses-test-%d' % os.getpid()
        got = []
        unplug = threading.Event()

        def fake_glasses():
            for _ in range(2):             # unplugged once
                pipe = win32pipe.CreateNamedPipe(
                    name, win32pipe.PIPE_ACCESS_DUPLEX,
                    win32pipe.PIPE_TYPE_MESSAGE | win32pipe.PIPE_READMODE_MESSAGE,
                    1, 65536, 65536, 0, None)
                win32pipe.ConnectNamedPipe(pipe, None)
                for _ in range(3):
                    got.append(win32file.ReadFile(pipe, 100)[1])
                for data in Motion(lambda t: (0, -30 * DEG, 0)).reports(500):
                    win32file.WriteFile(pipe, data)
                unplug.wait(5)
                unplug.clear()
                win32file.CloseHandle(pipe)

        threading.Thread(target=fake_glasses, daemon=True).start()
        time.sleep(0.1)
        g = rayneo.RayNeoGlasses(find=lambda: [name])
        g.start()

        def wait(condition, seconds=5):
            end = time.time() + seconds
            while not condition() and time.time() < end:
                time.sleep(0.02)
            self.assertTrue(condition(), g.error)

        def yaw():
            q = g.unreal_quaternion
            return coords.to_rotator(q)[2] if q else 0

        try:
            wait(lambda: abs(yaw() - 30) < 0.3)
            self.assertTrue(g.connected and g.worn)
            self.assertEqual([c[:4] for c in got], [
                b'\x01\x66\x01\x00', b'\x01\x66\x09\x01', b'\x01\x66\x38\x01'])
            self.assertEqual({len(c) for c in got}, {65})
            unplug.set()
            wait(lambda: not g.connected)
            wait(lambda: g.connections == 2 and abs(yaw() - 30) < 0.3)
        finally:
            t = time.time()
            g.stop()
            self.assertLess(time.time() - t, 1.5)     # not stuck in a read
            unplug.set()
        self.assertFalse(g.connected)


if __name__ == '__main__':
    unittest.main()
