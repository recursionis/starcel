"""
kingdon_fix.py - make ``mv.e13 = x`` work (kingdon 2.1.1)

kingdon's MultiVector.__setattr__ uses a blade's binary key as the index into the
list of stored values, so assigning a coefficient raises IndexError, or silently
writes another coefficient, unless the multivector is full and in binary order. It
also ignores the sign of swapped blades (mv.e31) that reading mv.e31 respects.

Importing this module replaces the method. It lives here rather than in
site-packages so that reinstalling kingdon, or another machine, keeps the fix. It
does nothing once kingdon itself behaves.
"""

import re

from kingdon import Algebra
from kingdon.multivector import MultiVector

_BLADE = re.compile(r'^e[0-9a-fA-Z]*$')          # as in kingdon
_IMMUTABLE = ('The keys of a MultiVector are immutable, '
              'please create a new MultiVector.')


def _setattr(self, name, value):
    if not _BLADE.match(name):
        return object.__setattr__(self, name, value)
    blade, swaps = self.algebra._blade2canon(name)
    key = self.algebra.canon2bin.get(blade)
    if key is None or key not in self.keys():
        raise TypeError(_IMMUTABLE)
    self._values[self.keys().index(key)] = -value if swaps % 2 else value


def _works() -> bool:
    """Does the installed kingdon assign and read back correctly?"""
    try:
        mv = Algebra(3).bivector([1, 2, 3])      # e12 e13 e23
        mv.e13 = 5
        mv.e32 = 7
        return list(mv.values()) == [1, 5, -7]
    except Exception:
        return False


if not _works():
    MultiVector.__setattr__ = _setattr
