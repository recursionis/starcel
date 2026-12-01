"""
fonts.py - glyph outlines of the fonts that come with matplotlib

Symbols are named as in LaTeX, without the backslash. Computer Modern (the
BaKoMa fonts cm*.ttf) is used where it has the glyph, else STIX, else DejaVu.
matplotlib itself isn't imported, only its data files are read.
"""

from __future__ import annotations

import functools
import importlib.util
import os

import numpy as np

FLATNESS = 0.003        # em, how far a straight piece may stray from its curve

# STIX letters of the styles Computer Modern has no letters for:
# style -> (font, code of A, of a, of 0)
_ALPHABETS = {
    'bb':   ('STIXGeneral', 0x1D538, 0x1D552, 0x1D7D8),
    'frak': ('STIXGeneral', 0x1D504, 0x1D51E, None),
    'scr':  ('STIXGeneralItalic', 0x1D49C, 0x1D4B6, None),
}
# Letters that Unicode had before the rest of their alphabet
_HOLES = {
    'bb': dict(C=0x2102, H=0x210D, N=0x2115, P=0x2119, Q=0x211A, R=0x211D,
               Z=0x2124),
    'frak': dict(C=0x212D, H=0x210C, I=0x2111, R=0x211C, Z=0x2128),
    'scr': dict(B=0x212C, E=0x2130, F=0x2131, H=0x210B, I=0x2110, L=0x2112,
                M=0x2133, R=0x211B, e=0x212F, g=0x210A, o=0x2134),
}
_TEXT_FONT = {'rm': 'cmr10', 'bf': 'cmb10', 'sf': 'cmss10', 'tt': 'cmtt10',
              'it': 'cmmi10', 'bi': 'STIXGeneralBolIta'}
# ASCII that isn't where it should be in cmr10 and the like
_ASCII = {'<': ('cmmi10', 0x3C), '>': ('cmmi10', 0x3E), '|': ('cmsy10', 0x6A),
          '{': ('cmsy10', 0x66), '}': ('cmsy10', 0x67), '\\': ('cmsy10', 0x6E),
          '_': ('STIXGeneral', 0x5F)}
_MATH = {**_ASCII,
         '-': ('cmsy10', 0xA1), '*': ('cmsy10', 0xA4), '/': ('cmmi10', 0x3D),
         ',': ('cmmi10', 0x3B), '.': ('cmmi10', 0x3A)}
# Names matplotlib's tables lack, or have for another purpose
_NAMED = {
    'partial': ('cmmi10', 0x40), 'star': ('cmmi10', 0x3F),
    'neg': ('cmsy10', 0x3A), 'lnot': ('cmsy10', 0x3A),
    'langle': ('cmsy10', 0x68), 'rangle': ('cmsy10', 0x69),
    'lbrace': ('cmsy10', 0x66), 'rbrace': ('cmsy10', 0x67),
    'notslash': ('cmsy10', 0x36), 'vec': ('cmmi10', 0x7E),
    'perp': ('cmsy10', 0x3F), 'lbrack': ('cmr10', 0x5B),
    'rbrack': ('cmr10', 0x5D), 'colon': ('cmr10', 0x3A),
    'ldotp': ('cmmi10', 0x3A), 'cdotp': ('cmsy10', 0xA2),
    'triangleleft': ('cmmi10', 0x2F), 'triangleright': ('cmmi10', 0x2E),
    'AA': ('STIXGeneral', 0xC5), 'ss': ('cmr10', 0xBC), 'ae': ('cmr10', 0xBD),
    'oe': ('cmr10', 0xBE), 'o': ('cmr10', 0xBF), 'AE': ('cmr10', 0xC0),
    'OE': ('cmr10', 0xC1), 'O': ('cmr10', 0xC2), 'i': ('cmr10', 0xB3),
    'j': ('cmr10', 0xB4), 'hbar': ('STIXGeneral', 0x210F),
    'mapsto': ('STIXGeneral', 0x21A6), 'models': ('STIXGeneral', 0x22A8),
    'bullet': ('cmsy10', 0xB2), 'setminus': ('cmsy10', 0x6E),
    'amalg': ('cmsy10', 0x71), 'parallel': ('cmsy10', 0x6B),
    'surd': ('cmsy10', 0x70),
}
# LaTeX names -> matplotlib's
_ALIASES = {
    'le': 'leq', 'ge': 'geq', 'ne': 'neq', 'gets': 'leftarrow', 'land': 'wedge',
    'lor': 'vee', 'owns': 'ni', 'iff': 'Longleftrightarrow',
    'implies': 'Longrightarrow', 'impliedby': 'Longleftarrow',
    'dagger': 'dag', 'ddagger': 'ddag', 'lvert': 'vert', 'rvert': 'vert',
    'lVert': 'Vert', 'rVert': 'Vert', 'square': 'boxempty', 'Box': 'boxempty',
    'dots': 'ldots', 'dotsc': 'ldots', 'dotsb': 'cdots', 'dotsm': 'cdots',
    'dotsi': 'cdots', 'dotso': 'ldots', 'hslash': 'hbar',
    'gggtr': 'ggg', 'llless': 'lll', 'restriction': 'upharpoonright',
    'Diamond': 'diamond', 'doublecup': 'Cup', 'doublecap': 'Cap',
}
_UNICODE = {
    'boxempty': 0x25A1, 'lozenge': 0x25CA, 'ldots': 0x2026, 'cdots': 0x22EF,
    'vdots': 0x22EE, 'ddots': 0x22F1, 'longmapsto': 0x27FC,
    'rightleftharpoons': 0x21CC, 'checkmark': 0x2713, 'qedsymbol': 0x25A1,
    'blacksquare': 0x25A0, 'pounds': 0xA3, 'euro': 0x20AC, 'copyright': 0xA9,
    'textdegree': 0xB0, 'degree': 0xB0, 'mho': 0x2127, 'triangleq': 0x225C,
    'coloneqq': 0x2254, 'eqqcolon': 0x2255, 'lmoustache': 0x23B0,
    'rmoustache': 0x23B1, 'Bbbk': 0x1D55C, 'prime': 0x2032,
}


def _matplotlib_dir():
    spec = importlib.util.find_spec('matplotlib')
    if spec is None:
        raise RuntimeError('latex: needs the fonts of matplotlib '
                           '(pip install matplotlib)')
    return os.path.dirname(spec.origin)


@functools.lru_cache(None)
def tables():
    """matplotlib's (latex_to_bakoma, tex2uni), names without backslash."""
    path = os.path.join(_matplotlib_dir(), '_mathtext_data.py')
    spec = importlib.util.spec_from_file_location('_latex_mathtext_data', path)
    data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(data)
    cm = {k.lstrip('\\') or k: tuple(v) for k, v in data.latex_to_bakoma.items()}
    return cm, dict(data.tex2uni)


@functools.lru_cache(None)
def _by_codepoint():
    """Unicode -> (Computer Modern font, code)."""
    cm, uni = tables()
    out = {}
    for name, where in cm.items():
        if name in uni and where[0] != 'cmex10':
            out.setdefault(uni[name], where)
    out.update({0x2212: ('cmsy10', 0xA1), 0x22C5: ('cmsy10', 0xA2),
                0x2202: ('cmmi10', 0x40), 0xAC: ('cmsy10', 0x3A)})
    return out


class Font:
    def __init__(self, name):
        import logging
        from fontTools.ttLib import TTFont
        logging.getLogger('fontTools').setLevel(logging.ERROR)
        tt = TTFont(os.path.join(_matplotlib_dir(), 'mpl-data', 'fonts', 'ttf',
                                 name + '.ttf'), lazy=True)
        self.name = name
        self.units = float(tt['head'].unitsPerEm)
        self.cmap = tt.getBestCmap()
        self.glyphs = tt.getGlyphSet()


@functools.lru_cache(None)
def font(name):
    return Font(name)


# OUTLINES

def _quad(p0, p1, p2):
    """Points after p0 of a quadratic curve."""
    sag = np.linalg.norm(p0 - 2 * p1 + p2) / 4
    n = min(12, max(1, int(np.ceil(np.sqrt(sag / FLATNESS)))))
    t = np.linspace(0, 1, n + 1)[1:, None]
    return (1 - t) ** 2 * p0 + 2 * t * (1 - t) * p1 + t * t * p2


def clean(points):
    """A closed outline without its repeated points."""
    p = np.asarray(points, float).reshape(-1, 2)
    if len(p) > 1:
        p = p[np.linalg.norm(p - np.roll(p, 1, axis=0), axis=1) > 1e-4]
    return p


@functools.lru_cache(4096)
def outline(name, code):
    """(contours, advance, (x0, y0, x1, y1)) of a glyph."""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    f = font(name)
    glyph = f.glyphs[f.cmap[code]]
    pen = DecomposingRecordingPen(f.glyphs)
    glyph.draw(pen)
    contours, pts = [], []

    def vec(p):
        return np.array(p, float) / f.units

    for op, args in pen.value:
        if op == 'moveTo':
            pts = [vec(args[0])]
        elif op == 'lineTo':
            pts.append(vec(args[0]))
        elif op == 'qCurveTo':
            if args[-1] is None:            # no point of it is on the curve
                off = [vec(a) for a in args[:-1]]
                end = (off[-1] + off[0]) / 2
                pts = [end]
            else:
                off, end = [vec(a) for a in args[:-1]], vec(args[-1])
            for i, q in enumerate(off):
                to = end if i == len(off) - 1 else (q + off[i + 1]) / 2
                pts.extend(_quad(pts[-1], q, to))
            if not off:
                pts.append(end)
        elif op in ('closePath', 'endPath'):
            c = clean(pts)
            if len(c) > 2:
                contours.append(c)
            pts = []
    return tuple(contours), glyph.width / f.units, bounds(contours)


def bounds(contours):
    if not len(contours):
        return 0.0, 0.0, 0.0, 0.0
    p = np.concatenate(contours)
    return tuple(p.min(axis=0).tolist() + p.max(axis=0).tolist())


# LOOKING UP

def _has(where):
    return where is not None and where[1] in font(where[0]).cmap


def find_codepoint(code, bold=False):
    """(font, code) with the character, or None."""
    where = _by_codepoint().get(code)
    if where is not None and not bold:
        return where
    names = ('STIXGeneral', 'STIXNonUni', 'STIXSizOneSymReg', 'DejaVuSans')
    if bold:
        names = ('STIXGeneralBol',) + names
    for name in names:
        if code in font(name).cmap:
            return name, code
    return where


@functools.lru_cache(None)
def find_symbol(name, bold=False):
    r"""(font, code) of the symbol \name, or None."""
    name = _ALIASES.get(name, name)
    cm, uni = tables()
    greek = uni.get(name, 0)
    if bold and 0x391 <= greek <= 0x3F6:
        if name[0].isupper() and cm.get(name, ('',))[0] == 'cmr10':
            return 'cmb10', cm[name][1]
        if greek in font('STIXGeneralBolIta').cmap:
            return 'STIXGeneralBolIta', greek
    if _has(_NAMED.get(name)):
        return _NAMED[name]
    where = cm.get(name)
    if where is not None and where[0] != 'cmex10' and _has(where):
        return where
    if name in _UNICODE:
        where = find_codepoint(_UNICODE[name])
        if where is not None:
            return where
    return find_codepoint(uni[name]) if name in uni else None


@functools.lru_cache(None)
def find_char(ch, style=None):
    """
    (font, code) of a character in math (style None) or in a style: rm, bf, it,
    bi, sf, tt, cal, bb, frak, scr. None when no font has it.
    """
    if style in _ALPHABETS and ch.isascii() and ch.isalnum():
        name, upper, lower, zero = _ALPHABETS[style]
        code = _HOLES[style].get(ch)
        if code is None:
            base, first = ((zero, '0') if ch.isdigit() else
                           (upper, 'A') if ch.isupper() else (lower, 'a'))
            code = None if base is None else base + ord(ch) - ord(first)
        for n in (name, 'STIXGeneral', 'STIXGeneralItalic', 'DejaVuSans'):
            if code is not None and code in font(n).cmap:
                return n, code
    if style == 'cal' and 'A' <= ch <= 'Z':
        return 'cmsy10', ord(ch)
    if ch.isascii() and ch.isalnum():
        if style == 'bi' and ch.isdigit():
            style = 'bf'
        if style == 'it' and ch.isdigit():
            return 'STIXGeneralItalic', ord(ch)
        if style in _TEXT_FONT:
            return _TEXT_FONT[style], ord(ch)
        return ('cmmi10' if ch.isalpha() else 'cmr10'), ord(ch)
    if style == 'tt' and _has(('cmtt10', ord(ch))):
        return 'cmtt10', ord(ch)
    # punctuation and the like: cmr10 unless math has it elsewhere
    if ch in (_MATH if style is None else _ASCII):
        return (_MATH if style is None else _ASCII)[ch]
    if ch.isascii():
        name = _TEXT_FONT.get(style, 'cmr10')
        if name in ('cmmi10', 'STIXGeneralBolIta'):
            name = 'cmr10'
        return (name, ord(ch)) if _has((name, ord(ch))) else None
    return find_codepoint(ord(ch), bold=style in ('bf', 'bi'))
