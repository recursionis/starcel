"""
plot_tooltip.py - what is under the mouse, next to it as a Text3D

Point at a plot or graph: x, y, z, the colour there and, if there is one, the
value. While the cursor is hidden, what the camera looks at is shown. Run by
ue_math.plot_grab; turn it off with

    from ue_math.plot_tooltip import TOOLTIP
    TOOLTIP.enabled = False

A target may have

    tooltip(origin, direction) -> Tip or None

Offline, only format_tip and the finding of things can be used.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Optional, Tuple

import numpy as np

INTERVAL = 0.06             # seconds between looks at what is pointed at
TEXT_ANGLE = 0.018          # height of a line, radians
GAP = 0.025                 # from the pointer, radians
CLOSER = 0.94               # of the distance: in front of what is pointed at

# BP_Cell's font, measured: UU at scale 1
CHAR, LINE, PAD = 38.0, 80.0, 34.0
TOP = 50.0                  # empty above the first line
BACK_COLOR = (0.012, 0.012, 0.016)
MATERIAL = '/Game/Materials/M_ColorUnlit.M_ColorUnlit'


@dataclass
class Tip:
    """Something a ray hits."""
    distance: float
    at:       Any                               # (3,) world
    xyz:      Any                               # (3,) math
    color:    Optional[Tuple] = None            # LINEAR rgb
    value:    Any = None                        # real or complex
    name:     str = 'value'


# TEXT

def number(x, digits=4) -> str:
    if isinstance(x, (complex, np.complexfloating)):
        if not (np.isfinite(x.real) and np.isfinite(x.imag)):
            return 'undefined'
        return (f'{number(x.real, digits)} {"-" if x.imag < 0 else "+"} '
                f'{number(abs(x.imag), digits)}i')
    x = float(x)
    if math.isnan(x):
        return 'undefined'
    if math.isinf(x):
        return 'infinity' if x > 0 else '-infinity'
    s = f'{x:.{digits}g}'
    return '0' if float(s) == 0 else s


def position(x, step) -> str:
    """A coordinate with the digits that matter where *step* is a pixel or so."""
    if not (np.isfinite(step) and step > 0):
        return number(x)
    d = int(np.clip(math.ceil(-math.log10(step)), 0, 15))
    s = f'{float(x):.{d}f}'
    return s.lstrip('-') if float(s) == 0 else s


def hex_color(linear) -> str:
    from ue_math import ue_math_color as umc
    c = np.rint(umc.linear_to_srgb(np.asarray(linear, dtype=float)[:3]) * 255)
    return '#%02x%02x%02x' % tuple(int(v) for v in c)


def format_tip(tip: Tip, step=1e-3) -> str:
    """The text. *step*: how much xyz changes per pixel."""
    out = [f'{n} {position(c, step)}' for n, c in zip('xyz', tip.xyz)]
    if tip.color is not None:
        out.append(f'color {hex_color(tip.color)}')
    if tip.value is not None:
        v = np.asarray(tip.value)
        out.append(f'{tip.name} ' + (
            ', '.join(number(c) for c in v) if v.ndim else number(v.item())))
    return '\n'.join(out)


# IN THE WORLD

class Tooltip:
    enabled = True

    def __init__(self):
        self._forget()

    def _forget(self):
        self.text = self.back = self.swatch = None
        self._mids = []
        self._said = self._color = None
        self._size = (1, 1)
        self.shown = None                       # Tip
        self._since = 0.0

    def destroy(self):
        for a in (self.text, self.back, self.swatch):
            if a is not None:
                try:
                    a.actor_destroy()
                except Exception:
                    pass
        self._forget()

    def due(self, dt):
        self._since += dt
        if self._since < INTERVAL:
            return False
        self._since = 0.0
        return True

    def _valid(self):
        try:
            return self.text is not None and self.text.is_valid()
        except Exception:
            return False

    def _make(self, world):
        self._forget()
        import unreal_engine as ue
        from unreal_engine import FRotator, FVector
        from unreal_engine.classes import (
            KismetMaterialLibrary, Material, StaticMesh, StaticMeshActor)
        from unreal_engine.enums import EComponentMobility
        from unreal_engine_tools import load_blueprint_class
        mat = ue.load_object(Material, MATERIAL)

        def mid(color):
            m = KismetMaterialLibrary.CreateDynamicMaterialInstance(world, mat)
            m.set_material_vector_parameter('Color', FVector(*color))
            return m

        self.text = world.actor_spawn(
            load_blueprint_class('/Game/Blueprints/Assets/BP_Cell.BP_Cell'),
            FVector(0, 0, 0), FRotator(0, 0, 0))
        self._t3d = self.text.get_actor_component('Text3DComponent')
        self._t3d.SetHorizontalAlignment(0)     # left
        self._t3d.SetVerticalAlignment(1)       # top
        self._t3d.SetText('')
        m = mid((1.0, 1.0, 1.0))
        for side in ('Front', 'Bevel', 'Extrude', 'Back'):
            getattr(self._t3d, f'Set{side}Material')(m)

        def box(color):
            a = world.actor_spawn(StaticMeshActor)
            c = a.StaticMeshComponent
            c.Mobility = EComponentMobility.Movable     # before SetStaticMesh
            c.SetStaticMesh(ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube.Cube'))
            c.SetCastShadow(False)
            m = c.create_material_instance_dynamic(mat)
            m.set_material_vector_parameter('Color', FVector(*color))
            c.set_material(0, m)
            return a, m

        self.back, _ = box(BACK_COLOR)
        self.swatch, self._swatch_mid = box((0.0, 0.0, 0.0))
        for a in (self.text, self.back, self.swatch):
            a.SetActorEnableCollision(False)    # never in the way of the mouse

    def hide(self):
        if self.shown is None:
            return
        self.shown = None
        if self._valid():
            for a in (self.text, self.back, self.swatch):
                a.SetActorHiddenInGame(True)

    def show(self, world, tip, step, origin, rotation, axes):
        """*rotation*: the camera's FRotator; *axes*: its (forward, right, up)."""
        from unreal_engine import FVector
        if not self._valid():
            self._make(world)
        said = format_tip(tip, step)
        if said != self._said:                  # glyphs are only built anew then
            self._said = said
            self._t3d.SetText(said)
            rows = said.split('\n')
            self._size = (max(map(len, rows)), len(rows))
        if tip.color is not None:
            color = tuple(float(c) for c in tip.color[:3])
            if color != self._color:
                self._color = color
                self._swatch_mid.set_material_vector_parameter('Color', FVector(*color))
        if self.shown is None:
            for a in (self.text, self.back, self.swatch):
                a.SetActorHiddenInGame(False)
        self.swatch.SetActorHiddenInGame(tip.color is None)
        self.shown = tip
        self._place(np.asarray(tip.at, dtype=float), origin, rotation, axes)

    def _place(self, at, origin, rotation, axes):
        """Facing the camera, the same size on screen at every distance."""
        from unreal_engine import FTransform, FVector
        forward, right, up = axes
        ray = at - origin
        depth = max(float(ray @ forward), 1.0) * CLOSER
        at = origin + ray * CLOSER
        k = depth * TEXT_ANGLE / LINE           # scale of the text
        cols, rows = self._size
        w, h = cols * CHAR + 2 * PAD, rows * LINE + 2 * PAD
        bar = PAD * 0.8
        corner = at + (right + up) * depth * GAP + up * h * k   # upper left

        def put(actor, x, y, scale, nearer):
            p = corner + right * x * k + up * y * k - forward * nearer * k
            actor.set_actor_transform(FTransform(
                FVector(*p.tolist()), rotation, FVector(*[float(s) for s in scale])))

        put(self.text, bar + PAD, TOP - PAD, (k, k, k), 6.0)
        put(self.back, bar + w / 2, -h / 2, (0.01 * k, w / 100 * k, h / 100 * k), 0.0)
        put(self.swatch, bar / 2, -h / 2, (0.01 * k, bar / 100 * k, h / 100 * k), 0.0)


TOOLTIP = Tooltip()


def find(targets, origin, direction, visible=lambda tip, target: True):
    """(target, Tip) of the nearest thing pointed at that can be seen."""
    found = []
    for t in targets:
        f = getattr(t, 'tooltip', None)
        tip = f(origin, direction) if f is not None else None
        if tip is not None:
            found.append((tip.distance, len(found), t, tip))
    for _, _, t, tip in sorted(found, key=lambda f: f[:2]):
        if visible(tip, t):
            return t, tip
    return None
