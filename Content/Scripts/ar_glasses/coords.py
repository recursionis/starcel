"""
coords.py - quaternions from Unity's axes to Unreal's (no UE imports)

                 Unity    Unreal
    forward       +Z        +X
    right         +X        +Y
    up            +Y        +Z

Both are left-handed, so going from one to the other only renames the axes (a
cyclic permutation): nothing is mirrored, and neither w nor any sign changes.
A quaternion's vector part is an axis, so it is renamed the same way.

Quaternions are tuples (x, y, z, w). Component order matters as much as the
axes do: Unity's Quaternion and Unreal's FQuat both take (x, y, z, w), unlike
the (w, x, y, z) of the Quaternion class in the C# SDK's readme. Products
compose the same way in both too: mul(a, b), a * b, rotates by b first and
then by a.
"""

import math

IDENTITY = (0.0, 0.0, 0.0, 1.0)


def unity_to_unreal(q):
    x, y, z, w = q
    return (z, x, y, w)


def unreal_to_unity(q):
    x, y, z, w = q
    return (y, z, x, w)


def unity_to_unreal_vector(v):
    x, y, z = v
    return (z, x, y)


def mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def inverse(q):
    return (-q[0], -q[1], -q[2], q[3])     # of a unit quaternion


def normalized(q):
    n = math.sqrt(sum(c * c for c in q))
    return tuple(c / n for c in q) if n > 1e-12 else IDENTITY


def rotate(q, v):
    x, y, z, _ = mul(mul(q, (v[0], v[1], v[2], 0.0)), inverse(q))
    return (x, y, z)


def yaw_only(q):
    """The part of an Unreal rotation that turns about +Z: which way the head
    faces, without pitch and roll. Follows the forward direction, so tilting
    the head doesn't count as turning it."""
    fx, fy, fz = rotate(q, (1.0, 0.0, 0.0))
    if math.hypot(fx, fy) < 1e-3:
        # Looking straight up or down: the top of the head shows the way.
        ux, uy, _ = rotate(q, (0.0, 0.0, 1.0))
        s = -1.0 if fz > 0 else 1.0
        fx, fy = s * ux, s * uy
    half = math.atan2(fy, fx) / 2.0
    return (0.0, 0.0, math.sin(half), math.cos(half))


def amplified(q, yaw_gain=1.0, pitch_gain=1.0, pitch_offset=0.0):
    """An Unreal rotation with its yaw and pitch multiplied, and pitch_offset
    degrees added to the pitch (clamped to straight up or down). Roll and the
    horizon stay as they are. With a whole-number yaw_gain, turning all the
    way round stays smooth."""
    roll, pitch, yaw = to_rotator(q)
    pitch = max(-90.0, min(90.0, pitch * pitch_gain + pitch_offset))
    return from_rotator(roll, pitch, yaw * yaw_gain)


def to_rotator(q):
    """(roll, pitch, yaw) in degrees, the argument order of UEP's FRotator.
    The same as FQuat::Rotator, which UEP doesn't expose."""
    x, y, z, w = q
    s = z * x - w * y
    yaw = math.degrees(math.atan2(2.0 * (w * z + x * y),
                                  1.0 - 2.0 * (y * y + z * z)))
    if s < -0.4999995:
        pitch = -90.0
        roll = -yaw - math.degrees(2.0 * math.atan2(x, w))
    elif s > 0.4999995:
        pitch = 90.0
        roll = yaw - math.degrees(2.0 * math.atan2(x, w))
    else:
        pitch = math.degrees(math.asin(2.0 * s))
        roll = math.degrees(math.atan2(-2.0 * (w * x + y * z),
                                       1.0 - 2.0 * (x * x + y * y)))
    return ((roll + 180.0) % 360.0 - 180.0, pitch, yaw)


def from_rotator(roll, pitch, yaw):
    """The same as FRotator::Quaternion."""
    r, p, y = (math.radians(a) / 2.0 for a in (roll, pitch, yaw))
    sr, cr = math.sin(r), math.cos(r)
    sp, cp = math.sin(p), math.cos(p)
    sy, cy = math.sin(y), math.cos(y)
    return (cr * sp * sy - sr * cp * cy,
            -cr * sp * cy - sr * cp * sy,
            cr * cp * sy - sr * sp * cy,
            cr * cp * cy + sr * sp * sy)
