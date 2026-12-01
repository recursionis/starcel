"""
ue_math_color.py — colour math for ue_math_plotter (pure numpy, no UE imports)
==============================================================================

Colour spaces
    LINEAR  linear-light RGB 0..1. What M_Color's 'Color' parameter, glTF
            baseColorFactor and every plotter color=(r,g,b,a) tuple use.
    SRGB    gamma-encoded RGB 0..1. What images / textures store.

Main entry points
    colormap(name)(t)            t in 0..1          -> LINEAR (..., 3)
    map_scalars(values, ...)     any real values    -> LINEAR (..., 3)
    complex_to_linear(w)         domain colouring   -> LINEAR (..., 3)
    evaluate(fn, args)           colour function    -> values
    colors_from_values(values)   those values       -> LINEAR (N, 3)
    to_color_fn('sin(x)*y')      string             -> callable
    COLORMAPS / COLOR_FUNCTIONS  names usable from the plotter

Gradients are interpolated in OKLab (Björn Ottosson) so equal steps look
equally large. Colours outside the sRGB gamut are brought inside by reducing
chroma, which keeps lightness and hue; clipping RGB would not.
"""

from __future__ import annotations

import math
from typing import Callable, Dict, Optional, Sequence, Tuple, Union

import numpy as np

NAN_COLOR = (0.18, 0.18, 0.18)      # linear grey for undefined values
TAU = 2.0 * math.pi


# SRGB <-> LINEAR <-> OKLAB

def linear_to_srgb(c) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=float), 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def srgb_to_linear(c) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=float), 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hex_to_linear(h: str) -> Tuple[float, float, float]:
    h = h.lstrip('#')
    if len(h) != 6:
        raise ValueError(f"expected '#rrggbb', got {h!r}")
    return tuple(float(v) for v in
                 srgb_to_linear([int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]))


_LMS_TO_RGB = np.array([[ 4.0767416621, -3.3077115913,  0.2309699292],
                        [-1.2684380046,  2.6097574011, -0.3413193965],
                        [-0.0041960863, -0.7034186147,  1.7076147010]])
_LAB_TO_LMS = np.array([[1.0,  0.3963377774,  0.2158037573],
                        [1.0, -0.1055613458, -0.0638541728],
                        [1.0, -0.0894841775, -1.2914855480]])
_RGB_TO_LMS = np.linalg.inv(_LMS_TO_RGB)
_LMS_TO_LAB = np.linalg.inv(_LAB_TO_LMS)


def oklab_to_linear(lab) -> np.ndarray:
    """(..., 3) OKLab -> LINEAR. Not clipped: may fall outside 0..1."""
    return ((np.asarray(lab, dtype=float) @ _LAB_TO_LMS.T) ** 3) @ _LMS_TO_RGB.T


def linear_to_oklab(rgb) -> np.ndarray:
    return np.cbrt(np.asarray(rgb, dtype=float) @ _RGB_TO_LMS.T) @ _LMS_TO_LAB.T


# Largest in-gamut chroma on a (lightness, hue) grid, built on first use.
_N_L, _N_H = 129, 360
_max_chroma = None


def _chroma_table() -> np.ndarray:
    global _max_chroma
    if _max_chroma is None:
        L = np.linspace(0, 1, _N_L)[:, None]
        h = (np.arange(_N_H) * TAU / _N_H)[None, :]
        L, h = np.broadcast_arrays(L, h)
        lo, hi = np.zeros(L.shape), np.full(L.shape, 0.4)
        for _ in range(16):
            mid = (lo + hi) / 2
            rgb = oklab_to_linear(
                np.stack([L, mid * np.cos(h), mid * np.sin(h)], axis=-1))
            ok = ((rgb >= -1e-6) & (rgb <= 1 + 1e-6)).all(axis=-1)
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        _max_chroma = lo
    return _max_chroma


def oklch_to_linear(L, C, hue) -> np.ndarray:
    """OKLCh (hue in radians) -> LINEAR, chroma reduced to fit sRGB."""
    L, C, hue = np.broadcast_arrays(np.asarray(L, float), np.asarray(C, float),
                                    np.asarray(hue, float))
    table = _chroma_table()
    fl = np.clip(L, 0, 1) * (_N_L - 1)
    fh = (hue / TAU % 1.0) * _N_H
    l0 = np.minimum(fl.astype(int), _N_L - 2)
    h0 = fh.astype(int) % _N_H
    h1 = (h0 + 1) % _N_H
    a, b = fl - l0, fh - np.floor(fh)
    limit = ((1-a)*(1-b)*table[l0, h0] + (1-a)*b*table[l0, h1]
             + a*(1-b)*table[l0+1, h0] + a*b*table[l0+1, h1])
    C = np.minimum(C, limit)
    rgb = oklab_to_linear(np.stack([L, C * np.cos(hue), C * np.sin(hue)], -1))
    return np.clip(rgb, 0.0, 1.0)


# COLORMAPS

_STOPS: Dict[str, str] = {
    'viridis':  '440154 482878 3e4989 31688e 26828e 1f9e89 35b779 6ece58 b5de2b fde725',
    'plasma':   '0d0887 46039f 7201a8 9c179e bd3786 d8576b ed7953 fb9f3a fdca26 f0f921',
    'inferno':  '000004 1b0c41 4a0c6b 781c6d a52c60 cf4446 ed6925 fb9b06 f7d13d fcffa4',
    'magma':    '000004 180f3d 440f76 721f81 9e2f7f cd4071 f1605d fd9668 feca8d fcfdbf',
    'coolwarm': '3b4cc0 7b9ff9 c0d4f5 dddddd f2cbb7 ee8468 b40426',
    'gray':     '080808 f7f7f7',
}
CYCLIC = ('phase',)             # wraps around: t=0 and t=1 are the same colour
COLORMAPS = tuple(_STOPS) + CYCLIC
_LUT_N = 256
_luts: Dict[str, np.ndarray] = {}

ColormapLike = Union[str, Sequence[str], Callable]


def _gradient_lut(stops: Sequence[str]) -> np.ndarray:
    lab = linear_to_oklab([hex_to_linear(s) for s in stops])
    t = np.linspace(0, 1, _LUT_N)
    pos = np.linspace(0, 1, len(stops))
    lut = np.stack([np.interp(t, pos, lab[:, k]) for k in range(3)], axis=-1)
    return np.clip(oklab_to_linear(lut), 0.0, 1.0)


def check_colormap(cmap: ColormapLike) -> ColormapLike:
    """Return *cmap* unchanged, or raise ValueError naming the valid ones."""
    if isinstance(cmap, str) and cmap not in COLORMAPS:
        raise ValueError(f"unknown colormap '{cmap}'. "
                         f"Use one of: {', '.join(COLORMAPS)}")
    return cmap


def colormap(cmap: ColormapLike) -> Callable[[np.ndarray], np.ndarray]:
    """Name, list of '#rrggbb' stops, or callable -> f(t in 0..1) -> LINEAR."""
    if callable(cmap):
        return cmap
    if isinstance(cmap, str):
        check_colormap(cmap)
        if cmap == 'phase':
            return lambda t: oklch_to_linear(0.75, 0.12, np.asarray(t) * TAU)
        if cmap not in _luts:
            _luts[cmap] = _gradient_lut(_STOPS[cmap].split())
        lut = _luts[cmap]
    else:
        lut = _gradient_lut(list(cmap))

    def apply(t):
        f = np.clip(np.asarray(t, dtype=float), 0, 1) * (_LUT_N - 1)
        i = np.minimum(f.astype(int), _LUT_N - 2)
        w = (f - i)[..., None]
        return lut[i] * (1 - w) + lut[i + 1] * w
    return apply


# SCALARS -> COLOURS

SCALES = ('linear', 'log', 'atan')


def normalize(values, vmin=None, vmax=None, scale: str = 'linear') -> np.ndarray:
    """
    Map values to 0..1 (NaN stays NaN, +-inf goes to the ends).

    scale='linear'  vmin..vmax (default: the finite min..max)
    scale='log'     same, on log10; values <= 0 become NaN
    scale='atan'    0.5 + atan(v / s) / pi, where s is vmax or the median |v|.
                    Keeps detail next to poles that would flatten 'linear'.
    """
    if scale not in SCALES:
        raise ValueError(f"unknown scale '{scale}'. Use one of: {', '.join(SCALES)}")
    v = np.array(values, dtype=float)
    if scale == 'atan':
        mags = np.abs(v[np.isfinite(v) & (v != 0)])
        s = float(vmax) if vmax else (float(np.median(mags)) if len(mags) else 1.0)
        return 0.5 + np.arctan(v / s) / math.pi
    if scale == 'log':
        with np.errstate(divide='ignore', invalid='ignore'):
            v = np.where(v > 0, np.log10(v), np.nan)
        vmin = math.log10(vmin) if vmin else None
        vmax = math.log10(vmax) if vmax else None
    finite = v[np.isfinite(v)]
    lo = float(vmin) if vmin is not None else (float(finite.min()) if len(finite) else 0.0)
    hi = float(vmax) if vmax is not None else (float(finite.max()) if len(finite) else 1.0)
    span = hi - lo
    if abs(span) <= 1e-12 * max(1.0, abs(lo), abs(hi)):
        return np.where(np.isnan(v), np.nan, 0.5)      # constant: mid colour
    return np.clip((v - lo) / span, 0.0, 1.0)


def map_scalars(values, cmap: ColormapLike = 'viridis', vmin=None, vmax=None,
                scale: str = 'linear') -> np.ndarray:
    """
    Real values -> LINEAR (..., 3). NaN -> NAN_COLOR.

    A cyclic colormap with the default linear scale and no vmin/vmax treats
    values as angles in radians: one turn of the colormap per 2*pi.
    """
    if isinstance(cmap, str) and cmap in CYCLIC and scale == 'linear' \
            and vmin is None and vmax is None:
        v = np.asarray(values, dtype=float)
        t = np.where(np.isfinite(v), v, np.nan) / TAU % 1.0
    else:
        t = normalize(values, vmin, vmax, scale)
    bad = np.isnan(t)
    rgb = np.array(colormap(cmap)(np.where(bad, 0.0, t)))
    rgb[bad] = NAN_COLOR
    return rgb


def complex_to_linear(w, dot_radius: float = 1.0, chroma: float = 0.14) -> np.ndarray:
    """
    Domain colouring. Hue = arg(w) (positive reals red), lightness = |w|:
    zeros dark, poles light. |w| = dot_radius sits half way.
    """
    w = np.asarray(w, dtype=complex)
    bad = np.isnan(w.real) | np.isnan(w.imag)
    w = np.where(bad, 0, w)
    with np.errstate(over='ignore', invalid='ignore'):
        am = 2.0 * np.arctan(np.abs(w) / dot_radius) / math.pi
        hue = np.angle(w) + math.radians(29.0)
    rgb = np.array(oklch_to_linear(0.22 + 0.74 * am, chroma, hue))
    rgb[bad] = NAN_COLOR
    return rgb


# COLOUR FUNCTIONS

def evaluate(fn: Callable, args: Sequence) -> np.ndarray:
    """
    fn over equally long 1-D arrays: one vectorised call if fn supports it,
    otherwise point by point. A pole (ZeroDivisionError) gives inf, any other
    error NaN. Result: (N,) real / complex, or (N, 3) when fn returns r,g,b.
    """
    args = [np.asarray(a) for a in args]
    n = len(args[0])
    if n > 4:           # so an (r,g,b) result can't be mistaken for (N,)
        with np.errstate(all='ignore'):
            try:
                out = fn(*args)
                if isinstance(out, (tuple, list)) and len(out) == 3:
                    out = np.stack([np.broadcast_to(c, (n,)) for c in out], -1)
                out = np.asarray(out)
                if out.dtype.kind in 'biufc' and out.shape in ((n,), (n, 3)):
                    return out
            except Exception:
                pass

    rows, kinds = [], set()
    for vals in zip(*[a.tolist() for a in args]):
        try:
            r = fn(*vals)
            if isinstance(r, (tuple, list, np.ndarray)):
                r = tuple(float(c) for c in r[:3])
                kinds.add('rgb')
            elif isinstance(r, (complex, np.complexfloating)):
                kinds.add('complex')
            else:
                r = float(r)
        except (ZeroDivisionError, OverflowError):
            r = math.inf
        except Exception:
            r = math.nan
        rows.append(r)
    if 'rgb' in kinds:
        return np.array([r if isinstance(r, tuple) else (math.nan,) * 3
                         for r in rows], dtype=float)
    return np.array(rows, dtype=complex if 'complex' in kinds else float)


def colors_from_values(values, cmap: ColormapLike = 'viridis',
                       vmin=None, vmax=None, scale: str = 'linear') -> np.ndarray:
    """(N,) real -> colormap, (N,) complex -> domain colour, (N,3) -> as is."""
    values = np.asarray(values)
    if values.ndim == 2:
        out = np.array(values, dtype=float)
        out[~np.isfinite(out).all(axis=1)] = NAN_COLOR
        return np.clip(out, 0.0, 1.0)
    if np.iscomplexobj(values):
        return complex_to_linear(values)
    return map_scalars(values, cmap, vmin, vmax, scale)


_EXPR_NAMES = {_n: getattr(np, _n) for _n in (
    'sin cos tan sinh cosh tanh sqrt exp log log10 abs floor sign minimum '
    'maximum where hypot real imag angle pi e').split()}
_EXPR_NAMES.update(asin=np.arcsin, acos=np.arccos, atan=np.arctan,
                   atan2=np.arctan2, pow=np.power, min=np.minimum,
                   max=np.maximum, i=1j, j=1j)


def to_color_fn(f, variables: Sequence[str] = ('x', 'y', 'z')) -> Callable:
    """Callable, COLOR_FUNCTIONS name, or expression string -> callable."""
    if callable(f):
        return f
    if f in COLOR_FUNCTIONS:
        return COLOR_FUNCTIONS[f][0]
    code = compile(f, '<color>', 'eval')
    # Attribute names land in co_names too, so this also rejects 'x.__class__'.
    unknown = set(code.co_names) - set(_EXPR_NAMES) - set(variables)
    if unknown:
        raise ValueError(f"unknown name(s) in color expression: {sorted(unknown)}")

    def fn(*args):
        ns = dict(_EXPR_NAMES)
        ns.update(zip(variables, args))
        return eval(code, {'__builtins__': {}}, ns)
    fn.__name__ = f
    return fn


# name -> (f(x, y, z) on math-space positions, colormap that suits it or None)
COLOR_FUNCTIONS: Dict[str, Tuple[Callable, Optional[str]]] = {
    'height':  (lambda x, y, z: z, None),
    'radius':  (lambda x, y, z: np.sqrt(x*x + y*y), None),
    'angle':   (lambda x, y, z: np.arctan2(y, x), 'phase'),
    'bands':   (lambda x, y, z: np.sin(6.0 * z), 'coolwarm'),
    'checker': (lambda x, y, z: np.sin(3.0 * x) * np.sin(3.0 * y), 'coolwarm'),
    'complex': (lambda x, y, z: x + 1j * y, None),
}
