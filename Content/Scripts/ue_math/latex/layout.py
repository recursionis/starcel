r"""
layout.py - tree -> Box

The rules are TeX's (The TeXbook, appendix G), with the font dimensions of
Computer Modern. Layouter has a method per kind of Node. A Box has a width, a
height above and a depth below its baseline, and what is in it; Box.pieces()
lists the outlines with where they go.

Delimiters, braces and arrows that have to be longer than any glyph are cut
where they are straight and pulled apart, so they stay one solid piece. Roots
and rules are outlines of their own.
"""

from __future__ import annotations

import functools
import math
from collections import namedtuple

import numpy as np

from ue_math.latex import fonts, parse

# Font dimensions of cmsy10 and cmex10 at 1 em
AXIS, X_HEIGHT, RULE = .25, .430555, .04
NUM1, NUM2, NUM3 = .676508, .393732, .443731
DENOM1, DENOM2 = .685951, .344841
SUP1, SUP2, SUP3 = .412892, .362892, .288889
SUB1, SUB2 = .15, .247217
SUP_DROP, SUB_DROP = .386108, .05
OP_SPACE = (.111112, .166667, .2, .6, .1)
DELIM1, DELIM2 = 2.39, 1.01
SCRIPT_SPACE, NULL_DELIMITER = .05, .12
SIZES = (1., 1., .7, .5)
LINE, STRUT_H, STRUT_D, JOT = 1.2, .84, .36, .3
DISPLAY, TEXT, SCRIPT = 0, 1, 2

ERROR_COLOR = (1.0, 0.03, 0.02)

# Italic corrections and accent shifts of cmmi10, by its code
_IC = {c: v for chars, v in (
    ('Bf', .1), ('C', .0715), ('D', .0278), ('E', .0576), ('FPT', .1389),
    ('HI', .08), ('J', .0962), ('K', .0715), ('MNU', .109), ('O', .0278),
    ('R', .0077), ('S', .0576), ('VY', .2222), ('W', .1389), ('X', .0785),
    ('Z', .0715), ('g', .0359), ('j', .0572), ('k', .0315), ('l', .0197),
    ('q', .0359), ('r', .0278), ('v', .0359), ('w', .0269), ('y', .0359),
    ('z', .044)) for c in map(ord, chars)}
_IC.update({ord('B'): .0502, 0xAF: .0528, 0xB0: .0556, 0xB1: .0379, 0xB3: .0738,
            0xB4: .0359, 0xB5: .0278, 0xBA: .0637, 0xBB: .046, 0xBC: .0359,
            0xBE: .0359, 0xBF: .1132, 0xC0: .0359, 0xC3: .0359, 0x40: .0556,
            0x27: .0})
_SKEW = {ord(c): v for chars, v in (
    ('A', .1389), ('BCEFGMNOPQRSTXZ', .0833), ('DHKef', .0556), ('I', .1111),
    ('J', .1667), ('LUguvx', .0278), ('cors', .0556), ('yz', .0556),
    ('dqw', .0833), ('tlp', .0833), ('h', -.0278)) for c in chars}
_SKEW.update({ord('d'): .1667, ord('f'): .1667, 0xAE: .0278, 0xAF: .0833,
              0xB1: .0556, 0xB2: .0833, 0xB3: .0833, 0xB4: .0556, 0xB5: .0833,
              0xB6: .0556, 0xB9: .0278, 0xBB: .1111, 0xBD: .0833, 0xBF: .0278,
              0xC0: .0278, 0xC1: .0833, 0xC2: .0556, 0xC3: .1111, 0x40: .0833})

# Delimiters: what they are in text, then 1.2, 1.8, 2.4 and 3 em of cmex10
_DELIMS = {
    '(': (('cmr10', 0x28), 0xA1, 0xB3, 0xB5, 0xC3),
    ')': (('cmr10', 0x29), 0xA2, 0xB4, 0xB6, 0x21),
    '[': (('cmr10', 0x5B), 0xA3, 0x68, 0x2219, 0x22),
    ']': (('cmr10', 0x5D), 0xA4, 0x69, 0xB8, 0x23),
    'lfloor': (('cmsy10', 0x62), 0xA5, 0x6A, 0xB9, 0x24),
    'rfloor': (('cmsy10', 0x63), 0xA6, 0x6B, 0xBA, 0x25),
    'lceil': (('cmsy10', 0x64), 0xA7, 0x6C, 0xBB, 0x26),
    'rceil': (('cmsy10', 0x65), 0xA8, 0x6D, 0xBC, 0x27),
    'lbrace': (('cmsy10', 0x66), 0xA9, 0x6E, 0xBD, 0x28),
    'rbrace': (('cmsy10', 0x67), 0xAA, 0x6F, 0xBE, 0x29),
    'langle': (('cmsy10', 0x68), 0xAD, 0x44, 0xBF, 0x2A),
    'rangle': (('cmsy10', 0x69), 0xAE, 0x45, 0xC0, 0x2B),
    '/': (('cmmi10', 0x3D), 0xB1, 0x2E, 0xC1, 0x2C),
    'backslash': (('cmsy10', 0x6E), 0xB2, 0x2F, 0xC2, 0x2D),
}
_BIG = (1.2, 1.8, 2.4, 3.0)

# Space between classes in mu (negative: not in scripts)
_CLASSES = ('ord', 'op', 'bin', 'rel', 'open', 'close', 'punct', 'inner')
_SPACING = {a: dict(zip(_CLASSES, row)) for a, row in zip(_CLASSES, (
    (0, 3, -4, -5, 0, 0, 0, -3),
    (3, 3, 0, -5, 0, 0, 0, -3),
    (-4, -4, 0, 0, -4, 0, 0, -4),
    (-5, -5, 0, 0, -5, 0, 0, -5),
    (0, 0, 0, 0, 0, 0, 0, 0),
    (0, 3, -4, -5, 0, 0, 0, -3),
    (-3, -3, 0, -3, -3, -3, -3, -3),
    (-3, 3, -4, -5, -3, 0, -3, -3)))}

# One outline to be extruded: scale it, then move it by x, y. key names the
# outline (None: there is only one like it).
Piece = namedtuple('Piece', 'key contours x y scale color')


class Box:
    __slots__ = ('w', 'h', 'd', 'items', 'cls', 'ic', 'skew', 'char')

    def __init__(self, w=0., h=0., d=0., items=(), cls='ord', ic=0., skew=0.,
                 char=False):
        self.w, self.h, self.d = w, h, d
        self.items = list(items)        # (x, y, Box or (key, contours, scale, color))
        self.cls = cls
        self.ic = ic                    # italic correction, included in w
        self.skew = skew                # of an accent over it
        self.char = char                # it is a single character

    def pieces(self):
        out, stack = [], [(0., 0., self)]
        while stack:
            x, y, box = stack.pop()
            for dx, dy, it in box.items:
                if isinstance(it, Box):
                    stack.append((x + dx, y + dy, it))
                else:
                    key, contours, scale, color = it
                    out.append(Piece(key, contours, x + dx, y + dy, scale, color))
        return out

    def ink(self):
        """(x0, y0, x1, y1) of the box and everything that sticks out of it."""
        x0, y0, x1, y1 = 0., -self.d, self.w, self.h
        for p in self.pieces():
            b = fonts.bounds(p.contours)
            x0, y0 = min(x0, p.x + b[0] * p.scale), min(y0, p.y + b[1] * p.scale)
            x1, y1 = max(x1, p.x + b[2] * p.scale), max(y1, p.y + b[3] * p.scale)
        return x0, y0, x1, y1


def hlist(boxes):
    """Boxes (and widths of space) side by side."""
    x, h, d, items = 0., 0., 0., []
    for b in boxes:
        if not isinstance(b, Box):
            x += b
            continue
        if b.items:
            items.append((x, 0., b))
        x += b.w
        h, d = max(h, b.h), max(d, b.d)
    return Box(x, h, d, items)


def shifted(b, dy, dx=0.):
    return Box(b.w, b.h + dy, b.d - dy, [(dx, dy, b)], b.cls)


def rebox(b, **changes):
    out = Box(b.w, b.h, b.d, b.items, b.cls, b.ic, b.skew, b.char)
    for k, v in changes.items():
        setattr(out, k, v)
    return out


def rect(x0, y0, x1, y1):
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)


def stretch(contours, axis, cuts, extra):
    """Outlines pulled *extra* longer along an axis, in equal parts at cuts."""
    out = []
    for c in contours:
        c = c.copy()
        by = sum((c[:, axis] > cut).astype(float) for cut in cuts)
        c[:, axis] += by * (extra / len(cuts))
        out.append(c)
    return tuple(out)


class Context(namedtuple('Context', 'style cramped font color size')):
    """What is inherited from the outside in."""
    __slots__ = ()

    @property
    def scale(self):
        return SIZES[self.style] * self.size

    def sup(self):
        return self._replace(style=min(3, 2 if self.style < 2 else 3))

    def sub(self):
        return self.sup()._replace(cramped=True)

    def num(self):
        return self._replace(style=(1, 2, 3, 3)[self.style])

    def denom(self):
        return self.num()._replace(cramped=True)

    def cramp(self):
        return self._replace(cramped=True)


# GLYPHS

def glyph(where, ctx, cls='ord'):
    """The character at (font, code)."""
    name, code = where
    contours, adv, (x0, y0, x1, y1) = fonts.outline(name, code)
    s = ctx.scale
    ic = _IC.get(code, 0.) if name == 'cmmi10' else (
        max(0., x1 - adv) if 'Ita' in name else 0.)
    skew = _SKEW.get(code, 0.) if name == 'cmmi10' else (
        .05 if 'Ita' in name else 0.)
    if not contours:
        y0 = y1 = 0.
    items = [(0., 0., (where, contours, s, ctx.color))] if contours else []
    return Box((adv + ic) * s, max(0., y1) * s, max(0., -y0) * s, items, cls,
               ic * s, skew * s, True)


def shape(contours, w, h, d, ctx, key=None, scale=1., dx=0., dy=0.):
    return Box(w, h, d, [(dx, dy, (key, tuple(contours), scale, ctx.color))])


def rule(w, h, d, ctx):
    """A bar from d below to h above the baseline."""
    if w <= 0 or h + d <= 0:
        return Box(w, h, d)
    return shape([rect(0, -d, w, h)], w, h, d, ctx)


def centered(b, ctx):
    """b moved so that its ink is centered on the math axis."""
    x0, y0, x1, y1 = b.ink()
    dy = AXIS * ctx.scale - (y0 + y1) / 2
    half = (y1 - y0) / 2
    a = AXIS * ctx.scale
    return Box(b.w, a + half, half - a, [(0., dy, b)], b.cls, b.ic)


def _ex(code, ctx, cls='ord'):
    """A cmex10 glyph with a box as tall as its ink."""
    contours, adv, (x0, y0, x1, y1) = fonts.outline('cmex10', code)
    s = ctx.scale
    return Box(adv * s, y1 * s, -y0 * s,
               [(0., 0., (('cmex10', code), contours, s, ctx.color))], cls)


def _bars(n, height, ctx):
    """| or a double bar, *height* tall."""
    s, gap, t = ctx.scale, .17, RULE
    pad = .12
    w = (2 * pad + t + (n - 1) * gap) * s
    c = [rect((pad + i * gap) * s, 0, (pad + i * gap + t) * s, height)
         for i in range(n)]
    return shape(c, w, height, 0., ctx)


_ARROWS = {'uparrow': 0x22, 'downarrow': 0x23, 'updownarrow': 0x6C,
           'Uparrow': 0x2A, 'Downarrow': 0x2B, 'Updownarrow': 0x6D}


def delimiter(name, height, ctx, at_least=0):
    """A delimiter *height* tall or a bit less, centered on the axis.
    at_least: 1..4, not smaller than this one of the big sizes."""
    if name is None:
        return Box(NULL_DELIMITER * ctx.size)
    s = ctx.scale
    height = max(height, _BIG[at_least - 1] * ctx.size * .99 if at_least else 0.)
    if name in ('vert', 'Vert'):
        return centered(_bars(1 if name == 'vert' else 2, max(height, s), ctx), ctx)
    if name in _ARROWS:
        b = glyph(('cmsy10', _ARROWS[name]), ctx)
        if height > b.h + b.d:
            b = _pulled(('cmsy10', _ARROWS[name]), 1, (.45,), height / s, ctx)
        return centered(b, ctx)
    if name not in _DELIMS:
        return glyph(fonts.find_symbol(name), ctx)
    small, *big = _DELIMS[name]
    b = glyph(small, ctx)
    if height <= (b.h + b.d) * 1.02 and not at_least:
        return centered(b, ctx)
    one = ctx._replace(style=1)         # cmex10 comes in one size only
    for i, code in enumerate(big):
        b = _ex(code, one)
        if b.h + b.d >= height * .97 and i + 1 >= at_least:
            return centered(b, ctx)
    cuts = {'lbrace': (.25, .75), 'rbrace': (.25, .75)}.get(name, (.5,))
    if name in ('langle', 'rangle', '/', 'backslash'):
        k = height / (b.h + b.d)        # no straight part: make it taller
        contours, adv, box = fonts.outline('cmex10', big[-1])
        key = ('tall', big[-1], round(k, 3))
        tall = tuple(c * (1., k) for c in contours)
        t = one.scale
        b = Box(b.w, box[3] * k * t, -box[1] * k * t,
                [(0., 0., (key, tall, t, ctx.color))])
        return centered(b, ctx)
    return centered(_pulled(('cmex10', big[-1]), 1, cuts, height / one.scale, one),
                    ctx)


def _pulled(where, axis, cuts, length, ctx, pad=0.):
    """A glyph pulled along an axis (0 x, 1 y) to be *length* em long. cuts: where
    it is pulled apart, as fractions of it."""
    contours, adv, (x0, y0, x1, y1) = fonts.outline(*where)
    lo, hi = ((x0, x1), (y0, y1))[axis]
    extra = length - (hi - lo)
    s = ctx.scale
    if extra > 0:
        contours = stretch(contours, axis,
                           [lo + (hi - lo) * c for c in cuts], extra)
        x0, y0, x1, y1 = fonts.bounds(contours)
    key = where + (axis, round(max(0., extra), 3))
    w = adv * s if axis == 1 else (x1 - x0) * s
    dx = 0. if axis == 1 else -x0 * s
    return Box(w, y1 * s, -y0 * s, [(dx, 0., (key, contours, s, ctx.color))])


@functools.lru_cache(256)
def _brace(width, up):
    """A brace lying on its side, bulging up or down, on the baseline."""
    sizes = (0xA9, 0x6E, 0xBD, 0x28)
    for code in sizes:
        contours, _, (x0, y0, x1, y1) = fonts.outline('cmex10', code)
        if y1 - y0 >= width:
            break
    else:
        code = 0x28
    contours, _, (x0, y0, x1, y1) = fonts.outline('cmex10', 0xA9)
    k = min(1., width / (y1 - y0))
    if width > y1 - y0:
        h = y1 - y0
        contours = stretch(contours, 1, (y0 + .25 * h, y0 + .75 * h), width - h)
        y1 = y0 + width
    # the brace { points left; turned, that is up (or down)
    out = []
    for c in contours:
        x, y = (c[:, 0] - x0) * k, (c[:, 1] - y0) * k
        hgt = (x1 - x0) * k
        out.append(np.stack([y, hgt - x if up else x], 1))
    return tuple(out), (x1 - x0) * k


def _radical(width, height, t, s):
    """Outline of a root sign over something *width* wide; *height* from its
    lowest point to the top of its bar, which is t thick. (outline, where the
    content starts)"""
    tall = min(1., max(0., (height / s - 1.) / 2.))
    w = (.76 + .2 * tall) * s               # where the thin stroke meets the bar
    hook = min(.56 * height, height - .3 * s)
    thick, thin, low = .098 * s, .05 * s, .37 * w
    # the thick stroke runs down between two parallel lines, the thin one up
    d0, d1 = np.array((.135 * s, hook - .05 * s)), np.array((low, 0.))
    u0, u1 = np.array((low + .028 * s, 0.)), np.array((w + thin, height))
    down, up = d1 - d0, u1 - u0
    a, b = d0 + (thick, 0.), u0 - (thin, 0.)
    k = np.linalg.solve(np.stack([down, -up], 1), b - a)
    return np.array([
        (.045 * s, hook - .085 * s), (.20 * s, hook + .01 * s),
        a + down * k[0], u1 - (thin, 0.),
        (w + width, height), (w + width, height - t),
        u0 + up * ((height - t) / height), u0, d1,
        d0 + down * .02, (.065 * s, hook - .115 * s)], float), w


class Layouter:
    def __init__(self, color):
        self.color = tuple(color)

    def box(self, n, ctx):
        return getattr(self, 'do_' + n.kind)(n, ctx)

    # LISTS

    def row(self, nodes, ctx):
        """[Box or space] of nodes, with TeX's spaces between them."""
        seq = []                        # (class or None, Box or space)
        for n in self._flat(nodes):
            if n.kind == 'space':
                seq.append((None, n.mu / 18. * ctx.scale))
            else:
                b = self.box(n, ctx)
                seq.append((b.cls, b))
        classes = [c for c, _ in seq]
        last = None                     # index of the last thing with a class
        for i, c in enumerate(classes):
            if c is None:
                continue
            prev = classes[last] if last is not None else None
            if c == 'bin' and prev in (None, 'bin', 'op', 'rel', 'open', 'punct'):
                classes[i] = 'ord'
            elif c in ('rel', 'close', 'punct') and prev == 'bin':
                classes[last] = 'ord'
            last = i
        if last is not None and classes[last] == 'bin':
            classes[last] = 'ord'
        out, prev = [], None
        for c, (_, b) in zip(classes, seq):
            if c is not None:
                if prev is not None:
                    mu = _SPACING[prev][c]
                    if mu > 0 or (mu < 0 and ctx.style < SCRIPT):
                        out.append(abs(mu) / 18. * ctx.scale)
                prev = c
            out.append(b)
        return out

    @staticmethod
    def _flat(nodes):
        """nodes, with lists in lists opened up: 'a{}b' vs. what macros make."""
        for n in nodes:
            if n.kind == 'list':
                yield from Layouter._flat(n.items)
            else:
                yield n

    def do_list(self, n, ctx):
        boxes = self.row(n.items, ctx)
        real = [b for b in boxes if isinstance(b, Box)]
        if len(boxes) == 1 and len(real) == 1:
            return real[0]
        return hlist(boxes)

    def do_group(self, n, ctx):
        return rebox(self.box(n.body, ctx), cls='ord')

    def do_space(self, n, ctx):
        return Box(n.mu / 18. * ctx.scale)

    def do_color(self, n, ctx):
        c = n.color
        if c is not None:
            c = tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
                      for v in c)
            ctx = ctx._replace(color=c)
        return self.box(n.body, ctx)

    def do_style(self, n, ctx):
        return self.box(n.body, ctx._replace(style=n.style))

    def do_size(self, n, ctx):
        return self.box(n.body, ctx._replace(size=n.size))

    def do_font(self, n, ctx):
        return self.box(n.body, ctx._replace(font=n.font))

    def do_class(self, n, ctx):
        return rebox(self.box(n.body, ctx), cls=n.cls)

    def do_phantom(self, n, ctx):
        b = self.box(n.body, ctx)
        return Box(b.w * n.w, b.h * n.h, b.d * n.h)

    def do_smash(self, n, ctx):
        return rebox(self.box(n.body, ctx), h=0., d=0.)

    def do_rule(self, n, ctx):
        return rule(n.w * ctx.scale, n.h * ctx.scale, 0., ctx)

    def do_missing(self, n, ctx):
        """An empty square, where something has yet to be typed."""
        s, t = ctx.scale, .05
        out = [rect(.06, 0, .56, .6) * s, rect(.06 + t, t, .56 - t, .6 - t) * s]
        return shape(out, .62 * s, .6 * s, 0.,
                     ctx._replace(color=ERROR_COLOR))

    def do_unknown(self, n, ctx):
        return self.text(n.text, 'tt', ctx._replace(color=ERROR_COLOR))

    # CHARACTERS

    def do_char(self, n, ctx):
        style = ctx.font
        if n.ch.isascii() and not n.ch.isalnum():
            style = None                # + and ( are the same in every font
        where = fonts.find_char(n.ch, style) or fonts.find_char(n.ch)
        if where is None:
            return self.do_missing(n, ctx)
        return glyph(where, ctx, n.cls)

    def do_sym(self, n, ctx):
        bold = ctx.font in ('bi', 'bf')
        where = fonts.find_symbol(n.name, bold)
        if n.name == 'Vert':
            b = centered(_bars(2, ctx.scale, ctx), ctx)
            return rebox(b, cls=n.cls)
        return glyph(where, ctx, n.cls)

    def do_text(self, n, ctx):
        return self.text(n.text, n.font, ctx)

    _LIGATURES = (('---', 0x7B), ('--', 0x7C), ('ffi', 0xB1), ('ffl', 0xB2),
                  ('ff', 0xAE), ('fi', 0xAF), ('fl', 0xB0), ('``', 0x5C),
                  ("''", 0x22))

    def text(self, text, font, ctx):
        boxes, i, s = [], 0, ctx.scale
        prev_space = False
        while i < len(text):
            c = text[i]
            if c in ' \t ':
                if not prev_space or c == ' ' or font == 'tt':
                    boxes.append((.525 if font == 'tt' else .3333) * s)
                prev_space, i = True, i + 1
                continue
            prev_space = False
            where = None
            if font in ('rm', 'bf', 'sf'):
                for seq, code in self._LIGATURES:
                    if text.startswith(seq, i):
                        where = {'rm': 'cmr10', 'bf': 'cmb10',
                                 'sf': 'cmss10'}[font], code
                        i += len(seq) - 1
                        break
            if where is None:
                where = fonts.find_char(c, font)
            i += 1
            if where is None:
                boxes.append(self.do_missing(None, ctx))
                continue
            b = glyph(where, ctx)
            boxes.append(rebox(b, w=b.w - b.ic, ic=0.))
        if len(boxes) == 1 and isinstance(boxes[0], Box):
            return boxes[0]
        return hlist(boxes)

    def do_logo(self, n, ctx):
        s = ctx.scale
        g = lambda ch: glyph(('cmr10', ord(ch)), ctx)
        t, e, x = g('T'), g('E'), g('X')
        e = shifted(e, -.2153 * s)
        seq = [t, -.1667 * s, e, -.125 * s, x]
        if n.name == 'LaTeX':
            a = glyph(('cmr10', ord('A')), ctx._replace(style=2)
                      if ctx.style < 2 else ctx)
            l = g('L')
            seq = [l, -.31 * s, shifted(a, l.h - a.h), -.15 * s] + seq
        return hlist(seq)

    # OPERATORS

    def do_bigop(self, n, ctx):
        display = ctx.style == DISPLAY
        s = ctx.scale
        if n.name in parse.BIG_OPS:
            b = _ex(parse.BIG_OPS[n.name][display], ctx)
            ic = 0.
            if n.name in ('int', 'oint'):
                ic = (.4444 if display else .1944) * s
            b = rebox(b, w=b.w + ic, ic=ic)
        else:                           # in STIX only, and only in one size
            k = 1.9 if display else 1.2
            b = glyph(fonts.find_symbol(n.name), ctx._replace(size=ctx.size * k))
        if n.times > 1:
            step = (.45 if display else .3) * s
            items = [(i * step, 0., b) for i in range(n.times)]
            b = Box(b.w + step * (n.times - 1), b.h, b.d, items, ic=b.ic)
        b = centered(b, ctx)
        b.cls = 'op'
        return b

    def do_function(self, n, ctx):
        words = n.text.replace('\\,', ' ').split()
        boxes = []
        for i, w in enumerate(words):
            if i:
                boxes.append(ctx.scale / 6.)
            if '\\' in w or '{' in w:
                boxes.append(self.box(parse.parse(w)[0], ctx._replace(font='rm')))
            else:
                # - and * as in text
                boxes.append(hlist([glyph(fonts.find_char(c, 'rm') or
                                          fonts.find_char(c), ctx) for c in w
                                    if fonts.find_char(c, 'rm')]))
        return rebox(hlist(boxes), cls='op')

    def do_opgroup(self, n, ctx):
        return rebox(self.box(n.body, ctx), cls='op')

    def do_not(self, n, ctx):
        b = self.box(n.base, ctx)
        slash = glyph(('cmsy10', 0x36), ctx)
        _, _, (gx0, gy0, gx1, gy1) = fonts.outline('cmsy10', 0x36)
        s = ctx.scale
        dx = b.w / 2 - (gx0 + gx1) / 2 * s
        dy = AXIS * s - (gy0 + gy1) / 2 * s
        out = Box(b.w, max(b.h, gy1 * s + dy), max(b.d, -gy0 * s - dy),
                  [(0., 0., b), (dx, dy, slash)], b.cls)
        return out

    # SCRIPTS

    def do_script(self, n, ctx):
        base = n.base
        if base.kind == 'list' and len(base.items) == 1:
            base = base.items[0]
        if base.kind in ('bigop', 'function', 'opgroup') and (
                base.limits and (ctx.style == DISPLAY or base.always)):
            return self.limits(n, base, ctx)
        if base.kind == 'over' and base.name in ('overbrace', 'underbrace'):
            return self.limits(n, base, ctx)
        return self.scripts(n, base, ctx)

    def scripts(self, n, base, ctx):
        b, s = self.box(base, ctx), ctx.scale
        if b.char:
            u = v = 0.
        else:
            k = ctx.sup().scale
            u, v = b.h - SUP_DROP * k, b.d + SUB_DROP * k
        ic = b.ic
        # the slant of a character is left out of where a subscript goes
        nucleus = rebox(b, w=b.w - ic)
        x = nucleus.w
        if n.sup is None:
            sub = self.box(n.sub, ctx.sub())
            v = max(v, SUB1 * s, sub.h - .8 * X_HEIGHT * s)
            return Box(x + sub.w + SCRIPT_SPACE * s, max(b.h, sub.h - v),
                       max(b.d, sub.d + v), [(0., 0., b), (x, -v, sub)], b.cls)
        sup = self.box(n.sup, ctx.sup())
        p = SUP3 if ctx.cramped else SUP1 if ctx.style == DISPLAY else SUP2
        u = max(u, p * s, sup.d + X_HEIGHT * s / 4)
        if n.sub is None:
            return Box(b.w + sup.w + SCRIPT_SPACE * s, max(b.h, sup.h + u),
                       max(b.d, sup.d - u), [(0., 0., b), (b.w, u, sup)], b.cls)
        sub = self.box(n.sub, ctx.sub())
        v = max(v, SUB2 * s)
        gap = (u - sup.d) - (sub.h - v)
        if gap < 4 * RULE * s:
            v += 4 * RULE * s - gap
            psi = .8 * X_HEIGHT * s - (u - sup.d)
            if psi > 0:
                u, v = u + psi, v - psi
        w = max(b.w + sup.w, x + sub.w) + SCRIPT_SPACE * s
        return Box(w, max(b.h, sup.h + u), max(b.d, sub.d + v),
                   [(0., 0., b), (b.w, u, sup), (x, -v, sub)], b.cls)

    def limits(self, n, base, ctx):
        b, s = self.box(base, ctx), ctx.scale
        ic = b.ic
        sup = self.box(n.sup, ctx.sup()) if n.sup is not None else None
        sub = self.box(n.sub, ctx.sub()) if n.sub is not None else None
        return self._stacked(b, sup, sub, s, ic, b.cls)

    @staticmethod
    def _stacked(b, sup, sub, s, ic=0., cls='op'):
        w = max([b.w] + [c.w for c in (sup, sub) if c is not None])
        items = [((w - b.w) / 2, 0., b)]
        h, d = b.h, b.d
        if sup is not None:
            y = b.h + max(OP_SPACE[0] * s, OP_SPACE[2] * s - sup.d) + sup.d
            items.append(((w - sup.w) / 2 + ic / 2, y, sup))
            h = y + sup.h + OP_SPACE[4] * s
        if sub is not None:
            y = b.d + max(OP_SPACE[1] * s, OP_SPACE[3] * s - sub.h) + sub.h
            items.append(((w - sub.w) / 2 - ic / 2, -y, sub))
            d = y + sub.d + OP_SPACE[4] * s
        return Box(w, h, d, items, cls)

    def do_stack(self, n, ctx):
        b = self.box(n.base, ctx)
        over = self.box(n.over, ctx.sup()) if n.over is not None else None
        under = self.box(n.under, ctx.sub()) if n.under is not None else None
        cls = b.cls if b.cls in ('rel', 'bin', 'op') else 'ord'
        return self._stacked(b, over, under, ctx.scale, cls=cls)

    # FRACTIONS AND ROOTS

    def do_frac(self, n, ctx):
        if n.style is not None:
            ctx = ctx._replace(style=n.style)
        s, display = ctx.scale, ctx.style == DISPLAY
        if n.continued:
            top = self.box(n.top, ctx)
            bottom = self.box(n.bottom, ctx.cramp())
            top = rebox(top, h=max(top.h, .7 * s))
        else:
            top = self.box(n.top, ctx.num())
            bottom = self.box(n.bottom, ctx.denom())
        w = max(top.w, bottom.w)
        u = (NUM1 if display else NUM2 if n.rule else NUM3) * s
        v = (DENOM1 if display else DENOM2) * s
        a, t = AXIS * s, RULE * s
        if n.rule:
            gap = (3 if display else 1) * t
            u = max(u, gap + top.d + a + t / 2)
            v = max(v, gap + bottom.h - a + t / 2)
        else:
            gap = (7 if display else 3) * t
            psi = (u - top.d) - (bottom.h - v)
            if psi < gap:
                u, v = u + (gap - psi) / 2, v + (gap - psi) / 2
        pad = .06 * s if n.rule else 0.         # the bar a bit past a wide part
        items = [(pad + (w - top.w) / 2, u, top),
                 (pad + (w - bottom.w) / 2, -v, bottom)]
        if n.rule:
            items.append((0., a, rule(w + 2 * pad, t / 2, t / 2, ctx)))
        b = Box(w + 2 * pad, u + top.h, v + bottom.d, items)
        side = NULL_DELIMITER * s
        if n.left is None and n.right is None:
            return hlist([side, b, side])
        size = (DELIM1 if display else DELIM2) * s
        return hlist([delimiter(n.left, size, ctx), b,
                      delimiter(n.right, size, ctx)])

    def do_sqrt(self, n, ctx):
        s, t = ctx.scale, RULE * ctx.scale
        b = self.box(n.body, ctx.cramp())
        psi = t + (X_HEIGHT * s if ctx.style == DISPLAY else t) / 4
        inner_h, inner_d = max(b.h, .45 * s), max(b.d, .02 * s)
        total = inner_h + inner_d + psi + t
        low = -inner_d
        if total < s:                   # at least as tall as the sign in text
            low -= (s - total) * .6
            total = inner_h + psi + t - low
        contour, x = _radical(b.w + .04 * s, total, t, s)
        w = x + b.w + .04 * s
        out = Box(w, total + low + t, max(b.d, -low),
                  [(0., 0., shape([contour], w, total, 0., ctx, dy=low)),
                   (x + .02 * s, 0., b)])
        if n.root is None:
            return out
        r = self.box(n.root, ctx._replace(style=3))
        y = low + .6 * total + r.d
        left = max(0., r.w - .24 * s)
        return Box(left + out.w, max(out.h, y + r.h), out.d,
                   [(max(0., .24 * s - r.w), y, r), (left, 0., out)])

    # DELIMITERS

    def do_left(self, n, ctx):
        rows, inner = [], []
        for part in n.parts:
            b = part if part.kind == 'middle' else self.box(part, ctx)
            rows.append(b)
            if isinstance(b, Box):
                inner.append(b)
        a = AXIS * ctx.scale
        delta = max([max(b.h - a, b.d + a) for b in inner] + [0.])
        size = max(.901 * 2 * delta, 2 * delta - .5 * ctx.size)
        boxes = [delimiter(n.left, size, ctx)]
        for b in rows:
            boxes.append(b if isinstance(b, Box) else
                         hlist([ctx.scale / 6., delimiter(b.delim, size, ctx),
                                ctx.scale / 6.]))
        boxes.append(delimiter(n.right, size, ctx))
        return rebox(hlist(boxes), cls='inner')

    def do_bigdelim(self, n, ctx):
        if n.delim is None:
            return Box(NULL_DELIMITER * ctx.size, cls=n.cls)
        b = delimiter(n.delim, _BIG[n.size] * ctx.size * .97, ctx, n.size + 1)
        return rebox(b, cls=n.cls)

    # ABOVE AND BELOW

    def do_accent(self, n, ctx):
        base = n.base
        while base.kind in ('list', 'group') and len(
                getattr(base, 'items', (0,))) == 1:
            base = base.items[0] if base.kind == 'list' else base.body
        if base.kind in ('char', 'sym') and n.name != 'vec':
            dotless = {'i': 'imath', 'j': 'jmath'}.get(getattr(base, 'ch', None))
            if dotless and ctx.font is None:
                base = parse.Node('sym', name=dotless, cls='ord')
        b, s = self.box(base, ctx.cramp()), ctx.scale
        acc = glyph(parse.ACCENTS[n.name], ctx)
        if n.name in ('dddot', 'ddddot'):
            acc = hlist([acc, -.06 * s] * (3 if n.name == 'dddot' else 4))
        y1, ink = acc.ink()[3], acc.pieces()
        lo = min(p.x + fonts.bounds(p.contours)[0] * p.scale for p in ink)
        hi = max(p.x + fonts.bounds(p.contours)[2] * p.scale for p in ink)
        dy = max(0., b.h - min(b.h, X_HEIGHT * s))
        if n.name == 'vec':
            dy += .03 * s
        dx = (b.w - b.ic) / 2 + (b.skew if b.char else 0.) - (lo + hi) / 2
        return Box(b.w, max(b.h, y1 + dy), b.d, [(0., 0., b), (dx, dy, acc)],
                   b.cls, b.ic, b.skew, b.char)

    def do_over(self, n, ctx):
        s, t = ctx.scale, RULE * ctx.scale
        under = n.name.startswith('under')
        b = self.box(n.base, ctx if under else ctx.cramp())
        what = n.name[5:] if under else n.name[4:]
        if n.name in ('widehat', 'widetilde'):
            first = 0x62 if n.name == 'widehat' else 0x65
            for code in range(first, first + 3):
                contours, adv, ink = fonts.outline('cmex10', code)
                if (ink[2] - ink[0]) * s >= b.w * .9:
                    break
            k = min(1.6, max(1., b.w * .9 / ((ink[2] - ink[0]) * s)))
            mark = tuple((c - (ink[0], ink[1])) * (k, 1.) for c in contours)
            w, h = (ink[2] - ink[0]) * k * s, (ink[3] - ink[1]) * s
            gap, x = .05 * s, (b.w - w) / 2 + b.ic / 2
            key = ('wide', code, round(k, 3))
            return Box(b.w, b.h + gap + h, b.d, [
                (0., 0., b), (x, b.h + gap, (key, mark, s, ctx.color))], b.cls)
        if what == 'line':
            gap = 3 * t
            if under:
                y, h, d = -b.d - gap - t, b.h, b.d + gap + 2 * t
            else:
                y, h, d = b.h + gap, b.h + gap + 2 * t, b.d
            return Box(b.w, h, d, [(0., 0., b), (0., y, rule(b.w, t, 0., ctx))],
                       b.cls)
        if what == 'brace':
            contours, height = _brace(round(max(b.w / s, .3), 3), not under)
            height, gap = height * s, .1 * s
            mark, w = (None, contours, s, ctx.color), b.w
            x = min(0., (b.w - .3 * s) / 2)
        else:
            name = {'rightarrow': 0x21, 'leftarrow': 0xC3,
                    'leftrightarrow': 0x24}[what]
            small = ctx._replace(style=max(ctx.style, SCRIPT))
            arrow = _pulled(('cmsy10', name), 0, (.5,), b.w / small.scale, small)
            x0, y0, x1, y1 = fonts.outline('cmsy10', name)[2]
            k = small.scale
            height, gap = (y1 - y0) * k, .06 * s
            (dx, _, mark), = arrow.items
            w = max(b.w, arrow.w)
            x = (b.w - arrow.w) / 2 + dx
            lift = y0 * k
            y = (-b.d - gap - height if under else b.h + gap) - lift
            left = max(0., (arrow.w - b.w) / 2)
            return Box(w, b.h + (0. if under else gap + height),
                       b.d + (gap + height if under else 0.),
                       [(left, 0., b), (left + x, y, mark)])
        y = -b.d - gap - height if under else b.h + gap
        return Box(w, b.h + (0. if under else gap + height),
                   b.d + (gap + height if under else 0.),
                   [(0., 0., b), (x, y, mark)],
                   'op' if what == 'brace' else b.cls)

    def do_xarrow(self, n, ctx):
        s = ctx.scale
        code = {'rightarrow': 0x21, 'leftarrow': 0xC3, 'leftrightarrow': 0x24,
                'Rightarrow': 0x29, 'Leftarrow': 0x28}[n.name]
        over = self.box(n.over, ctx.sup())
        under = self.box(n.under, ctx.sub()) if n.under is not None else Box()
        w = max(over.w, under.w) + .55 * s
        arrow = _pulled(('cmsy10', code), 0, (.5,), max(1., w / s), ctx)
        w = arrow.w
        y = arrow.h + .12 * s + over.d
        items = [(0., 0., arrow), ((w - over.w) / 2, y, over)]
        h, d = y + over.h, max(0., arrow.d)
        if n.under is not None:
            y = max(arrow.d, -AXIS * s + .25 * s) + .12 * s + under.h
            items.append(((w - under.w) / 2, -y, under))
            d = y + under.d
        return Box(w, h, d, items, 'rel')

    def do_boxed(self, n, ctx):
        b, s = self.box(n.body, ctx), ctx.scale
        pad, t = .3 * s, RULE * s
        w, h, d = b.w + 2 * pad + 2 * t, b.h + pad + t, b.d + pad + t
        frame = [rect(0, -d, w, h), rect(t, -d + t, w - t, h - t)]
        return Box(w, h, d, [(pad + t, 0., b), (0., 0., (None, tuple(frame), 1.,
                                                        ctx.color))])

    # TABLES

    def do_array(self, n, ctx):
        s = ctx.size
        form = n.form
        if form == 'substack':
            cell = ctx
        elif form in ('aligned', 'gathered', 'dcases'):
            cell = ctx._replace(style=DISPLAY)
        elif form == 'small':
            cell = ctx._replace(style=SCRIPT)
        else:
            cell = ctx._replace(style=max(TEXT, min(ctx.style, TEXT)
                                          if ctx.style < 2 else ctx.style))
        k = cell.scale if form in ('small', 'substack') or ctx.style >= 2 else s
        columns, bars = self._columns(n.columns, form)
        rows = []
        for r in n.rows:
            boxes = []
            for j, c in enumerate(r):
                body = c
                if form == 'aligned' and j % 2:
                    # so that a = at its start is spaced as after something
                    body = parse.Node('list', items=[parse.Node(
                        'group', body=parse.empty())] + list(c.items))
                boxes.append(self.box(body, cell))
            rows.append(boxes)
        ncols = max([len(r) for r in rows] + [1])
        align = [columns[min(j, len(columns) - 1)] if form != 'aligned'
                 else 'rl'[j % 2] for j in range(ncols)]
        widths = [max([r[j].w for r in rows if j < len(r)] + [0.])
                  for j in range(ncols)]
        outer = .5 * k if form == 'array' else 0.
        x, xs = outer, []
        for j, w in enumerate(widths):
            if j:
                x += (1.0 * k if form not in ('aligned', 'small') else
                      .56 * k if form == 'small' else
                      (0. if j % 2 else 1.0 * k))
            xs.append(x)
            x += w
        width = x + outer
        roomy = form in ('aligned', 'gathered', 'dcases')
        strut = .75 if form in ('small', 'substack') else 1.
        if form == 'cases':
            strut = 1.2
        # baselines, downwards from the first row's
        ys, y, prev_d = [], 0., None
        heights = [(max([b.h for b in r] + [STRUT_H * k * strut]),
                    max([b.d for b in r] + [STRUT_D * k * strut])) for r in rows]
        for i, (h, d) in enumerate(heights):
            if prev_d is not None:
                y += prev_d + h + (JOT * k if roomy else 0.)
            ys.append(y)
            prev_d = d
        top = heights[0][0]
        total = top + y + heights[-1][1]
        if form in ('aligned', 'gathered') and len(rows) == 1:
            base = 0.
        else:
            base = total / 2 + AXIS * ctx.scale - top   # of the first row
        items = []
        for r, yy in zip(rows, ys):
            for j, b in enumerate(r):
                dx = {'l': 0., 'r': widths[j] - b.w}.get(
                    align[j], (widths[j] - b.w) / 2)
                items.append((xs[j] + dx, base - yy, b))
        t = RULE * k
        for i in n.lines:
            yy = (base + top if i == 0 else
                  base - ys[i - 1] - heights[i - 1][1]
                  if i - 1 < len(ys) else base + top - total)
            items.append((0., yy, rule(width, t / 2, t / 2, ctx)))
        for j in bars:
            at = (0. if j == 0 else width - t if j >= ncols else
                  (xs[j - 1] + widths[j - 1] + xs[j] - t) / 2)
            items.append((at, base + top - total, rule(t, total, 0., ctx)))
        h, d = base + top, total - top - base
        b = Box(width, h, d, items)
        if n.left is None and n.right is None:
            return rebox(b, cls='ord')
        a = AXIS * ctx.scale
        size = 2 * max(h - a, d + a) * .95
        left = delimiter(n.left, size, ctx) if n.left else Box()
        right = delimiter(n.right, size, ctx) if n.right else Box()
        gap = s / 6. if form in ('cases', 'dcases') else .08 * s
        return rebox(hlist([left, gap, b, gap, right]), cls='inner')

    @staticmethod
    def _columns(spec, form):
        """(['l', 'c', 'r' per column], [column numbers with a bar before])."""
        cols, bars = [], []
        for c in spec or 'c':
            if c in 'lcr':
                cols.append(c)
            elif c == '|':
                bars.append(len(cols))
        return cols or ['c'], bars

    def do_lines(self, n, ctx):
        """Lines of text and displayed formulas, one below the other."""
        s = ctx.size
        rows = []
        for r in n.rows:
            display = r.kind == 'display'
            b = self.box(r.body if display else r, ctx)
            rows.append((display, b))
        width = max([b.w for _, b in rows] + [0.])
        items, y, prev = [], 0., None
        for display, b in rows:
            h, d = max(b.h, .7 * s), max(b.d, .2 * s)
            gap = .45 * s if display or (prev and prev[0]) else .3 * s
            if prev is not None:
                y -= prev[1] + gap + h
            else:
                first = h
            items.append(((width - b.w) / 2 if display else 0., y, b))
            prev = display, d
        return Box(width, first, prev[1] - y, items)

    def do_display(self, n, ctx):
        return self.box(n.body, ctx._replace(style=DISPLAY))


def layout(tree, color=(1., 1., 1.)):
    """The Box of a tree, with its first baseline at y = 0. color: linear RGB."""
    ctx = Context(style=DISPLAY, cramped=False, font=None,
                  color=tuple(color), size=1.)
    if tree.kind == 'lines' or _is_text_line(tree):
        ctx = ctx._replace(style=TEXT)
    return Layouter(color).box(tree, ctx)


def _is_text_line(tree):
    return tree.kind == 'list' and any(n.kind == 'text' for n in tree.items)
