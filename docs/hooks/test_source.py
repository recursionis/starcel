"""
MkDocs hook: show the source of a test function on a page.

A line of its own in a page

    ::: test Content/Scripts/test_spawn.py test_table

becomes a collapsible example holding the source of ``test_table`` as it is in
that file when the site is built, so the docs always show the code the tests
run. ``open`` after the name shows it expanded:

    ::: test Content/Scripts/ue_math/test_ga_graph.py test_triangle open

Paths are relative to the folder of mkdocs.yml. The file is only parsed, never
imported, so it doesn't need Unreal. A missing file or function stops the
build.
"""

import ast
import os
import re
import textwrap

_MARKER = re.compile(r'^::: test\s+(\S+)\s+([\w.]+)(\s+open)?\s*$', re.M)
_trees = {}


def _function(path, name):
    if path not in _trees:
        with open(path, encoding='utf-8') as f:
            source = f.read()
        _trees[path] = (source, ast.parse(source, path))
    source, tree = _trees[path]
    node = tree
    for part in name.split('.'):            # 'Class.method' works too
        for child in ast.iter_child_nodes(node):
            if (isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef,
                                   ast.ClassDef)) and child.name == part):
                node = child
                break
        else:
            raise ValueError(f'{name} not found in {path}')
    lines = source.splitlines()
    start = min([node.lineno] + [d.lineno for d in node.decorator_list])
    code = '\n'.join(lines[start - 1:node.end_lineno])
    return textwrap.dedent(code), start


def on_page_markdown(markdown, page, config, files):
    root = os.path.dirname(config.config_file_path)

    def replace(match):
        rel, name, is_open = match.group(1), match.group(2), match.group(3)
        code, line = _function(os.path.join(root, rel), name)
        repo = (config.repo_url or '').rstrip('/')
        link = f'{repo}/blob/master/{rel}#L{line}' if repo else ''
        title = f'From the tests: {name} ({rel}:{line})'
        body = textwrap.indent(f'```python\n{code}\n```', '    ')
        more = f'\n\n    [View it on GitHub]({link})' if link else ''
        return f'???{"+" if is_open else ""} example "{title}"\n\n{body}{more}\n'

    return _MARKER.sub(replace, markdown)
