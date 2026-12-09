"""
verse.py - write coroutines in the Verse syntax from the slides.

Python cannot parse `race:` or `F(X:int)<suspends>:int =`, so this module
translates a `.vpy` file (Verse structure, Python expressions) into Python that
runs on unreal_coroutines. After `import unreal_coroutines.verse`, a plain
`import game` finds `game.vpy` next to the .py files.

    # game.vpy
    WaitForInput()<suspends>:int =
        Input.Await()

    F(X:int)<suspends>:int =
        Y := X + 1
        Z := WaitForInput()
        Y + Z

    Main()<suspends>:void =
        race:
            block:
                defer:
                    Print("cleanup")
                Sleep(5.0)
            Sleep(1.0)

    Input := Event()
    spawn{Main()}

Supported Verse:
    Name(Params)<suspends>:type =       function (<suspends> -> async def);
                                        the last expression is returned
    block: / sync: / race: / rush:      structured concurrency, also as values:
                                        Winner := race: ...
    branch: / spawn: / spawn{Expr}      background work
    defer:                              runs when the enclosing block exits
    X := Expr   var X:t = Expr          bind / declare
    set X = Expr   (and +=, -= ...)     reassign (handles nonlocal/global)
    loop:   for (X := 1..10):   for (Item : Items):
    true / false

Everything else is Python, passed through: if/else, while, try, imports,
`def`, `async def`, classes, comments. Expressions are Python, so compare with
`==`, not Verse's `=`.

Inside <suspends> code every call is awaited if it returns something awaitable,
as in Verse, so `Sleep(1.0)` needs no `await`.

    translate(source)            -> the Python text (to see what it became)
    exec_source(source, globals) -> run a snippet
"""

import importlib.abc
import importlib.util
import linecache
import os
import re
import sys

from . import core
from .core import (                                         # noqa: F401
    Cancelled, Event, Future, block, branch, current_task, defer, get_scheduler,
    next_tick, race, rush, sleep, spawn, sync, wait_until,
)

# the names a translated module starts with
__all__ = [
    '_r', 'Print', 'Sleep', 'Event', 'Cancelled', 'defer', 'block', 'branch',
    'spawn', 'sync', 'race', 'rush', 'sleep', 'next_tick', 'wait_until',
    'current_task', 'GetSimulationElapsedTime',
]


# --------------------------------------------------------------------------
# runtime helpers used by translated code
# --------------------------------------------------------------------------

def _r(value):
    """`await _r(x)`: wait for x if it is awaitable, else just x."""
    if hasattr(value, '__await__'):
        return value
    fut = Future()
    fut._state, fut._value = 1, value       # already done, no tick spent
    return fut


def Sleep(seconds):
    return sleep(seconds)


def GetSimulationElapsedTime():
    return get_scheduler().time


def Print(*args):
    text = ' '.join(str(a) for a in args)
    try:
        import unreal_engine as ue
    except ImportError:
        print(text)
    else:
        ue.log(text)


def prelude(namespace):
    """Give a translated module the runtime names it lacks. Names the caller
    put in its globals first (a demo's own Print, say) are kept."""
    g = globals()
    for name in __all__:
        namespace.setdefault(name, g[name])


# Verse spellings on Event
Event.Await = Event.wait
Event.Signal = Event.signal


# --------------------------------------------------------------------------
# translator
# --------------------------------------------------------------------------

class VerseSyntaxError(SyntaxError):
    pass


class _Node:
    def __init__(self, text, lineno, indent):
        self.text = text
        self.lineno = lineno
        self.indent = indent
        self.children = []


def _scan(line, state):
    """Track bracket depth and open triple-quoted strings across lines."""
    depth, quote = state
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if quote:
            if c == '\\':
                i += 2
                continue
            if line.startswith(quote, i):
                i += len(quote)
                quote = None
                continue
        elif c == '#':
            break
        elif c in '"\'':
            quote = line[i:i + 3] if line[i:i + 3] in ('"""', "'''") else c
            i += len(quote)
            continue
        elif c in '([{':
            depth += 1
        elif c in ')]}':
            depth -= 1
        i += 1
    if quote in ('"', "'"):
        quote = None                    # unterminated one-line string
    return depth, quote


def _parse(source):
    """Indentation tree of logical lines (continuations joined)."""
    raw = source.expandtabs(4).splitlines()
    root = _Node('', 0, -1)
    stack = [root]
    i = 0
    while i < len(raw):
        start, text = i, raw[i]
        state = _scan(text, (0, None))
        while (state[0] > 0 or state[1] or text.rstrip().endswith('\\')) \
                and i + 1 < len(raw):
            i += 1
            text += '\n' + raw[i]
            state = _scan(raw[i], state)
        i += 1
        stripped = text.strip()
        if not stripped or stripped.startswith('#'):
            continue
        indent = len(text) - len(text.lstrip())
        node = _Node(stripped, start + 1, indent)
        while stack[-1].indent >= indent:
            stack.pop()
        stack[-1].children.append(node)
        stack.append(node)
    return root.children


def _code_sub(text, fn):
    """Apply fn to the parts of text that are outside string literals."""
    out, i, n, last = [], 0, len(text), 0
    while i < n:
        c = text[i]
        if c == '#':
            break
        if c in '"\'':
            q = text[i:i + 3] if text[i:i + 3] in ('"""', "'''") else c
            out.append(fn(text[last:i]))
            j = i + len(q)
            while j < n and not text.startswith(q, j):
                j += 2 if text[j] == '\\' else 1
            j = min(n, j + len(q))
            out.append(text[i:j])
            i = last = j
            continue
        i += 1
    out.append(fn(text[last:i]))
    out.append(text[i:])
    return ''.join(out)


def _expr(text):
    def fix(code):
        code = re.sub(r'\btrue\b', 'True', code)
        code = re.sub(r'\bfalse\b', 'False', code)
        return re.sub(r'\bspawn\s*\{(.*)\}', r'spawn(lambda: (\1))', code)
    return _code_sub(text, fix).strip()


_FUNC = re.compile(r'^([A-Za-z_]\w*)\s*\(([^()]*)\)\s*((?:<\w+>\s*)*)'
                   r'(?::\s*([^=]+?))?\s*=(?!=)\s*(.*)$', re.S)
_STRUCT = re.compile(r'^(?:([A-Za-z_]\w*)\s*:=\s*)?'
                     r'(block|sync|race|rush|branch|spawn)\s*:$')
_BIND = re.compile(r'^([A-Za-z_]\w*)\s*:=\s*(.+)$', re.S)
_TYPED = re.compile(r'^(?:var\s+)?([A-Za-z_]\w*)\s*:\s*[\w\[\]?.]+\s*=(?!=)\s*(.+)$', re.S)
_VAR = re.compile(r'^var\s+([A-Za-z_]\w*)\s*=(?!=)\s*(.+)$', re.S)
_SET = re.compile(r'^set\s+([A-Za-z_]\w*)(.*?)\s*'
                  r'(=|\+=|-=|\*=|/=|//=|%=)(?!=)\s*(.+)$', re.S)
_ASSIGN = re.compile(r'^([A-Za-z_][\w.]*(?:\[.*\])?(?:\s*,\s*[A-Za-z_]\w*)*)\s*'
                     r'(=|\+=|-=|\*=|/=|//=|%=|\*\*=)(?!=)\s*(.+)$', re.S)
_FOR_RANGE = re.compile(r'^for\s*\(\s*([A-Za-z_]\w*)\s*:=\s*(.+?)\s*\.\.\s*(.+)\)\s*:$')
_FOR_EACH = re.compile(r'^for\s*\(\s*([A-Za-z_]\w*)\s*:\s*(.+)\)\s*:$')
_PY_BLOCK = ('if', 'elif', 'else', 'for', 'while', 'try', 'except', 'finally',
             'with', 'def', 'async', 'class')
_PY_SIMPLE = ('pass', 'break', 'continue', 'raise', 'import', 'from', 'global',
              'nonlocal', 'del', 'assert', 'yield', '@', 'await')


class _Scope:
    def __init__(self, is_async, generated, insert_at, indent, names=()):
        self.is_async = is_async
        self.generated = generated
        self.locals = set(names)
        self.decls = {}
        self.insert_at = insert_at
        self.indent = indent


class _Translator:

    def __init__(self, filename):
        self.filename = filename
        self.out = []
        self.count = 0
        self.scopes = [_Scope(False, False, 0, 0)]

    # output

    def emit(self, ind, text, lineno):
        lines = text.split('\n')
        self.out.append('    ' * ind + lines[0] + f'  # vpy:{lineno}')
        self.out.extend(lines[1:])

    def fresh(self, prefix='_v'):
        self.count += 1
        return f'{prefix}{self.count}'

    def error(self, node, msg):
        return VerseSyntaxError(msg, (self.filename, node.lineno, 1, node.text))

    # scopes

    @property
    def scope(self):
        return self.scopes[-1]

    def push(self, is_async, generated, ind, names=()):
        self.scopes.append(_Scope(is_async, generated, len(self.out), ind, names))

    def pop(self):
        sc = self.scopes.pop()
        lines = [f"{'    ' * sc.indent}{kind} {name}"
                 for name, kind in sc.decls.items()]
        self.out[sc.insert_at:sc.insert_at] = lines

    def declare(self, name):
        self.scope.locals.add(name)

    def reassign(self, name):
        """`set X`: make X refer to the enclosing binding."""
        sc = self.scope
        if name in sc.locals or len(self.scopes) == 1 or name in sc.decls:
            return
        for outer in reversed(self.scopes[1:-1]):
            if name in outer.locals:
                sc.decls[name] = 'nonlocal'
                return
        sc.decls[name] = 'global'

    def aw(self, expr):
        expr = _expr(expr)
        return f'await _r({expr})' if self.scope.is_async else expr

    # structure

    def body(self, nodes, ind, ret):
        if not nodes:
            self.emit(ind, 'pass', 0)
            return
        for i, node in enumerate(nodes):
            if node.text == 'defer:':
                self.defer(node, ind)
                self.body(nodes[i + 1:], ind + 1, ret)
                return
            self.stmt(node, ind, ret and i == len(nodes) - 1)

    def defer(self, node, ind):
        d, f = self.fresh('_defer'), self.fresh('_deferred')
        self.emit(ind, f'with defer() as {d}:', node.lineno)
        self.emit(ind + 1, f'@{d}', node.lineno)
        self.emit(ind + 1, f'def {f}():', node.lineno)
        self.push(False, True, ind + 2)
        self.body(node.children, ind + 2, False)
        self.pop()

    def helper(self, nodes, ind, lineno):
        """An `async def _vN():` running nodes, returning the last value."""
        name = self.fresh()
        self.emit(ind, f'async def {name}():', lineno)
        self.push(True, True, ind + 1)
        self.body(nodes, ind + 1, True)
        self.pop()
        return name

    def stmt(self, node, ind, ret):
        text = node.text
        word = re.match(r'[A-Za-z_]\w*', text)
        word = word.group() if word else ''

        m = _FUNC.match(text)
        if m and word not in _PY_BLOCK + _PY_SIMPLE:
            return self.function(node, m, ind)

        m = _STRUCT.match(text)
        if m:
            target, kind = m.groups()
            expr = self.structured(node, kind, ind)
            if target:
                self.declare(target)
                self.emit(ind, f'{target} = {expr}', node.lineno)
            elif ret and kind not in ('branch', 'spawn'):
                self.emit(ind, f'return {expr}', node.lineno)
            else:
                self.emit(ind, expr, node.lineno)
            return

        if text == 'loop:':
            self.emit(ind, 'while True:', node.lineno)
            return self.body(node.children, ind + 1, False)

        m = _FOR_RANGE.match(text)
        if m:
            var, lo, hi = m.groups()
            self.declare(var)
            self.emit(ind, f'for {var} in range({_expr(lo)}, ({_expr(hi)}) + 1):',
                      node.lineno)
            return self.body(node.children, ind + 1, False)
        m = _FOR_EACH.match(text)
        if m:
            var, seq = m.groups()
            self.declare(var)
            self.emit(ind, f'for {var} in {_expr(seq)}:', node.lineno)
            return self.body(node.children, ind + 1, False)

        if word in _PY_BLOCK and text.endswith(':'):
            return self.python_block(node, word, ind)

        if node.children:
            raise self.error(node, 'unexpected indented block')
        self.simple(node, ind, ret)

    def function(self, node, m, ind):
        name, params, specs, rtype, inline = m.groups()
        is_async = '<suspends>' in specs
        args, names = [], []
        for p in filter(None, (s.strip() for s in params.split(','))):
            pm = re.match(r'^\??([A-Za-z_]\w*)\s*(?::\s*[^=]+?)?\s*(?:=\s*(.+))?$', p)
            if not pm:
                raise self.error(node, f'cannot read parameter {p!r}')
            names.append(pm.group(1))
            args.append(pm.group(1) + (f'={_expr(pm.group(2))}' if pm.group(2) else ''))
        self.declare(name)
        self.emit(ind, f"{'async ' if is_async else ''}def {name}({', '.join(args)}):",
                  node.lineno)
        self.push(is_async, False, ind + 1, names)
        ret = (rtype or '').strip() != 'void'
        if inline.strip():
            inner = _Node(inline.strip(), node.lineno, node.indent)
            inner.children = node.children
            self.stmt(inner, ind + 1, ret)
        else:
            self.body(node.children, ind + 1, ret)
        self.pop()

    def structured(self, node, kind, ind):
        if kind in ('branch', 'spawn'):
            if kind == 'branch' and not self.scope.is_async:
                raise self.error(node, 'branch: needs a <suspends> context')
            return f'{kind}({self.helper(node.children, ind, node.lineno)})'
        if not self.scope.is_async:
            raise self.error(node, f'{kind}: needs a <suspends> context '
                                   f'(use spawn: at top level)')
        if kind == 'block':
            return f'await {self.helper(node.children, ind, node.lineno)}()'
        items = [self.helper([child], ind, child.lineno) for child in node.children]
        return f'await {kind}({", ".join(items)})'

    def python_block(self, node, word, ind):
        text = _expr(node.text)
        self.emit(ind, text, node.lineno)
        if word == 'def':
            self.push(False, False, ind + 1)
        elif word == 'async' and text.startswith('async def'):
            self.push(True, False, ind + 1)
        elif word == 'class':
            self.push(False, False, ind + 1)
        else:
            m = re.match(r'for\s+([\w\s,]+?)\s+in\b', text)
            if m:
                for v in m.group(1).split(','):
                    self.declare(v.strip())
            return self.body(node.children, ind + 1, False)
        self.body(node.children, ind + 1, False)
        self.pop()

    def simple(self, node, ind, ret):
        text, ln = node.text, node.lineno

        m = _SET.match(text)
        if m:
            name, sub, op, rhs = m.groups()
            self.reassign(name)
            return self.emit(ind, f'{name}{sub} {op} {self.aw(rhs)}', ln)
        for pat in (_BIND, _VAR, _TYPED):
            m = pat.match(text)
            if m:
                name, rhs = m.groups()
                self.declare(name)
                return self.emit(ind, f'{name} = {self.aw(rhs)}', ln)
        if re.match(r'(pass|break|continue)\b', text) or text[0] in '"\'@':
            return self.emit(ind, text, ln)
        if re.match(r'return\b', text):
            rest = text[6:].strip()
            return self.emit(ind, f'return {self.aw(rest)}' if rest else 'return', ln)
        if re.match(r'(raise|import|from|global|nonlocal|del|assert|yield|await)\b', text):
            return self.emit(ind, _expr(text), ln)
        m = _ASSIGN.match(text)
        if m:
            lhs, op, rhs = m.groups()
            for v in lhs.split(','):
                if re.fullmatch(r'\s*[A-Za-z_]\w*\s*', v):
                    self.declare(v.strip())
            return self.emit(ind, f'{lhs} {op} {self.aw(rhs)}', ln)
        expr = self.aw(text)
        self.emit(ind, f'return {expr}' if ret else expr, ln)


def translate(source, filename='<vpy>'):
    """Python source for a .vpy source."""
    t = _Translator(filename)
    t.emit(0, "__import__('unreal_coroutines.verse', fromlist=['_']).prelude(globals())", 0)
    t.body(_parse(source), 0, False)
    return '\n'.join(t.out) + '\n'


def compile_source(source, filename='<vpy>'):
    py = translate(source, filename)
    name = f'{filename} [translated]'
    linecache.cache[name] = (len(py), None, py.splitlines(True), name)
    return compile(py, name, 'exec')


def exec_source(source, globals_=None, filename='<vpy>'):
    """Run .vpy source; returns the namespace it ran in."""
    ns = {'__name__': '__vpy__'} if globals_ is None else globals_
    exec(compile_source(source, filename), ns)
    return ns


# --------------------------------------------------------------------------
# `import name` finds name.vpy
# --------------------------------------------------------------------------

class _Loader(importlib.abc.Loader):

    def __init__(self, path):
        self.path = path

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        module.__file__ = self.path
        with open(self.path, encoding='utf-8') as f:
            source = f.read()
        exec(compile_source(source, self.path), module.__dict__)


class _Finder(importlib.abc.MetaPathFinder):

    def find_spec(self, fullname, path, target=None):
        leaf = fullname.rpartition('.')[2]
        for d in (path or sys.path):
            f = os.path.join(d or '.', leaf + '.vpy')
            if os.path.isfile(f):
                return importlib.util.spec_from_loader(fullname, _Loader(f), origin=f)
        return None


if not any(isinstance(f, _Finder) for f in sys.meta_path):
    sys.meta_path.append(_Finder())         # after the normal .py finders
