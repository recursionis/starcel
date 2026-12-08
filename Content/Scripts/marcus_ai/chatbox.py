"""
chatbox.py - a panel with the conversation and a line to type into

    box = ChatBox(location, yaw)    location: middle of its bottom edge
    box.place(location)             move it
    box.width, box.height           its size in UU
    marcus.box = box                Marcus's words go there, not beside him
    box.tick(dt)                    each frame
    box.button                      the popout button (marcus_ai/popout.py)
    box.mic_button                  the microphone button (marcus.listen())
    box.hearing(state)              colours it: None, 'listening', 'transcribing'
    box.destroy()

The panel grows upwards when it has to, so that what Marcus asks to be allowed
is never cut off. Log decides what it says and needs no Unreal.
"""

import math
import textwrap

from marcus_ai import animations

COLS = 46                   # characters per line
ROWS = 11                   # lines of conversation, unless told otherwise
KEPT = 60                   # messages remembered
NAMES = {'user': 'You', 'model': 'Marcus'}
HINT = 'Click here to chat'

TEXT_SCALE = 0.16           # of a BP_Cell text
CHAR, LINE = 6.1, 13.0      # UU of a character and a line at that scale
MARGIN = 10.0
FIELD = 22.0                # height of the line to type into
WIDTH = COLS * CHAR + 2 * MARGIN
PANEL_COLOR, FIELD_COLOR = (0.70, 0.72, 0.75), (1.0, 1.0, 1.0)
GRIP_COLOR, GRIP = (0.42, 0.44, 0.48), (70.0, 5.0)   # what resizes it: color, size
BUTTON, BUTTON_COLOR, BUTTON_TEXT = FIELD, (0.60, 0.72, 0.92), 'Pop'  # pops the chat out
MIC_TEXT = 'Mic'                                    # the microphone button, left of it
MIC_COLORS = {None: (0.62, 0.80, 0.66), 'listening': (0.92, 0.42, 0.38),
              'transcribing': (0.95, 0.78, 0.42)}
FIELD_WIDTH = WIDTH - 2 * MARGIN - 2 * BUTTON       # the line to type into, beside them
TYPED_COLS = int((FIELD_WIDTH - MARGIN) / CHAR)     # characters that fit on that line


class Log:
    """The lines of the conversation."""

    def __init__(self, rows=ROWS):
        self.rows = rows
        self.entries = []       # [who, text, still being said?]
        self.status = ''

    def add(self, who, text, go_on=False):
        """*go_on*: more of what *who* is saying, if it was the last to speak."""
        if go_on and self.entries and self.entries[-1][0] == who and self.entries[-1][2]:
            self.entries[-1][1] += ' ' + text
        else:
            self.entries.append([who, text, go_on])
        del self.entries[:-KEPT]

    def end(self):
        if self.entries:
            self.entries[-1][2] = False

    def load(self, history):
        """Messages of brain.py's history."""
        for content in history:
            parts = content.get('parts', [])
            words = ''.join(p['text'] for p in parts if 'text' in p and not p.get('thought'))
            if content.get('role') == 'model':
                words = ' '.join(w for _, w in animations.parse_reply(words) if w)
            who = NAMES.get(content.get('role'))
            if who and words.strip():
                self.add(who, words.strip())

    def lines(self):
        """What to show: the end of the conversation, and all of the status."""
        status = wrap(self.status) if self.status else []
        out = []
        for who, text, _ in reversed(self.entries):
            out[:0] = wrap(f'{who}: {text}')
            if len(out) >= self.rows:
                break
        room = max(0, self.rows - len(status))
        return (out[-room:] if room else []) + status


def wrap(text):
    out = []
    for line in text.split('\n'):
        out += textwrap.wrap(line, COLS, replace_whitespace=False) or ['']
    return out


def button_centers():
    """(Pop, Mic): UU right of the middle of the box to the middle of each."""
    pop = WIDTH / 2 - MARGIN / 2 - BUTTON / 2
    return pop, pop - BUTTON - MARGIN / 2


class ChatBox:

    def __init__(self, location, yaw=0.0, scale=1.0, shell=None, rows=ROWS):
        from unreal_engine import FRotator, FVector
        from ue_spawn import spawn_focused_shell_executor, spawn_text3d
        self.x, self.y, self.z, self.yaw, self.s = location.x, location.y, location.z, yaw, scale
        self.log = Log(rows)
        self._shown, self._rows, self._hint_shown, self._mouse = None, None, None, True
        self._lines = 0
        self._length = 0
        rot, t = FRotator(0, 0, yaw), TEXT_SCALE * scale
        size = FVector(t, t, t)
        # The text is 1 UU in front of the field, which is 1 in front of the panel
        self.panel = self._slab(PANEL_COLOR)
        self.field = self._slab(FIELD_COLOR)
        self.grip = self._slab(GRIP_COLOR)
        self.button = self._slab(BUTTON_COLOR)
        self.mic_button = self._slab(MIC_COLORS[None])
        self.mic = None
        kw = dict(generate_overlap_events=False, enable_collision=False)
        self.words = spawn_text3d('', self._at(0, 0, 0), rot, size, **kw)
        self.label = spawn_text3d(BUTTON_TEXT, self._at(0, 0, 0), rot, size, **kw)
        self.mic_label = spawn_text3d(MIC_TEXT, self._at(0, 0, 0), rot, size, **kw)
        self.hint = spawn_text3d(HINT, self._at(0, 0, 0), rot, size, **kw)
        self.prompt = spawn_focused_shell_executor(
            '', location=self._at(0, 0, 0), rotation=rot, scale=size, shell=shell,
            focus=False, name='MarcusChatBox')
        # Black text whatever display_settings.dark_mode: it sits on light slabs
        import display_settings
        for t in (self.words, self.label, self.mic_label, self.hint,
                  getattr(self.prompt, 'text3d_actor', None)):
            display_settings.paint_text(t, dark=False)
        self.update()
        self._arrange()

    # PARTS

    def _at(self, right, up, forward):
        """*forward* is away from the reader."""
        from unreal_engine import FVector
        a, s = math.radians(self.yaw), self.s
        return FVector(self.x + s * (forward * math.cos(a) - right * math.sin(a)),
                       self.y + s * (forward * math.sin(a) + right * math.cos(a)),
                       self.z + s * up)

    def _slab(self, color):
        from ue_spawn import spawn_primitive
        slab = spawn_primitive('cube')
        self._paint(slab, color)
        return slab

    @staticmethod
    def _paint(slab, color):
        from unreal_engine_tools import apply_material
        r, g, b = color
        apply_material(actor=slab, material_path='/Game/Materials/M_ColorUnlit.M_ColorUnlit',
                       params={'Color': (r, g, b, 1)})

    def _put(self, slab, right, up, forward, width, height):
        from unreal_engine import FRotator, FTransform, FVector
        s = self.s / 100.0
        slab.set_actor_transform(FTransform(
            self._at(right, up, forward), FRotator(0, 0, self.yaw),
            FVector(0.01 * self.s, width * s, height * s)))

    def _arrange(self):
        """Put the parts where they belong for self.x, y and z."""
        self._put(self.panel, 0.0, self._height / 2, 0.0, WIDTH, self._height)
        self._put(self.field, (FIELD_WIDTH - WIDTH) / 2 + MARGIN / 2, MARGIN + FIELD / 2, -1.0,
                  FIELD_WIDTH, FIELD)
        pop, mic = button_centers()
        self._put(self.button, pop, MARGIN + FIELD / 2, -1.0, BUTTON, BUTTON)
        self._put(self.mic_button, mic, MARGIN + FIELD / 2, -1.0, BUTTON, BUTTON)
        self._put(self.grip, 0.0, -GRIP[1] / 2, -1.0, *GRIP)
        self.label.set_actor_location(self._at(
            pop - len(BUTTON_TEXT) * CHAR / 2, MARGIN + FIELD - 4.0, -2.5))
        self.mic_label.set_actor_location(self._at(
            mic - len(MIC_TEXT) * CHAR / 2, MARGIN + FIELD - 4.0, -2.5))
        self.words.set_actor_location(self._at(
            MARGIN - WIDTH / 2, 2 * MARGIN + FIELD + self._lines * LINE, -1.5))
        line = self._at(MARGIN - WIDTH / 2, MARGIN + FIELD - 4.0, -2.5)
        for a in (self.hint, self.prompt, self.child):
            a.set_actor_location(line)

    def place(self, location, typing=False):
        """Move the box. *typing*: is the line focused (the caret moves too)?"""
        if max(abs(location.x - self.x), abs(location.y - self.y),
               abs(location.z - self.z)) < 0.05:
            return
        self.x, self.y, self.z = location.x, location.y, location.z
        self._arrange()
        if typing:
            self.prompt.get_py_proxy()._reshow_caret()

    def set_rows(self, rows):
        """Show *rows* lines of conversation."""
        self.log.rows, self._rows, self._shown = rows, None, None
        self.update()
        self._arrange()

    @property
    def width(self):
        return WIDTH * self.s

    @property
    def height(self):
        return self._height * self.s

    @property
    def child(self):
        return getattr(self.prompt, 'text3d_actor', None)

    # WORDS

    def add(self, who, text, go_on=False):
        self.log.add(who, text, go_on)
        self.update()

    def status(self, text):
        if text != self.log.status:
            self.log.status = text
            self.update()

    def update(self):
        lines = self.log.lines()
        rows = max(self.log.rows, len(lines))
        if rows != self._rows:
            self._rows = rows
            self._height = 3 * MARGIN + FIELD + rows * LINE
            self._put(self.panel, 0.0, self._height / 2, 0.0, WIDTH, self._height)
        text = '\n'.join(lines)
        if text == self._shown:
            return
        self._shown, self._lines = text, len(lines)
        self.words.set_actor_location(self._at(
            MARGIN - WIDTH / 2, 2 * MARGIN + FIELD + len(lines) * LINE, -1.5))
        self.words.get_actor_component('Text3DComponent').Text = text
        self.words.SetActorHiddenInGame(not text)    # empty, it shows a dot

    # TYPING

    def focus(self):
        from ue_spawn import focus_text3d
        focus_text3d(self.child, 0.1, 'Marcus is listening (Enter to send)')

    def tick(self, dt, typing):
        """*typing*: is the line focused?"""
        text = str(self.child.get_actor_component('Text3DComponent').Text or '')
        hint = not typing and not text
        if hint != self._hint_shown:
            self._hint_shown = hint
            self.hint.SetActorHiddenInGame(not hint)
        if len(text) != self._length:
            # Long lines get smaller, so that they stay on the panel
            self._length = len(text)
            from unreal_engine import FVector
            t = TEXT_SCALE * self.s * min(1.0, (TYPED_COLS - 1) / max(1, len(text)))
            if abs(t - self.child.get_actor_scale().y) > 1e-4:
                self.child.set_actor_scale(FVector(t, t, t))
                if typing:
                    self.prompt.get_py_proxy()._reshow_caret()

    def hearing(self, state):
        """The microphone button shows what marcus.hearing is."""
        self.mic = state
        try:
            self._paint(self.mic_button, MIC_COLORS.get(state, MIC_COLORS['listening']))
        except Exception:
            pass

    def clicked(self, player, down):
        """Was the panel just clicked? *player*: the player controller."""
        pressed, self._mouse = down and not self._mouse, down
        if not pressed:
            return False
        from click_helpers import cursor_hit_actor
        hit = cursor_hit_actor(self.panel, player)
        return hit is not None and hit in (self.panel, self.field)

    def destroy(self):
        for a in (self.child, self.prompt, self.hint, self.words, self.label, self.button,
                  self.mic_label, self.mic_button, self.field, self.grip, self.panel):
            try:
                a.actor_destroy()
            except Exception:
                pass
