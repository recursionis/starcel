"""
demos.py - the coroutine slides as live scenes in Unreal (test_spawn.test_coroutines).

Each demo, left to right:
    the Verse code, in a Text3D executor (editable)
    a play sphere
    four balls in lanes between two yellow bars, like the arrows on the
    slide: Drop(Ball, Seconds) moves a ball from the top bar to the bottom one
    a cube, Next, that the code drops once the expression being shown is done
    under the lanes, the Print output

Click the sphere to run the code as the executor shows it now (edit it, then
click again); a click while it runs stops it. Ctrl+Enter in the code restarts it.

Ball colours: grey waiting, yellow moving, blue finished, red cancelled (the
red X on the slide). Paint(Ball, "green") paints one from the code.

The demo logic runs offline too (no actors): see test_demos.py.
"""

import math

from .core import Cancelled, Event, get_scheduler, next_tick, race, spawn
from .verse import exec_source

D = (0.8, 1.6, 1.1, 2.4)      # Coro1..Coro4: the arrow lengths on the slide

DEMOS = [
    ('block', f'''\
# block: one after another
Main()<suspends>:void =
    block:
        Drop(Ball1, {D[0]})
        Drop(Ball2, {D[1]})
        Drop(Ball3, {D[2]})
        Drop(Ball4, {D[3]})
    Drop(Next, 0.5)
'''),
    ('sync', f'''\
# sync: all at once, wait for all
Main()<suspends>:void =
    sync:
        Drop(Ball1, {D[0]})
        Drop(Ball2, {D[1]})
        Drop(Ball3, {D[2]})
        Drop(Ball4, {D[3]})
    Drop(Next, 0.5)
'''),
    ('race', f'''\
# race: the first to finish wins,
# the rest are cancelled
Main()<suspends>:void =
    race:
        Drop(Ball1, {D[0]})
        Drop(Ball2, {D[1]})
        Drop(Ball3, {D[2]})
        Drop(Ball4, {D[3]})
    Drop(Next, 0.5)
'''),
    ('rush', f'''\
# rush: go on after the first,
# the rest keep running
Main()<suspends>:void =
    rush:
        Drop(Ball1, {D[0]})
        Drop(Ball2, {D[1]})
        Drop(Ball3, {D[2]})
        Drop(Ball4, {D[3]})
    Drop(Next, 0.5)
    Sleep(3.0)
'''),
    ('branch', f'''\
# branch: Main goes on at once; the
# branch is cancelled when Main ends
Main()<suspends>:void =
    branch:
        Drop(Ball1, {D[0]})
        Drop(Ball2, {D[1]})
        Drop(Ball3, {D[2]})
        Drop(Ball4, {D[3]})
    Drop(Next, 2.5)
'''),
    ('defer', '''\
# defer: runs when the block exits
Main()<suspends>:void =
    defer:
        Print("world!")
    Print("hello ")
    Drop(Ball1, 1.0)
'''),
    ('race_defer', '''\
# defer runs when race cancels it
Main()<suspends>:void =
    race:
        block:
            defer:
                Paint(Ball1, "green")
            Drop(Ball1, 4.0)
        Drop(Ball2, 1.0)
    Drop(Next, 0.5)
'''),
    ('suspends', '''\
# WaitForInput(): click Ball1
F(X:int)<suspends>:int =
    Y := X + 1
    Z := WaitForInput()
    Y + Z

Main()<suspends>:void =
    Result := F(1)
    Print("F(1) =", Result)
    Drop(Next, 0.5)
'''),
]

COLORS = {
    'waiting':   (0.25, 0.25, 0.25),
    'moving':    (0.90, 0.65, 0.02),
    'done':      (0.05, 0.20, 0.90),
    'cancelled': (0.80, 0.02, 0.02),
    'input':     (0.02, 0.55, 0.80),
    'green':     (0.02, 0.60, 0.05),
    'red':       (0.80, 0.02, 0.02),
    'blue':      (0.05, 0.20, 0.90),
    'yellow':    (0.90, 0.65, 0.02),
    'white':     (0.80, 0.80, 0.80),
}

# layout, in UU (camera looks along +X: +Y is to the right, +Z up)
CODE_SCALE = 0.3            # Text3D glyphs are ~50 UU at scale 1
CHAR_W = 50.0 * CODE_SCALE
TOP, BOTTOM = 600.0, 150.0  # ball centres at the start / end of a Drop
LANE = 110.0
BALL_SCALE = 0.6            # sphere mesh is 100 UU across at scale 1
GAP = 250.0                 # between demos


class Ball:
    """A ball (or the Next cube) that moves between TOP and BOTTOM. Works
    without an actor (offline): then it only keeps its state."""

    def __init__(self, name, y=0.0, actor=None, mid=None, x=0.0):
        self.name, self.x, self.y = name, x, y
        self.actor, self.mid = actor, mid
        self.frac = 0.0
        self.color = 'waiting'

    def place(self, frac):
        self.frac = frac
        if self.actor is not None:
            from unreal_engine import FVector
            z = TOP + (BOTTOM - TOP) * frac
            self.actor.set_actor_location(FVector(self.x, self.y, z))

    def paint(self, color):
        self.color = color
        if self.mid is not None:
            from ue_math.plot_components import set_mid_color
            set_mid_color(self.mid, COLORS.get(color, COLORS['white']))

    def reset(self):
        self.place(0.0)
        self.paint('waiting')

    def __repr__(self):
        return f'<{self.name} {self.color} {self.frac:.2f}>'


async def drop(ball, seconds):
    """Move ball from the top bar to the bottom one in `seconds`."""
    sched = get_scheduler()
    t0 = sched.time
    ball.paint('moving')
    try:
        while True:
            f = (sched.time - t0) / seconds if seconds > 0 else 1.0
            ball.place(min(f, 1.0))
            if f >= 1.0:
                break
            await next_tick()
    except Cancelled:
        ball.paint('cancelled')
        raise
    ball.paint('done')


def paint(ball, color):
    ball.paint(str(color))


class Demo:

    def __init__(self, name, code, balls, next_ball):
        self.name, self.code = name, code
        self.balls, self.next = balls, next_ball
        self.task = None
        self.lines = []
        self.state = 'ready'
        self.input = None               # Event while WaitForInput waits
        # set by spawn_demo inside Unreal
        self.code_actor = None          # the executor's Text3D child
        self.out_actor = None
        self.button = None              # SphereButton (play)
        self.input_button = None        # SphereButton on Ball1 while waiting

    # what the play sphere and Ctrl+Enter do

    def click(self):
        """Sphere: start, or stop while running."""
        if self.running:
            self.stop()
        else:
            self.start()

    def restart(self, code=None):
        """Ctrl+Enter in the executor."""
        self.stop()
        self.start(code)

    @property
    def running(self):
        return self.task is not None and not self.task.done()

    def stop(self):
        if self.running:
            self.task.cancel()
        self._set_state('ready')

    def start(self, code=None):
        if code is None:
            code = self.current_code()
        for b in self.balls + [self.next]:
            b.reset()
        self.lines = []
        self._show_output()
        ns = {
            '__name__': f'coroutine_demo_{self.name}',
            'Drop': drop, 'Paint': paint, 'Print': self.print,
            'WaitForInput': self.wait_for_input, 'Next': self.next,
        }
        for i, b in enumerate(self.balls):
            ns[f'Ball{i + 1}'] = b
        try:
            exec_source(code, ns, filename=f'<coroutine demo {self.name}>')
            main = ns.get('Main')
            if main is None:
                raise NameError('the code defines no Main()<suspends>')
        except Exception as e:
            self.print(f'{type(e).__name__}: {e}')
            self._set_state('error')
            return
        self._set_state('playing')      # before: Main may fail at once
        self.task = spawn(self._run(main), name=f'demo {self.name}')
        self.task.add_done_callback(self._finished)

    async def _run(self, main):
        """Main(), its error shown under the lanes rather than logged."""
        try:
            await main()
        except Exception as e:
            self.print(f'{type(e).__name__}: {e}')
            return 'error'
        return 'ok'

    def current_code(self):
        if self.code_actor is not None:
            try:
                t3d = self.code_actor.get_actor_component('Text3DComponent')
                text = str(t3d.Text or '')
                if text.strip():
                    return text
            except Exception:
                pass
        return self.code

    # names the code can use

    def print(self, *args):
        text = ' '.join(str(a) for a in args)
        self.lines.append(text)
        self._show_output()
        try:
            import unreal_engine as ue
            ue.log(f'[{self.name}] {text}')
        except ImportError:
            pass

    async def wait_for_input(self):
        """Ball1 bobs and can be clicked; returns 40 when it is."""
        ball = self.balls[0]
        self.input = Event()
        self._make_input_button(ball)
        ball.paint('input')
        try:
            return await race(self.input, self._bob(ball))
        finally:
            self.input = None
            self._drop_input_button()
            ball.reset()

    def give_input(self, value=40):
        if self.input is not None:
            self.input.signal(value)

    async def _bob(self, ball):
        sched = get_scheduler()
        t0 = sched.time
        while True:
            ball.place(0.12 * abs(math.sin(3.0 * (sched.time - t0))))
            await next_tick()

    # internals

    def _finished(self, task):
        if task is not self.task:
            return
        failed = not task.cancelled() and task.result() == 'error'
        self._set_state('error' if failed else 'ready')

    def _set_state(self, state):
        self.state = state
        if self.button is not None:
            try:
                self.button.show_state(state)
            except Exception:
                pass

    def _show_output(self):
        if self.out_actor is None:
            return
        try:
            t3d = self.out_actor.get_actor_component('Text3DComponent')
            t3d.Text = '\n'.join(self.lines[-5:])
        except Exception:
            pass

    def _make_input_button(self, ball):
        if ball.actor is None:
            return
        from system_tools.sphere_buttons import SphereButton
        self.input_button = SphereButton(ball.actor, f'coroutines {self.name} input',
                                         lambda: self.give_input(40), ball.mid)

    def _drop_input_button(self):
        button, self.input_button = self.input_button, None
        if button is None:
            return
        from system_tools import sphere_buttons
        sphere_buttons.unregister(button)
        try:
            button.uobject.set_actor_scale(button.base_scale)
        except Exception:
            pass

    def buttons(self):
        return [b for b in (self.button, self.input_button) if b is not None]

    def forget(self):
        """The world is gone (or a new run replaces this demo)."""
        if self.task is not None and not self.task.done():
            self.task.cancel()
        from system_tools import sphere_buttons
        for b in self.buttons():
            sphere_buttons.unregister(b)
        self.button = self.input_button = None


def offline_demo(name):
    """A Demo with no actors, for tests."""
    code = dict(DEMOS)[name]
    return Demo(name, code, [Ball(f'Ball{i + 1}') for i in range(4)], Ball('Next'))


# --------------------------------------------------------------------------
# Unreal
# --------------------------------------------------------------------------

_demos = []
_ticker_task = None


def demo_width(code):
    code_w = max(len(line) for line in code.splitlines()) * CHAR_W
    return code_w + 260.0 + 5 * LANE + 60.0


def total_width(names=None):
    chosen = [c for n, c in DEMOS if names is None or n in names]
    return sum(demo_width(c) for c in chosen) + GAP * max(0, len(chosen) - 1)


def spawn_demos(base_y=0.0, x=0.0, names=None):
    """Spawn every demo (or those in names) side by side from base_y along +Y.
    Returns the Demo objects."""
    global _demos
    for d in _demos:
        d.forget()
    _demos = []
    y = base_y
    for name, code in DEMOS:
        if names is not None and name not in names:
            continue
        _demos.append(spawn_demo(name, code, y, x))
        y += demo_width(code) + GAP
    _ensure_ticking()
    return list(_demos)


def spawn_demo(name, code, y, x=0.0):
    from unreal_engine import FVector
    from ue_spawn import spawn_primitive, spawn_text3d, spawn_text3d_executor
    from ue_math.plot_components import make_mid
    from system_tools.sphere_buttons import SphereButton

    code_w = max(len(line) for line in code.splitlines()) * CHAR_W
    s = CODE_SCALE
    executor = spawn_text3d_executor(text=code, location=FVector(x, y, TOP + 60),
                                     scale=FVector(s, s, s),
                                     name=f'CoroutineDemo_{name}')

    def ball_actor(shape, at_y, scale, color):
        a = spawn_primitive(shape, location=FVector(x, at_y, TOP),
                            scale=FVector(scale, scale, scale))
        mid = make_mid(a.StaticMeshComponent, 0, COLORS[color]) if a else None
        return a, mid

    # play sphere, between the code and the lanes
    play, play_mid = ball_actor('sphere', y + code_w + 130, 0.9, 'green')
    lanes_y = y + code_w + 260

    balls = []
    for i in range(4):
        by = lanes_y + i * LANE
        a, mid = ball_actor('sphere', by, BALL_SCALE, 'waiting')
        balls.append(Ball(f'Ball{i + 1}', by, a, mid, x))
    ny = lanes_y + 4 * LANE + 20
    a, mid = ball_actor('cube', ny, BALL_SCALE * 0.8, 'waiting')
    next_ball = Ball('Next', ny, a, mid, x)

    # the yellow bars of the slide, across the four lanes
    bar_len = 3 * LANE + 80
    for z in (TOP + 45, BOTTOM - 45):
        bar = spawn_primitive('cube', location=FVector(x, lanes_y + 1.5 * LANE, z),
                              scale=FVector(0.05, bar_len / 100.0, 0.05))
        if bar:
            make_mid(bar.StaticMeshComponent, 0, COLORS['yellow'])

    labels = []
    for b in balls + [next_ball]:
        t = spawn_text3d(text=b.name, location=FVector(x, b.y - 30, TOP + 110),
                         scale=FVector(0.15, 0.15, 0.15),
                         generate_overlap_events=False, enable_collision=False)
        labels.append(t)
    out = spawn_text3d(text='', location=FVector(x, lanes_y - 30, BOTTOM - 90),
                       scale=FVector(0.2, 0.2, 0.2),
                       generate_overlap_events=False, enable_collision=False)

    demo = Demo(name, code, balls, next_ball)
    demo.labels = labels
    demo.out_actor = out
    demo.code_actor = getattr(executor, 'text3d_actor', None) if executor else None
    if executor is not None:
        executor.run_override = demo.restart    # Ctrl+Enter runs it as Verse
    if play is not None:
        demo.button = SphereButton(play, f'coroutines {name}', demo.click, play_mid)
        demo.button.show_state('ready')
    for b in balls + [next_ball]:
        b.reset()
    return demo


def _ensure_ticking():
    """The play spheres need SphereButton.tick every frame: a coroutine."""
    global _ticker_task
    if _ticker_task is None or _ticker_task.done():
        _ticker_task = spawn(_tick_buttons(), name='coroutine demo buttons')


async def _tick_buttons():
    sched = get_scheduler()
    last = sched.time
    failed = False
    while True:
        await next_tick()
        dt, last = sched.time - last, sched.time
        for d in list(_demos):
            for b in d.buttons():
                try:
                    b.tick(dt)
                except Exception as e:
                    if not failed:
                        failed = True
                        print(f'coroutine demos: button tick failed: {e!r}')
