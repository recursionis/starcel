"""
mesh.py - outlines -> solid characters. numpy only, no Unreal.

A character has a front and a back face, the front with a bevelled edge. Every
piece of a formula is equally deep, so fronts and backs are flush. Front, bevel
and sides have their own shades of the piece's colour (as vertex colours), darker
than the front or, for dark colours, lighter: the depth shows whatever the light.

In Unreal, x becomes Y, y becomes Z, and the front faces -X: someone looking
along +X reads it. Triangles wind the way Unreal wants them.
"""

from __future__ import annotations

from collections import OrderedDict, namedtuple

import numpy as np

DEPTH = 0.18            # em, front to back
BEVEL = 0.011           # em of the character's own size
SHADES = (1.0, 0.72, 0.42)      # of the front, the bevel and the sides: darker
TINTS = (0.0, 0.11, 0.12)       # or for dark colours, how far towards white
DARK = 0.06                     # linear luminance below which a colour is dark
SMOOTH = np.cos(np.radians(32))         # edges that turn less look round

Mesh = namedtuple('Mesh', 'vertices normals triangles colors')
_cache = OrderedDict()
_CACHE_SIZE = 600


def area(c):
    x, y = c[:, 0], c[:, 1]
    return .5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _inside(p, c):
    """Whether point p is inside outline c."""
    x, y = c[:, 0], c[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    hit = (y > p[1]) != (y2 > p[1])
    if not hit.any():
        return False
    xs = x[hit] + (p[1] - y[hit]) * (x2[hit] - x[hit]) / (y2[hit] - y[hit])
    return bool(np.count_nonzero(xs > p[0]) % 2)


def polygons(contours):
    """[[outer, hole, ...]]: outers counterclockwise, holes clockwise."""
    cs = [c for c in contours if len(c) > 2 and abs(area(c)) > 1e-8]
    level, parent = [], []
    for i, c in enumerate(cs):
        around = [j for j, o in enumerate(cs) if j != i
                  and abs(area(o)) > abs(area(c)) and _inside(c[0], o)]
        level.append(len(around))
        parent.append(min(around, key=lambda j: abs(area(cs[j])), default=None))
    out = {}
    for i, c in enumerate(cs):
        if level[i] % 2 == 0:
            out[i] = [c if area(c) > 0 else c[::-1]]
    for i, c in enumerate(cs):
        if level[i] % 2:
            out[parent[i]].append(c if area(c) < 0 else c[::-1])
    return list(out.values())


def triangulate(rings):
    from mapbox_earcut import triangulate_float32
    v = np.concatenate(rings)
    lo = v.min(axis=0)
    size = max(1e-9, float((v.max(axis=0) - lo).max()))
    t = triangulate_float32(
        np.ascontiguousarray((v - lo) / size, dtype=np.float32),
        np.cumsum([len(r) for r in rings]).astype(np.uint32))
    t = np.asarray(t, dtype=np.int64).reshape(-1, 3)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    back = ((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) < 0
    t[back] = t[back][:, ::-1]
    return v, t


def _edge_normals(c):
    """Outward normal of the edge after each point."""
    e = np.roll(c, -1, axis=0) - c
    e /= np.maximum(np.linalg.norm(e, axis=1), 1e-12)[:, None]
    return np.stack([e[:, 1], -e[:, 0]], 1)


def inset(c, d):
    """An outline moved inwards by d; less where that would turn an edge round,
    inside tight curves."""
    n1 = _edge_normals(c)
    n0 = np.roll(n1, 1, axis=0)
    k = np.maximum(1 + (n0 * n1).sum(1), .35)
    way = (n0 + n1) / k[:, None]
    e = np.roll(c, -1, axis=0) - c
    by = np.full(len(c), float(d))
    for _ in range(8):
        out = c - by[:, None] * way
        turned = ((np.roll(out, -1, axis=0) - out) * e).sum(1) <= .02 * (e * e).sum(1)
        if not turned.any():
            return out
        by[turned | np.roll(turned, 1)] *= .5
    return c - by[:, None] * way


def solid(contours, depth, bevel):
    """
    (vertices, normals, triangles, part) with x right, y up, z to the viewer,
    front at z = 0 and back at z = -depth. part: 0 front and back, 1 bevel,
    2 sides, per vertex. Triangles are counterclockwise seen from outside.
    """
    V, N, T, P = [], [], [], []
    count = 0

    def add(v, n, t, part):
        nonlocal count
        V.append(v)
        N.append(n)
        T.append(np.asarray(t, dtype=np.int64) + count)
        P.append(np.full(len(v), part))
        count += len(v)

    for rings in polygons(contours):
        edge = sum(np.linalg.norm(np.roll(c, -1, axis=0) - c, axis=1).sum()
                   for c in rings)
        stroke = 2 * sum(area(c) for c in rings) / edge     # about how thick
        b = min(bevel, depth * .3, stroke * .18)
        small = [inset(c, b) for c in rings]
        flat, t = triangulate(small)
        z = np.zeros((len(flat), 1))
        up = np.tile((0., 0., 1.), (len(flat), 1))
        add(np.hstack([flat, z]), up, t, 0)
        flat, t = triangulate(rings)
        z, up = np.zeros((len(flat), 1)), np.tile((0., 0., 1.), (len(flat), 1))
        add(np.hstack([flat, z - depth]), -up, t[:, ::-1], 0)
        for c, s in zip(rings, small):
            n = len(c)
            n1 = _edge_normals(c)
            n0 = np.roll(n1, 1, axis=0)
            mid = n0 + n1
            mid /= np.maximum(np.linalg.norm(mid, axis=1), 1e-9)[:, None]
            soft = ((n0 * n1).sum(1) > SMOOTH)[:, None]
            # point i starts edge i with one normal and ends edge i - 1 with
            # another, the same one where the outline is round
            start, end = np.where(soft, mid, n1), np.where(soft, mid, n0)
            i = np.arange(n)
            j = (i + 1) % n
            for a, za, e, ze, tilt, part in (
                    (s, 0., c, -b, 1., 1), (c, -b, c, -depth, 0., 2)):
                # per edge: upper start, upper end, lower start, lower end
                v = np.concatenate([
                    np.hstack([a[i], np.full((n, 1), za)]),
                    np.hstack([a[j], np.full((n, 1), za)]),
                    np.hstack([e[i], np.full((n, 1), ze)]),
                    np.hstack([e[j], np.full((n, 1), ze)])])
                nn = np.concatenate([start[i], end[j], start[i], end[j]])
                nn = np.hstack([nn, np.full((4 * n, 1), tilt)])
                nn /= np.linalg.norm(nn, axis=1)[:, None]
                tt = np.concatenate([np.stack([i, i + 2 * n, i + 3 * n], 1),
                                     np.stack([i, i + 3 * n, i + n], 1)])
                add(*_weld(v, nn, tt), part)
    if not V:
        z = np.zeros((0, 3))
        return z, z, z.astype(np.int64), np.zeros(0, int)
    return (np.concatenate(V), np.concatenate(N), np.concatenate(T),
            np.concatenate(P))


def _weld(v, n, t):
    """The same with vertices that are alike made one."""
    key = np.round(np.hstack([v * 1e5, n * 1e3])).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return v[first], n[first], inv.reshape(-1)[t]


def _solid(piece, depth, bevel):
    """solid() of a piece at scale 1, kept for the next time."""
    key = (None if piece.key is None
           else (piece.key, round(depth / piece.scale, 4), bevel))
    if key is not None and key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    # an outline without a size of its own (a rule, a root) is in em already
    out = solid(piece.contours, depth / piece.scale, bevel)
    if key is not None:
        _cache[key] = out
        if len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
    return out


def shades(color):
    """Linear colours of the front, the bevel and the sides."""
    c = np.asarray(color, float)
    if c @ (.2126, .7152, .0722) < DARK:
        k = np.array(TINTS)[:, None]
        return c * (1 - k) + k
    return c * np.array(SHADES)[:, None]


def build(box, depth=DEPTH, bevel=BEVEL):
    """The Mesh of a layout Box, in em. Its baseline is at z = 0 and its left
    edge at y = 0; the front is at x = 0 and the back at x = depth."""
    V, N, T, C, count = [], [], [], [], 0
    for p in box.pieces():
        v, n, t, part = _solid(p, depth, bevel)
        if not len(t):
            continue
        out = np.empty_like(v)
        out[:, 0] = -v[:, 2] * p.scale
        out[:, 1] = v[:, 0] * p.scale + p.x
        out[:, 2] = v[:, 1] * p.scale + p.y
        V.append(out)
        N.append(np.stack([-n[:, 2], n[:, 0], n[:, 1]], 1))
        T.append(t + count)
        C.append(shades(p.color)[part])
        count += len(v)
    if not V:
        z = np.zeros((0, 3))
        return Mesh(z, z, z.astype(np.int64), z)
    return Mesh(np.concatenate(V), np.concatenate(N), np.concatenate(T),
                np.concatenate(C))
