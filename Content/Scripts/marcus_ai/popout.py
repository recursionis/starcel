"""
popout.py - the conversation in a window of its own (tkinter)

    box = Popout(log, near=hwnd)    opens it beside the window *near* (or not)
    marcus.box = box                Marcus's words go there, as to a ChatBox
    for text in box.sent(): ...     what was typed (Enter), on Unreal's thread
    box.closed                      the user closed the window
    box.listening                   the line to type into has the keyboard
    box.pressed_mic()               was the microphone button (or F2) pressed since?
    box.hearing(state)              shows marcus.hearing on that button
    box.close()

Tk runs on a thread of its own and is only touched there; Unreal's thread
hands it what to show through a queue. MarcusMap's popout button opens it and
closing it brings the chat box back.

It wears the Starcel logo, from the PNGs in marcus_ai/logo (they ship with
the scripts and need no Pillow; `python -m marcus_ai.popout` makes them again
from Images/branding/logonobackground.png, which does). Your words are in
bubbles on the right, his in a serif without one, a rounded card to type into
(Enter sends, Shift+Enter is a new line) with a microphone button beside it
(F2 too: speak, and it sends what you said), Yes and No buttons when he asks to
be allowed something. Drag over words to select them (double-click: a word,
triple-click: the message), Ctrl+C or a right click copies.
"""

import os
import queue
import sys
import threading

from marcus_ai.chatbox import Log

SIZE = (440, 700)               # pixels at 96 dpi, at first
TITLE = 'Marcus'
POLL = 50                       # ms between looks at the queue
MAX_LINES = 6                   # the card to type into grows to this many lines
ASK = 'Yes or no?'              # how chat.py ends a question

# Colours: a warm light theme with a green accent
BG = '#FAF9F5'                  # the window
FG = '#1F1E1D'                  # words
DIM = '#8A877F'                 # quieter words
RULE = '#E8E6DC'                # lines and outlines
SHADOW = '#F0EEE7'
BUBBLE = '#F0EEE6'              # your messages
CARD = '#FFFFFF'                # the card to type into, questions
ACCENT = '#3F8F5F'              # green: the send button, the spinner
ACCENT_OFF = '#C6DFCD'          # the send button with nothing to send
ERROR = '#B5402F'
HOVER = '#EFEDE6'
SELECT = '#CFE6D6'              # selected words
THUMB, THUMB_ON = '#D9D6CC', '#BDB9AD'
SANS = ('Segoe UI', 'Helvetica Neue', 'Helvetica', 'Arial')
SERIF = ('Georgia', 'Cambria', 'Times New Roman')
HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(HERE, '..', '..', '..', 'Images', 'branding',
                    'logonobackground.png')     # white, see-through; not in packaged builds
LOGO_DIR = os.path.join(HERE, 'logo')           # what make_logo_files() makes from it
LOGO_SIZES = {'head': 26, 'big': 84, 'spin': 20}   # pixels at 96 dpi
SPIN = 16                       # turns of the logo while he works
DOTS = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'               # the spinner without the logo
_logo = None                    # the logo, cropped and square (a PIL image)

# Windows of this process that are not the game, for chat.in_game()
windows = set()


def _tcl_paths():
    """Embedded in Unreal, Tcl may not find its library next to the executable."""
    if os.environ.get('TCL_LIBRARY'):
        return
    for root in (sys.base_prefix, sys.prefix, os.path.dirname(sys.executable)):
        tcl = os.path.join(root, 'tcl')
        if os.path.isdir(os.path.join(tcl, 'tcl8.6')):
            os.environ['TCL_LIBRARY'] = os.path.join(tcl, 'tcl8.6')
            os.environ.setdefault('TK_LIBRARY', os.path.join(tcl, 'tk8.6'))
            return


def window_rect(hwnd):
    """(left, top, right, bottom) of a window, or None."""
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        if ctypes.WinDLL('user32').GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(r)):
            return r.left, r.top, r.right, r.bottom
    except (AttributeError, ImportError, OSError, TypeError):
        pass
    return None


def foreground():
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL('user32')
        user32.GetForegroundWindow.restype = wintypes.HWND
        return user32.GetForegroundWindow()
    except (AttributeError, ImportError, OSError):
        return None


def place_beside(rect, size, screen):
    """Where (x, y) a window of *size* goes: right of *rect*, else left of it,
    else over its right edge; on the *screen* (width, height)."""
    w, h = size
    if rect is None:
        return max(0, (screen[0] - w) // 2), max(0, (screen[1] - h) // 2)
    left, top, right, bottom = rect
    if right + w <= screen[0]:
        x = right
    elif left - w >= 0:
        x = left - w
    else:
        x = max(0, min(right, screen[0]) - w)
    y = max(0, min(top + (bottom - top - h) // 2, screen[1] - h))
    return x, y


def status_label(status):
    """(what a status says, is it work in progress?) '(read file)' -> ('Read file…', True)."""
    s = status.strip()
    if s.startswith('(') and s.endswith(')') and '\n' not in s:
        s = s[1:-1].strip()
        return (s[:1].upper() + s[1:] + '…'), True
    return s, False


def logo(size, colour=ACCENT, angle=0.0):
    """The Starcel logo *size* pixels square in *colour*, turned *angle* degrees,
    as a PIL image. Raises ImportError without Pillow, OSError without the file."""
    global _logo
    from PIL import Image
    if _logo is None:
        im = Image.open(LOGO).convert('RGBA')
        im = im.crop(im.getchannel('A').getbbox())
        side = int(max(im.size) * 1.05)
        square = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        square.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        _logo = square
    im = Image.new('RGBA', _logo.size, colour)
    im.putalpha(_logo.getchannel('A'))
    if angle:
        im = im.rotate(angle, resample=Image.BICUBIC)
    return im.resize((size, size), Image.LANCZOS)


def logo_file(name, scale=1):
    return os.path.join(LOGO_DIR, f'{name}@{scale}x.png' if scale else f'{name}.png')


def make_logo_files():
    """The green logo PNGs that the window loads, at 1x and 2x (needs Pillow)."""
    os.makedirs(LOGO_DIR, exist_ok=True)
    for scale in (1, 2):
        for name in ('head', 'big'):
            logo(LOGO_SIZES[name] * scale).save(logo_file(name, scale))
        for i in range(SPIN):
            logo(LOGO_SIZES['spin'] * scale, angle=-360.0 * i / SPIN).save(
                logo_file(f'spin{i:02d}', scale))
    for n in (16, 32, 48):
        logo(n).save(logo_file(f'icon{n}', 0))


def rounded(canvas, x1, y1, x2, y2, r, **kw):
    """A rectangle with corners of radius *r* on a Tk canvas."""
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    points = (x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
              x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1)
    return canvas.create_polygon(points, smooth=True, splinesteps=12, **kw)


class Popout:
    """What chat.py and MarcusMap need of a ChatBox, in a Tk window."""

    prompt = None               # no line in the world to type into
    _TK = ('root', 'entry', 'view', 'inp', 'bar', 'placeholder', 'pin', 'images', 'menu')

    def __init__(self, log=None, near=None, start=True):
        self.log = log or Log()
        self.closed = False
        self.listening = False
        self.mic = None                 # what hearing() was last told
        self._near = near
        self._todo = queue.Queue()      # to Tk: ('show', entries, status), ('mic', state),
        #                                 ('focus',), ('quit',)
        self._sent = queue.Queue()      # from Tk: typed text
        self._mic = queue.Queue()       # from Tk: presses of the microphone button
        self._ready = threading.Event()
        self.error = None
        self.warning = None             # for Unreal's log: something is missing
        self._thread = None
        self._show()
        if start:
            self._thread = threading.Thread(target=self._run, daemon=True, name='marcus-popout')
            self._thread.start()

    # ON UNREAL'S THREAD (what chat.py calls on a ChatBox)

    def add(self, who, text, go_on=False):
        self.log.add(who, text, go_on)
        self._show()

    def status(self, text):
        if text != self.log.status:
            self.log.status = text
            self._show()

    def update(self):
        self._show()

    def focus(self):
        self._todo.put(('focus',))

    def sent(self):
        """What was typed since last asked."""
        out = []
        while not self._sent.empty():
            out.append(self._sent.get())
        return out

    def pressed_mic(self):
        """Was the microphone button pressed since last asked?"""
        pressed = False
        while not self._mic.empty():
            pressed = self._mic.get() or pressed
        return pressed

    def hearing(self, state):
        self.mic = state
        self._todo.put(('mic', state))

    def close(self):
        self.closed = True
        self._todo.put(('quit',))

    destroy = close

    def _show(self):
        self._todo.put(('show', [(w, t) for w, t, _ in self.log.entries], self.log.status))

    # ON TK'S THREAD

    def _run(self):
        try:
            self._build()
        except Exception as e:
            self.error = f'{type(e).__name__}: {e}'
            self.closed = True
            self._release()
            self._ready.set()
            return
        self._ready.set()
        try:
            self.root.mainloop()
        finally:
            windows.discard(getattr(self, '_hwnd', None))
            self.closed = True
            self.listening = False
            self._release()

    def _release(self):
        """Tk objects must die on this thread: freed on another, Tcl aborts
        the process ("async handler deleted by the wrong thread")."""
        for name in self._TK:
            setattr(self, name, None)
        import gc
        gc.collect()

    def p(self, n):
        """*n* pixels at 96 dpi, at this screen's."""
        return int(round(n * self._k))

    def _build(self):
        _tcl_paths()
        import tkinter as tk
        from tkinter import font as tkfont
        from tkinter import ttk
        root = self.root = tk.Tk()
        self._mic_state = None          # what the microphone button shows
        self._k = max(1.0, float(root.tk.call('tk', 'scaling')) / (96 / 72))
        p = self.p
        families = set(tkfont.families(root))
        sans = next((f for f in SANS if f in families), 'TkDefaultFont')
        serif = next((f for f in SERIF if f in families), sans)
        self.f_user = (sans, 11)
        self.f_marcus = (serif, 12)
        self.f_title = (sans, 12, 'bold')
        self.f_small = (sans, 10)
        self.f_status = (sans, 10, 'italic')
        self.f_mark = (sans, 15)
        self._line = tkfont.Font(root, font=self.f_user).metrics('linespace')

        root.title(TITLE)
        root.configure(bg=BG)
        self.images = self._images()
        if self.images:
            root.iconphoto(True, self.images['icon48'], self.images['icon32'],
                           self.images['icon16'])
        root.minsize(p(300), p(320))
        size = (p(SIZE[0]), p(SIZE[1]))
        rect = window_rect(self._near) if self._near else None
        x, y = place_beside(rect, size, (root.winfo_screenwidth(), root.winfo_screenheight()))
        root.geometry(f'{size[0]}x{size[1]}+{x}+{y}')
        root.protocol('WM_DELETE_WINDOW', self._on_close)

        # The top: his mark and name, and two quiet buttons
        head = tk.Frame(root, bg=BG)
        head.pack(side='top', fill='x', padx=p(14), pady=(p(10), p(8)))
        if self.images:
            tk.Label(head, image=self.images['head'], bg=BG).pack(side='left')
        tk.Label(head, text=TITLE, fg=FG, bg=BG, font=self.f_title).pack(
            side='left', padx=(p(8) if self.images else 0, 0))
        self._flat(head, 'Pop back in', self._on_close).pack(side='right')
        self.pin = self._flat(head, 'On top', self._toggle_pin)
        self.pin.pack(side='right', padx=(0, p(4)))
        tk.Frame(root, bg=RULE, height=1).pack(side='top', fill='x')

        # The bottom: a rounded card to type into, with a send button
        self.inp = tk.Canvas(root, bg=BG, highlightthickness=0, height=p(80), cursor='xterm')
        self.inp.pack(side='bottom', fill='x')
        self.entry = tk.Text(self.inp, height=1, wrap='word', font=self.f_user, relief='flat',
                             bd=0, bg=CARD, fg=FG, insertbackground=FG, highlightthickness=0,
                             padx=0, pady=0, undo=True, selectbackground=SELECT,
                             selectforeground=FG, insertwidth=p(2), insertofftime=500,
                             insertontime=600)
        self._entry_at = self.inp.create_window(0, 0, window=self.entry, anchor='nw')
        self.placeholder = tk.Label(self.entry, text='Reply to Marcus…', fg=DIM, bg=CARD,
                                    font=self.f_user, bd=0, padx=0, pady=0, cursor='xterm')
        self.placeholder.place(x=p(4), y=0)     # right of the caret, which shows
        self.placeholder.bind('<Button-1>', lambda e: self.entry.focus_set())
        self.inp.bind('<Configure>', lambda e: self._draw_input())
        self.inp.tag_bind('card', '<Button-1>', lambda e: self.entry.focus_set())
        self.inp.tag_bind('send', '<Button-1>', self._send)
        self.inp.tag_bind('send', '<Enter>', lambda e: self.inp.configure(cursor='hand2'))
        self.inp.tag_bind('send', '<Leave>', lambda e: self.inp.configure(cursor='xterm'))
        self.inp.tag_bind('mic', '<Button-1>', lambda e: self._mic.put(True))
        self.inp.tag_bind('mic', '<Enter>', lambda e: self.inp.configure(cursor='hand2'))
        self.inp.tag_bind('mic', '<Leave>', lambda e: self.inp.configure(cursor='xterm'))
        root.bind_all('<F2>', lambda e: self._mic.put(True))
        self.entry.bind('<Return>', self._send)
        self.entry.bind('<Shift-Return>', lambda e: None)      # a new line
        self.entry.bind('<KeyRelease>', lambda e: self._typed())
        self.entry.bind('<FocusIn>', lambda e: self._listen(True))
        self.entry.bind('<FocusOut>', lambda e: self._listen(False))

        # The middle: the conversation, drawn on a canvas
        style = ttk.Style(root)
        style.theme_use('clam')
        style.layout('Marcus.Vertical.TScrollbar', [('Vertical.Scrollbar.trough', {
            'sticky': 'ns',
            'children': [('Vertical.Scrollbar.thumb', {'expand': '1', 'sticky': 'nswe'})]})])
        style.configure('Marcus.Vertical.TScrollbar', troughcolor=BG, background=THUMB,
                        bordercolor=BG, lightcolor=THUMB, darkcolor=THUMB, arrowsize=p(7),
                        gripcount=0, relief='flat')
        style.map('Marcus.Vertical.TScrollbar', background=[('active', THUMB_ON)],
                  lightcolor=[('active', THUMB_ON)], darkcolor=[('active', THUMB_ON)])
        body = tk.Frame(root, bg=BG)
        body.pack(side='top', fill='both', expand=True)
        self.bar = ttk.Scrollbar(body, orient='vertical', style='Marcus.Vertical.TScrollbar')
        self.view = tk.Canvas(body, bg=BG, highlightthickness=0, yscrollincrement=p(18),
                              selectbackground=SELECT, selectforeground=FG,
                              selectborderwidth=0)
        self.view.pack(side='left', fill='both', expand=True)
        self.bar.configure(command=self.view.yview)
        self.view.configure(yscrollcommand=self._scrolled)
        self.view.bind('<Configure>', lambda e: self._render(*self._shown))
        root.bind_all('<MouseWheel>', self._wheel)
        self._anchor = None                     # (text's tag, index) where a drag began
        v = self.view
        v.bind('<ButtonPress-1>', self._press)
        v.bind('<B1-Motion>', self._drag)
        v.bind('<Double-Button-1>', self._select_word)
        v.bind('<Triple-Button-1>', self._select_message)
        v.bind('<Control-c>', lambda e: self._copy_selection())
        v.bind('<Control-C>', lambda e: self._copy_selection())
        v.bind('<Control-Insert>', lambda e: self._copy_selection())
        v.bind('<Button-3>', self._context)
        v.tag_bind('txt', '<Enter>', lambda e: v.configure(cursor='xterm'))
        v.tag_bind('txt', '<Leave>', lambda e: v.configure(cursor=''))
        self.menu = tk.Menu(root, tearoff=0, bg=CARD, fg=FG, activebackground=SELECT,
                            activeforeground=FG, bd=1, relief='solid', font=self.f_small)

        self._shown = ([], '')
        self._count = 0
        self._spin = None
        self._ticks = 0
        self._pinned = True
        self._toggle_pin(set_to=True)
        root.update_idletasks()
        try:
            self._hwnd = int(root.wm_frame(), 16)
            windows.add(self._hwnd)
            self._caption()
        except (ValueError, TypeError):
            self._hwnd = None
        self.entry.focus_set()
        self._typed()
        root.after(POLL, self._poll)

    def _images(self):
        """The logo in the sizes the window needs, as Tk images from LOGO_DIR;
        {} when they are missing. 'spin' is the logo turning, a frame a turn."""
        import tkinter as tk
        scale = 2 if self._k >= 1.5 else 1

        def load(name, scale=scale):
            return tk.PhotoImage(master=self.root, file=logo_file(name, scale))

        try:
            return {'head': load('head'), 'big': load('big'),
                    'icon16': load('icon16', 0), 'icon32': load('icon32', 0),
                    'icon48': load('icon48', 0),
                    'spin': [load(f'spin{i:02d}') for i in range(SPIN)]}
        except (tk.TclError, OSError) as e:
            self.warning = f'no logo in {LOGO_DIR} ({e})'
            return {}

    def _caption(self):
        """The title bar in the window's colour (Windows 11; elsewhere nothing)."""
        try:
            import ctypes
            r, g, b = (int(BG[i:i + 2], 16) for i in (1, 3, 5))
            colour = ctypes.c_int(r | g << 8 | b << 16)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                self._hwnd, 35, ctypes.byref(colour), ctypes.sizeof(colour))
        except (AttributeError, OSError):
            pass

    def _flat(self, parent, text, command):
        """A quiet button: words that get a background under the mouse."""
        import tkinter as tk
        b = tk.Label(parent, text=text, fg=DIM, bg=BG, font=self.f_small, cursor='hand2',
                     padx=self.p(10), pady=self.p(4))
        b.bind('<Enter>', lambda e: b.configure(bg=HOVER))
        b.bind('<Leave>', lambda e: b.configure(bg=BG))
        b.bind('<Button-1>', lambda e: command())
        return b

    def _toggle_pin(self, set_to=None):
        self._pinned = (not self._pinned) if set_to is None else set_to
        self.root.attributes('-topmost', self._pinned)
        self.pin.configure(text='● On top' if self._pinned else '○ On top',
                           fg=ACCENT if self._pinned else DIM)

    def _listen(self, on):
        self.listening = on

    # TYPING

    def _typed(self):
        if self.entry.get('1.0', 'end-1c'):
            self.placeholder.place_forget()
        else:
            self.placeholder.place(x=self.p(4), y=0)
        self.root.after_idle(self._draw_input)

    def _draw_input(self):
        c, p = self.inp, self.p
        if c is None:
            return
        w = c.winfo_width()
        if w < 20:
            return
        try:
            breaks = self.entry.count('1.0', 'end-1c', 'displaylines')
            lines = 1 + (breaks[0] if isinstance(breaks, tuple) else breaks or 0)
        except Exception:
            lines = 1
        lines = max(1, min(MAX_LINES, lines))
        margin, pad, button = p(14), p(14), p(32)
        text_h = lines * self._line
        card_h = max(text_h + 2 * pad, button + 2 * p(9))
        height = card_h + margin + p(6)
        if int(c.cget('height')) != height:
            c.configure(height=height)
        x1, y1, x2, y2 = margin, p(6), w - margin, p(6) + card_h
        c.delete('card')
        rounded(c, x1, y1 + p(2), x2, y2 + p(2), p(18), fill=SHADOW, outline='', tags='card')
        rounded(c, x1, y1, x2, y2, p(18), fill=CARD, outline=RULE, width=1, tags='card')
        c.coords(self._entry_at, x1 + pad + p(2), y1 + (card_h - text_h) / 2)
        c.itemconfigure(self._entry_at, width=max(10, x2 - x1 - 2 * pad - 2 * button - p(14)),
                        height=text_h)
        ready = bool(self.entry.get('1.0', 'end-1c').strip())
        bx2, by2 = x2 - p(9), y2 - p(9)
        rounded(c, bx2 - button, by2 - button, bx2, by2, p(10), outline='',
                fill=ACCENT if ready else ACCENT_OFF, tags=('card', 'send'))
        c.create_text(bx2 - button / 2, by2 - button / 2, text='↑', fill='white',
                      font=(self.f_user[0], 14, 'bold'), tags=('card', 'send'))
        self._draw_mic(bx2 - button - p(6), by2, button)

    def _draw_mic(self, x2, y2, size):
        """The microphone button, its bottom right at (x2, y2): a microphone,
        a square to stop while it listens, dots while Google writes it down."""
        c, p, state = self.inp, self.p, self._mic_state
        tags = ('card', 'mic')
        idle = state is None
        ink = DIM if idle else 'white'
        rounded(c, x2 - size, y2 - size, x2, y2, p(10), outline=RULE if idle else '',
                fill=CARD if idle else ACCENT_OFF if state == 'transcribing' else ERROR,
                tags=tags)
        x, y = x2 - size / 2, y2 - size / 2
        if state == 'transcribing':
            c.create_text(x, y, text='…', fill=ink, font=(self.f_user[0], 12, 'bold'), tags=tags)
        elif not idle:
            rounded(c, x - p(5), y - p(5), x + p(5), y + p(5), p(2), fill=ink, outline='',
                    tags=tags)
        else:
            w = max(1, p(2))
            rounded(c, x - p(4), y - p(9), x + p(4), y + p(2), p(4), fill=ink, outline='',
                    tags=tags)
            c.create_arc(x - p(7), y - p(5), x + p(7), y + p(5), start=180, extent=180,
                         style='arc', outline=ink, width=w, tags=tags)
            c.create_line(x, y + p(5), x, y + p(9), fill=ink, width=w, tags=tags)
            c.create_line(x - p(4), y + p(9), x + p(4), y + p(9), fill=ink, width=w,
                          capstyle='round', tags=tags)

    def _send(self, event=None):
        text = self.entry.get('1.0', 'end-1c').strip()
        if text:
            self.entry.delete('1.0', 'end')
            self._sent.put(text)
        self._typed()
        return 'break'

    def _answer(self, word):
        self._sent.put(word)

    def _copy(self, words):
        self.root.clipboard_clear()
        self.root.clipboard_append(words)

    # SELECTING WORDS IN THE CONVERSATION (one message at a time: a canvas
    # selects within one text)

    def _at(self, event):
        """(canvas x, canvas y, the text under *event* or None)."""
        c = self.view
        x, y = c.canvasx(event.x), c.canvasy(event.y)
        for item in reversed(c.find_overlapping(x - 1, y - 1, x + 1, y + 1)):
            if 'txt' in c.gettags(item):
                return x, y, item
        return x, y, None

    def _key(self, item):
        """The tag that finds this text again after the next _render."""
        return next((t for t in self.view.gettags(item) if t.startswith('t:')), None)

    def _find(self, key):
        found = self.view.find_withtag(key) if key else ()
        return found[0] if found else None

    def _press(self, event):
        c = self.view
        c.focus_set()
        c.select_clear()
        x, y, item = self._at(event)
        self._anchor = (self._key(item), c.index(item, f'@{x},{y}')) if item else None

    def _drag(self, event):
        c = self.view
        if self._anchor is None:
            return
        item = self._find(self._anchor[0])
        if item is None:
            return
        if event.y < 0:
            c.yview_scroll(-1, 'units')
        elif event.y > c.winfo_height():
            c.yview_scroll(1, 'units')
        x, y = c.canvasx(event.x), c.canvasy(event.y)
        c.select_from(item, self._anchor[1])
        c.select_to(item, f'@{x},{y}')

    def _select_word(self, event):
        import re
        x, y, item = self._at(event)
        if item is None:
            return
        c = self.view
        text, i = c.itemcget(item, 'text'), c.index(item, f'@{x},{y}')
        for m in re.finditer(r'\w+|\S', text):
            if m.start() <= i < m.end():
                c.select_from(item, m.start())
                c.select_to(item, m.end() - 1)
                break
        self._anchor = None

    def _select_message(self, event):
        x, y, item = self._at(event)
        if item is not None:
            self.view.select_from(item, 0)
            self.view.select_to(item, 'end')
        self._anchor = None

    def _selection(self):
        """(text's key, first, last) of what is selected, or None."""
        c = self.view
        item = c.select_item()
        if not item:
            return None
        item = item[0] if isinstance(item, tuple) else item
        try:
            return self._key(item), c.index(item, 'sel.first'), c.index(item, 'sel.last')
        except Exception:
            return None

    def _copy_selection(self, item=None):
        sel = self._selection()
        if sel is not None:
            text = self.view.itemcget(self._find(sel[0]), 'text')
            self._copy(text[sel[1]:sel[2] + 1])
        elif item is not None:
            self._copy(self.view.itemcget(item, 'text'))
        return 'break'

    def _context(self, event):
        """Right click: copy what is selected, or the message under the mouse."""
        _, _, item = self._at(event)
        m = self.menu
        m.delete(0, 'end')
        if self._selection() is not None:
            m.add_command(label='Copy', command=self._copy_selection)
        if item is not None:
            m.add_command(label='Copy message',
                          command=lambda: self._copy(self.view.itemcget(item, 'text')))
        if m.index('end') is not None:
            m.tk_popup(event.x_root, event.y_root)

    def _on_close(self):
        self.closed = True
        self.root.destroy()

    # SHOWING

    def _scrolled(self, first, last):
        """The scrollbar only when there is something to scroll."""
        self.bar.set(first, last)
        if float(first) <= 0.0 and float(last) >= 1.0:
            self.bar.pack_forget()
        elif not self.bar.winfo_ismapped():
            self.bar.pack(side='right', fill='y', before=self.view)

    def _wheel(self, event):
        if self.view is not None and self.view.yview() != (0.0, 1.0):
            self.view.yview_scroll(int(-event.delta / 40), 'units')

    def _poll(self):
        if self.root is None:
            return
        show = None
        while not self._todo.empty():
            item = self._todo.get()
            if item[0] == 'quit':
                self.root.destroy()
                return
            if item[0] == 'show':
                show = item[1:]
            elif item[0] == 'mic':
                if item[1] != self._mic_state:
                    self._mic_state = item[1]
                    self._draw_input()
            elif item[0] == 'focus':
                self.root.deiconify()
                self.root.lift()
                self.entry.focus_force()
        if show is not None and show != self._shown:
            self._render(*show)
        self._ticks += 1
        if self._spin is not None:
            if self.images:
                frames = self.images['spin']
                self.view.itemconfigure(self._spin, image=frames[self._ticks % len(frames)])
            elif self._ticks % 2 == 0:
                self.view.itemconfigure(self._spin, text=DOTS[self._ticks // 2 % len(DOTS)])
        self.root.after(POLL, self._poll)

    def _render(self, entries, status):
        self._shown = (entries, status)
        c, p = self.view, self.p
        width = c.winfo_width()
        if width < 50:
            return
        follow = c.yview()[1] >= 0.999 or len(entries) != self._count
        self._count = len(entries)
        selected = self._selection()
        c.delete('all')
        self._spin = None
        side, y = p(22), p(20)
        across = width - 2 * side

        if not entries and not status:
            mid = c.winfo_height() / 2
            if self.images:
                c.create_image(width / 2, mid - p(30), image=self.images['big'])
            c.create_text(width / 2, mid + p(34), text='Say hello to Marcus', fill=DIM,
                          font=(self.f_marcus[0], 15))

        for i, (who, words) in enumerate(entries):
            tag = f'm{i}'
            if who == 'You':
                px, py = p(14), p(9)
                t = c.create_text(0, 0, text=words, font=self.f_user, fill=FG, anchor='nw',
                                  width=int(across * 0.8) - 2 * px,
                                  tags=(tag, 'txt', f't:{i}'))
                x1, y1, x2, y2 = c.bbox(t)
                bw, bh = (x2 - x1) + 2 * px, (y2 - y1) + 2 * py
                c.coords(t, width - side - bw + px, y + py)
                bubble = rounded(c, width - side - bw, y, width - side, y + bh, p(18),
                                 fill=BUBBLE, outline='', tags=tag)
                c.tag_lower(bubble, t)
                y += bh + p(20)
            else:
                t = c.create_text(side, y, text=words, font=self.f_marcus, fill=FG,
                                  anchor='nw', width=across, tags=(tag, 'txt', f't:{i}'))
                y = c.bbox(t)[3] + p(22)

        if status and status.rstrip().endswith(ASK):
            y = self._question(status.rstrip()[:-len(ASK)].rstrip(), side, y, across)
        elif status:
            label, working = status_label(status)
            if working:
                if self.images:
                    self._spin = c.create_image(side, y, anchor='nw',
                                                image=self.images['spin'][0])
                else:
                    self._spin = c.create_text(side, y, text=DOTS[0], fill=ACCENT,
                                               anchor='nw', font=(self.f_mark[0], 13))
                t = c.create_text(side + p(24), y + p(2), text=label, fill=DIM, anchor='nw',
                                  font=self.f_status, width=across - p(24),
                                  tags=('txt', 't:status'))
            else:
                t = c.create_text(side, y, text=label, fill=ERROR, anchor='nw',
                                  font=self.f_small, width=across, tags=('txt', 't:status'))
            y = c.bbox(t)[3] + p(16)

        c.configure(scrollregion=(0, 0, width, y))
        if selected is not None:                # what was selected stays selected
            item = self._find(selected[0])
            if item is not None and selected[2] < len(c.itemcget(item, 'text')):
                c.select_from(item, selected[1])
                c.select_to(item, selected[2])
        if follow:
            c.yview_moveto(1.0)

    def _question(self, text, side, y, across):
        """What he asks to be allowed, on a card with Yes and No."""
        c, p = self.view, self.p
        pad = p(16)
        t = c.create_text(side + pad, y + pad, text=text, font=self.f_user, fill=FG,
                          anchor='nw', width=across - 2 * pad, tags=('txt', 't:ask'))
        top = c.bbox(t)[3] + p(14)
        x = side + pad
        for word, fill, ink, outline in (('Yes', ACCENT, 'white', ''), ('No', CARD, FG, RULE)):
            tag = f'ask_{word}'
            label = c.create_text(0, 0, text=word, font=(self.f_user[0], 10, 'bold'),
                                  fill=ink, anchor='nw', tags=tag)
            x1, y1, x2, y2 = c.bbox(label)
            bw, bh = (x2 - x1) + p(32), (y2 - y1) + p(12)
            c.coords(label, x + p(16), top + p(6))
            back = rounded(c, x, top, x + bw, top + bh, p(10), fill=fill,
                           outline=outline or fill, tags=tag)
            c.tag_lower(back, label)
            c.tag_bind(tag, '<Button-1>', lambda e, w=word.lower(): self._answer(w))
            c.tag_bind(tag, '<Enter>', lambda e: c.configure(cursor='hand2'))
            c.tag_bind(tag, '<Leave>', lambda e: c.configure(cursor=''))
            x += bw + p(8)
        bottom = top + bh + pad
        card = rounded(c, side, y, side + across, bottom, p(16), fill=CARD, outline=RULE)
        c.tag_lower(card)
        return bottom + p(18)


if __name__ == '__main__':
    make_logo_files()
    print(f'made the logo in {LOGO_DIR}')
