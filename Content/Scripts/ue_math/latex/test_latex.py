r"""
test_latex.py - offline checks of the LaTeX renderer. From Content/Scripts:

    python -m unittest ue_math.latex.test_latex

Nothing in here needs Unreal.
"""

import random
import unittest

import numpy as np

from ue_math.latex import fonts, mesh, parse, typeset
from ue_math.latex.layout import RULE

GOOD = [
    r'\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}',
    r'\begin{pmatrix} a & b \\ c & d \end{pmatrix}',
    r'\begin{cases} x & \text{if } x>0 \\ -x & \text{else} \end{cases}',
    r'\begin{aligned} a &= b \\ &= c \end{aligned}', r'a &= b \\ c &= d',
    r'\left[\begin{array}{cc|c} 1&0&a\\ \hline 0&1&b\end{array}\right]',
    r'\left\langle\phi\middle|\psi\right\rangle', r'\sqrt[3]{x+1}',
    r'\overbrace{a+b}^{2}+\underbrace{c}_d+\widehat{xyz}+\overrightarrow{AB}',
    r'\mathbb{R}\mathcal{L}\mathfrak{g}\mathscr{B}\mathbf{x}\boldsymbol{\alpha}',
    r'\color{red}a+\textcolor{#00ff00}{b}', r'\boxed{E=mc^2}', r"f''^2", r'a \ne b',
    r'\xrightarrow[b]{a}', r'\sum_{\substack{i<n\\j<m}}', r'{a \over b}{n \choose k}',
    r'\big(\Big[\bigg\{\Bigg\langle', r'\operatorname*{argmax}_x', r'\lim\limits_x',
    r'\newcommand{\R}{\mathbb{R}}\newcommand{\n}[2][x]{\|#1 #2\|}\R\n{y}\n[z]{w}',
    r'\frac12\sqrt2\mathbb R', 'α+β≤∞∑', r'\text{a $x^2$ b}', r'\hspace{1em}\!',
    'Let $x\\in\\mathbb{R}$.\n$$x^2$$\nEnd \\textbf{b} \\LaTeX', r'50\% \& \#',
    r'\hat{i}\vec{v}\dddot{x}\bar{\alpha}', r'\phantom{x}\smash{y}\rule{1em}{2pt}',
]


def box(source):
    b, errors = typeset(source)
    assert not errors, (source, errors)
    return b


class Parsing(unittest.TestCase):

    def test_good(self):
        for s in GOOD:
            with self.subTest(s):
                b, errors = typeset(s)
                self.assertEqual(errors, [])
                m = mesh.build(b)
                self.assertTrue(len(m.triangles) or 'phantom' in s or 'hspace' in s)
                for a in m[:2] + m[3:]:
                    self.assertTrue(np.isfinite(a).all())

    def test_every_prefix(self):
        """What is there while it is being typed."""
        for s in GOOD:
            for i in range(len(s)):
                with self.subTest(s[:i]):
                    typeset(s[:i])

    def test_garbage(self):
        rnd = random.Random(1)
        bits = ['{', '}', '^', '_', '&', '\\\\', '\\frac', '\\left(', '\\right)',
                '\\begin{matrix}', '\\end{matrix}', '\\sqrt[', ']', 'x', "'", '$',
                '\\text{', '\\color', '\\def\\a{\\a}', '\\a', '\\', '%', '\n',
                '\\newcommand{\\b}[1]{#1#1}', '\\b', '\\over', '\\limits', '\\not',
                '\\hat', '\\substack', '\\middle', '\\begin', '\\[', '\\(', '#',
                '\\hspace', '\\mathbb', '中']
        for _ in range(1500):
            s = ' '.join(rnd.choice(bits) for _ in range(rnd.randrange(1, 9)))
            with self.subTest(s):
                typeset(s)

    def test_errors(self):
        for s, what in ((r'\frac{a}{', 'missing }'), (r'\foo', r'\foo'),
                        (r'\left( x', r'missing \right'), ('a}', 'unexpected }'),
                        (r'\begin{matrix}a', r'missing \end{matrix}'),
                        ('x^1^2', 'double superscript'),
                        (r'\color{nope}x', 'unknown color nope'),
                        (r'\def\a{\a}\a', 'without end')):
            with self.subTest(s):
                self.assertIn(what, ' '.join(typeset(s)[1]))

    def test_deep(self):
        for s in ('{' * 500, r'\frac{' * 300, r'\left(' * 300, r'\text{' * 200,
                  'x^{' * 300):
            self.assertTrue(typeset(s)[1])

    def test_colors(self):
        self.assertEqual(parse.parse_color('#ff0000'), (1, 0, 0))
        self.assertEqual(parse.parse_color('0, 0.5, 1'), (0, .5, 1))
        self.assertIsNone(parse.parse_color('nope'))
        b = box(r'\textcolor{red}{x}y')
        self.assertEqual(sorted(p.color for p in b.pieces()), [(1, 0, 0), (1, 1, 1)])

    def test_text_or_math(self):
        self.assertFalse(parse.is_text(r'\text{a $x$ b}'))
        self.assertFalse(parse.is_text(r'50\$'))
        self.assertFalse(parse.is_text(r'a \\[2pt] b'))
        self.assertTrue(parse.is_text('a $x$'))


class Layout(unittest.TestCase):

    def test_spacing(self):
        """Binary operators get space, signs don't."""
        self.assertGreater(box('a-b').w, box('{a}{-}{b}').w + .4)
        self.assertAlmostEqual(box('-b').w, box('{-}b').w)

    def test_scripts(self):
        b = box('x^2_3')
        one = {p.key[1]: p for p in b.pieces()}
        self.assertGreater(one[ord('2')].y, .3)
        self.assertLess(one[ord('3')].y, -.1)
        self.assertAlmostEqual(one[ord('2')].scale, .7)
        self.assertAlmostEqual(box('x^{2^2}').pieces() and
                               min(p.scale for p in box('x^{2^2}').pieces()), .5)

    def test_delimiters_grow(self):
        last = 0
        for rows in range(1, 9):
            inner = r'\begin{matrix}' + r'\\'.join('x' * rows) + r'\end{matrix}'
            tall = box(inner)
            b = box(r'\left(' + inner + r'\right)')
            ink = [f for f in b.pieces() if f.key and f.key[0] in ('cmex10', 'cmr10')]
            h = max(fonts.bounds(p.contours)[3] - fonts.bounds(p.contours)[1]
                    for p in ink) * ink[0].scale
            self.assertGreaterEqual(h, .85 * (tall.h + tall.d) - .4)
            self.assertGreaterEqual(h, last)
            last = h

    def test_aligned(self):
        b = box(r'a &= b \\ cccc &= d')
        eq = [p.x for p in b.pieces() if p.key == ('cmr10', ord('='))]
        self.assertEqual(len(eq), 2)
        self.assertAlmostEqual(eq[0], eq[1])

    def test_fraction(self):
        b = box(r'\frac{a}{b}')
        bar = [p for p in b.pieces() if p.key is None]
        self.assertEqual(len(bar), 1)
        _, y0, _, y1 = fonts.bounds(bar[0].contours)
        self.assertAlmostEqual(y1 - y0, RULE)

    def test_root_is_one_piece(self):
        b = box(r'\sqrt{x+y}')
        sign = [p for p in b.pieces() if p.key is None]
        self.assertEqual(len(sign), 1)
        x0, _, x1, _ = fonts.bounds(sign[0].contours)
        self.assertGreater(x1 - x0, box('x+y').w)


class Solids(unittest.TestCase):

    def check(self, v, n, t):
        a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
        cross = np.cross(b - a, c - a)
        size = np.linalg.norm(cross, axis=1)
        keep = size > 1e-7
        face = cross[keep] / size[keep][:, None]
        # faces look the way their normals do
        dots = (face[:, None] * n[t[keep]]).sum(2)
        self.assertGreater((dots > .2).mean(), .995)
        return (a * cross).sum() / 6

    def test_closed(self):
        """The volume inside is the same wherever it is measured from."""
        for where in (('cmr10', ord('O')), ('cmmi10', ord('x')), ('cmr10', ord('8')),
                      ('cmex10', 0x58), ('cmsy10', 0x31), ('STIXGeneral', 0x211D)):
            contours, _, _ = fonts.outline(*where)
            v, n, t, part = mesh.solid(contours, .18, .01)
            volume = self.check(v, n, t)
            flat = sum(mesh.area(r) for p in mesh.polygons(contours) for r in p)
            self.assertLess(abs(volume / (flat * .18) - 1), .1, where)
            for by in ((9, 0, 0), (0, 9, 0), (0, 0, 9)):
                self.assertAlmostEqual(self.check(v + by, n, t), volume, 5)

    def test_depth(self):
        for source in (r'x^{y^z}', r'\frac{a}{b}', r'\sqrt{x}'):
            m = mesh.build(box(source), depth=.3)
            self.assertAlmostEqual(m.vertices[:, 0].min(), 0)
            self.assertAlmostEqual(m.vertices[:, 0].max(), .3)
            # small pieces are as deep as the others
            self.assertGreater((m.vertices[:, 0] > .29).sum(), 20)

    def test_faces_the_viewer(self):
        m = mesh.build(box('x'))
        front = m.vertices[:, 0] < 1e-6
        self.assertLess(m.normals[front][:, 0].min(), -.99)
        # Unreal: the visible side is the one cross() points away from
        a, b, c = (m.vertices[m.triangles[:, i]] for i in range(3))
        cross = np.cross(b - a, c - a)
        dots = (cross * m.normals[m.triangles[:, 0]]).sum(1)
        self.assertGreater((dots <= 1e-9).mean(), .99)

    def test_holes(self):
        self.assertEqual([len(r) for r in mesh.polygons(
            fonts.outline('cmr10', ord('8'))[0])], [3])
        self.assertEqual([len(r) for r in mesh.polygons(
            fonts.outline('cmr10', ord('='))[0])], [1, 1])

    def test_every_symbol(self):
        cm, uni = fonts.tables()
        for name in sorted(set(cm) | set(uni)):
            where = fonts.find_symbol(name)
            if where is None or not name.isalpha():
                continue
            with self.subTest(name):
                contours, adv, _ = fonts.outline(*where)
                mesh.solid(contours, .18, .01)


if __name__ == '__main__':
    unittest.main()
