"""
color.py - colours for Entity(color=...)

    from entity import Entity, color
    Entity(model='cube', color=color.magenta)
    Entity(model='cube', color=color.rgb(1, .5, 0))       # 0..1
    Entity(model='cube', color=color.rgb32(255, 128, 0))  # 0..255
    Entity(model='cube', color=color.hsv(300, 1, 1))      # hue in degrees
    Entity(model='cube', color=color.hex('#ff00ff80'))    # rrggbb or rrggbbaa
    Entity(model='cube', color='magenta')                 # a name or '#rrggbb'

Every value is sRGB, what a colour picker shows. (ue_math colours are linear;
to_linear() converts.) No Unreal imports.
"""

import colorsys


class Color(tuple):
    """(r, g, b, a), sRGB, 0..1."""

    def __new__(cls, r, g, b, a=1.0):
        return super().__new__(cls, (float(r), float(g), float(b), float(a)))

    r = property(lambda self: self[0])
    g = property(lambda self: self[1])
    b = property(lambda self: self[2])
    a = property(lambda self: self[3])

    def with_alpha(self, a):
        return Color(*self[:3], a)

    def __repr__(self):
        return 'Color(%g, %g, %g, %g)' % tuple(self)


def rgb(r, g, b, a=1.0):
    return Color(r, g, b, a)


def rgb32(r, g, b, a=255):
    return Color(r / 255, g / 255, b / 255, a / 255)


rgba, rgba32 = rgb, rgb32


def hsv(h, s, v, a=1.0):
    """Hue in degrees, the rest 0..1."""
    return Color(*colorsys.hsv_to_rgb(h / 360.0 % 1.0, s, v), a)


def hex(value):
    digits = value.lstrip('#')
    if len(digits) in (3, 4):
        digits = ''.join(c * 2 for c in digits)
    if len(digits) not in (6, 8):
        raise ValueError(f"expected '#rrggbb' or '#rrggbbaa', got {value!r}")
    return rgb32(*(int(digits[i:i + 2], 16) for i in range(0, len(digits), 2)))


white = hex('ffffff')
black = hex('000000')
gray = grey = hex('808080')
light_gray = hex('c0c0c0')
dark_gray = hex('404040')
red = hex('ff0000')
orange = hex('ff8000')
yellow = hex('ffff00')
lime = hex('80ff00')
green = hex('00ff00')
turquoise = hex('00ff80')
cyan = hex('00ffff')
azure = hex('0080ff')
blue = hex('0000ff')
violet = hex('8000ff')
magenta = hex('ff00ff')
pink = hex('ff0080')
brown = hex('8b5a2b')
gold = hex('ffd700')
clear = Color(1, 1, 1, 0)

NAMED = {k: v for k, v in list(globals().items()) if isinstance(v, Color)}


def to_color(value):
    """A Color from a Color, a name, '#rrggbb', 3-4 numbers in 0..1 or an
    FLinearColor."""
    if isinstance(value, Color):
        return value
    if isinstance(value, str):
        named = NAMED.get(value.lower().replace(' ', '_'))
        if named is not None:
            return named
        try:
            return hex(value)
        except ValueError:
            raise ValueError(f'unknown color {value!r}. Use "#rrggbb" or one of '
                             f'{", ".join(sorted(NAMED))}') from None
    if all(hasattr(value, c) for c in 'rgba'):
        return Color(*(_to_srgb(getattr(value, c)) for c in 'rgb'), value.a)
    values = tuple(value)
    if len(values) not in (3, 4):
        raise ValueError(f'a color needs 3 or 4 numbers, got {value!r}')
    return Color(*values)


def _to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _to_srgb(c):
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def to_linear(value):
    """(r, g, b, a) as Unreal materials want it."""
    c = to_color(value)
    return tuple(_to_linear(v) for v in c[:3]) + (c.a,)
