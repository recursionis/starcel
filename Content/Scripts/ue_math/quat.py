"""
quat.py - quaternions and a trackball (pure numpy, no UE imports)

Quaternions are arrays (x, y, z, w), the order of FQuat(x, y, z, w), and
multiply the way FQuat does: mul(a, b) rotates by b first, then by a.
"""

from __future__ import annotations

import numpy as np

IDENTITY = np.array([0.0, 0.0, 0.0, 1.0])


def normalized(q) -> np.ndarray:
    q = np.asarray(q, dtype=float)
    n = np.linalg.norm(q)
    return q / n if n > 1e-12 else IDENTITY.copy()


def mul(a, b) -> np.ndarray:
    av, aw, bv, bw = a[:3], a[3], b[:3], b[3]
    return np.append(aw * bv + bw * av + np.cross(av, bv), aw * bw - av @ bv)


def conjugate(q) -> np.ndarray:
    return np.array([-q[0], -q[1], -q[2], q[3]])


def rotate(q, v) -> np.ndarray:
    """Rotate a vector, or an (n, 3) array of them."""
    v = np.asarray(v, dtype=float)
    t = 2.0 * np.cross(q[:3], v)
    return v + q[3] * t + np.cross(q[:3], t)


def axis_angle(axis, angle) -> np.ndarray:
    axis = np.asarray(axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    return np.append(axis * np.sin(angle / 2), np.cos(angle / 2))


def between(a, b) -> np.ndarray:
    """The shortest rotation that turns direction a into direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    d = a @ b
    if d < -1.0 + 1e-9:                     # opposite: any axis across will do
        return axis_angle(np.cross(a, np.eye(3)[np.argmin(np.abs(a))]), np.pi)
    return normalized(np.append(np.cross(a, b), 1.0 + d))


def to_matrix(q) -> np.ndarray:
    """Columns are where the axes go."""
    return rotate(q, np.eye(3)).T


def from_matrix(m) -> np.ndarray:
    m = np.asarray(m, dtype=float)
    k = np.array([                          # eigenvector method, always stable
        [m[0, 0] - m[1, 1] - m[2, 2], m[1, 0] + m[0, 1], m[2, 0] + m[0, 2], m[2, 1] - m[1, 2]],
        [m[1, 0] + m[0, 1], m[1, 1] - m[0, 0] - m[2, 2], m[2, 1] + m[1, 2], m[0, 2] - m[2, 0]],
        [m[2, 0] + m[0, 2], m[2, 1] + m[1, 2], m[2, 2] - m[0, 0] - m[1, 1], m[1, 0] - m[0, 1]],
        [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]])
    q = np.linalg.eigh(k)[1][:, -1]
    return q if q[3] >= 0 else -q


class Trackball:
    """
    One drag. Made from the ray that grabbed something; rotation(ray) is how far
    the thing has to turn since then.

    The ray is followed on the plane through *center* facing the viewer, and
    lifted from there onto a ball, or further out onto the hyperbolic sheet that
    continues it smoothly (Bell's trackball). So the middle tilts, the rim
    spins, and nothing jumps at the edge of the ball.

    far: something behind the center was grabbed; it follows the pointer too
    """

    def __init__(self, center, radius, forward, origin, direction, far=False):
        self.center = np.asarray(center, dtype=float)
        self.radius = float(radius)
        self.normal = forward / np.linalg.norm(forward)
        self.side = 1.0 if far else -1.0
        self.start = self._lift(origin, direction)

    @property
    def valid(self) -> bool:
        return self.start is not None

    def _lift(self, origin, direction):
        facing = direction @ self.normal
        if facing < 1e-3:
            return None
        t = (self.center - origin) @ self.normal / facing
        if t <= 0:
            return None
        p = origin + t * direction - self.center
        r2, d2 = self.radius ** 2, p @ p
        z = np.sqrt(r2 - d2) if d2 < r2 / 2 else r2 / (2.0 * np.sqrt(d2))
        v = p + self.side * z * self.normal
        return v / np.linalg.norm(v)

    def rotation(self, origin, direction):
        """Quaternion, or None when the ray doesn't meet the plane."""
        now = self._lift(origin, direction)
        return None if now is None else between(self.start, now)


def pick_triangle(v, t, origin, direction):
    """The triangles a ray (unit direction) hits, from near to far; both sides
    count: (distances, points, their indices, weights of their corners)."""
    a = v[t[:, 0]]
    e1, e2 = v[t[:, 1]] - a, v[t[:, 2]] - a
    p = np.cross(direction, e2)
    det = (e1 * p).sum(1)
    ok = np.abs(det) > 1e-12
    inv = 1.0 / np.where(ok, det, 1.0)
    s = origin - a
    u = (s * p).sum(1) * inv
    q = np.cross(s, e1)
    w = (q @ direction) * inv
    d = (e2 * q).sum(1) * inv
    i = np.nonzero(ok & (u >= 0) & (w >= 0) & (u + w <= 1) & (d > 0))[0]
    i = i[np.argsort(d[i])]
    weights = np.stack([1.0 - u[i] - w[i], u[i], w[i]], axis=1)
    return d[i], origin + d[i, None] * direction, i, weights


def pick_segment(a, b, radius, origin, direction, tolerance):
    """
    The segment a[i]-b[i] the ray points at: (i, point on it, distance along the
    ray), or None. Nearest first among those within *radius* [i], or
    *tolerance* radians, of the ray.
    """
    if not len(a):
        return None
    d = b - a
    w = a - origin
    dd, dr = (d * d).sum(1), d @ direction
    dw, rw = (d * w).sum(1), w @ direction
    den = dd - dr * dr
    s = np.where(den > 1e-9 * np.maximum(dd, 1e-12),
                 (dr * rw - dw) / np.where(den > 0, den, 1.0), 0.0)
    q = a + np.clip(s, 0.0, 1.0)[:, None] * d
    t = (q - origin) @ direction
    off = np.linalg.norm(q - origin - t[:, None] * direction, axis=1)
    ok = (t > 1.0) & (off <= np.maximum(radius, tolerance * t))
    if not ok.any():
        return None
    i = int(np.argmin(np.where(ok, t, np.inf)))
    return i, q[i], float(t[i])
