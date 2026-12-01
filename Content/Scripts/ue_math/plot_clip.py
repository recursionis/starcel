"""
plot_clip.py - cut lines and meshes off at a box (pure numpy, no UE imports)

A box is (lo, hi), two arrays of 3; -inf / inf leave an axis open.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

Box = Tuple[np.ndarray, np.ndarray]


def inside(p, box: Box, margin: float = 0.0) -> bool:
    p = np.asarray(p, dtype=float)
    return bool((p >= box[0] - margin).all() and (p <= box[1] + margin).all())


def _span(a, b, box: Box):
    """Parameters (t0, t1) of where each segment a[i]-b[i] is in the box;
    t0 > t1 where it isn't."""
    d = b - a
    with np.errstate(divide='ignore', invalid='ignore'):
        u, v = (box[0] - a) / d, (box[1] - a) / d
    flat = d == 0
    out = flat & ((a < box[0]) | (a > box[1]))
    lo = np.where(flat, np.where(out, np.inf, -np.inf), np.minimum(u, v))
    hi = np.where(flat, np.where(out, -np.inf, np.inf), np.maximum(u, v))
    return np.maximum(lo.max(axis=1), 0.0), np.minimum(hi.min(axis=1), 1.0)


def clip_segment(a, b, box: Box) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    t0, t1 = _span(a[None], b[None], box)
    if t0[0] >= t1[0]:
        return None
    return a + t0[0] * (b - a), a + t1[0] * (b - a)


def clip_polyline(pts, box: Box) -> List[np.ndarray]:
    """The parts of a polyline that are in the box."""
    p = np.asarray(pts, dtype=float).reshape(-1, 3)
    if len(p) < 2:
        return []
    if ((p >= box[0]) & (p <= box[1])).all():
        return [p]
    a, b = p[:-1], p[1:]
    t0, t1 = _span(a, b, box)
    out, run = [], []
    for i in np.nonzero(t0 < t1)[0]:
        s, e = a[i] + t0[i] * (b[i] - a[i]), a[i] + t1[i] * (b[i] - a[i])
        if run and last == i - 1 and t0[i] == 0.0 and whole:
            run.append(e)
        else:
            if len(run) > 1:
                out.append(np.array(run))
            run = [s, e]
        last, whole = i, t1[i] == 1.0
    if len(run) > 1:
        out.append(np.array(run))
    return out


def clip_triangles(v, t, box: Box, extra=None):
    """
    Cut a triangle mesh. Returns (vertices, triangles, extra), or None when it
    is all inside. *extra*: (N, K) values per vertex, interpolated along.
    Triangles with a corner that isn't finite are dropped.
    """
    v, t = np.asarray(v, dtype=float), np.asarray(t, dtype=int).reshape(-1, 3)
    finite = np.isfinite(v).all(axis=1)
    if ((v >= box[0]) & (v <= box[1])).all():
        return None
    k = 0 if extra is None else extra.shape[1]
    w = v if extra is None else np.concatenate([v, extra], axis=1)
    t = t[finite[t].all(axis=1)]
    for axis in range(3):
        for sign, limit in ((1.0, box[0][axis]), (-1.0, -box[1][axis])):
            if not np.isfinite(limit) or not len(t):
                continue
            w, t = _half_space(w, t, sign * w[:, axis] - limit)
    used, inv = np.unique(t, return_inverse=True)
    w = w[used]
    return w[:, :3], inv.reshape(-1, 3), (w[:, 3:] if k else None)


def _half_space(w, t, d):
    """Keep where d >= 0 (d per vertex of w)."""
    ok = d >= 0
    n = ok[t].sum(axis=1)
    if (n == 3).all():
        return w, t
    keep = [t[n == 3]]
    new, count = [w], len(w)

    def cross(i, j):
        """Vertices where the edges i-j cross; i is inside."""
        nonlocal count
        f = (d[i] / (d[i] - d[j]))[:, None]
        new.append(w[i] + f * (w[j] - w[i]))
        ids = np.arange(count, count + len(i))
        count += len(i)
        return ids

    def turned(tri, first):
        """Triangles with their corner *first* [i] in front."""
        r = np.arange(len(tri))
        return tri[r, first], tri[r, (first + 1) % 3], tri[r, (first + 2) % 3]

    one = t[n == 1]
    if len(one):
        a, b, c = turned(one, ok[one].argmax(axis=1))
        keep.append(np.stack([a, cross(a, b), cross(a, c)], axis=1))
    two = t[n == 2]
    if len(two):
        a, b, c = turned(two, (~ok[two]).argmax(axis=1))    # a is outside
        ab, ac = cross(b, a), cross(c, a)
        keep.append(np.stack([ab, b, c], axis=1))
        keep.append(np.stack([ab, c, ac], axis=1))
    return np.concatenate(new), np.concatenate(keep)


def nice_spacing(home: float, zoom: float) -> float:
    """*home* divided by about *zoom*, as 1, 2 or 5 times a power of ten of it."""
    if zoom == 1.0:
        return home
    e = np.floor(np.log10(1.0 / zoom))
    m = (1.0 / zoom) / 10.0 ** e
    step = min((1.0, 2.0, 5.0, 10.0), key=lambda s: abs(np.log(s / m)))
    return float(home * step * 10.0 ** e)


def tick_text(x: float, spacing: float) -> str:
    """A tick label with the digits that tell neighbouring ticks apart."""
    if abs(x) < spacing * 1e-6:
        return '0'
    if abs(x) >= 1e6 or spacing < 1e-9:
        return f'{x:.6g}'
    digits = max(0, int(np.ceil(-np.log10(spacing) - 1e-9)))
    if abs(spacing * 10 ** digits - round(spacing * 10 ** digits)) > 1e-6:
        digits += 1                                 # 0.25
    return f'{x:.{min(digits, 10)}f}'
