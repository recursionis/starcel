"""Click, type and scroll into BP_WebBrowser pages.

One PyActorWebBrowserInput per world (spawned by ``register``) hosts a
WidgetInteractionComponent that follows the mouse, so it is the "virtual
mouse and keyboard" every BP_WebBrowser in the world shares.

Focus works like a text cell:
  - LMB on a browser focuses it AND clicks the page under the mouse.
  - While focused the browser holds the keyboard (PyActorGlobalClick's
    keyboard owner), so the drone stops flying / turning, keys typed go to
    the page (via PyActorText3D's buffered Raw Input reader, see
    ``BrowserKeyboard.on_vk``), and the mouse wheel scrolls the page
    (PyPawnDrone calls ``wheel``).
  - LMB anywhere else, Esc, or Alt+Tab drops the focus.

Shortcuts while focused: Ctrl+A/C/X/V/Z/Y, Ctrl+R or F5 reload,
Alt+Left / Alt+Right back / forward.

    from actors import pyactor_web_browser_input as web_input
    web_input.register(browser_actor)   # done by ue_spawn.spawn_web_browser
    web_input.focus(browser_actor)      # focus from code
    web_input.unfocus()
"""
import json
import sys
from urllib.parse import unquote

import unreal_engine as ue

WIDGET_COMPONENT = '3DWidget'      # WidgetComponent in BP_WebBrowser
BROWSER_WIDGET = 'WebBrowser_44'   # WebBrowser widget in W_WebBrowser
INTERACTION_COMPONENT = 'WebInteraction'
INTERACTION_DISTANCE = 1000000.0   # cm; WidgetInteractionComponent default is 500
SOURCE_MOUSE = 1                   # EWidgetInteractionSource::Mouse
WHEEL_STEP = 1.0                   # ScrollWheel delta per wheel notch
COPY_TIMEOUT = 1.0                 # seconds to wait for the page's copy reply
_CLIP_TAG = 'STARCEL_CLIP:'

# Win32 VK -> UE key name, for keys that are not characters.
VK_TO_UE_KEY = {
    0x08: 'BackSpace', 0x09: 'Tab', 0x0D: 'Enter',
    0x21: 'PageUp', 0x22: 'PageDown', 0x23: 'End', 0x24: 'Home',
    0x25: 'Left', 0x26: 'Up', 0x27: 'Right', 0x28: 'Down',
    0x2E: 'Delete',
}

# UnrealEnginePython reloads this module when the actor spawns, and the
# interpreter outlives PIE: shared state lives in module globals that a
# reload keeps.
_STATE = globals().get('_STATE') or {
    'browsers': [],        # registered BP_WebBrowser actors
    'focused': None,       # the browser that has the keyboard
    'input_actor': None,   # the PyActorWebBrowserInput actor
    'keyboard': None,      # BrowserKeyboard (PyActorGlobalClick keyboard owner)
    'pointer_down': False, # LMB pressed into a page, not released yet
    'copy': None,          # (browser, seconds left) while a copy is pending
}


# -- helpers ---------------------------------------------------------------

def _alive(actor):
    if actor is None:
        return False
    try:
        actor.get_name()
        return True
    except Exception:
        return False


def _same(a, b):
    try:
        return a is b or (a is not None and b is not None and a == b)
    except Exception:
        return False


def _global_click():
    from actors.pyactor_global_click import PyActorGlobalClick
    return PyActorGlobalClick


def _interaction():
    """The WidgetInteractionComponent, or None."""
    actor = _STATE['input_actor']
    if not _alive(actor):
        return None
    try:
        return actor.get_actor_component(INTERACTION_COMPONENT)
    except Exception:
        return None


def browser_widget(actor):
    """The UMG WebBrowser inside a BP_WebBrowser, or None until the
    WidgetComponent has created its user widget."""
    try:
        comp = actor.get_actor_component(WIDGET_COMPONENT)
        user_widget = comp.GetUserWidgetObject() if comp is not None else None
        if user_widget is None:
            return None
    except Exception:
        return None
    # GetWidgetFromName returns None through UnrealEnginePython, so read
    # the widget's variable (Is Variable is on), then scan the widget tree.
    for get in (lambda: user_widget.get_property(BROWSER_WIDGET),
                lambda: user_widget.GetWidgetFromName(BROWSER_WIDGET),
                lambda: _find_web_browser(user_widget)):
        try:
            widget = get()
            if widget is not None:
                return widget
        except Exception:
            pass
    return None


def _find_web_browser(user_widget):
    """First WebBrowser widget in *user_widget*'s widget tree."""
    tree = user_widget.get_property('WidgetTree')
    if tree is None:
        return None
    root = tree.get_property('RootWidget')
    stack = [root] if root is not None else []
    while stack:
        w = stack.pop()
        try:
            if w.get_class().get_name() == 'WebBrowser':
                return w
        except Exception:
            continue
        try:
            slots = w.get_property('Slots') or []   # panel widgets only
        except Exception:
            slots = []
        for s in slots:
            try:
                child = s.get_property('Content')
            except Exception:
                child = None
            if child is not None:
                stack.append(child)
    return None


def run_js(actor, script):
    """Run *script* in *actor*'s page. Returns True if it was sent."""
    browser = browser_widget(actor)
    if browser is None:
        return False
    try:
        browser.ExecuteJavascript(script)
        return True
    except Exception as e:
        ue.log_warning(f'web browser: ExecuteJavascript failed: {e}')
        return False


def _press_key(name):
    wic = _interaction()
    if wic is None:
        return
    try:
        wic.call(f'PressAndReleaseKey {name}')
    except Exception as e:
        ue.log_warning(f'web browser: key {name} failed: {e}')


def _send_text(text):
    wic = _interaction()
    if wic is None or not text:
        return
    try:
        wic.SendKeyChar(text, False)
    except Exception as e:
        ue.log_warning(f'web browser: typing failed: {e}')


def _pointer(press):
    wic = _interaction()
    if wic is None:
        return
    try:
        wic.call(('PressPointerKey' if press else 'ReleasePointerKey')
                 + ' LeftMouseButton')
    except Exception as e:
        ue.log_warning(f'web browser: click failed: {e}')


def _prune():
    _STATE['browsers'] = [b for b in _STATE['browsers'] if _alive(b)]
    if _STATE['focused'] is not None and not _alive(_STATE['focused']):
        _STATE['focused'] = None
        _release_keyboard()
    if not _alive(_STATE['input_actor']):
        _STATE['input_actor'] = None
        _STATE['pointer_down'] = False


# -- registration ----------------------------------------------------------

def register(actor):
    """Make *actor* (a BP_WebBrowser) clickable / typeable."""
    _prune()
    if actor is None:
        return
    if not any(_same(actor, b) for b in _STATE['browsers']):
        _STATE['browsers'].append(actor)
    _ensure_input_actor()
    try:
        # Keys reach the browser through PyActorText3D's Raw Input reader.
        from actors.pyactor_text3d import PyActorText3D
        PyActorText3D._ensure_global_typing()
    except Exception as e:
        ue.log_warning(f'web browser: typing system unavailable: {e}')


def _ensure_input_actor():
    if _alive(_STATE['input_actor']):
        return _STATE['input_actor']
    from ue_spawn import spawn_pyactor
    from unreal_engine import FVector
    actor = spawn_pyactor(
        'actors.pyactor_web_browser_input', 'PyActorWebBrowserInput',
        location=FVector(0, 0, 0),
        components=[dict(class_name='WidgetInteractionComponent',
                         name=INTERACTION_COMPONENT, root=True)],
        name='PyActorWebBrowserInput')
    _STATE['input_actor'] = actor
    _STATE['pointer_down'] = False
    wic = _interaction()
    if wic is not None:
        for prop, value in (('InteractionSource', SOURCE_MOUSE),
                            ('InteractionDistance', INTERACTION_DISTANCE),
                            ('bShowDebug', False)):
            try:
                setattr(wic, prop, value)
            except Exception as e:
                ue.log_warning(f'web browser: {prop} not set: {e}')
    else:
        ue.log_warning('web browser: no WidgetInteractionComponent; '
                       'pages will not take clicks or keys')
    return actor


def browser_at(hit_actor):
    """The registered browser *hit_actor* is, or None."""
    if hit_actor is None:
        return None
    for b in _STATE['browsers']:
        if _same(b, hit_actor):
            return b
    return None


# -- focus -----------------------------------------------------------------

class BrowserKeyboard:
    """PyActorGlobalClick keyboard owner while a browser is focused.
    PyActorText3D hands it every key press (``on_vk``)."""

    def on_vk(self, vk, ctrl, shift, alt, vk_text):
        browser = _STATE['focused']
        if browser is None:
            return
        if vk == 0x1B or (vk == 0x09 and alt and not ctrl):   # Esc, Alt+Tab
            unfocus()
            return
        if alt and not ctrl:
            if vk == 0x25:
                run_js(browser, 'history.back()')
            elif vk == 0x27:
                run_js(browser, 'history.forward()')
            return
        if vk == 0x74 or (ctrl and not alt and vk == 0x52):  # F5, Ctrl+R
            run_js(browser, 'location.reload()')
            return
        if ctrl and not alt:
            if vk == 0x41:
                run_js(browser, "document.execCommand('selectAll')")
            elif vk == 0x43:
                _copy(browser, cut=False)
            elif vk == 0x58:
                _copy(browser, cut=True)
            elif vk == 0x56:
                _paste(browser)
            elif vk == 0x5A:
                run_js(browser, "document.execCommand('undo')")
            elif vk == 0x59:
                run_js(browser, "document.execCommand('redo')")
            elif vk in VK_TO_UE_KEY:
                _press_key(VK_TO_UE_KEY[vk])
            return
        name = VK_TO_UE_KEY.get(vk)
        if name is not None:
            _press_key(name)
            return
        _send_text(vk_text(vk))

    def deactivate(self):
        unfocus()


def _keyboard():
    kb = _STATE['keyboard']
    if kb is None or not hasattr(kb, 'on_vk'):
        kb = _STATE['keyboard'] = BrowserKeyboard()
    return kb


def _release_keyboard():
    try:
        gc = _global_click()
        if gc.get_keyboard_owner() is _STATE['keyboard']:
            gc.set_keyboard_owner(None)
    except Exception:
        pass


def focused():
    """The browser that has the keyboard, or None."""
    b = _STATE['focused']
    return b if _alive(b) else None


def focus(actor):
    """Give *actor* (a registered BP_WebBrowser) the keyboard and wheel."""
    if actor is None:
        unfocus()
        return
    register(actor)
    # Drop a text being typed in and a table's cell selection.
    text3d = sys.modules.get('actors.pyactor_text3d')
    if text3d is not None:
        try:
            if text3d.PyActorText3D._get_focused() is not None:
                text3d.PyActorText3D._unfocus()
        except Exception:
            pass
    sheets = sys.modules.get('ue_math.nd_table.sheet_selection')
    if sheets is not None:
        try:
            sheet = sheets.active()
            if sheet is not None:
                sheet.deactivate()
        except Exception:
            pass
    if not _same(_STATE['focused'], actor):
        ue.log(f'web browser: focused {actor.get_name()}')
    _STATE['focused'] = actor
    _global_click().set_keyboard_owner(_keyboard())


def unfocus():
    if _STATE['focused'] is not None:
        try:
            ue.log('web browser: unfocused')
        except Exception:
            pass
    _STATE['focused'] = None
    _release_keyboard()


def wheel(steps):
    """Mouse wheel (+1 up / -1 down). Scrolls the page under the mouse and
    returns True while a browser is focused, else False (not handled)."""
    if focused() is None:
        return False
    wic = _interaction()
    if wic is not None:
        try:
            wic.ScrollWheel(float(steps) * WHEEL_STEP)
        except Exception as e:
            ue.log_warning(f'web browser: scroll failed: {e}')
    return True


# -- clipboard -------------------------------------------------------------

def _clipboard_text():
    try:
        from actors.pyactor_text3d import PyActorText3D
        return PyActorText3D._clipboard_get_text() or ''
    except Exception:
        return ''


def _paste(browser):
    text = _clipboard_text()
    if text:
        run_js(browser, "document.execCommand('insertText', false, %s)"
               % json.dumps(text.replace('\r\n', '\n')))


def _copy(browser, cut):
    """Pages can't hand text back to Python directly, so the selection is
    passed out through document.title (read back in tick) and the title is
    restored afterwards."""
    script = (
        "(function(){var a=document.activeElement,s='';"
        "if(a&&typeof a.value==='string'&&typeof a.selectionStart==='number')"
        "{s=a.value.substring(a.selectionStart,a.selectionEnd);}"
        "else{s=String(window.getSelection());}"
        "if(window.__starcelTitle===undefined){window.__starcelTitle=document.title;}"
        "document.title='%s'+encodeURIComponent(s);%s})()"
        % (_CLIP_TAG, "document.execCommand('delete');" if cut else ''))
    if run_js(browser, script):
        _STATE['copy'] = (browser, COPY_TIMEOUT)


def _restore_title(browser):
    run_js(browser, "if(window.__starcelTitle!==undefined){"
                    "document.title=window.__starcelTitle;"
                    "delete window.__starcelTitle;}")


def _poll_copy(dt):
    pending = _STATE['copy']
    if pending is None:
        return
    browser, left = pending
    widget = browser_widget(browser) if _alive(browser) else None
    title = ''
    if widget is not None:
        try:
            title = str(widget.GetTitleText() or '')
        except Exception:
            title = ''
    if title.startswith(_CLIP_TAG):
        _STATE['copy'] = None
        try:
            from actors.pyactor_text3d import PyActorText3D
            PyActorText3D._clipboard_set_text(unquote(title[len(_CLIP_TAG):]))
        except Exception as e:
            ue.log_warning(f'web browser: copy failed: {e}')
        _restore_title(browser)
        return
    left -= dt
    if left <= 0 or widget is None:
        _STATE['copy'] = None
        if widget is not None:
            _restore_title(browser)
            ue.log_warning('web browser: copy got no reply from the page')
    else:
        _STATE['copy'] = (browser, left)


# -- the actor -------------------------------------------------------------

class PyActorWebBrowserInput:
    """Per-world tick: LMB focus / click forwarding, copy replies."""

    def begin_play(self):
        self._lmb = False
        self._pc = None

    def _player_controller(self):
        if self._pc is None:
            try:
                self._pc = self.uobject.get_world().get_player_controller(0)
            except Exception:
                self._pc = None
        return self._pc

    def _hit_actor(self, pc):
        from unreal_engine.enums import ECollisionChannel
        for channel in (ECollisionChannel.ECC_Visibility,
                        ECollisionChannel.ECC_WorldDynamic):
            try:
                hit = pc.get_hit_result_under_cursor(channel)
            except Exception:
                hit = None
            if hit is not None:
                return getattr(hit, 'actor', None)
        return None

    def tick(self, dt):
        try:
            self._tick(dt)
        except Exception as e:
            ue.log_warning(f'PyActorWebBrowserInput tick error: {e}')

    def _tick(self, dt):
        _prune()
        # Someone else took the keyboard (a text or table cell was clicked).
        if _STATE['focused'] is not None:
            owner = _global_click().get_keyboard_owner()
            if owner is not _STATE['keyboard']:
                _STATE['focused'] = None
        _poll_copy(dt)

        pc = self._player_controller()
        if pc is None:
            return
        try:
            down = bool(pc.is_input_key_down('LeftMouseButton'))
        except Exception:
            self._pc = None
            return
        prev = getattr(self, '_lmb', False)
        self._lmb = down
        if down and not prev:
            browser = browser_at(self._hit_actor(pc))
            if browser is None:
                if _STATE['focused'] is not None:
                    unfocus()
                return
            focus(browser)
            _pointer(True)
            _STATE['pointer_down'] = True
        elif prev and not down and _STATE['pointer_down']:
            _STATE['pointer_down'] = False
            _pointer(False)
