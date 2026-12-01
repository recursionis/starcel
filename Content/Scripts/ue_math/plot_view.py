"""
plot_view.py - what part of the plane a zoomable plot shows (no UE imports)
===========================================================================

A plot has a frame, the rectangle in the world, which stays where it is, and a
view, the rectangle of the plane shown in it. Zooming only changes the view.

    View        centre and width of a rectangle of the plane
    ZoomView    the current View, easing towards where the user zooms
    LayerPlan   when to redraw the images the frame is filled from

Points in the frame are (u, v): u 0..1 left to right, v 0..1 bottom to top.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Tuple

FLOAT32_EPS = 2.0 ** -23


@dataclass(frozen=True)
class View:
    cx: float
    cy: float
    width: float
    aspect: float = 1.0         # height / width, the same for frame and view

    @property
    def height(self) -> float:
        return self.width * self.aspect

    def point(self, u: float, v: float) -> Tuple[float, float]:
        """The math point at (u, v)."""
        return (self.cx + (u - 0.5) * self.width,
                self.cy + (v - 0.5) * self.height)

    def scaled(self, k: float) -> 'View':
        return View(self.cx, self.cy, self.width * k, self.aspect)

    def contains(self, other: 'View') -> bool:
        tol = 1e-9 * self.width
        return (abs(other.cx - self.cx) <= (self.width - other.width) / 2 + tol
                and abs(other.cy - self.cy)
                <= (self.height - other.height) / 2 + tol)

    def inside(self, layer: 'View') -> Tuple[float, float, float]:
        """(scale, du, dv): (u, v) in this view is at
        (u - 0.5) * scale + 0.5 + du, (v - 0.5) * scale + 0.5 + dv
        in an image showing *layer*."""
        return (self.width / layer.width,
                (self.cx - layer.cx) / layer.width,
                (self.cy - layer.cy) / layer.height)


def float32_min_width(cx: float, cy: float, pixels: int) -> float:
    """Width at which neighbouring pixels are still distinct in float32."""
    return 2.0 * pixels * FLOAT32_EPS * max(abs(cx), abs(cy), 1e-3)


class ZoomView:
    """
    The current view, easing towards where the user scrolls. The math point
    under the cursor stays under it the whole time.
    """

    STEP = 0.8                  # width per wheel notch
    EASE = 0.06                 # seconds; 95 % of the way after three of these
    SNAP = 1e-4                 # relative difference that counts as arrived

    def __init__(self, home: View, pixels: int = 1024, max_out: float = 2.0):
        self.home = home
        self.pixels = pixels
        self.max_width = home.width * max_out
        self.reset()

    def reset(self) -> None:
        self.view = self.home
        self._target = self.home.width
        self._anchor = (self.home.cx, self.home.cy)
        self._uv = (0.5, 0.5)

    @property
    def moving(self) -> bool:
        return self.view.width != self._target

    @property
    def magnification(self) -> float:
        return self.home.width / self.view.width

    def zoom_at(self, u: float, v: float, steps: float) -> None:
        """*steps* wheel notches, positive = in, at the frame point (u, v)."""
        self._anchor = self.view.point(u, v)
        self._uv = (u, v)
        lo = float32_min_width(*self._anchor, self.pixels)
        want = self._target * self.STEP ** steps
        # A limit may already be passed (it depends on the anchor): then stay
        # put rather than jump the other way
        if steps > 0:
            want = max(want, min(lo, self._target))
        else:
            want = min(want, max(self.max_width, self._target))
        self._target = want

    def put(self, point, u: float, v: float) -> None:
        """Move so that the math *point* is at (u, v)."""
        w, a = self.view.width, self.home.aspect
        self.view = View(point[0] - (u - 0.5) * w, point[1] - (v - 0.5) * w * a, w, a)
        self._target, self._anchor, self._uv = w, tuple(point), (u, v)

    def tick(self, dt: float) -> bool:
        """Advance the easing. Returns whether the view changed."""
        if not self.moving:
            return False
        w = self.view.width
        left = math.log(self._target / w)
        if abs(left) < self.SNAP:
            w = self._target
        else:
            w *= math.exp(left * (1.0 - math.exp(-max(dt, 0.0) / self.EASE)))
        (x, y), (u, v) = self._anchor, self._uv
        a = self.home.aspect
        self.view = View(x - (u - 0.5) * w, y - (v - 0.5) * w * a, w, a)
        return True


class LayerPlan:
    """
    Decides when the two images behind the frame have to be drawn again.

    front   the view itself
    back    a wider view, drawn rarely: shows at the edges while zooming out
    """

    BACK = 3.0                  # back width / view width when drawn
    INTERVAL = 1 / 30           # seconds between front images while moving

    def __init__(self):
        self.front = self.back = None
        self._age = 0.0
        self._final = False     # front is the full quality one

    def invalidate(self) -> None:
        self.front = self.back = None

    def step(self, view: View, moving: bool, dt: float):
        """Returns [(layer name, View, final quality)], to be drawn now."""
        out = []
        self._age += dt
        b = self.back
        if (b is None or not b.contains(view.scaled(1.3))
                or b.width > 2.5 * self.BACK * view.width):
            self.back = view.scaled(self.BACK)
            out.append(('back', self.back, False))
        if moving:
            due = self.front != view and self._age >= self.INTERVAL
        else:
            due = self.front != view or not self._final
        if self.front is None or due:
            self.front, self._final, self._age = view, not moving, 0.0
            out.append(('front', view, self._final))
        return out
