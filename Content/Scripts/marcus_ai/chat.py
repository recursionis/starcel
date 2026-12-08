"""
chat.py - marcus(): the conversation, on Unreal's thread

    marcus("Hello")         say something to him
    marcus.chat()           open the text to type into (like clicking him)
    marcus.listen()         say it into the microphone instead (again: done)
    marcus.stop()           be quiet
    marcus.forget()         start a new conversation
    marcus.play('Frolic')   act out a clip or posture
    marcus.come()           walk to the player

Gemini (brain.py), the voice and the ears (ears.py) run on threads of their
own. They leave what they have in queues, which tick() empties; Unreal is only
touched in tick().
"""

import math
import os
import queue
import textwrap
import threading
import time
from concurrent.futures import Future, TimeoutError

from marcus_ai import animations, config, voice
from marcus_ai.brain import Brain
from marcus_ai.ears import Ears
from marcus_ai.tools import ToolError, Toolbox

GAME_TIMEOUT = 120.0        # seconds for a tool to run in the game
ASK_TIMEOUT = 180.0         # seconds to answer a question
LINGER = 8.0                # seconds the last words stay
MAX_ASKED = 1500            # characters of a question that are shown
WRAP = 36                   # characters per line
TEXT_SCALE = 0.16           # of a BP_Cell text, at Marcus's scale 1
LINE = 13.0                 # UU between lines of it
NO = {'n', 'no', 'nah', 'nope', 'stop', 'cancel', "don't"}
YES = {'y', 'yes', 'yeah', 'yep', 'ok', 'okay', 'sure', 'do it', 'go ahead'}


def _log(text, warning=False):
    """Only on Unreal's thread."""
    try:
        import unreal_engine as ue
        (ue.log_warning if warning else ue.log)(f'marcus: {text}')
    except (ImportError, SyntaxError, AttributeError):
        print(f'marcus: {text}')


def in_game():
    """Is a window of this process the one that the user is in? (Not the
    popped out chat window, which is ours but not the game.)"""
    try:
        import ctypes
        from ctypes import wintypes
        from marcus_ai import popout
        user32 = ctypes.WinDLL('user32')
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND,
                                                    ctypes.POINTER(wintypes.DWORD)]
        pid = wintypes.DWORD()
        front = user32.GetForegroundWindow()
        if front and front in popout.windows:
            return False
        user32.GetWindowThreadProcessId(front, ctypes.byref(pid))
        return pid.value == os.getpid()
    except (AttributeError, ImportError, OSError):
        return True                 # not Windows, where typing isn't read that way


class Question:
    def __init__(self, text):
        self.text, self.yes, self.ready = text, False, threading.Event()

    def answer(self, yes):
        self.yes = yes
        self.ready.set()


class Marcus:

    def __init__(self, make_brain=Brain, make_ears=Ears):
        self._make_brain, self._make_ears = make_brain, make_ears
        self.actor = self.body = None
        self.box = None             # a chatbox.ChatBox, where a map has one
        self.always_face = False    # turn to the player even when idle
        self._reset()

    def _reset(self):
        self.life = getattr(self, 'life', 0) + 1    # a new world, or the user said stop
        self.brain = None
        self._events = queue.Queue()        # (life, kind, text) from the brain
        self._calls = queue.Queue()         # (name, given, future) for Unreal's thread
        self._to_voice = queue.Queue()      # (speech, clip name, words)
        self._to_say = queue.Queue()        # (speech, clip name, voice.Clip, error)
        self._voice_thread = None
        self.speech = 0                     # goes up when he is interrupted
        self._waiting = 0                   # spoken pieces that are not ready
        self._thinking = False
        self._questions = []
        self._last = ('', 0.0)
        self._sound = self._wave = None
        self._bubble = self._prompt = None
        self._bubble_text, self._clear_at = '', None
        self._bubble_lines = 1
        self._voice_errors = set()
        self._now = 0.0
        self._spawned = False
        self._left_typing = False   # was the user typing when they left the game?
        self._ears = None           # an ears.Ears while it listens or transcribes
        self.hearing = None         # None, 'listening' or 'transcribing'

    # FOR THE USER

    def __call__(self, text='Hello'):
        text = str(text).strip()
        if not text:
            return
        last, when = self._last
        if text == last and (self._thinking or time.monotonic() - when < 1.0):
            if not self._questions:
                return              # the cell was clicked again
        self._last = (text, time.monotonic())
        if self.box is not None:
            self.box.add('You', text)
        if self._questions:
            word = text.lower().strip(' .!')
            self._questions[0].answer(word in YES)
            if word in YES or word in NO:
                return              # anything else is a no and a message
        self._ensure_spawned()
        self.stop()
        if self.box is not None:
            self.box.log.end()
        self._thinking = True
        if self.body is not None:
            self.body.face_player = True
            clip = animations.reaction(text)
            if clip:
                self.body.mind.do(clip)
        self._ensure_brain().send(text)

    def run(self, text):
        """What the prompt (pyactor_shell_executor) calls."""
        if in_game():
            self(text)

    def listen(self):
        """Hear what is said into the microphone (ears.py) and send it, as if
        typed. It ends at a pause after speaking; called again while it
        listens, it ends there."""
        if self._ears is not None:
            if self.hearing == 'listening':
                self._ears.stop()
            return
        try:
            cfg = config.load()
        except ValueError as e:
            _log(str(e), True)
            self._show(str(e))
            return
        self._ensure_spawned()
        if not self._questions:
            self.stop()             # and not hear himself
        life, events = self.life, self._events
        ears = self._make_ears(cfg)
        self._ears, self.hearing = ears, 'listening'
        ears.start(lambda kind, value: events.put((life, 'hear', (ears, kind, value))))

    def stop(self):
        """Stop talking, and listening."""
        if self._ears is not None:
            self._ears.cancel()
            self._ears = self.hearing = None
        self.speech += 1
        self._waiting = 0
        if self._sound is not None:
            try:
                self._sound.Stop()
            except Exception:
                pass
            self._sound = None
        if self.body is not None:
            self.body.mouth.clip = None
        self._show('')

    def forget(self):
        self._ensure_brain().forget()
        _log('a new conversation starts with the next message')

    def play(self, name):
        found = animations.find(name)
        if found is None:
            _log(f'no clip called {name}. There are: {", ".join(animations.ALL)}', True)
        elif self.body is not None:
            self.body.mind.do(found)

    def come(self, teleport=False):
        if self.body is not None:
            self.body.go_to(None, teleport)

    def chat(self):
        """Open the prompt, or go back to it."""
        from unreal_engine import FRotator, FVector
        from ue_spawn import focus_text3d, spawn_focused_shell_executor
        if self.body is None:
            return
        self.body.face_player = True
        if self.box is not None:
            self.box.focus()
            return
        loc, yaw, s = self._beside(14.0)
        child = getattr(self._prompt, 'text3d_actor', None) if self._alive(self._prompt) else None
        if child is None or not self._alive(child):
            self._prompt = spawn_focused_shell_executor(
                '', location=loc, rotation=FRotator(0, 0, yaw),
                scale=FVector(s, s, s), shell=self, name='MarcusPrompt')
        else:
            self._prompt.set_actor_location(loc)
            self._prompt.set_actor_rotation(FRotator(0, 0, yaw))
            focus_text3d(child, 0.1, 'Marcus is listening (Enter to send)')

    @property
    def typing(self):
        """Is the prompt focused?"""
        try:
            from actors.pyactor_global_click import PyActorGlobalClick
            focused = PyActorGlobalClick.get_focused_actor()
            prompt = self.box.prompt if self.box is not None else self._prompt
            return focused is not None and focused is getattr(prompt, 'text3d_actor', None)
        except Exception:
            return False

    @staticmethod
    def _shorten(text):
        if len(text) <= MAX_ASKED:
            return text
        return text[:MAX_ASKED] + f'\n(and {len(text) - MAX_ASKED} more characters, in the log)'

    def _ensure_spawned(self):
        if self.actor is None and not self._spawned:
            from marcus_ai.game import spawn_marcus
            self._spawned = True    # he attaches on his first tick
            spawn_marcus()

    @staticmethod
    def _user_is_typing():
        try:
            from actors.pyactor_global_click import PyActorGlobalClick
            return PyActorGlobalClick.is_any_focused()
        except Exception:
            return False

    # FOR THE ACTOR

    def attach(self, actor, body):
        self.actor, self.body = actor, body
        self._ensure_brain().start()

    def detach(self, actor):
        """The actor is gone (with its world, or alone)."""
        if actor is not self.actor and self.actor is not None:
            return
        for q in self._questions:
            q.answer(False)
        if self._ears is not None:
            self._ears.cancel()
        if self.brain is not None:
            self.brain.close()
        self._to_voice.put(None)
        for a in (self._bubble, self._prompt and getattr(self._prompt, 'text3d_actor', None),
                  self._prompt):
            try:
                if a:
                    a.actor_destroy()
            except Exception:
                pass
        try:
            if self._sound is not None:
                self._sound.Stop()
        except Exception:
            pass
        calls = self._calls
        self.actor = self.body = None
        self._reset()
        while not calls.empty():
            future = calls.get()[2]
            if future.set_running_or_notify_cancel():
                future.set_exception(RuntimeError('The game ended.'))

    def tick(self, dt):
        self._now += dt
        self._guard_typing()
        self._run_calls()
        self._take_events()
        if self.body.tick(dt):
            self._sound = None
            self._clear_at = self._now + LINGER
        if not self.body.mouth.speaking:
            self._say_next()
        box = self.box
        if box is not None and getattr(box, 'mic', self.hearing) != self.hearing:
            box.hearing(self.hearing)       # its microphone button
        mind = self.body.mind
        mind.mode = ('talk' if self.body.mouth.speaking else
                     'think' if self._thinking or self._waiting
                     or self.hearing == 'transcribing' else
                     'listen' if self.typing or self.hearing
                     or getattr(self.box, 'listening', False)
                     else 'idle')
        if mind.mode != 'idle' and self.body.target is None:
            self.body.face_player = True
        elif mind.mode == 'idle':
            self.body.face_player = self.always_face and self.body.target is None
        if self._clear_at is not None and self._now > self._clear_at and not self._questions:
            self._show('')
        self._follow()

    def _guard_typing(self):
        """The typing system reads the keyboard wherever the user types. What is
        typed in other programs must not get to Gemini, so leaving the game leaves
        the prompt, and coming back goes back to it."""
        typing = self.typing
        if not typing and not self._left_typing:
            return
        here = in_game()
        if typing and not here:
            from actors.pyactor_text3d import PyActorText3D
            PyActorText3D._unfocus()
            self._left_typing = True
        elif self._left_typing and here:
            self._left_typing = False
            if not typing and not self._user_is_typing():
                self.chat()

    # BETWEEN THREADS

    def _ensure_brain(self):
        if self.brain is None:
            life, events, calls = self.life, self._events, self._calls
            questions = self._questions

            def game(name, given):
                f = Future()
                if life != self.life:
                    raise RuntimeError('The game ended.')
                calls.put((name, given, f))
                try:
                    return f.result(GAME_TIMEOUT)
                except TimeoutError:
                    f.cancel()
                    raise ToolError('The game took too long.')

            def ask(text):
                q = Question(text)
                questions.append(q)
                events.put((life, 'ask', q))
                q.ready.wait(ASK_TIMEOUT)
                questions.remove(q)
                events.put((life, 'asked', q))
                return q.yes

            self.brain = self._make_brain(lambda kind, text: events.put((life, kind, text)),
                                          Toolbox(game, ask))
        return self.brain

    def _run_calls(self):
        while not self._calls.empty():
            name, given, future = self._calls.get()
            if not future.set_running_or_notify_cancel():
                continue
            try:
                from marcus_ai import game
                future.set_result(game.TOOLS[name](given, self))
            except BaseException as e:
                future.set_exception(e)

    def _take_events(self):
        while not self._events.empty():
            life, kind, text = self._events.get()
            if life != self.life:
                continue
            if kind == 'say':
                for clip, words in animations.parse_reply(text):
                    self._waiting += 1
                    self._to_voice.put((self.speech, clip, words))
                self._ensure_voice()
            elif kind == 'status':
                clip = animations.TOOL_CLIPS.get(text)
                if clip:
                    self.body.mind.do(clip)
                if not self.body.mouth.speaking and not self._waiting:
                    self._show('' if text == 'thinking' and self.box is None else
                               f'({text.replace("_", " ")})', keep=self.box is not None)
            elif kind == 'ask':
                _log(f'asks: {text.text}')
                self.body.mind.do('Question')
                self._show(self._shorten(text.text) + '\n\nYes or no?', keep=True)
                if not self._user_is_typing():
                    self.chat()
            elif kind == 'asked':
                self._show('')
            elif kind == 'error':
                _log(text, True)
                self.body.mind.do('Worry')
                self._show(text)
                self._clear_at = self._now + 3 * LINGER
            elif kind == 'done':
                self._thinking = False
                if self.box is not None:
                    if self.box.log.status.startswith('('):
                        self.box.status('')
                self._last = ('', 0.0) if not self._questions else self._last
            elif kind == 'hear':
                self._heard(*text)

    def _heard(self, ears, kind, value):
        """What the ears (ears.py) tell, on Unreal's thread."""
        if ears is not self._ears:
            return                  # stopped since
        if kind == 'status':
            self.hearing = value
            if not self._questions:
                self._show(f'({value})', keep=True)
            return
        self._ears = self.hearing = None
        if kind == 'error':
            _log(f'could not hear: {value}', True)
            if not self._questions:
                self._show(value)
                self._clear_at = self._now + 3 * LINGER
        elif value:
            self(value)
        elif not self._questions:
            self._show("Marcus didn't hear anything.")

    def _ensure_voice(self):
        if self._voice_thread is None:
            self._voice_thread = threading.Thread(
                target=self._voice_loop, args=(self._to_voice, self._to_say),
                daemon=True, name='marcus-voice')
            self._voice_thread.start()

    def _voice_loop(self, todo, done):
        while True:
            item = todo.get()
            if item is None:
                return
            speech, clip, words = item
            if speech != self.speech:
                continue
            try:
                spoken, error = voice.speak(words, config.load())
            except Exception as e:
                spoken, error = voice.Clip(words), f'{type(e).__name__}: {e}'
            done.put((speech, clip, spoken, error))

    # SPEAKING

    def _say_next(self):
        if self._questions:
            return
        while not self._to_say.empty():
            speech, clip, spoken, error = self._to_say.get()
            if speech != self.speech:
                continue
            self._waiting -= 1
            if error and error not in self._voice_errors:
                self._voice_errors.add(error)
                _log(f'no voice: {error} (see {config.path("config.json")})', True)
            if clip:
                self.body.mind.do(clip)
            if not spoken.text:
                continue
            _log(spoken.text)
            if self.box is not None:
                self.box.status('')
                self.box.add('Marcus', spoken.text, go_on=True)
                self._show('', box=False)
            else:
                self._show(spoken.text, keep=True)
            self.body.mouth.speak(spoken)
            if spoken.pcm:
                try:
                    self._play_sound(spoken)
                except Exception as e:
                    _log(f'could not play the voice: {e}', True)
            return

    def _play_sound(self, spoken):
        import unreal_engine as ue
        from unreal_engine import FRotator
        from unreal_engine.classes import GameplayStatics, SoundWaveProcedural
        wave = ue.new_object(SoundWaveProcedural)
        wave.SampleRate, wave.NumChannels = voice.RATE, 1
        wave.Duration, wave.SoundGroup, wave.bLooping = spoken.seconds + 1.0, 0, False
        wave.queue_audio(spoken.pcm)
        self._wave = wave           # kept from garbage collection
        self._sound = GameplayStatics.SpawnSoundAtLocation(
            self.actor.get_world(), wave, self.actor.get_actor_location(), FRotator(0, 0, 0),
            float(config.load().get('volume', 1.0)), 1.0, 0.0, None, None, True)

    # WORDS IN THE WORLD

    @staticmethod
    def _alive(actor):
        try:
            return actor is not None and actor.is_valid() is not False
        except AttributeError:
            return True
        except Exception:
            return False

    def _beside(self, height):
        """Location, yaw and scale for text that the player reads left to
        right, to the right of him and *height* above his feet."""
        from unreal_engine import FVector
        here, s = self.actor.get_actor_location(), self.body.scale()
        cam, _ = self.body.player()
        yaw = math.degrees(math.atan2(here.y - cam.y, here.x - cam.x))
        a = math.radians(yaw + 90)
        # A little towards the player, so that it isn't inside him
        b = math.radians(yaw + 180)
        x = here.x + s * (45 * math.cos(a) + 25 * math.cos(b))
        y = here.y + s * (45 * math.sin(a) + 25 * math.sin(b))
        return FVector(x, y, here.z + height * s), yaw, TEXT_SCALE * s

    def _show(self, text, keep=False, box=True):
        """Words beside him, or at the end of the box. *keep*: until they are replaced."""
        if self.box is not None and box:
            self._clear_at = None if keep or not text else self._now + LINGER
            self.box.status(text)
            return
        lines = []
        for line in text.split('\n'):
            lines += textwrap.wrap(line, WRAP, replace_whitespace=False,
                                   drop_whitespace=False) or ['']
        text = '\n'.join(lines)
        self._clear_at = None if keep or not text else self._now + LINGER
        self._bubble_lines = len(lines)
        if text == self._bubble_text:
            return
        self._bubble_text = text
        if self.actor is None:
            return
        if not text and self._bubble is None:
            return
        try:
            if not self._alive(self._bubble):
                from unreal_engine import FRotator, FVector
                from ue_spawn import spawn_text3d
                loc, yaw, s = self._beside(30.0 + LINE * len(lines))
                self._bubble = spawn_text3d(text, loc, FRotator(0, 0, yaw), FVector(s, s, s),
                                            generate_overlap_events=False, enable_collision=False)
            else:
                self._bubble.get_actor_component('Text3DComponent').Text = text
                self._bubble.SetActorHiddenInGame(not text)
        except Exception as e:
            _log(f'could not show text: {e}', True)

    def _follow(self):
        if self._bubble is None or not self._bubble_text:
            return
        from unreal_engine import FRotator
        try:
            loc, yaw, _ = self._beside(30.0 + LINE * self._bubble_lines)
            self._bubble.set_actor_location(loc)
            self._bubble.set_actor_rotation(FRotator(0, 0, yaw))
        except Exception:
            self._bubble = None


marcus = Marcus()
