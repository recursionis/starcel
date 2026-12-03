"""
compat.py - make manimgl 1.6.1 work here. Call install() before using manim.

manimgl 1.6.1 predates numpy 1.25 and mapbox_earcut 2: without this, even
Square() raises. Nothing in site-packages is changed.

    VMobject.set_points, set_data, apply_function
        compare arrays of different lengths, which numpy now refuses
    VMobject.interpolate
        the same, when the two triangulations differ; and manim's own bug that
        a gradient can end up with more rows than the two it lies between
    earclip_triangulation
        mapbox_earcut 2 wants typed arrays
    LabelledString.rgb_to_int (Text)
        256 * a uint8 no longer fits
    matplotlib.cm.get_cmap (vector fields with a matplotlib colour map)
        was removed in matplotlib 3.9
    display_during_execution
        asks for the size of a terminal that a background process hasn't got
    Tex, TexText
        typeset by ue_math.latex (as spawn_latex is), whether or not LaTeX is
        installed; actors.py extrudes their glyphs into solid 3D characters.
        mathtext_svg (matplotlib's mathtext) is no longer used for them
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import os
import re
import shutil

import numpy as np

_installed = False


def install(temp_dir: str = None) -> None:
    """Patch manim in this process. temp_dir: where it caches its SVG files."""
    global _installed
    if temp_dir is not None:
        from manimlib.utils.customization import get_customization
        os.makedirs(temp_dir, exist_ok=True)
        get_customization()['directories']['temporary_storage'] = temp_dir
    if _installed:
        return
    _installed = True
    _patch_vmobject()
    _patch_earcut()
    _patch_text()
    _patch_tex()
    _patch_letters()
    import matplotlib
    import matplotlib.cm
    if not hasattr(matplotlib.cm, 'get_cmap'):
        matplotlib.cm.get_cmap = lambda name: matplotlib.colormaps[name]


# NUMPY

def _patch_vmobject():
    from manimlib.mobject.mobject import Mobject
    from manimlib.mobject.types.vectorized_mobject import VMobject
    from manimlib.utils.iterables import resize_with_interpolation

    def refreshing(name):
        inner = getattr(VMobject, name).__wrapped__

        @functools.wraps(inner)
        def method(self, *args, **kwargs):
            old = self.get_points().copy()
            inner(self, *args, **kwargs)
            if not np.array_equal(self.get_points(), old):
                self.refresh_unit_normal()
                self.refresh_triangulation()
            return self
        setattr(VMobject, name, method)

    for name in ('set_points', 'set_data', 'apply_function'):
        refreshing(name)

    def interpolate(self, mobject1, mobject2, alpha, *args, **kwargs):
        for key in ('fill_rgba', 'stroke_rgba', 'stroke_width'):
            rows = max(len(mobject1.data[key]), len(mobject2.data[key]))
            for m in (mobject1, mobject2, self):
                if len(m.data[key]) != rows:
                    m.data[key] = np.array(
                        resize_with_interpolation(m.data[key], rows), float)
        Mobject.interpolate(self, mobject1, mobject2, alpha, *args, **kwargs)
        if self.has_fill():
            # manim keeps the triangulation where both ends share it. The
            # geometry here doesn't use it, so always ask for a new one.
            self.refresh_triangulation()
        return self
    VMobject.interpolate = interpolate


def _patch_earcut():
    import manimlib.utils.space_ops as space_ops
    original = space_ops.earcut

    def earcut(verts, rings):
        return original(np.ascontiguousarray(verts, dtype=np.float32),
                        np.asarray(rings, dtype=np.uint32))
    space_ops.earcut = earcut


def _patch_text():
    import logging
    from manimlib.mobject.svg.labelled_string import LabelledString
    from manimlib.logger import log

    def rgb_to_int(rgb):
        r, g, b = (int(c) for c in rgb)
        return (r * 256 + g) * 256 + b
    LabelledString.rgb_to_int = staticmethod(rgb_to_int)

    class NoUse(logging.Filter):
        # svgelements also yields what a <use> refers to, so nothing is lost
        def filter(self, record):
            return 'svgelements.Use' not in record.getMessage()
    log.addFilter(NoUse())


# TEX

def have_latex() -> bool:
    return bool(shutil.which('latex') and shutil.which('dvisvgm'))


def _patch_tex():
    import manimlib.mobject.svg.mtex_mobject as mtex
    import manimlib.mobject.svg.tex_mobject as tex

    @contextlib.contextmanager
    def quietly(message):
        yield
    tex.display_during_execution = mtex.display_during_execution = quietly

    # Tex and TexText are always typeset by ue_math.latex, whose glyphs
    # actors.py extrudes, as spawn_latex does: not by LaTeX, nor mathtext
    def get_file_path(self):
        return latex_svg(self.get_modified_expression(self.tex_string),
                         self.math_mode)
    tex.SingleStringTex.get_file_path = get_file_path
    if have_latex():
        return

    def no_mtex(self, content):
        raise RuntimeError('MTex needs LaTeX (latex and dvisvgm on PATH); '
                           'Tex works without it')
    mtex.MTex.get_file_path_by_content = no_mtex


EM = 10.0              # SVG units per em: Tex's SVGs are in points, at 10 pt


def latex_svg(tex: str, math_mode: bool = True) -> str:
    """Path of an SVG of *tex* typeset by ue_math.latex, one <path> per glyph
    or rule in the order of the source, as dvisvgm makes. What it can't read
    is drawn in red, as spawn_latex does."""
    from manimlib.utils.directories import get_tex_dir
    key = hashlib.sha256(f'latex3d1|{math_mode}|{tex}'.encode()).hexdigest()[:16]
    path = os.path.join(get_tex_dir(), key + '.svg')
    if not os.path.exists(path):
        paths, fills = _latex_paths(tex, math_mode)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(_svg(paths, fills))
    return path


def latex_source(tex: str, math_mode: bool = True) -> str:
    """What ue_math.latex reads for a Tex (math) or TexText (text)."""
    from ue_math.latex.parse import is_text
    if math_mode or is_text(tex):
        return tex
    return r'\\'.join(r'\text{%s}' % line for line in re.split(r'\\\\', tex))


def _latex_paths(tex, math_mode):
    """([(vertices, codes)] in points at 10 pt, y up; [fill or None])."""
    from ue_math.latex import typeset
    from ue_math.latex.layout import Box
    from ue_math.ue_math_color import linear_to_srgb
    box, _errors = typeset(latex_source(tex, math_mode), (1.0, 1.0, 1.0))
    paths, fills = [], []

    def walk(b, x, y):                          # in order, unlike Box.pieces
        for dx, dy, it in b.items:
            if isinstance(it, Box):
                walk(it, x + dx, y + dy)
                continue
            _key, contours, scale, color = it
            verts, codes = [], []
            for c in contours:
                c = (np.asarray(c, float) * scale + (x + dx, y + dy)) * EM
                if len(c) < 3:
                    continue
                verts += [c, c[:1]]
                codes += [1] + [2] * (len(c) - 1) + [79]
            if verts:
                paths.append((np.concatenate(verts), np.array(codes)))
                rgb = np.clip(linear_to_srgb(np.asarray(color, float)), 0, 1)
                fills.append(None if min(rgb) > 0.999 else
                             '#%02x%02x%02x' % tuple(int(round(v * 255)) for v in rgb))
    walk(box, 0.0, 0.0)
    return paths, fills


def mathtext_svg(tex: str, math_mode: bool = True) -> str:
    """Path of an SVG of *tex*: one <path> per glyph or rule, as dvisvgm makes."""
    from manimlib.utils.directories import get_tex_dir
    key = hashlib.sha256(f'mathtext2|{math_mode}|{tex}'.encode()).hexdigest()[:16]
    path = os.path.join(get_tex_dir(), key + '.svg')
    if path not in _LETTERS:
        letters = []
        svg = _svg(_mathtext_paths(tex, math_mode, letters))    # may raise
        _LETTERS[path] = letters
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(svg)
    return path


_BRACKETS = re.compile(r'\\left\s*(\\?.)\s*\\begin\{array\}.*\\end\{array\}'
                       r'\s*\\right\s*(\\?.)\s*$', re.S)
_OVER = re.compile(r'\{([^{}]*)\\over\b([^{}]*)\}')
_REWRITES = [(re.compile(pattern), new) for pattern, new in (
    (r'\\(display|text)style(?![a-zA-Z])', ''),
    (r'\\[dt]frac(?![a-zA-Z])', r'\\frac'),
    (r'\\(big|left|right)\.', ''),
    (r'\\text\{', r'\\mathrm{'),
    (r'\\\\', ' '),
    (r'&', ''))]


def to_mathtext(tex: str, math_mode: bool = True) -> str:
    """Rewrite what mathtext doesn't know, where there is an equivalent."""
    if not math_mode:
        return tex.replace('\\\\', ' ').strip() or r'$\ $'
    for pattern, new in _REWRITES:
        tex = pattern.sub(new, tex)
    tex = _OVER.sub(r'\\frac{\1}{\2}', tex)
    parts = re.split(r'\\over(?![a-zA-Z])', tex)
    if len(parts) == 2:
        tex = r'\frac{%s}{%s}' % tuple(parts)
    return '$' + (tex.strip() or r'\ ') + '$'


# SVG path -> what its shapes are: letters, or None for other symbols
_LETTERS = {}


def _letter(glyph_id) -> str:
    """The character of a mathtext glyph 'Font-code', for fonts coded as ASCII."""
    font, _, code = str(glyph_id).rpartition('-')
    char = chr(int(code, 16)) if int(code, 16) < 127 else ''
    plain = not font.lower().startswith(('cmsy', 'cmex'))
    return char if plain and (char.isalnum() or char in '+=()[]!,.;:/') else None


TEXT_EM = 4 / 3        # Text's SVG units per em, per point of font_size (px)


def _patch_letters():
    """Mark every glyph of Tex and Text, so actors.py makes it a solid 3D
    character from its own outline, as spawn_latex does."""
    import manimlib.mobject.svg.tex_mobject as tex
    from manimlib.mobject.svg.text_mobject import MarkupText

    def mark(mob, em):
        from ue_math.manim_render.geometry import glyph_size
        # Still at SVG size: each glyph remembers its em relative to its own
        # size, so actors.py knows how deep to make it however it's scaled
        for m in mob.family_members_with_points():
            size = glyph_size(m.get_points())
            if size > 1e-9:
                m.latex_em = em / size
                # which way its normal points while it faces the viewer (+z):
                # SVG paths turn the other way once flipped to y up
                m.latex_front = -1.0 if m.get_unit_normal()[2] < 0 else 1.0

    markup, single = MarkupText.generate_mobject, tex.SingleStringTex.generate_mobject

    def generate_text(self):
        markup(self)
        mark(self, TEXT_EM * self.font_size)

    def generate_tex(self):
        single(self)
        mark(self, EM)
    MarkupText.generate_mobject = generate_text
    tex.SingleStringTex.generate_mobject = generate_tex


def _mathtext_paths(tex, math_mode, letters=None):
    """[(vertices, codes)] in points at 10 pt, y up. letters: list to which
    the character of each is added."""
    match = _BRACKETS.search(tex)
    if match:                       # what Matrix asks for: only its brackets
        rows = max(1, tex.count('\\\\'))
        return _tall_brackets(match.group(1), match.group(2), 12.0 * rows)

    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextToPath
    ttp = TextToPath()
    prop = FontProperties(family='serif', math_fontfamily='cm')
    text = to_mathtext(tex, math_mode)
    try:
        glyphs, outlines, rules = ttp.get_glyphs_mathtext(prop, text)
    except Exception as e:
        raise ValueError(
            f'mathtext cannot draw {tex!r} (installing LaTeX would): '
            f'{str(e).strip().splitlines()[-1]}') from None
    k = 10.0 / ttp.FONT_SCALE
    out = []
    for glyph_id, x, y, size in glyphs:
        verts, codes = outlines[glyph_id]
        if len(verts):
            verts = (np.asarray(verts) * size + (x, y)) * k
            out.append((verts, np.asarray(codes)))
            if letters is not None:
                letters.append(_letter(glyph_id))
    for verts, codes in rules:
        if letters is not None:
            letters.append(None)
        out.append((np.asarray(verts) * k, np.asarray(codes)))
    return out


def _tall_brackets(left, right, height):
    """Brackets around a matrix as plain polygons."""
    w, t, gap = 2.5, 0.45, 20.0

    def poly(pts):
        return (np.array(list(pts) + [pts[0]], float),
                np.array([1] + [2] * (len(pts) - 1) + [79]))

    def square(x, s):               # s = 1 opens to the right
        return poly([(x + s*w, 0), (x, 0), (x, height), (x + s*w, height),
                     (x + s*w, height - t), (x + s*t, height - t),
                     (x + s*t, t), (x + s*w, t)])

    def bar(x, s):
        return poly([(x, 0), (x + t, 0), (x + t, height), (x, height)])

    def curved(x, s):
        a = np.linspace(-1, 1, 13)
        outer = [(x + s*w*u*u, height/2 * (1 + u)) for u in a]
        inner = [(x + s*(w*u*u + t), height/2 * (1 + u)) for u in a[::-1]]
        return poly(outer + inner)

    shapes = {'[': square, ']': square, '|': bar, '(': curved, ')': curved}
    return [shapes.get(left, square)(0.0, 1),
            shapes.get(right, square)(gap, -1)]


def _svg(paths, fills=None) -> str:
    """matplotlib path codes -> SVG, flipped to y down. fills: a colour for
    each path, or None for manim's own."""
    body = []
    for k, (verts, codes) in enumerate(paths):
        d, i = [], 0
        while i < len(codes):
            n = {1: 1, 2: 1, 3: 2, 4: 3}.get(int(codes[i]), 0)
            if n == 0:                                  # CLOSEPOLY
                d.append('Z')
                i += 1
                continue
            pts = ' '.join(f'{x:.5f},{-y:.5f}' for x, y in verts[i:i + n])
            d.append({1: 'M', 2: 'L', 3: 'Q', 4: 'C'}[int(codes[i])] + pts)
            i += n
        fill = fills[k] if fills else None
        body.append('<path d="%s"%s/>' % (' '.join(d),
                                          f' fill="{fill}"' if fill else ''))
    return ('<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg">\n'
            + '\n'.join(body) + '\n</svg>\n')
