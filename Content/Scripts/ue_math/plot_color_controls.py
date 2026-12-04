"""
plot_color_controls.py — change plot colours live, from keys or the console
===========================================================================

Keys (bound by test_spawn_all when it has an input manager):
    ]           next colormap
    [           previous colormap
    (unbound)   next colour function (default → height → radius → ...);
                C cycles the cameras now (camera_settings.py). F is free if
                you want a key for it: see bind().
    Backslash   back to the colours the plots were made with

Console (PIE):
    from ue_math.plot_color_controls import CONTROLS
    CONTROLS.set('sin(3*x)*cos(3*y)', 'plasma')   # any f(x, y, z)
    CONTROLS.set(lambda x, y, z: x + 1j*y)        # complex → domain colours
    CONTROLS.set(colormap='magma')
    CONTROLS.reset()

Register anything with a recolor(color_fn, colormap, reset) method:
MathPlotter and PyActorPlotter both have one.
"""

import ue_math.ue_math_color as umc

try:
    import unreal_engine as ue
except (ImportError, SyntaxError):      # offline
    ue = None


def _log(msg):
    ue.log(f'plot colors: {msg}') if ue else print(f'plot colors: {msg}')


class PlotColorControls:

    def __init__(self):
        self.targets = []
        self._cmap_i = None     # index into COLORMAPS, None = as authored
        self._fn_i = 0          # 0 = as authored, else COLOR_FUNCTIONS[i - 1]
        self._custom = None     # function given to set()

    def clear(self):
        """Forget every plot (they are gone after a PIE restart)."""
        self.__init__()

    def add(self, target):
        self.targets.append(target)

    # Console API

    def set(self, color_fn=None, colormap=None):
        """Apply a colour function and / or colormap to every plot."""
        if color_fn is not None:
            umc.to_color_fn(color_fn)           # raise here if it's invalid
        if colormap is not None:
            umc.check_colormap(colormap)
        if color_fn is not None:
            self._custom, self._fn_i = color_fn, 0
        if colormap is not None:
            self._cmap_i = (umc.COLORMAPS.index(colormap)
                            if colormap in umc.COLORMAPS else None)
        self._apply(color_fn, colormap)

    def reset(self):
        self._cmap_i, self._fn_i, self._custom = None, 0, None
        self._apply(reset=True)
        _log('default colours')

    # Key handlers

    def next_colormap(self, step=1):
        n = len(umc.COLORMAPS)
        if self._cmap_i is None:
            self._cmap_i = 0 if step > 0 else n - 1
        else:
            self._cmap_i = (self._cmap_i + step) % n
        self._apply(colormap=umc.COLORMAPS[self._cmap_i])
        _log(f'colormap = {umc.COLORMAPS[self._cmap_i]}')

    def previous_colormap(self):
        self.next_colormap(-1)

    def next_color_function(self):
        names = list(umc.COLOR_FUNCTIONS)
        self._custom = None
        self._fn_i = (self._fn_i + 1) % (len(names) + 1)
        cmap = None if self._cmap_i is None else umc.COLORMAPS[self._cmap_i]
        name = names[self._fn_i - 1] if self._fn_i else None
        self._apply(name, cmap, reset=True)
        _log(f'color function = {name or "default"}')

    def bind(self, input_manager):
        """Bind the keys on a HotkeyManager; ignored while typing in a Text3D."""
        for key, fn in (('RightBracket', self.next_colormap),
                        ('LeftBracket', self.previous_colormap),
                        # C cycles the cameras now (camera_settings.py).
                        # F is unused if the colour function wants a key:
                        # ('F', self.next_color_function),
                        ('Backslash', self.reset)):
            input_manager.bind_press(key, self._unless_typing(fn))
        _log('keys: [ ] colormap, \\ reset')

    @staticmethod
    def _unless_typing(fn):
        def wrapped():
            try:
                from actors.pyactor_global_click import PyActorGlobalClick
                if PyActorGlobalClick.is_any_focused():
                    return
            except Exception:
                pass
            fn()
        return wrapped

    def _apply(self, color_fn=None, colormap=None, reset=False):
        for target in list(self.targets):       # one bad plot can't stop the rest
            try:
                target.recolor(color_fn, colormap, reset=reset)
            except Exception as e:
                _log(f'recolor failed on {target!r}: {e}')


CONTROLS = PlotColorControls()
