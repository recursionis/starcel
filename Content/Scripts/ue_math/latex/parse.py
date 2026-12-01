r"""
parse.py - LaTeX source -> tree

parse(source) reads math. Source with $ or \( or \[ outside math is read as
text with math in it, a line per line. Reading never fails, so that a formula
can be shown while it is being typed: open groups are closed at the end, missing
arguments are shown as a box, unknown commands in red.
"""

from __future__ import annotations

import re

from ue_math.latex import fonts


class Node:
    """kind says what it is, see layout.py for what attributes each has."""

    def __init__(self, kind, **args):
        self.kind = kind
        self.__dict__.update(args)

    def __repr__(self):
        return '%s(%s)' % (self.kind, ', '.join(
            f'{k}={v!r}' for k, v in self.__dict__.items() if k != 'kind'))


def empty():
    return Node('list', items=[])


def words(text):
    return frozenset(text.split())


BIN = words(r'''+ - * pm mp times div ast star circ bullet cdot cap cup uplus
    sqcap sqcup vee wedge lor land setminus wr diamond bigtriangleup
    bigtriangledown triangleleft triangleright lhd rhd unlhd unrhd oplus ominus
    otimes oslash odot bigcirc dagger ddagger dag ddag amalg ltimes rtimes
    leftthreetimes rightthreetimes smallsetminus Cup Cap doublecup doublecap
    curlyvee curlywedge barwedge veebar doublebarwedge boxplus boxminus boxtimes
    boxdot circleddash circledast circledcirc dotplus intercal divideontimes
    centerdot merge cdotp minus''')
REL = words(r'''= < > : leq le geq ge neq ne equiv prec succ sim simeq approx
    cong preceq succeq ll gg asymp subset supset subseteq supseteq sqsubset
    sqsupset sqsubseteq sqsupseteq in ni owns notin vdash dashv models perp mid
    parallel bowtie Join smile frown propto doteq doteqdot leqq geqq leqslant
    geqslant lesssim gtrsim lessapprox gtrapprox lll ggg llless gggtr lessgtr
    gtrless lesseqgtr gtreqless lesseqqgtr gtreqqless eqslantless eqslantgtr
    lessdot gtrdot approxeq backsim backsimeq subseteqq supseteqq Subset Supset
    preccurlyeq succcurlyeq precsim succsim precapprox succapprox vDash Vdash
    Vvdash nvdash nvDash nVdash nVDash trianglelefteq trianglerighteq
    vartriangleleft vartriangleright ntriangleleft ntriangleright
    ntrianglelefteq ntrianglerighteq between pitchfork varpropto therefore
    because risingdotseq fallingdotseq coloneqq eqqcolon coloneq eqcolon circeq
    eqcirc triangleq bumpeq Bumpeq nless ngtr nleq ngeq lneqq gneqq lnsim gnsim
    lnapprox gnapprox nprec nsucc precnsim succnsim precnapprox succnapprox nsim
    ncong nmid nparallel nsubseteq nsupseteq subsetneq supsetneq subsetneqq
    supsetneqq questeq stareq measeq eqdef wedgeq veeeq
    to gets iff implies impliedby leftarrow rightarrow uparrow downarrow
    leftrightarrow updownarrow Leftarrow Rightarrow Uparrow Downarrow
    Leftrightarrow Updownarrow longleftarrow longrightarrow longleftrightarrow
    Longleftarrow Longrightarrow Longleftrightarrow mapsto longmapsto
    hookleftarrow hookrightarrow leftharpoonup leftharpoondown rightharpoonup
    rightharpoondown rightleftharpoons leftrightharpoons nearrow searrow swarrow
    nwarrow leadsto dashleftarrow dashrightarrow leftleftarrows
    rightrightarrows leftrightarrows rightleftarrows Lleftarrow Rrightarrow
    twoheadleftarrow twoheadrightarrow leftarrowtail rightarrowtail
    looparrowleft looparrowright curvearrowleft curvearrowright
    circlearrowleft circlearrowright Lsh Rsh upuparrows downdownarrows
    upharpoonleft upharpoonright restriction downharpoonleft downharpoonright
    multimap leftrightsquigarrow rightsquigarrow nleftarrow nrightarrow
    nLeftarrow nRightarrow nleftrightarrow nLeftrightarrow mapsfrom''')
OPEN = words('( [ lbrace lbrack langle lfloor lceil lvert lVert ulcorner '
             'llcorner lgroup')
CLOSE = words(') ] rbrace rbrack rangle rfloor rceil rvert rVert urcorner '
              'lrcorner rgroup ! ?')
PUNCT = words(', ; colon ldotp')
INNER = words('ldots cdots vdots ddots dots dotsc dotsb dotsm dotsi dotso adots')

# cmex10 codes: (inside text, displayed)
BIG_OPS = {
    'sum': (0x50, 0x58), 'prod': (0x51, 0x59), 'int': (0x52, 0x5A),
    'bigcup': (0x53, 0x5B), 'bigcap': (0x54, 0x5C), 'biguplus': (0x55, 0x5D),
    'bigwedge': (0x56, 0x5E), 'bigvee': (0x57, 0x5F), 'coprod': (0x60, 0x61),
    'bigsqcup': (0x46, 0x47), 'oint': (0x48, 0x49), 'bigodot': (0x4A, 0x4B),
    'bigoplus': (0x4C, 0x4D), 'bigotimes': (0x4E, 0x4F),
}
INTEGRALS = words('int oint iint iiint iiiint oiint oiiint')
_REPEATED = {'iint': 2, 'iiint': 3, 'iiiint': 4}
UNICODE_OPS = {'∑': 'sum', '∏': 'prod', '∫': 'int', '∬': 'iint',
               '∭': 'iiint', '∮': 'oint', '∐': 'coprod',
               '≠': 'neq', '∉': 'notin'}
FUNCTIONS = words('''arccos arcsin arctan arg cos cosh cot coth csc deg dim exp
    hom ker lg ln log sec sin sinh tan tanh arccot arcsec arccsc sech csch sgn
    tr erf''')
LIMIT_FUNCTIONS = words('det gcd inf lim liminf limsup max min Pr sup argmax '
                        'argmin injlim projlim')
_FUNCTION_TEXT = {'liminf': 'lim inf', 'limsup': 'lim sup', 'argmax': 'arg max',
                  'argmin': 'arg min', 'injlim': 'inj lim', 'projlim': 'proj lim'}
SPACES = {',': 3, 'thinspace': 3, ':': 4, '>': 4, 'medspace': 4, ';': 5,
          'thickspace': 5, '!': -3, 'negthinspace': -3, 'negmedspace': -4,
          'negthickspace': -5, 'quad': 18, 'qquad': 36, 'enspace': 9, 'enskip': 9,
          ' ': 6, '\n': 6, '\t': 6, 'space': 6, 'nobreakspace': 6}
ACCENTS = {'hat': ('cmr10', 0x5E), 'check': ('cmr10', 0x2219),
           'tilde': ('cmr10', 0x7E), 'acute': ('cmr10', 0xB6),
           'grave': ('cmr10', 0xB5), 'dot': ('cmr10', 0x5F),
           'ddot': ('cmr10', 0xC4), 'breve': ('cmr10', 0xB8),
           'bar': ('cmr10', 0xB9), 'vec': ('cmmi10', 0x7E),
           'mathring': ('cmr10', 0xBA), 'dddot': ('cmr10', 0x5F),
           'ddddot': ('cmr10', 0x5F)}
TEXT_ACCENTS = {'^': 'hat', "'": 'acute', '`': 'grave', '"': 'ddot', '~': 'tilde',
                '=': 'bar', '.': 'dot', 'u': 'breve', 'v': 'check', 'r': 'mathring'}
OVER = words('widehat widetilde overline overbrace overrightarrow overleftarrow '
             'overleftrightarrow underline underbrace underrightarrow '
             'underleftarrow underleftrightarrow')
MATH_FONTS = {'mathrm': 'rm', 'mathbf': 'bf', 'mathit': 'it', 'mathsf': 'sf',
              'mathtt': 'tt', 'mathbb': 'bb', 'mathcal': 'cal', 'mathscr': 'scr',
              'mathfrak': 'frak', 'boldsymbol': 'bi', 'bm': 'bi', 'bold': 'bf',
              'Bbb': 'bb', 'mathnormal': None, 'mathbfit': 'bi', 'pmb': 'bi'}
TEXT_FONTS = {'text': 'rm', 'textrm': 'rm', 'textbf': 'bf', 'textit': 'it',
              'textsf': 'sf', 'texttt': 'tt', 'mbox': 'rm', 'hbox': 'rm',
              'textnormal': 'rm', 'emph': 'it', 'textup': 'rm', 'textmd': 'rm'}
SWITCHES = {'rm': 'rm', 'bf': 'bf', 'it': 'it', 'sf': 'sf', 'tt': 'tt',
            'cal': 'cal', 'frak': 'frak', 'bfseries': 'bf', 'itshape': 'it',
            'rmfamily': 'rm', 'sffamily': 'sf', 'ttfamily': 'tt'}
SIZES = {'tiny': .5, 'scriptsize': .7, 'footnotesize': .8, 'small': .9,
         'normalsize': 1., 'large': 1.2, 'Large': 1.44, 'LARGE': 1.728,
         'huge': 2.074, 'Huge': 2.488}
STYLES = {'displaystyle': 0, 'textstyle': 1, 'scriptstyle': 2,
          'scriptscriptstyle': 3}
BIG_DELIMITERS = {p + s: (i, c) for i, p in
                  enumerate(('big', 'Big', 'bigg', 'Bigg'))
                  for s, c in (('', 'ord'), ('l', 'open'), ('r', 'close'),
                               ('m', 'rel'))}
DELIMITERS = {'(': '(', ')': ')', '[': '[', ']': ']', '|': 'vert', '/': '/',
              '<': 'langle', '>': 'rangle', '.': None}
_DELIMITER_NAMES = {'{': 'lbrace', '}': 'rbrace', '|': 'Vert', 'lbrack': '[',
                    'rbrack': ']', 'lvert': 'vert', 'rvert': 'vert',
                    'lVert': 'Vert', 'rVert': 'Vert', 'vert': 'vert',
                    'Vert': 'Vert', 'lgroup': '(', 'rgroup': ')',
                    'lparen': '(', 'rparen': ')'}
_DELIMITER_SELF = words('langle rangle lfloor rfloor lceil rceil lbrace rbrace '
                        'backslash uparrow downarrow updownarrow Uparrow '
                        'Downarrow Updownarrow ulcorner urcorner llcorner lrcorner')
MATRICES = {'matrix': (None, None), 'pmatrix': ('(', ')'), 'bmatrix': ('[', ']'),
            'Bmatrix': ('lbrace', 'rbrace'), 'vmatrix': ('vert', 'vert'),
            'Vmatrix': ('Vert', 'Vert'), 'smallmatrix': (None, None)}
ALIGNED = words('align aligned split alignat alignedat eqnarray flalign')
GATHERED = words('gather gathered equation displaymath math multline')
COLORS = {
    'black': (0, 0, 0), 'white': (255, 255, 255), 'red': (255, 0, 0),
    'green': (0, 200, 0), 'blue': (40, 90, 255), 'cyan': (0, 255, 255),
    'magenta': (255, 0, 255), 'yellow': (255, 255, 0), 'gray': (128, 128, 128),
    'grey': (128, 128, 128), 'darkgray': (64, 64, 64),
    'lightgray': (191, 191, 191), 'orange': (255, 128, 0),
    'purple': (191, 0, 64), 'violet': (128, 0, 128), 'brown': (191, 128, 64),
    'pink': (255, 191, 191), 'lime': (191, 255, 0), 'olive': (128, 128, 0),
    'teal': (0, 128, 128), 'gold': (255, 215, 0), 'crimson': (220, 20, 60),
    'skyblue': (86, 180, 233), 'navy': (0, 0, 128), 'salmon': (250, 128, 114),
}
IGNORED = words('nonumber notag protect relax allowbreak nobreak noindent '
                'centering hfill strut mathstrut limits nolimits displaylimits '
                '- /')
# Tokens that end whatever they are in
_ENDS = ('}', '&', '\\\\', '\\cr', '\\right', '\\end', '\\middle')
MAX_EXPANSIONS = 500
MAX_DEPTH = 40


def parse_color(text):
    """sRGB 0..1 of a colour name, #hex, or 'r,g,b' (0..1 or 0..255), or None."""
    t = text.strip()
    c = COLORS.get(t.lower())
    if c is not None:
        return tuple(v / 255.0 for v in c)
    m = re.fullmatch(r'#?([0-9a-fA-F]{6})', t)
    if m:
        return tuple(int(m.group(1)[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    m = re.fullmatch(r'#([0-9a-fA-F]{3})', t)
    if m:
        return tuple(int(v * 2, 16) / 255.0 for v in m.group(1))
    try:
        rgb = [float(v) for v in t.split(',')]
    except ValueError:
        return None
    if len(rgb) != 3:
        return None
    if max(rgb) > 1:
        rgb = [v / 255.0 for v in rgb]
    return tuple(min(1.0, max(0.0, v)) for v in rgb)


def is_text(source):
    r"""Whether source is text with math in it: has $, \( or \[ outside \text."""
    s = re.sub(r'\\\\|\\\$', '', source)
    prev = None
    while prev != s:                    # $ in \text{..} is math in text in math
        prev = s
        s = re.sub(r'\\(text\w*|mbox|hbox)\s*\{[^{}]*\}', '', s)
    return bool(re.search(r'\$|\\\(|\\\[', s))


_TOKEN = re.compile(r'\\([a-zA-Z]+\*?|.|\n|$)')


class Parser:
    def __init__(self, source):
        self.s, self.i = source, 0
        self.errors = []
        self.macros = {}
        self.expansions = 0
        self.depth = 0
        self.open = 0           # groups, \left and environments we are in

    def error(self, text):
        if text not in self.errors:
            self.errors.append(text)

    # READING

    def space(self):
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == '%':
                end = self.s.find('\n', self.i)
                self.i = len(self.s) if end < 0 else end + 1
            elif c.isspace():
                self.i += 1
            else:
                return

    def token_at(self, i):
        """(token, where it ends): a character, \\name, or '' at the end."""
        if i >= len(self.s):
            return '', i
        if self.s[i] != '\\':
            return self.s[i], i + 1
        tok = _TOKEN.match(self.s, i).group(0)
        # only these have a starred form
        if len(tok) > 2 and tok[-1] == '*' and tok[1:-1] not in (
                'operatorname', 'hspace', 'tag', 'newcommand', 'renewcommand'):
            tok = tok[:-1]
        return tok, i + len(tok)

    def peek(self):
        self.space()
        return self.token_at(self.i)[0]

    def next(self):
        self.space()
        tok, self.i = self.token_at(self.i)
        return tok

    def raw_group(self):
        """The source of {...}, or of one token."""
        self.space()
        if self.i >= len(self.s):
            self.error('missing argument')
            return ''
        if self.s[self.i] != '{':
            return self.next()
        level, start = 0, self.i + 1
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == '\\':
                self.i += 1
            elif c == '{':
                level += 1
            elif c == '}':
                level -= 1
                if level == 0:
                    self.i += 1
                    return self.s[start:self.i - 1]
            self.i += 1
        self.i = len(self.s)
        self.error('missing }')
        return self.s[start:]

    def raw_optional(self):
        """The source of [...], or None."""
        if self.peek() != '[':
            return None
        start, level, j = self.i + 1, 0, self.i + 1
        while j < len(self.s):
            c = self.s[j]
            if c == '\\':
                j += 1
            elif c == '{':
                level += 1
            elif c == '}':
                level -= 1
            elif c == ']' and level == 0:
                self.i = j + 1
                return self.s[start:j]
            j += 1
        return None

    def sub(self, source, text=False, font='rm'):
        """Parse source apart from the rest, with the same macros."""
        if self.depth >= MAX_DEPTH:
            self.error('too deeply nested')
            return empty()
        p = Parser(source)
        p.macros, p.depth = self.macros, self.depth + 1
        p.expansions = self.expansions
        out = p.text(font) if text else p.top()
        self.expansions = p.expansions
        for e in p.errors:
            self.error(e)
        return out

    def argument(self):
        """A group or a single thing, as a Node."""
        tok = self.peek()
        if tok[1:] in self.macros and tok[:1] == '\\':
            self.next()
            self.expand(tok[1:], group=True)
            tok = self.peek()
        if tok == '{':
            self.next()
            return self.group()
        if tok in ('', '^', '_') + _ENDS:
            self.error('missing argument')
            return Node('missing')
        return self.nucleus() or empty()

    def group(self):
        """What follows a {, up to its }."""
        self.open += 1
        body = self.list(('}',))
        self.open -= 1
        if self.peek() == '}':
            self.next()
        else:
            self.error('missing }')
        return body

    # MATH

    def top(self):
        r"""Everything, with \\ and & if there are any."""
        rows, lines = self.rows()
        if len(rows) == 1 and len(rows[0]) == 1:
            return rows[0][0]
        aligned = any(len(r) > 1 for r in rows)
        return Node('array', rows=rows, columns='' if aligned else 'c',
                    form='aligned' if aligned else 'gathered', left=None,
                    right=None, lines=lines)

    def rows(self):
        """Cells separated by & and \\\\. Returns (rows, the rows with a line
        above them)."""
        rows, lines, row = [], [], []
        while True:
            while self.peek() in ('\\hline', '\\toprule', '\\midrule',
                                  '\\bottomrule'):
                self.next()
                lines.append(len(rows))
            row.append(self.list(('&', '\\\\', '\\cr')))
            tok = self.peek()
            if tok == '&':
                self.next()
                continue
            rows.append(row)
            row = []
            if tok not in ('\\\\', '\\cr'):
                break
            self.next()
            if self.s[self.i:self.i + 1] == '[':        # \\[2pt]
                self.raw_optional()
        last = rows[-1]
        if len(rows) > 1 and len(last) == 1 and not last[0].items:
            rows.pop()
        return rows, lines

    def list(self, stop):
        """A Node of everything up to a token in stop, which isn't read."""
        items = []
        if self.depth >= MAX_DEPTH:
            self.error('too deeply nested')
            self.i = len(self.s)
        self.depth += 1
        while True:
            tok = self.peek()
            if tok == '' or tok in stop:
                break
            if tok in _ENDS:
                if self.open:           # ends something around this
                    break
                self.next()
                self.error('unexpected ' + tok)
                continue
            if tok in ('\\over', '\\atop', '\\choose'):
                self.next()
                choose = tok == '\\choose'
                items = [Node('frac', top=Node('list', items=items),
                              bottom=self.list(stop), style=None,
                              rule=tok == '\\over', left='(' if choose else None,
                              right=')' if choose else None, continued=False)]
                break
            name = tok[1:]
            if tok[0] == '\\' and name not in self.macros and (
                    name in SWITCHES or name in SIZES or name in STYLES
                    or name == 'color'):
                self.next()
                items.append(self.switch(name, stop))
                break
            n = self.atom()
            if n is not None:
                items.append(n)
        self.depth -= 1
        return Node('list', items=items)

    def switch(self, name, stop):
        r"""\bf, \large, \color{..}: for the rest of the group."""
        if name == 'color':
            self.raw_optional()
            color = self.color()
            return Node('color', color=color, body=self.list(stop))
        body = self.list(stop)
        if name in STYLES:
            return Node('style', style=STYLES[name], body=body)
        if name in SIZES:
            return Node('size', size=SIZES[name], body=body)
        return Node('font', font=SWITCHES[name], body=body)

    def color(self):
        raw = self.raw_group()
        c = parse_color(raw)
        if c is None:
            self.error('unknown color ' + raw)
        return c

    def atom(self):
        """A nucleus with its scripts."""
        tok = self.peek()
        base = empty() if tok in ('^', '_', "'") else self.nucleus()
        if base is None:
            return None
        sup = sub = limits = None
        while True:
            tok = self.peek()
            if tok in ("'", '\u2019'):
                prime = []
                while self.peek() in ("'", '\u2019'):
                    self.next()
                    prime.append(Node('sym', name='prime', cls='ord'))
                if self.peek() == '^':
                    self.next()
                    prime.append(self.argument())
                sup = Node('list', items=([sup] if sup else []) + prime)
            elif tok == '^':
                self.next()
                arg = self.argument()
                if sup is not None:
                    self.error('double superscript')
                    arg = Node('list', items=[sup, arg])
                sup = arg
            elif tok == '_':
                self.next()
                arg = self.argument()
                if sub is not None:
                    self.error('double subscript')
                    arg = Node('list', items=[sub, arg])
                sub = arg
            elif tok in ('\\limits', '\\nolimits', '\\displaylimits'):
                self.next()
                limits = {'\\limits': True, '\\nolimits': False}.get(tok)
            else:
                break
        if limits is not None and base.kind in ('bigop', 'function', 'opgroup'):
            base.limits = limits
            base.always = limits
        if sup is None and sub is None:
            return base
        return Node('script', base=base, sup=sup, sub=sub)

    @staticmethod
    def char_class(c):
        return ('bin' if c in BIN else 'rel' if c in REL else 'open' if c in OPEN
                else 'close' if c in CLOSE else 'punct' if c in PUNCT else
                'inner' if c in INNER else 'ord')

    def nucleus(self):
        while True:
            tok = self.next()
            if tok[:1] != '\\' or tok[1:] not in self.macros:
                break
            if not self.expand(tok[1:]):
                return Node('unknown', text=tok)
            if self.peek() in ('', '^', '_') + _ENDS:
                return empty()
        if tok in ('', '$'):
            return None
        if tok[0] == '\\':
            return self.command(tok[1:])
        if tok == '{':
            return Node('group', body=self.group())
        if tok == '~':
            return Node('space', mu=6)
        if tok in UNICODE_OPS:
            return self.command(UNICODE_OPS[tok])
        if fonts.find_char(tok) is None:
            self.error('no glyph for ' + tok)
            return Node('missing')
        return Node('char', ch=tok, cls=self.char_class(tok) if tok.isascii()
                    else _unicode_class(ord(tok)))

    def command(self, name):
        if name in SPACES:
            return Node('space', mu=SPACES[name])
        if name in IGNORED or name == '':
            return empty()
        if name in BIG_OPS or name in INTEGRALS:
            return Node('bigop', name='int' if name in _REPEATED else name,
                        times=_REPEATED.get(name, 1),
                        limits=name not in INTEGRALS, always=False)
        if name in FUNCTIONS or name in LIMIT_FUNCTIONS:
            return Node('function', text=_FUNCTION_TEXT.get(name, name),
                        limits=name in LIMIT_FUNCTIONS, always=False)
        if name in ACCENTS:
            return Node('accent', name=name, base=self.argument())
        if name in OVER:
            return Node('over', name=name, base=self.argument())
        if name in MATH_FONTS:
            return Node('font', font=MATH_FONTS[name], body=self.argument())
        if name in TEXT_FONTS:
            return Node('group', body=self.sub(self.raw_group(), True,
                                               TEXT_FONTS[name]))
        if name in BIG_DELIMITERS:
            size, cls = BIG_DELIMITERS[name]
            return Node('bigdelim', size=size, cls=cls, delim=self.delimiter())
        method = getattr(self, 'cmd_' + name.rstrip('*'), None)
        if method is not None:
            return method() if name[-1] != '*' else method(star=True)
        if name in ('{', '}', '|'):
            return Node('sym', name={'{': 'lbrace', '}': 'rbrace',
                                     '|': 'Vert'}[name],
                        cls={'{': 'open', '}': 'close', '|': 'ord'}[name])
        if name in ('%', '#', '&', '$', '_'):
            return Node('char', ch=name, cls='ord')
        if name in TEXT_ACCENTS and not name.isalpha():
            return Node('accent', name=TEXT_ACCENTS[name], base=self.argument())
        if name in ('LaTeX', 'TeX'):
            return Node('logo', name=name)
        if name in ('neq', 'ne'):
            return Node('not', base=Node('char', ch='=', cls='rel'))
        if name == 'notin':
            return Node('not', base=Node('sym', name='in', cls='rel'))
        if fonts.find_symbol(name) is not None:
            return Node('sym', name=name, cls=self.char_class(name))
        self.error('unknown command \\' + name)
        return Node('unknown', text='\\' + name)

    def delimiter(self):
        tok = self.next()
        if tok in DELIMITERS:
            return DELIMITERS[tok]
        if tok[:1] == '\\':
            name = tok[1:]
            if name in _DELIMITER_NAMES:
                return _DELIMITER_NAMES[name]
            if name in _DELIMITER_SELF:
                return name
        self.error('not a delimiter: ' + (tok or 'end of source'))
        self.i -= len(tok)
        return None

    def cmd_left(self):
        left, parts = self.delimiter(), []
        self.open += 1
        while True:
            parts.append(self.list(('\\right', '\\middle')))
            if self.peek() != '\\middle':
                break
            self.next()
            parts.append(Node('middle', delim=self.delimiter()))
        self.open -= 1
        right = None
        if self.peek() == '\\right':
            self.next()
            right = self.delimiter()
        else:
            self.error('missing \\right')
        return Node('left', left=left, right=right, parts=parts)

    def _fraction(self, style=None, rule=True, left=None, right=None,
                  continued=False):
        top = self.argument()
        return Node('frac', top=top, bottom=self.argument(), style=style,
                    rule=rule, left=left, right=right, continued=continued)

    def cmd_frac(self): return self._fraction()
    def cmd_dfrac(self): return self._fraction(0)
    def cmd_tfrac(self): return self._fraction(1)
    def cmd_binom(self): return self._fraction(None, False, '(', ')')
    def cmd_dbinom(self): return self._fraction(0, False, '(', ')')
    def cmd_tbinom(self): return self._fraction(1, False, '(', ')')

    def cmd_cfrac(self):
        self.raw_optional()
        return self._fraction(0, continued=True)

    def cmd_sqrt(self):
        root = self.raw_optional()
        root = None if root is None else self.sub(root)
        return Node('sqrt', root=root, body=self.argument())

    def cmd_not(self): return Node('not', base=self.argument())

    def cmd_operatorname(self, star=False):
        return Node('function', text=self.raw_group(), limits=star, always=False)

    def cmd_mathop(self):
        return Node('opgroup', body=self.argument(), limits=True, always=False)

    def _class(self, cls): return Node('class', cls=cls, body=self.argument())
    def cmd_mathbin(self): return self._class('bin')
    def cmd_mathrel(self): return self._class('rel')
    def cmd_mathord(self): return self._class('ord')
    def cmd_mathopen(self): return self._class('open')
    def cmd_mathclose(self): return self._class('close')
    def cmd_mathpunct(self): return self._class('punct')
    def cmd_mathinner(self): return self._class('inner')

    def cmd_textcolor(self):
        self.raw_optional()
        color = self.color()
        return Node('color', color=color, body=self.argument())

    def _phantom(self, w, h):
        return Node('phantom', body=self.argument(), w=w, h=h)

    def cmd_phantom(self): return self._phantom(1, 1)
    def cmd_hphantom(self): return self._phantom(1, 0)
    def cmd_vphantom(self): return self._phantom(0, 1)
    def cmd_smash(self): return Node('smash', body=self.argument())
    def cmd_boxed(self): return Node('boxed', body=self.argument())
    def cmd_fbox(self): return Node('boxed', body=self.sub(self.raw_group(), True))

    def cmd_overset(self):
        over = self.argument()
        return Node('stack', over=over, under=None, base=self.argument())

    cmd_stackrel = cmd_overset

    def cmd_underset(self):
        under = self.argument()
        return Node('stack', over=None, under=under, base=self.argument())

    def cmd_substack(self):
        rows = self.sub(self.raw_group())
        if rows.kind == 'array':
            rows.form = 'substack'
        return rows

    def _arrow(self, name):
        under = self.raw_optional()
        under = None if under is None else self.sub(under)
        return Node('xarrow', name=name, under=under, over=self.argument())

    def cmd_xrightarrow(self): return self._arrow('rightarrow')
    def cmd_xleftarrow(self): return self._arrow('leftarrow')
    def cmd_xleftrightarrow(self): return self._arrow('leftrightarrow')
    def cmd_xRightarrow(self): return self._arrow('Rightarrow')
    def cmd_xLeftarrow(self): return self._arrow('Leftarrow')

    def cmd_bmod(self):
        return Node('class', cls='bin', body=self.sub('mod', True))

    def cmd_mod(self):
        return Node('list', items=[Node('space', mu=12), self.sub('mod', True),
                                   Node('space', mu=6), self.argument()])

    def cmd_pmod(self):
        arg = self.argument()
        return Node('list', items=[
            Node('space', mu=12), Node('char', ch='(', cls='open'),
            self.sub('mod', True), Node('space', mu=6), arg,
            Node('char', ch=')', cls='close')])

    def cmd_hspace(self, star=False):
        return Node('space', mu=18 * self.length(self.raw_group()))

    cmd_mspace = cmd_hspace

    def length(self, raw):
        m = re.match(r'\s*(-?\d*\.?\d+)\s*([a-z]+)', raw)
        unit = {'em': 1, 'ex': .43, 'pt': .1, 'mu': 1 / 18., 'cm': 2.85,
                'mm': .285, 'in': 7.2, 'px': .075}.get(m.group(2)) if m else None
        if unit is None:
            self.error('not a length: ' + raw)
            return 0.0
        return float(m.group(1)) * unit

    def cmd_rule(self):
        self.raw_optional()
        w = self.length(self.raw_group())
        return Node('rule', w=w, h=self.length(self.raw_group()))

    def cmd_label(self):
        self.raw_group()
        return empty()

    def cmd_tag(self, star=False):
        raw = self.raw_group()
        return Node('list', items=[
            Node('space', mu=36),
            self.sub(raw if star else '(' + raw + ')', True)])

    def cmd_begin(self):
        name = self.raw_group().strip()
        base = name.rstrip('*')
        columns = 'c'
        if base in ('array', 'alignat', 'alignedat', 'tabular'):
            columns = self.raw_group()
        elif self.s[self.i:self.i + 1] == '[':
            self.raw_optional()
        form, left, right = 'array', None, None
        if base in MATRICES:
            form = 'small' if base == 'smallmatrix' else 'matrix'
            left, right = MATRICES[base]
        elif base in ALIGNED:
            form, columns = 'aligned', ''
        elif base in GATHERED:
            form = 'gathered'
        elif base in ('cases', 'dcases', 'rcases'):
            form, columns = ('dcases' if base == 'dcases' else 'cases'), 'l'
            left, right = ((None, 'rbrace') if base == 'rcases'
                           else ('lbrace', None))
        elif base not in ('array', 'tabular'):
            self.error('unknown environment ' + name)
        self.open += 1
        rows, lines = self.rows()
        self.open -= 1
        if self.peek() == '\\end':
            self.next()
            end = self.raw_group().strip()
            if end != name:
                self.error(f'\\begin{{{name}}} ended by \\end{{{end}}}')
        else:
            self.error(f'missing \\end{{{name}}}')
        return Node('array', rows=rows, columns=columns, form=form, left=left,
                    right=right, lines=lines)

    # MACROS

    def cmd_newcommand(self, star=False):
        name = self.raw_group().strip().lstrip('\\')
        n = (self.raw_optional() or '').strip()
        default = self.raw_optional()
        self.macros[name] = (int(n) if n.isdigit() else 0, default,
                             self.raw_group())
        return empty()

    cmd_renewcommand = cmd_providecommand = cmd_newcommand

    def cmd_DeclareMathOperator(self):
        name = self.raw_group().strip().lstrip('\\')
        self.macros[name] = (0, None, r'\operatorname{%s}' % self.raw_group())
        return empty()

    def cmd_def(self):
        name = self.next().lstrip('\\')
        end = self.s.find('{', self.i)
        end = len(self.s) if end < 0 else end
        count = self.s[self.i:end].count('#')
        self.i = end
        self.macros[name] = (count, None, self.raw_group())
        return empty()

    def expand(self, name, group=False):
        """Put a macro's body where the macro was. False if that goes on forever."""
        count, default, body = self.macros[name]
        self.expansions += 1
        if self.expansions > MAX_EXPANSIONS or len(self.s) > 100000:
            self.error('macro expands without end: \\' + name)
            return False
        args = []
        if default is not None and count:
            opt = self.raw_optional()
            args.append(default if opt is None else opt)
        while len(args) < count:
            args.append(self.raw_group())
        out = re.sub(r'#([1-9])', lambda m: args[int(m.group(1)) - 1]
                     if int(m.group(1)) <= len(args) else '', body)
        if group:
            out = '{' + out + '}'
        elif (re.search(r'\\[a-zA-Z]+$', out)
                and self.s[self.i:self.i + 1].isalpha()):
            out += ' '          # a command must not run into the next letter
        self.s = self.s[:self.i] + out + self.s[self.i:]
        return True

    # TEXT

    def text(self, font='rm'):
        """Text with math in it. Lines stay lines."""
        rows, items, run = [], [], []

        def flush():
            if run:
                items.append(Node('text', text=''.join(run), font=font))
                run.clear()

        def new_row():
            flush()
            rows.append(Node('list', items=list(items)))
            items.clear()

        while self.i < len(self.s):
            tok, end = self.token_at(self.i)
            name = tok[1:]
            if tok == '%':
                stop = self.s.find('\n', self.i)
                self.i = len(self.s) if stop < 0 else stop
            elif tok in ('$', '\\(', '\\['):
                flush()
                close = {'\\(': '\\)', '\\[': '\\]'}.get(tok, '$')
                if self.s.startswith('$$', self.i):
                    close, end = '$$', self.i + 2
                stop = self._find_close(close, end)
                body = Node('style', style=1 if close in ('$', '\\)') else 0,
                            body=self.sub(self.s[end:stop]))
                self.i = min(len(self.s), stop + len(close))
                if close in ('$', '\\)'):
                    items.append(Node('group', body=body))
                    continue
                if any(n.kind != 'text' or n.text.strip() for n in items):
                    new_row()
                items.clear()
                rows.append(Node('display', body=body))
                self.i = re.compile(r'[ \t]*\n?').match(self.s, self.i).end()
            elif tok in ('\n', '\\\\', '\\newline', '\\par'):
                self.i = end
                if tok != '\n':
                    self.i = re.compile(r'[ \t]*\n?').match(self.s, end).end()
                new_row()
            elif tok == '{':
                flush()
                items.append(self.sub(self.raw_group(), True, font))
            elif tok == '}':
                self.i = end
                self.error('unexpected }')
            elif tok[0] != '\\':
                run.append('\u00a0' if tok == '~' else tok)
                self.i = end
            elif name in ('#', '$', '%', '&', '_', '{', '}'):
                run.append(name)
                self.i = end
            else:
                self.i = end
                flush()
                n = self.text_command(name, font)
                if n is not None:
                    items.append(n)
        if items or run or not rows:
            new_row()
        if len(rows) == 1 and rows[0].kind != 'display':
            return rows[0]
        return Node('lines', rows=rows)

    def _find_close(self, close, start):
        stop = start
        while True:
            stop = self.s.find(close, stop)
            if stop < 0:
                self.error('missing ' + close)
                return len(self.s)
            if close[0] != '$' or self.s[stop - 1] != '\\':
                return stop
            stop += 1

    def text_command(self, name, font):
        if name in self.macros:
            self.expand(name)
            return None
        if name in TEXT_FONTS:
            style = 'rm' if name == 'emph' and font == 'it' else TEXT_FONTS[name]
            return self.sub(self.raw_group(), True, style)
        if name in TEXT_ACCENTS and (not name.isalpha() or self.peek() == '{'):
            return Node('accent', name=TEXT_ACCENTS[name],
                        base=self.sub(self.raw_group(), True, font))
        if name in SPACES:
            return Node('space', mu=SPACES[name])
        if name == 'textcolor':
            color = self.color()
            return Node('color', color=color,
                        body=self.sub(self.raw_group(), True, font))
        if name in SWITCHES or name in SIZES or name == 'color':
            color = self.color() if name == 'color' else None
            self._eat_space()
            rest = self.sub(self.s[self.i:], True, SWITCHES.get(name, font))
            self.i = len(self.s)
            if name == 'color':
                return Node('color', color=color, body=rest)
            return (Node('size', size=SIZES[name], body=rest)
                    if name in SIZES else rest)
        if name in ('title', 'section', 'subsection'):
            return Node('size', size=1.2 if name == 'subsection' else 1.44,
                        body=self.sub(self.raw_group(), True, 'bf'))
        if name == 'begin':
            return Node('group', body=Node('style', style=0,
                                           body=self.cmd_begin()))
        if name == 'textbackslash':
            self._eat_space()
            return Node('text', text='\\', font=font)
        n = self.command(name)
        if name.isalpha() and n is not None and n.kind in ('sym', 'logo', 'list'):
            self._eat_space()
        return n

    def _eat_space(self):
        while self.i < len(self.s) and self.s[self.i] in ' \t':
            self.i += 1


_CLASSES = {}


def _unicode_class(code):
    if not _CLASSES:
        for name, c in fonts.tables()[1].items():
            cls = Parser.char_class(name)
            if cls != 'ord':
                _CLASSES.setdefault(c, cls)
    if code in _CLASSES:
        return _CLASSES[code]
    return 'rel' if 0x2190 <= code <= 0x21FF or 0x27F0 <= code <= 0x27FF else 'ord'


def parse(source):
    """(Node, [errors]) of LaTeX source."""
    source = source.replace('\r\n', '\n').replace('\r', '\n').strip()
    p = Parser(source)
    tree = p.text() if is_text(source) else p.top()
    return tree, p.errors
