"""
Cell references as importable names, created on first use:

    from ue_math.nd_table.cell_names import A1, B3𝒟
    t['C1'] = B3𝒟 * 2 + A1

Any column, row and layer works. cell_names.pyi lists the common ones for
autocomplete; it is written by gen_cell_stub.py.

Python NFKC-normalizes identifiers, so ``B3𝒟`` in source arrives here as
``B3D``. The trailing letters of a name are therefore always the layer.
"""

import re
import unicodedata

from .layer_letters import LAYER_LETTERS
from .ndtable import CellReference

_NAME_RE = re.compile(r'([A-Z]+)([1-9]\d*)([A-Z]*)')


def __getattr__(name):
    match = _NAME_RE.fullmatch(unicodedata.normalize('NFKC', name))
    if match is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    col, row, layer = match.groups()
    letters = ''.join(LAYER_LETTERS[ord(c) - ord('A')] for c in layer)
    ref = CellReference(f'{col}{row}{letters}')
    return globals().setdefault(match.group(0), ref)
