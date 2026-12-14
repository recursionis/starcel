"""
examples.py - manim scenes for the math tests (test_spawn.test_manim).

Only the worker imports this file; Unreal reads EXAMPLES with client.example_names().
"""

from manimlib import *
from manimlib.mobject.boolean_ops import Union as UnionShape      # manimlib's own
from manimlib.mobject.boolean_ops import Difference, Exclusion, Intersection

from ue_math.manim_render.rings import PowerRings

EXAMPLES = (
    'FourierEpicycles', 'RiemannSums', 'ComplexMaps', 'LinearMap',
    'TaylorSeries', 'VectorFieldFlow', 'DoublePendulumChaos', 'HilbertCurve',
    'LorenzAttractor', 'SurfaceMorph', 'HopfFibration', 'BooleanAndText',
    'SecretKinks', 'SineBifurcation', 'BifurcationToMandelbrot',
    'MandelbrotOrbitCloud', 'SpinningPinch', 'MandelbrotJuliaSolid',
    'AnalyticContinuation', 'PrimeCounting', 'IdentitySameLocation',
)


def polyline(points, closed=False, **style):
    points = [np.array(p, float) for p in points]
    if closed:
        points.append(points[0])
    return VMobject(**style).set_points_as_corners(points)


def title(text, **kw):
    return Text(text, font_size=36, **kw).to_corner(UL, buff=0.4)


class FourierEpicycles(Scene):
    """A star drawn by a chain of rotating vectors."""

    def construct(self):
        n, terms, seconds = 400, 41, 9
        corners = [np.exp(1j * (PI/2 + k * TAU/10)) * (2.9 if k % 2 == 0 else 1.25)
                   for k in range(10)]
        corners.append(corners[0])
        t = np.linspace(0, 10, n, endpoint=False)
        k = t.astype(int)
        shape = np.array(corners)[k] + (t - k) * (np.array(corners)[k + 1] - np.array(corners)[k])
        coefficients = np.fft.fft(shape) / n
        freqs = np.fft.fftfreq(n, 1 / n).astype(int)
        order = sorted(range(n), key=lambda i: -abs(coefficients[i]))
        order = [i for i in order if freqs[i] != 0][:terms]

        clock = ValueTracker(0)

        def chain():
            z = np.cumsum([0j] + [coefficients[i] * np.exp(TAU * 1j * freqs[i] * clock.get_value())
                                  for i in order])
            return np.stack([z.real, z.imag, 0 * z.real], axis=1) + 1.2 * RIGHT

        circles = VGroup(*(Circle(radius=abs(coefficients[i]), stroke_width=1,
                                  stroke_color=BLUE_D, stroke_opacity=0.7) for i in order[:20]))
        arms = VMobject(stroke_color=WHITE, stroke_width=2)
        tip = GlowDot(radius=0.25, color=YELLOW)

        def update_circles(group):
            for circle, centre in zip(group, chain()):
                circle.move_to(centre)
        circles.add_updater(update_circles)
        arms.add_updater(lambda m: m.set_points_as_corners(chain()))
        tip.add_updater(lambda m: m.move_to(chain()[-1]))
        trace = TracedPath(lambda: chain()[-1], stroke_color=YELLOW, stroke_width=4)
        self.add(title('Fourier epicycles'), circles, arms, trace, tip)
        self.play(clock.animate.set_value(1), run_time=seconds, rate_func=linear)
        for m in (circles, arms):
            m.clear_updaters()
        self.play(FadeOut(circles), FadeOut(arms), FadeOut(tip))


class RiemannSums(Scene):
    """Rectangles filling the area under a curve."""

    def construct(self):
        axes = Axes((0, 5, 1), (0, 4, 1), width=9, height=5.2).shift(0.5 * DOWN)

        def f(x):
            return 1.6 + np.sin(1.5 * x) + 0.18 * x

        exact = 1.6 * 4 + (np.cos(0.75) - np.cos(6.75)) / 1.5 + 0.09 * (4.5**2 - 0.5**2)
        graph = axes.get_graph(f, x_range=(0.2, 4.8), color=YELLOW)
        self.play(ShowCreation(axes), Write(title('Riemann sums')))
        self.play(ShowCreation(graph))

        label = Text('area', font_size=36).to_corner(UR).shift(2.2 * LEFT)
        number = DecimalNumber(0, num_decimal_places=4).next_to(label, RIGHT)
        self.add(label, number)
        rects = None
        for dx in (1.0, 0.5, 0.25, 0.125, 0.0625):
            new = axes.get_riemann_rectangles(graph, x_range=(0.5, 4.5), dx=dx,
                                              stroke_width=0.6, fill_opacity=0.75)
            total = sum(f(x) * dx for x in np.arange(0.5, 4.5 - 1e-9, dx))
            if rects is None:
                self.play(LaggedStartMap(GrowFromEdge, new, lambda r: (r, DOWN)),
                          ChangeDecimalToValue(number, total))
                rects = new
            else:
                self.play(Transform(rects, new), ChangeDecimalToValue(number, total))
            self.bring_to_front(graph)
            self.wait(0.3)
        area = axes.get_riemann_rectangles(graph, x_range=(0.5, 4.5), dx=0.02,
                                           stroke_width=0, colors=(BLUE, GREEN))
        self.play(FadeTransform(rects, area), ChangeDecimalToValue(number, exact),
                  number.animate.set_color(YELLOW))
        self.wait(0.5)


class ComplexMaps(Scene):
    """A grid carried along by z^2, exp and 1/z."""

    def construct(self):
        for name, f, x, y in ((r'z \rightarrow z^2', lambda z: z * z, 2.2, 2.2),
                              (r'z \rightarrow e^z', np.exp, 2.0, PI),
                              (r'z \rightarrow 1/z', lambda z: 1 / (z if abs(z) > 0.05 else 0.05),
                               3.0, 3.0)):
            lines = VGroup()
            for v in np.linspace(-1, 1, 15):
                lines.add(Line([v*x, -y, 0], [v*x, y, 0],
                               stroke_color=interpolate_color(BLUE, TEAL, (v + 1) / 2)))
                lines.add(Line([-x, v*y, 0], [x, v*y, 0],
                               stroke_color=interpolate_color(YELLOW, RED, (v + 1) / 2)))
            lines.set_stroke(width=2.5)
            for line in lines:
                line.insert_n_curves(60)
            label = Tex(name, font_size=56).to_corner(UL)
            self.play(ShowCreation(lines, lag_ratio=0.02), FadeIn(label), run_time=1)
            self.play(lines.animate.apply_complex_function(f), run_time=3)
            self.wait(0.4)
            self.play(FadeOut(lines), FadeOut(label), run_time=0.6)


class LinearMap(Scene):
    """What a matrix does to the plane, its eigenvectors and an area."""

    def construct(self):
        a = np.array([[2.0, 1.0], [1.0, 2.0]]) * 0.8
        plane = NumberPlane((-6, 6), (-4, 4))
        square = Polygon(ORIGIN, RIGHT, RIGHT + UP, UP, fill_color=YELLOW, fill_opacity=0.45,
                         stroke_color=YELLOW, stroke_width=2)
        basis = VGroup(Vector(RIGHT, color=GREEN), Vector(UP, color=RED))
        eigen = VGroup(Vector(0.9 * (RIGHT + UP), color=PINK), Vector(0.9 * (RIGHT + DOWN), color=TEAL))
        spans = VGroup(Line(4 * DL, 4 * UR), Line(4 * UL, 4 * DR)).set_stroke(GREY_B, 1)
        matrix = Matrix([['1.6', '0.8'], ['0.8', '1.6']]).scale(0.9).to_corner(UL)

        self.play(ShowCreation(plane, lag_ratio=0.01), run_time=1.2)
        self.play(FadeIn(square), *map(GrowArrow, basis), Write(matrix))
        self.play(ShowCreation(spans), *map(GrowArrow, eigen))
        self.play(*(m.animate.apply_matrix(a) for m in (plane, square)),
                  *(Transform(v, Vector(a @ v.get_end()[:2], color=v.get_color()))
                    for v in (*basis, *eigen)), run_time=3)
        det = Tex(r'\det = 1.92', font_size=48).move_to(square).shift(2.6 * RIGHT + 1.2 * DOWN)
        self.play(Write(det), Indicate(square))
        self.play(*(m.animate.apply_matrix(np.linalg.inv(a)) for m in (plane, square)),
                  *(Transform(v, Vector(np.linalg.inv(a) @ v.get_end()[:2], color=v.get_color()))
                    for v in (*basis, *eigen)), FadeOut(det), run_time=2)


class TaylorSeries(Scene):
    """Polynomials hugging sin x ever further out."""

    def construct(self):
        axes = Axes((-9, 9, 3), (-3, 3, 1), width=13, height=6)
        sine = axes.get_graph(np.sin, x_range=(-9, 9, 0.1), color=YELLOW)
        sine.set_stroke(width=5)
        self.play(ShowCreation(axes), run_time=0.8)
        self.play(ShowCreation(sine))

        def polynomial(degree):
            def p(x):
                total, term = 0.0, x
                for k in range(1, degree + 1, 2):
                    total += term
                    term *= -x * x / ((k + 1) * (k + 2))
                return total
            return p

        terms = ['x', r'-\frac{x^3}{3!}', r'+\frac{x^5}{5!}', r'-\frac{x^7}{7!}',
                 r'+\frac{x^9}{9!}', r'-\frac{x^{11}}{11!}']
        colors = [BLUE, TEAL, GREEN, GOLD, RED, PURPLE]
        formula = VGroup(*(Tex(s, font_size=40, color=c) for s, c in zip(terms, colors)))
        formula.arrange(RIGHT, buff=0.2).to_edge(UP, buff=0.25)

        def graph(i):
            p = polynomial(2 * i + 1)
            xs = [x for x in np.linspace(-9, 9, 361) if abs(p(x)) < 3.4]
            # the part connected to the origin
            left = max([x for x in np.linspace(-9, 0, 181) if abs(p(x)) >= 3.4], default=-9)
            right = min([x for x in np.linspace(0, 9, 181) if abs(p(x)) >= 3.4], default=9)
            xs = [x for x in xs if left <= x <= right]
            return axes.get_graph(p, x_range=(xs[0], xs[-1], 0.1), color=colors[i])

        current = graph(0)
        self.play(ShowCreation(current), Write(formula[0]))
        for i in range(1, len(terms)):
            self.play(Transform(current, graph(i)), FadeIn(formula[i], 0.3 * DOWN), run_time=0.9)
            self.wait(0.2)
        self.play(FlashAround(formula))


class VectorFieldFlow(Scene):
    """A dipole: its arrows, then the current along them."""

    def construct(self):
        plane = NumberPlane((-7, 7, 1), (-4, 4, 1), faded_line_ratio=0,
                            background_line_style=dict(stroke_opacity=0.25))
        charges = ((-2.0, 1.0), (2.0, -1.0))

        def field(x, y):
            out = np.zeros(2)
            for at, q in charges:
                d = np.array([x - at, y])
                out += q * d / max(d @ d, 0.15) ** 1.2
            return 2.0 * out

        arrows = VectorField(field, plane, step_multiple=2.0, magnitude_range=(0, 2))
        dots = VGroup(*(Dot(at * RIGHT, radius=0.18, color=RED if q > 0 else BLUE)
                        for at, q in charges))
        self.add(plane)
        self.play(FadeIn(dots), LaggedStartMap(GrowArrow, arrows, lag_ratio=0.01), run_time=2)
        self.play(arrows.animate.set_opacity(0.35), run_time=0.6)
        lines = StreamLines(field, plane, step_multiple=2.0, n_repeats=2, stroke_width=3, arc_len=3,
                            magnitude_range=(0, 2))
        self.add(AnimatedStreamLines(lines, lag_range=2), dots)
        self.wait(5)


def pendulum_derivatives(s):
    """
    As in ue_math_examples.py, copied because the worker can't import that
    file: it needs the plotter and so Unreal. s = [theta1, theta2, p1, p2].
    """
    th1, th2, p1, p2 = s
    cos_d, sin_d = np.cos(th1 - th2), np.sin(th1 - th2)
    k = 6.0 / (16.0 - 9.0 * cos_d * cos_d)
    d1 = k * (2.0 * p1 - 3.0 * cos_d * p2)
    d2 = k * (8.0 * p2 - 3.0 * cos_d * p1)
    coupling = d1 * d2 * sin_d
    return np.stack([d1, d2,
                     -0.5 * (3.0 * 9.8 * np.sin(th1) + coupling),
                     -0.5 * (9.8 * np.sin(th2) - coupling)])


class DoublePendulumChaos(Scene):
    """Thirty double pendulums, a thousandth of a radian apart."""

    def construct(self):
        n, seconds, steps = 30, 12, 4
        th1 = 2.2 + 0.001 * np.arange(n)
        s = np.stack([th1, np.full(n, 2.6), np.zeros(n), np.zeros(n)])
        frames, dt = [], 1 / 30 / steps
        for _ in range(seconds * 30 + 2):
            frames.append(s[:2].copy())
            for _ in range(steps):
                k1 = pendulum_derivatives(s)
                k2 = pendulum_derivatives(s + dt/2 * k1)
                k3 = pendulum_derivatives(s + dt/2 * k2)
                k4 = pendulum_derivatives(s + dt * k3)
                s = s + dt/6 * (k1 + 2*k2 + 2*k3 + k4)
        colors = color_gradient([BLUE, TEAL, YELLOW, RED], n)
        pivot, arm = 0.6 * UP, 1.65
        clock = ValueTracker(0)

        def joints(i):
            frame = min(int(round(clock.get_value() * 30)), len(frames) - 1)
            a, b = frames[frame][:, i]
            p = pivot + arm * np.array([np.sin(a), -np.cos(a), 0])
            return p, p + arm * np.array([np.sin(b), -np.cos(b), 0])

        rods = VGroup(*(VMobject(stroke_color=c, stroke_width=2) for c in colors))

        def update(group):
            for i, rod in enumerate(group):
                rod.set_points_as_corners([pivot, *joints(i)])
        rods.add_updater(update)
        bobs = DotCloud(np.zeros((n, 3)), radius=0.07)
        bobs.add_updater(lambda m: m.set_points([joints(i)[1] for i in range(n)]))
        update(rods)
        bobs.set_color_by_gradient(BLUE, TEAL, YELLOW, RED)
        tail = TracedPath(lambda: joints(0)[1], time_traced=1.5, stroke_color=WHITE, stroke_width=2)
        self.add(title('Double pendulums, 0.001 rad apart'), tail, rods, bobs,
                 Dot(pivot, color=GREY_B))
        self.play(clock.animate.set_value(seconds), run_time=seconds, rate_func=linear)


class HilbertCurve(Scene):
    """Each order of the curve unfolding into the next."""

    @staticmethod
    def points(order):
        pts = np.zeros((1, 2))
        for _ in range(order):
            flip = pts[:, ::-1]
            pts = np.concatenate([(flip + (-1, -1)), (pts + (-1, 1)),
                                  (pts + (1, 1)), (-flip + (1, -1))]) / 2
        return np.column_stack([3.6 * pts, np.zeros(len(pts))])

    def curve(self, order):
        m = polyline(self.points(order), stroke_width=max(2, 14 / order))
        m.set_stroke(color=[BLUE, GREEN, YELLOW, RED, PURPLE])
        return m

    def construct(self):
        current = self.curve(1)
        label = title('order 1')
        self.play(ShowCreation(current), FadeIn(label))
        for order in range(2, 5):
            new = self.curve(order)
            self.play(Transform(current, new), Transform(label, title(f'order {order}')),
                      run_time=1.6)
            self.wait(0.3)
        self.play(VShowPassingFlash(current.copy().set_stroke(WHITE, 6), time_width=0.3), run_time=3)


class LorenzAttractor(ThreeDScene):
    """Nearby starting points ending up anywhere on the butterfly."""

    def construct(self):
        frame = self.camera.frame
        frame.set_euler_angles(theta=-30 * DEGREES, phi=75 * DEGREES)
        heading = title('Lorenz attractor').fix_in_frame()
        axes = ThreeDAxes((-4, 4), (-4, 4), (-3, 3))
        axes.set_stroke(GREY_B, 1.5)

        def orbit(x, seconds=14.0, dt=0.005):
            out = []
            for k in range(int(seconds / dt)):
                def d(p):
                    return np.array([10 * (p[1] - p[0]), p[0] * (28 - p[2]) - p[1],
                                     p[0] * p[1] - 8/3 * p[2]])
                if k % 4 == 0:
                    out.append((x - np.array([0, 0, 25])) * 0.13)
                k1 = d(x); k2 = d(x + dt/2*k1); k3 = d(x + dt/2*k2); k4 = d(x + dt*k3)
                x = x + dt/6 * (k1 + 2*k2 + 2*k3 + k4)
            return np.array(out)

        colors = [BLUE, TEAL, YELLOW, RED]
        orbits = [orbit(np.array([1.0 + 0.02 * i, 1.0, 22.0])) for i in range(4)]
        clock = ValueTracker(0)
        curves, tips = VGroup(), Group()
        for pts, c in zip(orbits, colors):
            m = VMobject(stroke_color=c, stroke_width=2)
            m.add_updater(lambda m, pts=pts: m.set_points_as_corners(
                pts[max(0, int(clock.get_value() * (len(pts) - 1)) - 180):
                    max(3, int(clock.get_value() * (len(pts) - 1)))]))
            curves.add(m)
            tip = GlowDot(radius=0.3, color=c)
            tip.add_updater(lambda t, pts=pts: t.move_to(
                pts[max(2, int(clock.get_value() * (len(pts) - 1)) - 1)]))
            tips.add(tip)
        frame.add_updater(lambda m, dt: m.increment_theta(0.12 * dt))
        self.add(axes, heading, curves, tips, frame)
        self.play(clock.animate.set_value(1), run_time=12, rate_func=linear)
        frame.clear_updaters()


class SurfaceMorph(ThreeDScene):
    """Sheet, cylinder, torus, Moebius strip."""

    CONFIG = {'size': (25, 49)}

    def surface(self, f, colors):
        s = ParametricSurface(f, u_range=(0, 1), v_range=(0, 1), resolution=self.size)
        s.set_color([interpolate_color(*colors, i / (self.size[0] - 1))
                     for i in range(self.size[0]) for _ in range(self.size[1])])
        return s

    def construct(self):
        frame = self.camera.frame
        frame.set_euler_angles(theta=-35 * DEGREES, phi=65 * DEGREES)
        heading = title('sheet').fix_in_frame()

        def sheet(u, v):
            return ((v - 0.5) * 7, (u - 0.5) * 3, 0.4 * np.sin(TAU * v))

        def cylinder(u, v):
            return (1.6 * np.cos(TAU*v), 1.6 * np.sin(TAU*v), (u - 0.5) * 3)

        def torus(u, v):
            r = 2.2 + 0.85 * np.cos(TAU * u)
            return (r * np.cos(TAU*v), r * np.sin(TAU*v), 0.85 * np.sin(TAU * u))

        def moebius(u, v):
            w = (u - 0.5) * 2.0
            r = 2.2 + w * np.cos(PI * v)
            return (r * np.cos(TAU*v), r * np.sin(TAU*v), w * np.sin(PI * v))

        shape = self.surface(sheet, (BLUE_E, TEAL))
        frame.add_updater(lambda m, dt: m.increment_theta(0.15 * dt))
        self.add(frame, heading)
        self.play(ShowCreation(shape), run_time=1.5)
        for name, f, colors in (('cylinder', cylinder, (TEAL, GREEN)),
                                ('torus', torus, (PURPLE, RED)),
                                ('Moebius strip', moebius, (GOLD, RED))):
            self.play(Transform(shape, self.surface(f, colors)),
                      Transform(heading, title(name).fix_in_frame()), run_time=2)
            self.wait(0.8)
        frame.clear_updaters()


class HopfFibration(ThreeDScene):
    """Circles over points of a sphere, each linked with every other."""

    @staticmethod
    def fibre(theta, phi, n=61):
        """The circle in S^3 over one point of S^2, projected to space."""
        t = np.linspace(0, TAU, n)
        c, s = np.cos(theta / 2), np.sin(theta / 2)
        a, b = c * np.exp(1j * (t + phi)), s * np.exp(1j * t)
        w = np.maximum(1 - b.imag, 0.05)
        return np.stack([a.real, a.imag, b.real], axis=1) / w[:, None]

    def construct(self):
        frame = self.camera.frame
        frame.set_euler_angles(theta=20 * DEGREES, phi=65 * DEGREES)
        self.add(title('Hopf fibration').fix_in_frame())
        base = DotCloud(radius=0.05)
        pts, curves = [], VGroup()
        for ring, theta in enumerate((0.8, 1.35, 1.9)):
            for k in range(10):
                phi = TAU * k / 10 + 0.2 * ring
                pts.append(0.6 * np.array([np.sin(theta) * np.cos(phi),
                                           np.sin(theta) * np.sin(phi), np.cos(theta)]))
                color = interpolate_color([BLUE, YELLOW, RED][ring], WHITE, 0.4 * (k % 2))
                curves.add(polyline(0.95 * self.fibre(theta, phi), stroke_color=color,
                                    stroke_width=2.5))
        base.set_points(np.array(pts) + 4.6 * LEFT)
        base.set_color_by_gradient(BLUE, YELLOW, RED)
        frame.add_updater(lambda m, dt: m.increment_theta(0.1 * dt))
        self.add(frame)
        self.play(FadeIn(base), run_time=0.8)
        for ring in range(3):
            self.play(*map(ShowCreation, curves[10 * ring:10 * (ring + 1)]), run_time=1.6)
        self.play(Rotate(curves, PI, axis=RIGHT, about_point=ORIGIN), run_time=3)
        frame.clear_updaters()


class BooleanAndText(Scene):
    """Set operations on shapes, and letters finding their match."""

    def construct(self):
        left = Circle(radius=1.5, fill_color=BLUE, fill_opacity=0.5, stroke_color=BLUE).shift(0.9 * LEFT)
        right = Square(2.6, fill_color=RED, fill_opacity=0.5, stroke_color=RED).shift(0.9 * RIGHT)
        pair = VGroup(left, right).shift(0.6 * DOWN)
        self.play(DrawBorderThenFill(left), DrawBorderThenFill(right))
        words = Text('two shapes', font_size=48).to_edge(UP)
        self.play(Write(words))
        result = None
        for name, shape, color in (('union', UnionShape, GREEN), ('intersection', Intersection, YELLOW),
                                   ('difference', Difference, BLUE), ('exclusion', Exclusion, PURPLE)):
            new = shape(left, right, fill_color=color, fill_opacity=0.9, stroke_width=3)
            new_words = Text(name, font_size=48, color=color).to_edge(UP)
            if result is None:
                self.play(FadeIn(new), TransformMatchingShapes(words, new_words))
                self.play(pair.animate.set_opacity(0.15), run_time=0.4)
                self.bring_to_back(pair)
            else:
                self.play(ReplacementTransform(result, new),
                          TransformMatchingShapes(words, new_words))
            result, words = new, new_words
            self.wait(0.5)
        formula = Tex('a^2', '+', 'b^2', '=', 'c^2', font_size=96)
        moved = Tex('a^2', '=', 'c^2', '-', 'b^2', font_size=96)
        self.play(FadeOut(pair), FadeOut(result, scale=0.5), FadeOut(words), Write(formula))
        self.play(TransformMatchingTex(formula, moved, path_arc=PI / 2), run_time=1.5)
        self.play(moved.animate.set_color_by_gradient(BLUE, GREEN, YELLOW), FlashAround(moved))


def complex_path(w, limit, unit):
    """manim's Bezier points through the complex numbers w, times unit. Pieces
    that reach past |w| = limit are left out, and the path picks up again
    where it comes back."""
    w = np.asarray(w, complex)
    inside = np.isfinite(w) & (np.abs(w) < limit)
    keep = inside[:-1] & inside[1:]
    a, b = w[:-1][keep], w[1:][keep]
    z = np.stack([a, (a + b) / 2, b], axis=1).reshape(-1) * unit
    return np.stack([z.real, z.imag, np.zeros(len(z))], axis=1)


def pinch_samples(end):
    """x for graphs of x^n, from 0 to *end*. Down to x = 0 itself: near n = 0,
    x^n is about 1 except where x is tiny, so the graphs shoot up along the
    imaginary axis just below n = 0 and drop from n = 0 on."""
    return np.concatenate([[0.0], np.geomspace(1e-300, 1e-3, 150, endpoint=False),
                           np.geomspace(1e-3, 0.05, 60, endpoint=False),
                           np.linspace(0.05, end, 400)])


def power_branches(x, n, shift=0.0, top=np.inf):
    """x + i (x^n - shift) for x = pinch_samples(), and -x + i (x^n - shift)
    with both values of (-x)^n: SecretKinks' gold, blue and teal. 0^n is 0
    from n = 0 on (the limit from the right), infinite below; what overflows
    is left out by complex_path(). A finite *top* stands in for that infinity,
    so the pinch is drawn out to it even when n is so close to 0 that x^n
    only grows large for x far below the smallest float (n = -0.001: 2)."""
    with np.errstate(all='ignore'):
        power = x ** n
        power[0] = 0.0 if n >= 0 else top
        return (-x + 1j * (power * np.exp(1j * PI * n) - shift),
                -x + 1j * (power * np.exp(-1j * PI * n) - shift),
                x + 1j * (power - shift))


class SecretKinks(Scene):
    """
    x^n for n from -4 to 5, each point drawn at x + i x^n so that complex
    values show too. Where x > 0 that is the ordinary graph. Where x < 0, x^n
    is |x|^n e^(i pi n) (gold) or |x|^n e^(-i pi n) (blue): the two branches
    come apart and meet again at every whole n. Behind them, the circles
    |z| = r carried along by z + i z^n, coloured by r; as n goes from -1 to 0
    they spread out from r <= 1 to r <= 5.
    """

    UNIT = 1.6                  # manim units per unit of the plane
    RINGS, RADIUS = 125, 5.0    # circles, bent by Unreal's GPU (rings.py)
    STEP, HOLD = 3.0, 2.0       # seconds from one whole n to the next, and at it
    LIMIT = 12.0                # what is further out is off screen
    GOLD, BLUE, TEAL = '#e3b341', '#4f86c6', '#5fa3a0'

    @staticmethod
    def reach(n):
        """Radius of the outermost circle: 1 up to n = -1, 5 from n = 0 on,
        in between growing in step with n."""
        return 1.0 + 4.0 * min(max(n + 1.0, 0.0), 1.0)

    def construct(self):
        n = ValueTracker(-4)
        u, limit = self.UNIT, self.LIMIT
        rings = PowerRings(n=-4, rings=self.RINGS, radius=self.RADIUS, unit=u, limit=limit,
                           scale_of=lambda p: self.reach(p) / self.RADIUS,
                           hue=(0.0, -1.0), saturation=0.6, lightness=0.62,
                           stroke_width=3.2, stroke_opacity=0.4)

        def carry(m):
            m.set_n(n.get_value())

        x = pinch_samples(4.8)
        curves = VGroup(*(VMobject(stroke_color=c, stroke_width=6)
                          for c in (self.GOLD, self.BLUE, self.TEAL)))

        def graph(group):
            for curve, w in zip(group, power_branches(x, n.get_value())):
                curve.set_points(complex_path(w, limit, u))

        box = Rectangle(4.5, 1.16, stroke_width=0, fill_color=GREY_B, fill_opacity=0.18)
        box.to_corner(UL, buff=0.85)
        corner = box.get_left() + 0.3 * RIGHT + 0.32 * DOWN
        formulas = {}

        def formula(value):
            text = '%g' % round(value, 1)       # '-0' just below 0, as the original
            if text not in formulas:
                tex = Tex('f(x) = x^{%s}' % text, font_size=72)
                tex.shift(corner - tex.family_members_with_points()[0].get_corner(DL))
                formulas[text] = tex
            return formulas[text]

        label = VGroup(formula(-4))
        for m, f in ((rings, carry), (curves, graph),
                     (label, lambda m: m.set_submobjects([formula(n.get_value())]))):
            f(m)
            m.add_updater(f)
        self.add(rings, self.axes(), curves, box, label)
        self.wait(self.HOLD / 2)
        for k in range(-3, 6):
            self.play(n.animate.set_value(k), run_time=self.STEP)
            self.wait(self.HOLD)

    def axes(self):
        u, end = self.UNIT, 1.9 * self.UNIT
        faint = dict(color=GREY_A, stroke_width=2, stroke_opacity=0.45)

        def tex(s, size):
            return Tex(s, font_size=size).set_fill(GREY_A, opacity=0.45)
        out = VGroup(Arrow(end * LEFT, end * RIGHT, buff=0, **faint),
                     Arrow(end * DOWN, end * UP, buff=0, **faint))
        for k in (-1, 1):
            out.add(Line(k * u * RIGHT + 0.07 * DOWN, k * u * RIGHT + 0.07 * UP, **faint),
                    Line(k * u * UP + 0.07 * LEFT, k * u * UP + 0.07 * RIGHT, **faint),
                    tex(str(k), 28).next_to(k * u * RIGHT, DOWN, buff=0.25),
                    tex('%di' % k, 28).next_to(k * u * UP, LEFT, buff=0.2))
        out.add(tex(r'\mathrm{Re}', 40).next_to(end * RIGHT, DR, buff=0.08),
                tex(r'\mathrm{Im}', 40).next_to(end * UP, RIGHT, buff=0.15))
        return out


class SpinningPinch(SecretKinks):
    """
    SecretKinks around n = 0, where x^n is about 1 except at tiny x, so the
    graphs pinch: up the imaginary axis while n < 0, down once n >= 0. Here
    the equation is y = x^n - 1 with x -> x cos(theta) - y sin(theta) and
    y -> x sin(theta) + y cos(theta), which turns the graph, and the circles
    behind it (z + i (z^n - 1)), by -theta about 0. n swings between -SWING
    and SWING, so the pinch flips up and down while theta spins it round.
    """

    SWING = 0.001           # n goes from -SWING to SWING and back ...
    FLIP = 4.0              # ... in this many seconds
    SPIN = 15.0             # seconds for one turn
    TURNS = 2
    EQUATION = r'x\sin\theta + y\cos\theta = (x\cos\theta - y\sin\theta)^{%s} - 1'

    def n_at(self, s):
        """n after s seconds: -SWING first, staying near either end for a while."""
        return float(-self.SWING * np.tanh(3 * np.cos(2 * PI * s / self.FLIP)) / np.tanh(3))

    def construct(self):
        time = ValueTracker(0.0)
        u, limit = self.UNIT, self.LIMIT

        def state():
            """(n, theta) now"""
            s = time.get_value()
            return self.n_at(s), 2 * PI * s / self.SPIN

        rings = PowerRings(n=self.n_at(0), rings=self.RINGS, radius=self.RADIUS, unit=u,
                           limit=limit, shift=1.0, hue=(0.0, -1.0), saturation=0.6,
                           lightness=0.62, stroke_width=3.2, stroke_opacity=0.4)
        x = pinch_samples(5.2)                  # past the frame's corners, turned
        curves = VGroup(*(VMobject(stroke_color=c, stroke_width=6)
                          for c in (self.GOLD, self.BLUE, self.TEAL)))

        def graph(group):
            n, theta = state()
            # 0^n for n < 0 at |w| ~ LIMIT - 2: past the frame, inside the cut-off
            for curve, w in zip(group, power_branches(x, n, shift=1.0, top=limit - 1)):
                with np.errstate(all='ignore'):
                    w = w * np.exp(-1j * theta)
                curve.set_points(complex_path(w, limit, u))

        widest = Tex(self.EQUATION % '-0', font_size=48)
        box = Rectangle(widest.get_width() + 0.6, widest.get_height() + 0.5,
                        stroke_width=0, fill_color=GREY_B, fill_opacity=0.18)
        box.to_corner(UL, buff=0.6)
        widest.move_to(box)
        corner = widest.family_members_with_points()[0].get_corner(DL)
        formulas = {}

        def formula(value):
            text = '%g' % round(value, 1)       # '-0' and '0', as in SecretKinks
            if text not in formulas:
                tex = Tex(self.EQUATION % text, font_size=48)
                tex.shift(corner - tex.family_members_with_points()[0].get_corner(DL))
                formulas[text] = tex
            return formulas[text]

        label = VGroup(formula(self.n_at(0)))
        for m, f in ((rings, lambda m: m.set_n(*state())), (curves, graph),
                     (label, lambda m: m.set_submobjects([formula(state()[0])]))):
            f(m)
            m.add_updater(f)
        self.add(rings, self.axes(), curves, box, label)
        self.play(time.animate.set_value(self.TURNS * self.SPIN),
                  run_time=self.TURNS * self.SPIN, rate_func=linear)


def simplify(points, tol):
    """The points of a polyline it needs to stay within *tol* of itself
    (Ramer-Douglas-Peucker, in x and y)."""
    keep = np.zeros(len(points), bool)
    keep[[0, -1]] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, ab = points[i, :2], points[j, :2] - points[i, :2]
        rel = points[i + 1:j, :2] - a
        dist = np.abs(rel[:, 0] * ab[1] - rel[:, 1] * ab[0]) / max(np.hypot(*ab), 1e-12)
        k = int(np.argmax(dist))
        if dist[k] > tol:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return points[keep]


class Ribbon(Surface):
    """A path in the xy plane as a flat strip: one mesh, where a stroke takes
    an actor per corner and a chaotic curve is all corners (~500 each).
    Gentle bends share their vertices (mitred); sharp ones start a new quad,
    or a steep zigzag would come out paper thin. ShowCreation draws it from
    its first point."""

    CONFIG = {'prefered_creation_axis': 0}          # along the path

    def __init__(self, path, width=0.03, **kwargs):
        p = np.asarray(path, float)
        d = np.diff(p, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-12
        u = np.stack([-d[:, 1], d[:, 0], 0 * d[:, 0]], axis=1)  # unit normals
        u1, u2 = u[:-1], u[1:]                  # either side of each inner point
        sharp = (d[:-1] * d[1:]).sum(axis=1) <= 0.9
        bisector = u1 + u2
        bisector /= np.linalg.norm(bisector, axis=1, keepdims=True) + 1e-12
        mitre = bisector / np.maximum((bisector * u1).sum(axis=1, keepdims=True), 0.5)
        reps = np.where(sharp, 2, 1)
        first = np.cumsum(reps) - reps          # each inner point's first pair
        side = np.empty((reps.sum(), 3))
        side[first] = np.where(sharp[:, None], u1, mitre)
        side[first[sharp] + 1] = u2[sharp]
        self.centres = np.vstack([p[:1], np.repeat(p[1:-1], reps, axis=0), p[-1:]])
        self.sides = np.vstack([u[:1], side, u[-1:]]) * (width / 2)
        super().__init__(resolution=(len(self.centres), 2), **kwargs)

    def init_points(self):
        pts = np.stack([self.centres - self.sides, self.centres + self.sides],
                       axis=1).reshape(-1, 3)
        self.set_points(np.vstack([pts, pts, pts]))    # unshaded: no nudged copies


def nested_sine(depth):
    """sin(x sin(x ... sin(x))) with *depth* sines, on numpy arrays."""
    def f(x):
        y = np.sin(x)
        for _ in range(depth - 1):
            y = np.sin(x * y)
        return y
    return f


class SineBifurcation(Scene):
    """sin(x), then sin(x sin(x)) on top, then sin(x sin(x sin(x))), ...
    Wave k is the k-th step of y -> sin(xy) from y = 1, so as they pile up
    they draw that map's bifurcation diagram: one value up to x = 2.26, two,
    four from 2.62, then chaos up to 4.6 (with a window near 3.6)."""

    DEPTH = 18
    COLORS = ('#a53e02', '#e96f09', '#fcc7b1')       # dim to bright orange

    def construct(self):
        axes = Axes((-1.5, 5.5, 0.5), (-1.5, 1.5, 0.5), width=12.6, height=5.4)
        axes.shift(0.45 * DOWN)
        axes.get_x_axis().add_numbers([-1, 1, 2, 3, 4, 5], font_size=24)
        axes.get_y_axis().add_numbers([-1, 1], font_size=24)
        formula = Tex(r'\sin(x\sin(x\sin(\cdots\sin(x))))', font_size=40)
        formula.to_edge(UP, buff=0.35).shift(1.2 * LEFT)
        count = Integer(1, font_size=40, color=self.COLORS[1])
        sines = VGroup(Tex('n =', font_size=40), count)       # n sines
        sines.arrange(RIGHT, buff=0.15).next_to(formula, RIGHT, buff=0.8)
        self.play(ShowCreation(axes), Write(formula), run_time=1.2)
        self.play(FadeIn(sines), run_time=0.4)

        xs = np.linspace(-1.5, 5.5, 1201)
        for k in range(1, self.DEPTH + 1):
            ys = nested_sine(k)(xs)
            path = simplify(np.array([axes.c2p(x, y) for x, y in zip(xs, ys)]), 0.003)
            path[:, 2] = 0.0015 * k                  # later waves in front
            t = 2 * (k - 1) / (self.DEPTH - 1)       # 0..2 along the colours
            color = (interpolate_color(self.COLORS[0], self.COLORS[1], t) if t <= 1 else
                     interpolate_color(self.COLORS[1], self.COLORS[2], t - 1))
            count.set_value(k)
            sines.arrange(RIGHT, buff=0.15).next_to(formula, RIGHT, buff=0.8)
            first = k <= 3                           # slow while it can be followed
            self.play(ShowCreation(Ribbon(path, color=color)),
                      run_time=1.0 if first else 0.45)
            self.wait(0.35 if first else 0.1)
        self.play(FlashAround(axes, color=self.COLORS[2], time_width=0.6), run_time=1.5)
        self.wait(1.0)


class Mesh(Surface):
    """Given vertices, triangles and a colour per vertex (rgba rows): one
    mesh, for shapes a grid can't make (holes, several sheets)."""

    def __init__(self, verts, tris, rgba, **kwargs):
        self.verts = np.asarray(verts, float)
        self.tris = np.asarray(tris, int).reshape(-1, 3)
        super().__init__(**kwargs)
        self.data['rgbas'] = np.array(rgba, float)

    def init_points(self):
        self.set_points(np.vstack([self.verts] * 3))   # unshaded: no nudged copies

    def compute_triangle_indices(self):
        self.triangle_indices = self.tris.reshape(-1)


def grid_mesh(points, ok):
    """(vertices, triangles, which grid points they are) of an (nu, nv, 3)
    grid of points, two triangles a cell, keeping the triangles whose
    corners are all ok."""
    nu, nv = ok.shape
    i = np.arange(nu * nv).reshape(nu, nv)
    a, b, c, d = i[:-1, :-1], i[1:, :-1], i[:-1, 1:], i[1:, 1:]
    tris = np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3),
                           np.stack([c, b, d], -1).reshape(-1, 3)])
    tris = tris[ok.reshape(-1)[tris].all(axis=1)]
    used = np.zeros(nu * nv, bool)
    used[tris] = True
    return points.reshape(-1, 3)[used], (np.cumsum(used) - 1)[tris], used


def rgb(hex_color):
    return np.array(hex_to_rgb(hex_color), float)


class BifurcationToMandelbrot(ThreeDScene):
    """
    The bifurcation diagram of z -> z^2 + c turns into the Mandelbrot set.

    Over each c of the set whose orbit of 0 settles on a cycle, the cycle's
    points stand at height -Re z: one sheet per point, so the main cardioid
    (period 1) is one sheet, the period-2 bulb two, and so on. On the real
    axis those sheets are the bifurcation diagram's branches (orange); where
    no cycle attracts, the orbit's density is drawn instead (grey). Seen
    from the side that is the diagram; turned to be seen from above, the
    sheets cover just the set. Re c runs right to left, as r does in the
    logistic map's diagram (r = 1 + sqrt(1 - 4c)).
    """

    S = 2.93            # scene units per unit of c
    H = 1.9             # per unit of z, upwards
    MID = -0.5          # the c in the middle
    C_F = -1.401155     # where period doubling piles up: chaos beyond
    ORANGE, CUSP, BULB, SMALL, RIM = '#ea7a0a', '#d8301a', '#f03412', '#e0483c', '#f6c0b0'
    THREE = '#e2321e'
    BRANCH, ANTENNA = '#f0901a', '#d8d8d8'

    def at(self, c, z, im=0.0):
        """Scene point of parameter c (+ i im) and orbit value z."""
        return np.stack(np.broadcast_arrays(self.S * (self.MID - c), self.S * im,
                                            -self.H * z), axis=-1)

    def construct(self):
        from scipy.spatial.transform import Rotation
        frame = self.camera.frame

        def look(elevation, zoom):
            """From the side (0) to from above (1), zoom 1: the set fills
            the frame as at the end."""
            frame.set_orientation(Rotation.from_rotvec([PI / 2 * (1 - elevation), 0, 0]))
            frame.set_height(FRAME_HEIGHT * (1.26 - 0.26 * zoom))
        look(0, 0)
        cycles, base = self.cycles()
        slab, branches, antenna = self.slab(), self.branches(), self.antenna()
        last = [None]

        def show(level):
            """The cycles a tenth of the way in at a time, from dark red: a
            few meshes, where every frame of a fade would be one."""
            level = round(level * 10) / 10
            if level != last[0]:
                last[0] = level
                red = np.array([*rgb('#801808'), 0.0])
                rgba = red + (base - red) * level
                rgba[:, 3] = level
                cycles.data['rgbas'] = rgba
        show(0)
        self.add(slab, branches, cycles, antenna)
        self.wait(2.2)

        def ease_out(t, t0, t1):
            u = np.clip((t - t0) / (t1 - t0), 0, 1)
            return 1 - (1 - u) ** 2

        def step(m, a):
            t = 2.2 + 8.6 * a                   # seconds, timed on the video
            show(np.clip((t - 2.4) / 3.1, 0, 1))
            look(ease_out(t, 5.0, 10.6), smooth(np.clip((t - 2.2) / 8.0, 0, 1)))
            antenna.set_stroke(opacity=float(np.clip((t - 9.6) / 1.2, 0, 1)))
        self.play(UpdateFromAlphaFunc(cycles, step), run_time=8.6, rate_func=linear)
        self.wait(2.2)

    # what is drawn

    def cycles(self, n=600, periods=12):
        """The attracting cycles over the set, as one mesh, and the colour
        of each vertex."""
        re = np.linspace(-2.05, 0.5, 255)
        im = np.linspace(-1.2, 1.2, 240)
        c = re[:, None] + 1j * im[None, :]
        z = np.zeros_like(c)
        with np.errstate(all='ignore'):
            for _ in range(n):
                z = z * z + c
                z[np.abs(z) > 2] = np.nan
            zs = []
            for _ in range(periods + 1):
                zs.append(z)
                z = z * z + c
        period = np.zeros(c.shape, int)
        for p in range(periods, 0, -1):                 # the smallest wins
            period[np.abs(zs[p] - zs[0]) < 1e-6] = p
        mult = np.ones(c.shape, complex)                # of the whole cycle
        for j in range(periods):
            mult = np.where(j < period, mult * 2 * zs[j], mult)
        size = np.abs(mult)
        # orange, red round the cusp (more below, where the video's light
        # falls); red bulbs; a light edge
        cusp = 0.9 * np.exp(-np.abs(c - (0.17 - 0.12j)) ** 2 / (2 * 0.24 ** 2))
        colour = np.where((period == 1)[..., None],
                          rgb(self.ORANGE) + (rgb(self.CUSP) - rgb(self.ORANGE)) * cusp[..., None],
                          np.where((period == 2)[..., None], rgb(self.BULB),
                                   np.where((period == 3)[..., None], rgb(self.THREE),
                                            rgb(self.SMALL))))
        colour += (rgb(self.RIM) - colour) * (0.7 * size ** 30)[..., None]
        verts, tris, rgba = [], [], []
        for j in range(periods):                        # sheet j: z_{n+j}
            v, t, used = grid_mesh(self.at(c.real, zs[j].real, c.imag), period > j)
            tris.append(t + sum(len(x) for x in verts))
            verts.append(v)
            rgba.append(np.column_stack([colour.reshape(-1, 3)[used], np.ones(len(v))]))
        base = np.vstack(rgba)
        return Mesh(np.vstack(verts), np.vstack(tris), base), base

    def slab(self, columns=180, rows=240):
        """Where the orbit goes, for real c past the pile-up: grey by how
        often, orange where it settles on a cycle after all (windows)."""
        cs = np.linspace(-2.0, self.C_F, columns)
        z = np.zeros(columns)
        for _ in range(1000):
            z = z * z + cs
        seen = np.zeros((columns, rows))
        later = np.zeros((16, columns))
        for k in range(3000):
            z = z * z + cs
            seen[np.arange(columns), np.clip(((z + 2) / 4 * rows).astype(int), 0, rows - 1)] += 1
            if k >= 3000 - 17:
                later[k - (3000 - 16)] = z
        seen = seen + 0.5 * (np.roll(seen, 1, axis=1) + np.roll(seen, -1, axis=1))
        periodic = np.zeros(columns, bool)
        for p in range(1, 16):
            periodic |= np.abs(later[p] - later[0]) < 1e-6
        zs = np.linspace(-2, 2, rows)
        pts = self.at(cs[:, None], zs[None, :])
        level = np.log1p(seen) / np.log1p(seen.max())
        grey = (0.10 + 0.5 * level ** 0.8)[..., None] * np.ones(3)
        colour = np.where(periodic[:, None, None] & (seen > 0)[..., None], rgb(self.BRANCH), grey)
        v, t, used = grid_mesh(pts, seen > 0)
        return Mesh(v, t, np.column_stack([colour.reshape(-1, 3)[used], np.full(len(v), 0.85)]))

    def branches(self, n=4096):
        """The stable cycles for real c up to the pile-up: one curve per
        point of the longest cycle, each from where it splits off."""
        splits = {0: 0.25, 1: -0.75, 2: -1.25, 4: -1.3680989, 8: -1.3940462}
        out = VGroup()
        for j in range(16):
            start = splits[max(k for k in splits if k <= j)]
            cs = np.linspace(start, self.C_F, 300)
            z = np.zeros_like(cs)
            for _ in range(n + j):
                z = z * z + cs
            out.add(VMobject().set_points_smoothly(self.at(cs, z)))
        return out.set_stroke(self.BRANCH, width=2.5)

    def antenna(self):
        """The grey part seen edge on: a line along the needle."""
        return Line(self.at(self.C_F, 0.0), self.at(-2.0, 0.0),
                    stroke_color=self.ANTENNA, stroke_width=1.5, stroke_opacity=0.0)


class MandelbrotOrbitCloud(BifurcationToMandelbrot):
    """
    The glowing Mandelbrot set turns, tilts, and grows into the cloud of
    its orbits, which the camera then flies round.

    Sheet n (from z_2: z_1 = c is only a tilted disc) stands at height
    -Re z_n over the c whose orbit of 0 is still
    within |z| <= 2 after n steps. Seen from above the sheets add up to the
    usual picture: a dim halo where orbits leave at once, bright filaments
    where they stay long, the set where they never leave. Over the set the
    late steps settle on the attracting cycles (bright); the early ones are
    the long curved bands. Axes as in BifurcationToMandelbrot.
    """

    STEPS = 9                       # sheets, z_2 .. z_10
    PEACH, FAN, BAND, AXIS = '#f8a88a', '#ffb070', '#7c430c', '#f05a28'
    GLOW = ('#2a1206', '#a0400a', '#ff8020', '#ffd060')    # slow escape: brighter
    # Camera: seconds, then theta, phi, gamma (degrees, as frame.reorient),
    # frame height and middle; timed on the video
    KEYS = [
        (0.0,    0,   0,   0,  9.0, (0.44, 0, 0)),
        (2.5,    0,   8,   0, 12.2, (0.44, 0, 0)),
        (3.75, -14,  30,   0, 12.0, (0.44, 0, 0)),
        (5.5,   -6,  50,   0,  9.9, (0.44, 0, 0)),
        (7.0,    0,  63,   0, 10.6, (0.44, 0, 0)),
        (9.0,    0,  72,   0, 14.0, (0.44, 0, 0)),
        (12.0, -15,  95,   0,  5.5, (0.6, 0, 0)),
        (20.0, -90, 100,   0,  6.0, (-0.5, 0, 0)),
        (28.0,-160, 120,   0,  5.5, (-0.5, 0, 0)),
        (37.0,-270,  90,  90,  6.0, (-0.5, 0, 0)),
        (44.0,-300,  60,  60,  4.5, (-0.5, 0, 0)),
        (50.0,-340, 140, 100,  5.0, (-0.5, 0, 0)),
        (54.8,-360, 155, 120,  5.5, (-0.5, 0, 0)),
    ]
    GROW = (9.0, 12.0)              # seconds the cloud takes to stand up

    def construct(self):
        from scipy.spatial.transform import Rotation, Slerp
        frame = self.camera.frame
        keys = self.KEYS
        times = [k[0] for k in keys]
        turns = Rotation.from_euler('zxz', [[k[3], k[2], k[1]] for k in keys], degrees=True)

        def look(t):
            i = min(np.searchsorted(times, t, side='right') - 1, len(keys) - 2)
            u = smooth(np.clip((t - times[i]) / (times[i + 1] - times[i]), 0, 1))
            frame.set_orientation(Slerp([0, 1], turns[[i, i + 1]])([u])[0])
            frame.set_height(keys[i][4] + (keys[i + 1][4] - keys[i][4]) * u)
            frame.move_to(np.array(keys[i][5]) + (np.array(keys[i + 1][5]) - np.array(keys[i][5])) * u)

        glow = self.glow()
        bands, core = self.bands(), self.core()
        branches = self.branches().set_stroke(self.AXIS, width=2.5)
        stand = [m for m in (bands, core) + tuple(branches)]
        flat = {id(m): m.get_points().copy() for m in stand}
        glow_rgba = glow.data['rgbas'].copy()
        last = [None, None]

        def grow(level, fade):
            """The cloud a sixth of the way up, the glow half way out, at
            a time: a few meshes, not one every frame."""
            level, fade = round(level * 6) / 6, round(fade * 2) / 2
            if level != last[0]:
                last[0] = level
                for m in stand:
                    m.set_points(flat[id(m)] * [1, 1, level])
                core.data['rgbas'][:, 3] = 0.9 * level
                bands.data['rgbas'][:, 3] = 0.07 + 0.15 * level    # dim from above
            if fade != last[1]:
                last[1] = fade
                glow.data['rgbas'] = glow_rgba * [1, 1, 1, 1 - fade]
        look(0)
        grow(0, 0)
        self.add(bands, glow, core, branches)

        def step(m, a):
            t = keys[-1][0] * a
            look(t)
            up = np.clip((t - self.GROW[0]) / (self.GROW[1] - self.GROW[0]), 0, 1)
            grow(smooth(up), up)
        self.play(UpdateFromAlphaFunc(bands, step), run_time=keys[-1][0], rate_func=linear)

    def bands(self, size=81):
        """The early steps over everything that hasn't escaped yet."""
        re = np.linspace(-2.05, 2.05, size)
        c = re[:, None] + 1j * re[None, :]
        z = np.zeros_like(c)
        alive = np.ones(c.shape, bool)
        verts, tris = [], []
        with np.errstate(all='ignore'):
            for n in range(1, self.STEPS + 2):
                z = np.where(alive, z * z + c, 0)
                alive &= np.abs(z) <= 2
                if n == 1:
                    continue
                v, t, _ = grid_mesh(self.at(c.real, z.real, c.imag), alive)
                # where an orbit is about to leave, the sheet is a cliff
                # the grid can't follow: leave those out, keep the bands
                height = np.ptp(v[t][:, :, 2], axis=1)
                t = t[height < 0.35]
                used = np.zeros(len(v), bool)
                used[t] = True
                v, t = v[used], (np.cumsum(used) - 1)[t]
                tris.append(t + sum(len(x) for x in verts))
                verts.append(v)
        verts = np.vstack(verts)
        return Mesh(verts, np.vstack(tris), np.tile([*rgb(self.BAND), 0.22], (len(verts), 1)))

    def core(self, n=800, periods=12):
        """The attracting cycles over the set (as BifurcationToMandelbrot's,
        in one colour): where the late steps pile up."""
        re = np.linspace(-2.05, 0.5, 100)
        im = np.linspace(-1.2, 1.2, 94)
        c = re[:, None] + 1j * im[None, :]
        z = np.zeros_like(c)
        with np.errstate(all='ignore'):
            for _ in range(n):
                z = z * z + c
                z[np.abs(z) > 2] = np.nan
            zs = []
            for _ in range(periods + 1):
                zs.append(z)
                z = z * z + c
        period = np.zeros(c.shape, int)
        for p in range(periods, 0, -1):
            period[np.abs(zs[p] - zs[0]) < 1e-6] = p
        verts, tris = [], []
        for j in range(periods):
            v, t, _ = grid_mesh(self.at(c.real, zs[j].real, c.imag), period > j)
            tris.append(t + sum(len(x) for x in verts))
            verts.append(v)
        verts = np.vstack(verts)
        return Mesh(verts, np.vstack(tris), np.tile([*rgb(self.FAN), 0.0], (len(verts), 1)))

    def glow(self, step=0.015, n=200):
        """The flat picture at the start, finer than the sheets: peach where
        orbits stay, glowing by how long the others take to leave."""
        re = np.arange(-2.1, 0.65, step)
        im = np.arange(-1.35, 1.35 + step / 2, step)
        c = re[:, None] + 1j * im[None, :]
        z = np.zeros_like(c)
        mu = np.full(c.shape, np.inf)
        with np.errstate(all='ignore'):
            for k in range(n):
                z = np.where(np.isfinite(mu), z, z * z + c)
                out = np.isinf(mu) & (np.abs(z) > 100)
                mu[out] = k + 1 - np.log2(np.log(np.abs(z[out])))
        inside = np.isinf(mu)
        t = np.clip(np.log(np.where(inside, 1, mu)) / np.log(60), 0, 1)
        stops = np.array([rgb(s) for s in self.GLOW])
        x = np.clip((t - 0.45) / 0.55, 0, 1) * (len(stops) - 1)
        lo = np.minimum(x.astype(int), len(stops) - 2)
        colour = stops[lo] + (stops[lo + 1] - stops[lo]) * (x - lo)[..., None]
        colour[inside] = rgb(self.PEACH)
        keep = inside | (t > 0.45)
        v, tri, used = grid_mesh(self.at(c.real, 0 * c.real, c.imag), keep)
        v[:, 2] = 0.003         # just above the sheets: they show only round it
        return Mesh(v, tri, np.column_stack([colour.reshape(-1, 3)[used], np.ones(len(v))]))


class MandelbrotJuliaSolid(ThreeDScene):
    """
    The Mandelbrot set stands up into a solid, and then the solid turns
    round the set while the set stays where it is. Over each c, the starting
    points x e^(i spin), x real: the solid is every (c, x) whose orbit under
    z -> z^2 + c stays bounded. Its slice x = 0 is the Mandelbrot set at any
    spin; the line over a c is the filled Julia set of c cut along the
    direction spin. At spin 0 it reaches out to |x| = 2 at c = -2 (a
    straight edge) and bends in where c > 0: x is in the Julia set of real c
    while |x| <= (1 + sqrt(1 - 4c)) / 2.

    Points of a grid in (c, x): orange where the orbit stays (brighter where
    it settles fast on its cycle), brown to orange where it leaves late.
    Round them, translucent shells about everything still within |z| <= 2
    after 1, 2, 3, 4 steps: the long bands, about c = -x^2 e^(2 i spin).
    First the set itself, flat and glowing, turning and tilting; then the
    solid grows from it, x > 0 downwards, first stretched into a tall
    straight column (as in the clip) that then settles and bends, while
    x < 0 grows upwards; then spin turns (about 14 degrees a second): the
    bands swing round the axis c = 0 twice as fast, the solid round the set
    changes shape, and the camera only tilts and zooms. Re c runs right to
    left, so the needle (c = -2) is on the right. Timed on the clip
    bifurcation_mandelbrot3.mp4, from "Hidden Structures of the Mandelbrot
    and Julia Sets".

    Each point is a small tetrahedron, longer along x (streaks), in
    FrozenMeshes (frozen.py): Unreal loads each once, then only moves it or
    fades it. While the solid grows they are slabs of x at spin 0. Then they
    are groups by when they are drawn: spin and spin + 180 are the same
    solid, and each point is drawn for one or a few runs of the TURNS spins
    k * 180 / TURNS; a group fades in and out at its run's ends. The first
    shell turns as it is (exactly: |x^2 e^(2 i spin) + c| <= 2 turns with
    spin); the others are made at SHELL_TURNS spins, turned in between and
    faded from one to the next.
    """

    S, K = 2.0, 2.6                         # scene units per unit of c, of x
    MID = -0.75                             # the c in the middle
    RE, IM, X = (-3.0, 0.75, 190), (-1.5, 1.5, 151), (-2.2, 2.2, 221)
    STEPS = 60                              # iterations: never escaping is staying
    SLABS = 12                              # on each side of x = 0
    TURNS, SHELL_TURNS = 12, 6              # spins made, per half turn: points, shells
    SIZE, NEEDLE = 0.036, 2.5               # of a point (tetrahedron), and how much
                                            # longer it is along x: streaks
    KEEP_INSIDE, KEEP_GLOW = 0.09, 0.13     # of the grid's points, at most
    OPACITY = 0.22
    GLOW = 1.0                              # Emissive
    DEEP, ORANGE, BRIGHT = '#b8340a', '#f06a1c', '#ffa050'
    EMBER, BAND, FLARE = '#3a1a04', '#8a420a', '#e07418'
    PEACH = '#ffcfa6'                       # the flat set, inside
    # (second, value) pairs, eased in between (REACH_POS: straight): how far
    # out x is shown on each side, and how much taller than it is the solid
    # stands (the clip's column: x stretched while it grows, then settling)
    REACH_POS = [(8.6, 0.0), (10.0, 0.33), (11.6, 0.6), (15.0, 2.2)]     # linear
    REACH_NEG = [(12.5, 0.0), (15.5, 2.2)]
    TALL = [(11.6, 4.5), (15.5, 1.0)]
    SHEET = [(11.0, 1.0), (14.0, 0.3)]      # the flat set's opacity
    HANDOVER = [(16.0, 0.0), (17.6, 1.0)]   # from the slabs to the groups
    # the shells round everything that hasn't left after 1, 2, 3, 4 steps:
    # the long bands. Their colours and opacities, and when they fade in
    SHELLS = (('#8a4210', 0.1), ('#a45014', 0.11), ('#c06018', 0.12), ('#d8701c', 0.13))
    SHELL_FADE = [(13.5, 0.0), (17.0, 1.0)]
    # (second, spin in degrees), smooth and monotone in between: the bands
    # point right (0), at the camera (45), left (90), away (135), ...
    SPIN = [(17.0, 0), (17.8, 0), (21.0, 45), (29.5, 135), (34.0, 225), (40.0, 315),
            (46.5, 405), (53.0, 495), (54.8, 520)]
    # seconds, then the camera: theta, phi, gamma (degrees), frame height,
    # middle. From 17 s it never turns round: the set stays put
    KEYS = [
        (0.0,     0,   0, 0,  5.9, (-0.14, 0, 0)),
        (2.5,   -20,   8, 0,  6.6, (-0.14, 0, 0)),
        (4.5,   -25,  35, 0,  7.5, (-0.1, 0, 0)),
        (6.5,   -10,  58, 0,  8.5, (0, 0, -0.3)),
        (8.6,     0,  72, 0,  9.0, (0, 0, -0.5)),
        (10.2,    0,  80, 0,  9.0, (0, 0, -2.5)),
        (11.6,    0,  84, 0,  7.0, (0, 0, -3.2)),
        (13.5,    0,  88, 0,  8.0, (0.2, 0, -4.0)),
        (15.5,    0,  90, 0,  9.5, (0.3, 0, 0)),
        (17.0,    0,  90, 0,  9.0, (0.3, 0, 0)),
        (21.0,    0,  88, 0, 11.0, (0.0, 0, 0)),
        (25.5,    0,  85, 0, 10.0, (-0.5, 0, 0)),
        (28.0,    0,  62, 0, 10.0, (-0.5, 0, 0)),
        (30.0,    0,  35, 0, 13.0, (-0.5, 0, 1.0)),
        (32.5,    0,  72, 0, 10.5, (0.0, 0, 0)),
        (36.5,    0,  90, 0, 11.0, (0.0, 0, 0)),
        (40.0,    0,  90, 0, 13.0, (0.0, 0, 0)),
        (43.0,    0,  90, 0, 13.0, (0.0, 0, 0)),
        (47.0,    0,  90, 0,  8.0, (0.0, 0, 0)),
        (50.0,    0,  70, 0, 10.0, (0.0, 0, 0)),
        (53.0,    0,  35, 0, 13.0, (-0.5, 0, 1.0)),
        (54.8,    0,  30, 0, 12.5, (-0.5, 0, 1.0)),
    ]

    def point(self, c, x):
        """Scene point of (c, x)."""
        c = np.asarray(c, complex)
        return np.stack(np.broadcast_arrays(self.S * (self.MID - c.real), self.S * c.imag,
                                            -self.K * np.asarray(x, float)), axis=-1)

    @staticmethod
    def eased(t, pairs):
        """The value at second t of (second, value) pairs, eased between them."""
        if t <= pairs[0][0]:
            return pairs[0][1]
        for (t0, a), (t1, b) in zip(pairs, pairs[1:]):
            if t <= t1:
                return a + (b - a) * smooth((t - t0) / (t1 - t0))
        return pairs[-1][1]

    @staticmethod
    def ramp(t, *hexes):
        """Colour at t in [0, 1] along hex stops, for an array of t."""
        stops = np.array([hex_to_rgb(h) for h in hexes])
        u = np.clip(np.asarray(t, float), 0, 1) * (len(stops) - 1)
        i = np.minimum(u.astype(int), len(stops) - 2)
        return stops[i] + (stops[i + 1] - stops[i]) * (u - i)[..., None]

    def construct(self):
        self.build()
        self.at(0.0)
        end = self.KEYS[-1][0]
        self.play(UpdateFromAlphaFunc(self.flat, lambda mob, a: self.at(end * a)),
                  run_time=end, rate_func=linear)

    def build(self):
        """Everything drawn, and what at() needs."""
        from scipy.interpolate import PchipInterpolator
        from scipy.spatial.transform import Rotation
        self.times = np.array([k[0] for k in self.KEYS])
        self.turns = Rotation.from_euler('zxz', [[k[3], k[2], k[1]] for k in self.KEYS],
                                         degrees=True)
        self.spun = PchipInterpolator(*zip(*self.SPIN))
        self.flat = self.sheet()
        self.slabs, self.groups = self.clouds()
        self.first, self.rest = self.shells()
        self.shown = {id(self.flat)}
        self.add(self.flat)

    # each frame

    def at(self, t):
        """Camera and meshes at second t."""
        self.look(t)
        tall = self.eased(t, self.TALL)
        hand = self.eased(t, self.HANDOVER)
        self.grow(1, float(np.interp(t, *zip(*self.REACH_POS))), tall, hand)
        self.grow(-1, self.eased(t, self.REACH_NEG), tall, hand)
        self.fade(self.flat, self.eased(t, self.SHEET))
        spin = self.spin(t)
        u = (spin % 180) / (180 / self.TURNS)
        for (start, length), m in self.groups:
            self.fade(m, self.OPACITY * hand * self.presence(u, start, length))
        fade = self.eased(t, self.SHELL_FADE)
        if fade <= 0:
            return
        self.place(self.first, -2 * spin, tall)
        self.fade(self.first, self.SHELLS[0][1] * fade)
        step = 180 / self.SHELL_TURNS
        for k, meshes in enumerate(self.rest):
            d = (spin - k * step + 90) % 180 - 90          # from this one's spin
            w = max(0.0, 1 - abs(d) / step)
            for m, (_, opacity) in zip(meshes, self.SHELLS[1:]):
                if w > 0:
                    self.place(m, -2 * d, tall)
                self.fade(m, opacity * fade * w)

    def spin(self, t):
        """Degrees: the starting points are x e^(i spin)."""
        t = min(max(t, self.SPIN[0][0]), self.SPIN[-1][0])
        return float(self.spun(t))

    def presence(self, u, start, length):
        """How much a group is shown at u (spin in steps of 180 / TURNS)
        when it is drawn at steps start .. start + length - 1 (round)."""
        turns = self.TURNS
        d = (u - start) % turns
        if d <= length - 1:
            return 1.0
        if d < length:
            return length - d                              # fading out
        return max(0.0, d - (turns - 1))                    # fading in

    def look(self, t):
        from scipy.spatial.transform import Slerp
        frame, keys = self.camera.frame, self.KEYS
        i = int(np.clip(np.searchsorted(self.times, t, side='right') - 1, 0, len(keys) - 2))
        u = smooth(float(np.clip((t - self.times[i]) / (self.times[i + 1] - self.times[i]), 0, 1)))
        frame.set_orientation(Slerp([0, 1], self.turns[[i, i + 1]])([u])[0])
        frame.set_height(keys[i][4] + (keys[i + 1][4] - keys[i][4]) * u)
        a, b = np.array(keys[i][5], float), np.array(keys[i + 1][5], float)
        frame.move_to(a + (b - a) * u)

    def fade(self, m, opacity):
        """Show m at this opacity (added the first time it is seen)."""
        if opacity > 0 and id(m) not in self.shown:
            self.shown.add(id(m))
            self.add(m)
        if id(m) in self.shown and m.faded != opacity:
            m.data['rgbas'][:, 3] = opacity
            m.faded = opacity

    def place(self, m, degrees, tall):
        """A shell as made, turned round the axis c = 0 and stood *tall*."""
        if m.placed == (degrees, tall):
            return
        a = np.radians(degrees)
        A = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, tall]])
        pivot = self.point(0, 0)
        m.set_points((m.made - pivot) @ A.T + pivot)
        m.placed = (degrees, tall)

    def grow(self, side, reach, tall, hand):
        """The slabs of one side up to |x| = reach, the last one in part, all
        of them *tall* times as high; those drawn only at spin 0 fading out
        as the groups come in (hand)."""
        w = self.X[1] / self.SLABS
        for k, (face, meshes) in enumerate(self.slabs[side]):
            part = float(np.clip(reach / w - k, 0, 1))
            for m in meshes:
                if part > 0:
                    self.fade(m, self.OPACITY * (1 - hand if m.handed else 1))
                if id(m) in self.shown and (part, tall) != m.grown:
                    pts = m.made.copy()
                    pts[:, 2] = tall * (face + (pts[:, 2] - face) * max(part, 1e-3))
                    m.set_points(pts)
                    m.grown = (part, tall)

    # what is drawn

    def drawn(self):
        """The grid, and which of its points are drawn at each of the spins
        k * 180 / TURNS: (c, x jittered in its cell, [(index, rgb)] by k).
        Inside where the orbit of x e^(i spin) stays within |z| <= 2 for
        STEPS steps (coloured by how settled it is then, on its cycle or not
        yet), glow where it leaves after the second step (coloured by how
        late). Only some are kept, at random but the same ones at every
        spin, the late-leaving ones more often."""
        rng = np.random.default_rng(7)
        re, im, xs = (np.linspace(*a) for a in (self.RE, self.IM, self.X))
        shape = (len(re), len(im), len(xs))
        c = np.broadcast_to(re[:, None, None] + 1j * im[None, :, None], shape).reshape(-1)
        x = np.broadcast_to(xs, shape).reshape(-1)
        luck = rng.random(len(c))
        jitter = (rng.random(len(c)) - 0.5) * (xs[1] - xs[0])
        hope = luck < max(self.KEEP_INSIDE, self.KEEP_GLOW)     # all others are never drawn
        out = []
        for k in range(self.TURNS):
            z = x[hope] * np.exp(1j * np.pi * k / self.TURNS)
            cs, live = c[hope], np.arange(hope.sum())
            mu = np.full(len(live), np.inf)
            with np.errstate(all='ignore'):
                for n in range(self.STEPS):
                    z = z * z + cs
                    gone = np.abs(z) > 2
                    mu[live[gone]] = n
                    z, cs, live = z[~gone], cs[~gone], live[~gone]
                inside = np.isinf(mu)
                late = np.clip((np.where(inside, 0, mu) - 2) / 12, 0, 1)
                lk = luck[hope]
                keep = (inside & (lk < self.KEEP_INSIDE)) | \
                       ((late > 0) & (lk < self.KEEP_GLOW * (0.35 + 0.65 * late)))
                rgb = np.zeros((len(mu), 3))
                near, w = np.full(len(live), np.inf), z.copy()
                for _ in range(8):                  # how close the orbit comes back
                    w = w * w + cs
                    near = np.minimum(near, np.abs(w - z))
                settled = np.clip(-np.log10(np.maximum(near, 1e-12)) / 6, 0, 1)
                rgb[live] = self.ramp(settled, self.DEEP, self.ORANGE, self.BRIGHT)
                rgb[~inside] = self.ramp(late[~inside], self.EMBER, self.BAND, self.FLARE)
            index = np.flatnonzero(hope)[keep]
            out.append((index, rgb[keep]))
        return c, x + jitter, out

    def clouds(self):
        """(slabs, groups). slabs: side (1: x > 0, -1: x < 0) -> [(z of
        the slab's inner face, [FrozenMesh, ...])] from x = 0 out, the points
        drawn at spin 0 (m.handed: not drawn at every spin, so handed over to
        the groups). groups: [((start, length), FrozenMesh)], the other
        points by the run of spins they are drawn at."""
        c, x, by_spin = self.drawn()
        turns = self.TURNS
        every = np.unique(np.concatenate([i for i, _ in by_spin]))
        on = np.zeros((turns, len(every)), bool)
        rgb = np.zeros((turns, len(every), 3))
        for k, (index, colours) in enumerate(by_spin):
            j = np.searchsorted(every, index)
            on[k, j], rgb[k, j] = True, colours
        always = on.all(axis=0)
        w = self.X[1] / self.SLABS
        slabs = {1: [[] for _ in range(self.SLABS)], -1: [[] for _ in range(self.SLABS)]}
        for handed in (False, True):
            pick = on[0] & (always != handed)
            j = np.flatnonzero(pick)
            side = np.where(x[every[j]] > 0, 1, -1)
            slab = np.minimum((np.abs(x[every[j]]) / w).astype(int), self.SLABS - 1)
            for s in (1, -1):
                for k in range(self.SLABS):
                    q = j[(side == s) & (slab == k)]
                    if len(q):
                        m = self.cloud(c[every[q]], x[every[q]], rgb[0, q])
                        m.made, m.grown, m.handed = m.get_points().copy(), None, handed
                        slabs[s][k].append(m)
        slabs = {s: [(-self.K * s * k * w, meshes) for k, meshes in enumerate(slabs[s])]
                 for s in slabs}
        groups = []
        starts = on & ~np.roll(on, 1, axis=0)
        for a in range(turns):
            j = np.flatnonzero(starts[a])
            length, alive = np.zeros(len(j), int), np.ones(len(j), bool)
            for n in range(turns):
                alive &= on[(a + n) % turns, j]
                length += alive
            for n in np.unique(length):
                q = j[length == n]
                middle = (a + (n - 1) // 2) % turns
                groups.append(((a, int(n)), self.cloud(c[every[q]], x[every[q]], rgb[middle, q])))
        return slabs, groups

    def cloud(self, c, x, rgb):
        """A FrozenMesh of small tetrahedra at (c, x), longer along x."""
        from ue_math.manim_render.frozen import FrozenMesh, tetrahedra
        centres = self.point(c, x)
        v, t = tetrahedra(centres, self.SIZE)
        middle = np.repeat(centres[:, 2], 4)
        v[:, 2] = middle + (v[:, 2] - middle) * self.NEEDLE
        m = FrozenMesh(v, t, np.repeat(rgb, 4, axis=0), opacity=self.OPACITY,
                       glow=self.GLOW, depth_test=False)
        m.faded = self.OPACITY
        return m

    def shells(self, size=(181, 181, 71), reach=6.5):
        """(first, rest): FrozenMeshes round the (c, x) whose orbit is still
        within |z| <= 2 after 1 step (first: made at spin 0, it only turns),
        and after 2, 3, 4 steps at each of SHELL_TURNS spins (rest[k], three
        meshes at spin k * 180 / SHELL_TURNS). Smooth surfaces (marching
        cubes of the largest |z| so far), out to |c| = reach."""
        from skimage.measure import marching_cubes
        from ue_math.manim_render.frozen import FrozenMesh
        lo, hi = np.array([-reach, -reach, -2.5]), np.array([reach, reach, 2.5])
        re, im, xs = (np.linspace(a, b, n) for a, b, n in zip(lo, hi, size))
        c = re[:, None, None] + 1j * im[None, :, None] + 0 * xs[None, None, :]
        far = np.abs(c) > reach

        def mesh(most, n):
            v, tris, _, _ = marching_cubes(np.log(np.where(far, 1e6, most)), level=np.log(2.0))
            v = lo + v * (hi - lo) / (np.array(size) - 1)
            hexes, opacity = self.SHELLS[n]
            m = FrozenMesh(self.point(v[:, 0] + 1j * v[:, 1], v[:, 2]), tris, hex_to_rgb(hexes),
                           opacity=opacity, glow=self.GLOW, depth_test=False)
            m.made, m.placed, m.faded = m.get_points().copy(), None, opacity
            return m

        first, rest = None, []
        with np.errstate(all='ignore'):
            for k in range(self.SHELL_TURNS):
                z = xs[None, None, :] * np.exp(1j * np.pi * k / self.SHELL_TURNS) + 0 * c
                most = np.zeros(c.shape)
                meshes = []
                for n in range(len(self.SHELLS)):
                    z = z * z + c
                    most = np.minimum(np.maximum(most, np.abs(z)), 1e6)
                    if n:
                        meshes.append(mesh(most, n))
                    elif k == 0:
                        first = mesh(most, 0)
                rest.append(meshes)
        return first, rest

    def sheet(self, step=0.008, n=200):
        """The flat Mandelbrot set at x = 0, as at the start of the clip:
        peach where orbits stay, glowing by how long the others take to
        leave, dark where they leave at once (left out)."""
        from ue_math.manim_render.frozen import FrozenMesh
        re = np.arange(-2.3, 1.1 + step / 2, step)
        im = np.arange(-1.5, 1.5 + step / 2, step)
        c = re[:, None] + 1j * im[None, :]
        z = np.zeros_like(c)
        nu = np.full(c.shape, np.inf)
        with np.errstate(all='ignore'):
            for k in range(n):
                live = np.isinf(nu)
                z = np.where(live, z * z + c, z)
                gone = live & (np.abs(z) > 2)
                nu[gone] = k + 1 - np.log2(np.log2(np.abs(z[gone])))     # smooth
        inside = np.isinf(nu)
        # leaving at the first steps: black, left out; the halo starts at the
        # second (the oval |c^2 + c| <= 2)
        t = np.clip((np.log1p(np.where(inside, 0, nu)) / np.log(60) - 0.27) / 0.73, 0, 1)
        colour = self.ramp(t, '#000000', '#2a1204', '#5a2a06', '#c0500c', '#ff8a2a', '#ffd2a0')
        colour[inside] = hex_to_rgb(self.PEACH)
        axis = inside & (np.abs(c.imag) < step * 0.6)            # the real axis, as in the clip
        colour[axis] = hex_to_rgb('#f06030')
        keep = inside | (t > 0.02)
        nu_, nv = c.shape
        idx = np.arange(nu_ * nv).reshape(nu_, nv)
        a, b, d, e = idx[:-1, :-1], idx[1:, :-1], idx[:-1, 1:], idx[1:, 1:]
        cell = keep[:-1, :-1] & keep[1:, :-1] & keep[:-1, 1:] & keep[1:, 1:]
        tris = np.concatenate([np.stack([a, b, d], -1)[cell], np.stack([d, b, e], -1)[cell]])
        used = np.zeros(nu_ * nv, bool)
        used[tris] = True
        verts = self.point(c.reshape(-1)[used], 0.0)
        remap = np.cumsum(used) - 1
        m = FrozenMesh(verts, remap[tris], colour.reshape(-1, 3)[used], opacity=1.0,
                       glow=self.GLOW, depth_test=False)
        m.faded = None
        return m


# THE RIEMANN ZETA FUNCTION (AnalyticContinuation, PrimeCounting)

import math

# B_2k / (2k)! for the Euler-Maclaurin tail of zeta()
_ZETA_TAIL = []
for _k, _b in enumerate((1/6, -1/30, 1/42, -1/30, 5/66, -691/2730, 7/6, -3617/510,
                         43867/798, -174611/330, 854513/138, -236364091/2730), 1):
    _ZETA_TAIL.append(_b / math.factorial(2 * _k))


def zeta(s):
    """The Riemann zeta function, in numpy, for every complex s but 1 (the
    pole, inf or nan there). Euler-Maclaurin: sum_{n<N} n^-s, then the integral
    and twelve Bernoulli terms of the rest; to about 1e-11 for |Im s| up to a
    few hundred and Re s down to -5 (checked against mpmath)."""
    s = np.asarray(s, complex)
    shape, s = s.shape, s.ravel()
    N = 30 + int(np.abs(s.imag).max(initial=0.0) / 2)
    logs = np.log(np.arange(1, N, dtype=float))[:, None]
    out = np.empty(len(s), complex)
    with np.errstate(all='ignore'):
        for a in range(0, len(s), 4096):
            z = s[a:a + 4096]
            total = np.exp(-z[None, :] * logs).sum(axis=0)
            total += N ** (1 - z) / (z - 1) + 0.5 * N ** (-z)
            rising, power = z.copy(), N ** (-z - 1.0)       # s (s+1) ... (s+2k-2)
            for k, c in enumerate(_ZETA_TAIL):
                total += c * rising * power
                rising = rising * (z + 2 * k + 1) * (z + 2 * k + 2)
                power = power / (N * N)
            out[a:a + 4096] = total
    return out.reshape(shape)


def zeta_zeros(count):
    """Heights t of the first *count* zeros 1/2 + it of zeta: where Hardy's
    Z(t) = e^(i theta(t)) zeta(1/2 + it), which is real, changes sign."""
    from scipy.special import loggamma

    def hardy(t):
        theta = loggamma(0.25 + 0.5j * t).imag - 0.5 * t * np.log(PI)
        return (np.exp(1j * theta) * zeta(0.5 + 1j * t)).real
    top = 2 * PI * count / max(np.log(count), 1.0) + 30.0
    while True:
        t = np.arange(10.0, top, 0.02)
        z = hardy(t)
        at = np.flatnonzero(np.sign(z[1:]) != np.sign(z[:-1]))
        if len(at) >= count:
            break
        top *= 1.5
    a, b, fa = t[at], t[at + 1], z[at]
    for _ in range(40):
        m = (a + b) / 2
        fm = hardy(m)
        left = np.sign(fm) == np.sign(fa)
        a, fa, b = np.where(left, m, a), np.where(left, fm, fa), np.where(left, b, m)
    return ((a + b) / 2)[:count]


def hsl(hue, saturation, lightness):
    import colorsys
    return rgb_to_hex(colorsys.hls_to_rgb(hue % 1.0, lightness, saturation))


def label_box(tex, font_size=48):
    """A formula on a faint grey card in the top left corner."""
    box = Rectangle(tex.get_width() + 0.6, tex.get_height() + 0.5, stroke_width=0,
                    fill_color=GREY_B, fill_opacity=0.18).to_corner(UL, buff=0.6)
    tex.move_to(box)
    return VGroup(box, tex)


class AnalyticContinuation(Scene):
    """
    The zeta function as a map of the plane. The grid over Re(s) > 1, where
    zeta(s) is the sum of 1/n^s, is carried to zeta(s); then the grid over
    Re(s) < 1, where only the analytic continuation reaches, follows. Last,
    the critical line s = 1/2 + it is traced out for t from 0 to T_END: the
    curve zeta(1/2 + it), which runs through 0 at every zero of zeta.

    Every point of a grid line moves along the straight line from s to
    zeta(s), the lines one after another (a sweep outwards), so that only
    some of them move at once: Unreal moves every bent piece from Python.
    Lines of constant Re(s) are coloured by Re(s), from red on the
    left to violet on the right; lines of constant Im(s) are grey.
    """

    UNIT = 1.35             # manim units per unit of the plane
    CENTER = 0.75           # the point of the plane in the middle of the frame
    LIMIT = 40.0            # what lands further out than this is left out
    LEFT, RIGHT, TOP = -4.5, 6.0, 3.0   # the grid: LEFT < Re(s) < RIGHT, |Im(s)| <= TOP
    STEP = 0.25             # between grid lines
    MORPH = 7.0             # seconds for each half of the grid
    WAVE = 0.3              # of MORPH, that each line takes
    T_END, TRACE = 100.0, 20.0          # the critical line up to t = T_END, in TRACE s
    PIECE = 1.0             # the traced curve is kept in pieces of this much t
    GOLD, BLUE, TEAL = '#e3b341', '#4f86c6', '#5fa3a0'

    def at(self, w):
        """manim points of the complex numbers w (an array)."""
        w = (np.asarray(w, complex) - self.CENTER) * self.UNIT
        return np.stack([w.real, w.imag, np.zeros(len(w))], axis=1)

    def path(self, w):
        """Bezier points through w, broken where w leaves the plane (or is nan)."""
        w = np.asarray(w, complex)
        ok = np.isfinite(w) & (np.abs(w - self.CENTER) < self.LIMIT)
        keep = ok[:-1] & ok[1:]
        a, b = w[:-1][keep], w[1:][keep]
        return self.at(np.stack([a, (a + b) / 2, b], axis=1).reshape(-1))

    def grid(self, left, right):
        """[(domain samples, zeta of them, colour)] for left < Re(s) < right."""
        lines, top = [], self.TOP
        t = np.linspace(-top - 0.2, top + 0.2, 321)
        first = np.ceil((left + 1e-9) / self.STEP) * self.STEP
        for sigma in np.arange(first, right - 1e-9, self.STEP):
            hue = 0.0 + 0.78 * (sigma - self.LEFT) / (self.RIGHT - self.LEFT)
            # in the sweep: by distance from the pole at 1
            order = abs(sigma - 1) / max(abs(left - 1), abs(right - 1))
            lines.append((sigma + 1j * t, hsl(hue, 0.6, 0.62), order))
        # Re(s) towards 1 more and more densely: zeta(s) runs off near the pole
        if left >= 1:
            sigma = 1 + np.geomspace(1e-3, right - 1, 400)
        else:
            sigma = 1 - np.geomspace(1e-3, 1 - left, 400)[::-1]
        for y in np.arange(-top, top + 1e-9, self.STEP):
            lines.append((sigma + 1j * y, GREY_B, abs(y) / top))
        return [(s, zeta(s), c, o) for s, c, o in lines]

    def morphing(self, lines, alpha):
        """VMobjects of the grid lines and the tracker of the sweep: at alpha a
        line of order o (0 first, 1 last) is smooth((alpha - o (1 - WAVE)) / WAVE)
        of the way from s to zeta(s)."""
        group = VGroup()
        for s, w, colour, _ in lines:
            group.add(VMobject(stroke_color=colour, stroke_width=3.2, stroke_opacity=0.5))
        tracker = ValueTracker(alpha)
        wave = self.WAVE

        def move(g):
            alpha = tracker.get_value()
            with np.errstate(all='ignore'):
                for line, (s, w, _, o) in zip(g, lines):
                    a = smooth(float(np.clip((alpha - o * (1 - wave)) / wave, 0, 1)))
                    line.set_points(self.path(s + a * (w - s) if a > 0 else s))
        move(group)
        group.add_updater(move)
        return group, tracker

    def axes(self):
        faint = dict(color=GREY_A, stroke_width=2, stroke_opacity=0.45)

        def tex(s, size):
            return Tex(s, font_size=size).set_fill(GREY_A, opacity=0.45)
        left, right = self.at([self.CENTER - 5.0, self.CENTER + 4.7])[:, 0]
        o = self.at([0])[0]
        out = VGroup(Arrow(np.array([left, 0, 0]), np.array([right, 0, 0]), buff=0, **faint),
                     Arrow(o + 2.85 * DOWN, o + 2.85 * UP, buff=0, **faint))
        for k in (-3, -2, -1, 1, 2, 3, 4, 5):
            p = self.at([k])[0]
            out.add(Line(p + 0.07 * DOWN, p + 0.07 * UP, **faint),
                    tex(str(k), 28).next_to(p, DOWN, buff=0.2))
        for k in (-2, -1, 1, 2):
            p = self.at([1j * k])[0]
            out.add(Line(p + 0.07 * LEFT, p + 0.07 * RIGHT, **faint),
                    tex('%di' % k, 28).next_to(p, LEFT, buff=0.15))
        out.add(tex(r'\mathrm{Re}', 40).next_to(np.array([right, 0, 0]), DR, buff=0.08),
                tex(r'\mathrm{Im}', 40).next_to(o + 2.85 * UP, RIGHT, buff=0.15))
        return out

    def construct(self):
        right, rt = self.morphing(self.grid(1.0, self.RIGHT), 0.0)
        left, lt = self.morphing(self.grid(self.LEFT, 1.0), 0.0)
        self.add(self.axes())

        sum_label = label_box(Tex(
            r'\zeta(s) = \sum_{n=1}^{\infty} \frac{1}{n^{s}}, \quad \mathrm{Re}(s) > 1'))
        self.play(FadeIn(right), FadeIn(sum_label), run_time=1.0)
        self.play(FadeIn(left), run_time=1.0)
        self.wait(0.5)
        self.play(rt.animate.set_value(1.0), run_time=self.MORPH, rate_func=linear)
        self.wait(1.0)

        continued = label_box(Tex(
            r'\zeta(s) = 2^{s} \pi^{s-1} \sin\left(\frac{\pi s}{2}\right)'
            r' \Gamma(1-s) \, \zeta(1-s), \quad \mathrm{Re}(s) < 1', font_size=40))
        self.play(FadeOut(sum_label), FadeIn(continued), run_time=1.0)
        self.play(lt.animate.set_value(1.0), run_time=self.MORPH, rate_func=linear)
        self.wait(1.0)
        for g in (left, right):
            g.clear_updaters()

        self.trace(continued)
        self.wait(1.5)

    def trace(self, before):
        """zeta(1/2 + it) for t from 0 to T_END, drawn as t goes, with a dot at
        its end. The curve is a row of finished pieces (which never change
        again, so Unreal needn't move them) and the piece being drawn."""
        t = ValueTracker(0.0)
        dt = 0.01
        ts = np.arange(0.0, self.T_END + dt / 2, dt)
        w = zeta(0.5 + 1j * ts)
        per = int(round(self.PIECE / dt))
        style = dict(stroke_color=self.GOLD, stroke_width=6)
        done, tip = VGroup(), VMobject(**style)
        dot = Dot(self.at(w[:1])[0], radius=0.08, fill_color=WHITE)

        def now():
            return int(round(t.get_value() / dt))

        # each its own updater: manim draws a mobject without one as static
        def finish(g):
            while (len(g) + 1) * per <= now():
                a = len(g) * per
                g.add(VMobject(**style).set_points(self.path(w[a:a + per + 1])))

        def grow(m):
            k, a = now(), (now() // per) * per
            m.set_points(self.path(w[a:k + 1]) if k > a else np.zeros((0, 3)))

        def follow(m):
            m.move_to(self.at(w[now():now() + 1])[0])

        number = DecimalNumber(0, num_decimal_places=1, font_size=48)
        formula = Tex(r'\zeta\left(\frac{1}{2} + it\right), \quad t = ', font_size=48)
        card = label_box(VGroup(formula, number.copy()).arrange(RIGHT, buff=0.15))
        spot = card[1][1]
        number.move_to(spot.get_left(), LEFT)
        number.add_updater(lambda m: m.set_value(t.get_value()).move_to(
            spot.get_left(), LEFT))
        card[1].remove(spot)

        self.play(FadeOut(before), FadeIn(card), FadeIn(number), FadeIn(dot), run_time=1.0)
        for m, f in ((done, finish), (tip, grow), (dot, follow)):
            m.add_updater(f)
        self.add(done, tip, dot)
        self.play(t.animate.set_value(self.T_END), run_time=self.TRACE, rate_func=linear)
        for m in (done, tip, dot, number):
            m.clear_updaters()


def prime_powers(top):
    """[(p^k, log p)] for every prime power up to *top*, in order."""
    out = []
    for n in range(2, int(top) + 1):
        p = next(d for d in range(2, n + 1) if n % d == 0)       # smallest factor
        m = n
        while m % p == 0:
            m //= p
        if m == 1:
            out.append((n, math.log(p)))
    return out


class PrimeCounting(Scene):
    """
    pi(x), the number of primes up to x, a staircase with a step of 1 at
    every prime; then Chebyshev's psi(x), with a step of log p at every prime
    power p^k, which grows like x. Riemann's explicit formula writes psi(x)
    with the zeros rho = 1/2 + i gamma of zeta:

        psi(x) = x - sum over rho of x^rho / rho - log 2 pi - 1/2 log(1 - x^-2)

    Taking the zeros in pairs rho, conj(rho) (each pair adds 2 Re(x^rho / rho)),
    the sum over the first N pairs is a smooth curve that bends towards the
    staircase as N grows from 0 to ZEROS.
    """

    X_END = 33.0
    WIDTH, HEIGHT = 12.0, 5.6       # of the plot, manim units
    ORIGIN = np.array([-6.2, -3.1, 0.0])
    ZEROS = 100                     # pairs of zeros at the end
    GOLD, BLUE, TEAL = '#e3b341', '#4f86c6', '#5fa3a0'

    def construct(self):
        xu = self.WIDTH / self.X_END
        top = ValueTracker(11.0)        # y at the top of the plot

        def at(x, y, ymax=None):
            x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
            yu = self.HEIGHT / (ymax or top.get_value())
            return np.stack([self.ORIGIN[0] + xu * x, self.ORIGIN[1] + yu * y,
                             np.zeros(x.shape)], axis=-1)

        faint = dict(color=GREY_A, stroke_width=2, stroke_opacity=0.45)

        def tex(s, size=28):
            return Tex(s, font_size=size).set_fill(GREY_A, opacity=0.45)
        x_axis = VGroup(Arrow(at(0, 0), at(self.X_END + 1.2, 0), buff=0, **faint))
        for k in range(5, 35, 5):
            x_axis.add(Line(at(k, 0) + 0.07 * DOWN, at(k, 0) + 0.07 * UP, **faint),
                       tex(str(k)).next_to(at(k, 0), DOWN, buff=0.2))
        x_axis.add(tex('x', 40).next_to(at(self.X_END + 1.2, 0), DR, buff=0.08))

        def y_axis(ymax, step):
            out = VGroup(Arrow(at(0, 0), at(0, 0) + (self.HEIGHT + 0.5) * UP, buff=0, **faint))
            for k in range(step, ymax + 1, step):
                p = at(0, k, ymax)
                out.add(Line(p + 0.07 * LEFT, p + 0.07 * RIGHT, **faint),
                        tex(str(k)).next_to(p, LEFT, buff=0.15))
            return out
        y_big = y_axis(33, 5)
        y_small = y_axis(11, 2)

        def staircase(jumps):
            """(x, y) corners of the step function with these (x, jump)."""
            xs, ys, y = [0.0], [0.0], 0.0
            for x, h in jumps:
                xs += [x, x]
                ys += [y, y + h]
                y += h
            return np.array(xs), np.array(ys)

        def drawn(corners, color, upto):
            """The staircase up to x = upto(), as a VMobject kept up to date."""
            xs, ys = corners

            def update(m):
                end = upto()
                n = np.searchsorted(xs, end, side='right')
                px, py = np.append(xs[:n], end), np.append(ys[:n], ys[n - 1])
                if end > 0:
                    m.set_points_as_corners(at(px, py))
                else:
                    m.set_points(np.zeros((0, 3)))
            m = VMobject(stroke_color=color, stroke_width=6)
            update(m)
            m.add_updater(update)
            return m

        # pi(x)
        primes = [(p, 1.0) for p in range(2, 34) if all(p % d for d in range(2, p))]
        reach = ValueTracker(0.0)
        pi_curve = drawn(staircase(primes), self.TEAL, reach.get_value)
        card = label_box(Tex(r'\pi(x) = \#\{\, p \le x : p \ \mathrm{prime} \,\}'))
        self.add(x_axis, y_small, pi_curve)
        self.play(FadeIn(card), run_time=0.6)
        self.play(reach.animate.set_value(self.X_END), run_time=3.0, rate_func=linear)
        self.wait(0.6)

        # the y axis to 33; pi(x) and its formula go
        self.play(top.animate.set_value(33.0), FadeOut(y_small), FadeIn(y_big),
                  FadeOut(pi_curve), FadeOut(card), run_time=1.5)
        pi_curve.clear_updaters()

        # psi(x)
        reach2 = ValueTracker(0.0)
        psi_corners = staircase(prime_powers(self.X_END))
        psi_curve = drawn(psi_corners, self.GOLD, reach2.get_value)
        psi_card = label_box(Tex(r'\psi(x) = \sum_{p^{k} \le x} \log p'))
        self.add(psi_curve)
        self.play(FadeIn(psi_card), run_time=0.8)
        self.play(reach2.animate.set_value(self.X_END), run_time=3.0, rate_func=linear)

        # a step is log p high: the one at p = 13 lit up and marked
        below = sum(h for x, h in prime_powers(12))
        a, b = at(13.0, below)[()], at(13.0, below + math.log(13))[()]
        riser = Line(a, b, stroke_color=WHITE, stroke_width=8)
        bracket = VMobject(stroke_color=WHITE, stroke_width=3).set_points_as_corners(
            [a + 0.1 * RIGHT, a + 0.2 * RIGHT, b + 0.2 * RIGHT, b + 0.1 * RIGHT])
        note = Tex(r'\log(p)', font_size=34).next_to(bracket, RIGHT, buff=0.12)
        self.play(FadeIn(riser), FadeIn(bracket), FadeIn(note), run_time=0.8)
        self.wait(1.2)
        self.play(FadeOut(riser), FadeOut(bracket), FadeOut(note), run_time=0.6)

        # Riemann's explicit formula, with more and more zeros
        gamma = zeta_zeros(self.ZEROS)
        rho = 0.5 + 1j * gamma
        # a dozen points per wiggle of the last zero's x^rho, everywhere: no more,
        # every corner here can become an actor
        xs = np.geomspace(1.1, self.X_END, 1500)
        with np.errstate(all='ignore'):
            base = xs - np.log(2 * PI) - 0.5 * np.log(1 - xs ** -2.0)
            terms = 2 * (np.exp(np.log(xs)[:, None] * rho[None, :]) / rho[None, :]).real
        count, reach3 = ValueTracker(0.0), ValueTracker(1.1)

        def explicit(m):
            n = count.get_value()
            k = int(n)
            weight = np.zeros(self.ZEROS)
            weight[:k] = 1.0
            if k < self.ZEROS:
                weight[k] = n - k
            ys = base - terms @ weight
            shown = xs <= reach3.get_value()
            if shown.sum() < 2:
                m.set_points(np.zeros((0, 3)))
            else:
                m.set_points_as_corners(at(xs[shown], ys[shown]))
        formula = VMobject(stroke_color=self.BLUE, stroke_width=6)
        explicit(formula)
        formula.add_updater(explicit)

        pairs = Integer(0, font_size=40)
        f_tex = Tex(r'\psi(x) \approx x - \sum_{\rho} \frac{x^{\rho}}{\rho}'
                    r' - \log 2\pi - \frac{1}{2} \log\left(1 - x^{-2}\right)', font_size=40)
        n_tex = Tex(r'\mathrm{pairs\ of\ zeros\ } \frac{1}{2} \pm i\gamma :', font_size=34)
        lines = VGroup(f_tex, VGroup(n_tex, pairs.copy()).arrange(RIGHT, buff=0.15))
        lines.arrange(DOWN, aligned_edge=LEFT, buff=0.25)
        f_card = label_box(lines)
        spot = f_card[1][1][1]
        pairs.move_to(spot.get_left(), LEFT)
        f_card[1][1].remove(spot)
        pairs.add_updater(lambda m: m.set_value(int(count.get_value())).move_to(
            spot.get_left(), LEFT))

        self.add(formula)
        self.play(FadeOut(psi_card), FadeIn(f_card), FadeIn(pairs), run_time=0.8)
        self.play(reach3.animate.set_value(self.X_END), run_time=2.0, rate_func=linear)
        self.wait(0.5)
        self.play(count.animate.set_value(self.ZEROS), run_time=10.0,
                  rate_func=lambda u: smooth(u) ** 1.5)
        formula.clear_updaters()
        pairs.clear_updaters()
        # the staircase under it goes: the two no longer fight over the same pixels
        psi_curve.clear_updaters()
        self.play(FadeOut(psi_curve), run_time=1.0)
        self.wait(2.0)


def tree_layout(expr, gap=0.45, level=0.45):
    """An application tree, leaves in a row at the bottom: ([(point, leaf or
    None)], [(parent, child)]) centred on the origin. A leaf is 'S', 'K' or
    'I'; (f, x) applies f to x."""
    nodes, edges, column = [], [], [0]

    def walk(e, depth):
        i = len(nodes)
        nodes.append(None)
        if isinstance(e, tuple):
            kids = [walk(k, depth + 1) for k in e]
            x = sum(nodes[k][0][0] for k in kids) / len(kids)
            nodes[i] = (np.array([x, -depth * level, 0.0]), None)
            edges.extend((i, k) for k in kids)
        else:
            nodes[i] = (np.array([column[0] * gap, -depth * level, 0.0]), e)
            column[0] += 1
        return i
    walk(expr, 0)
    pts = np.array([p for p, _ in nodes])
    mid = (pts.min(axis=0) + pts.max(axis=0)) / 2
    return [(p - mid, leaf) for p, leaf in nodes], edges


def radial_layout(expr, step=0.4, solid=False):
    """The same nodes and edges as tree_layout, in the same order, root at the
    origin and a node at distance step * its depth from it. Every node's
    children share its angle equally, the root's the whole circle: the root's
    two children point left and right, theirs 45 degrees either side, and so
    on, whatever the tree's shape. solid: every other level spreads out of
    the plane instead, so the levels lie on spheres rather than circles."""
    nodes, edges = tree_layout(expr)
    kids = {}
    for a, b in edges:
        kids.setdefault(a, []).append(b)
    pos = {0: np.zeros(3)}

    def walk(i, depth, d, a, b, half):
        """d: the node's direction; a, b: across it, a in the plane at first."""
        children = sorted(kids.get(i, ()))
        if not children:
            return
        out = solid and depth % 2 == 1
        e = b if out else a
        for j, k in enumerate(children):
            phi = -half + (2 * j + 1) * half / len(children)
            d2 = math.cos(phi) * d + math.sin(phi) * e
            e2 = -math.sin(phi) * d + math.cos(phi) * e
            pos[k] = step * (depth + 1) * d2
            walk(k, depth + 1, d2, a if out else e2, e2 if out else b, half / len(children))
    walk(0, 0, UP.astype(float), RIGHT.astype(float), OUT.astype(float), PI)
    return [(pos[i], leaf) for i, (_, leaf) in enumerate(nodes)], edges


def leaf_count(expr):
    return sum(leaf_count(k) for k in expr) if isinstance(expr, tuple) else 1


def fibonacci_sphere(count, radius):
    """*count* points spread evenly over a sphere, the first at its top (+z)."""
    k = np.arange(count) + 0.5
    z = 1 - 2 * k / count
    r = np.sqrt(np.maximum(0, 1 - z * z))
    a = k * PI * (3 - np.sqrt(5))
    return radius * np.column_stack([r * np.cos(a), r * np.sin(a), z])


class IdentitySameLocation(ThreeDScene):
    """
    Where do the input and the output of the identity function live?

    1. Trees of S, K, I from a table, root at the top, laid out on an R^2
       grid; the grid goes and each tree opens out round its root, in R^2.
    2. Root in the middle in R^3; then all the trees in one space, an
       expression on the sphere whose radius is its size (number of leaves),
       with every other expression of that size: 3, 9, 54, 405 of them.
    3. One expression x up close; I x drawn the usual way, an arrow to a copy.
    4. y = x: input on one axis, output on another. The plane folds along the
       diagonal and the two axes become one.
    5. Two identical trees slide together and are one.
    6. x = x with the gap measured; the trees close it and crush the equals
       sign into a point: d = 0.
    7. The arrow from x to its copy shrinks to a loop and is gone; back out,
       the whole space stays where it is.
    """

    S, K, I = '#4f86c6', '#e3b341', '#5fa3a0'
    EDGE = '#9aa0ab'
    TABLE = ['S', 'K', 'I', ('K', 'I'), ('S', 'K'), ('I', 'S'),
             (('S', 'K'), 'K'), ('K', ('S', 'I')), (('K', 'I'), 'S'),
             ((('S', 'K'), 'I'), 'K'), (('S', ('K', 'K')), 'I'), ('I', ('K', ('S', 'I')))]
    X = ('K', ('S', 'I'))           # the expression the identity is given
    SHELL = 0.75                    # radius per leaf
    # expressions with n leaves: 3^n Catalan(n - 1), all of them
    COUNTS = (3, 9, 54, 405)
    SHELL_RGB = ('#e3b341', '#d9c45a', '#8fc07a', '#4f86c6')
    OPACITY = (1.0, 1.0, 0.85, 0.6)

    def tree(self, expr, scale=1.0, layout='flat'):
        """layout: 'top' root at the top; 'flat' root in the middle, in the
        plane; 'solid' root in the middle, in space (see radial_layout)."""
        nodes, edges = (tree_layout(expr) if layout == 'top' else
                        radial_layout(expr, solid=layout == 'solid'))
        lines = VGroup(*[Line(nodes[a][0], nodes[b][0], stroke_color=self.EDGE,
                              stroke_width=3) for a, b in edges])
        colour = dict(S=self.S, K=self.K, I=self.I)
        dots = VGroup(*[Dot(p, radius=0.1 if leaf else 0.055,
                            color=colour[leaf] if leaf else self.EDGE)
                        for p, leaf in nodes])
        return VGroup(lines, dots).scale(scale)

    def shells(self):
        from ue_math.manim_render.frozen import FrozenMesh, tetrahedra
        out = []
        for n, (count, hex_) in enumerate(zip(self.COUNTS, self.SHELL_RGB), 1):
            pts = fibonacci_sphere(count, self.SHELL * n)
            # the few small expressions big enough to see, the many big ones fine
            v, t = tetrahedra(pts, max(0.035 + 0.012 * n, 0.16 / n))
            out.append(FrozenMesh(v, t, hex_to_rgb(hex_), opacity=self.OPACITY[n - 1],
                                  glow=0.6))
        return out

    def construct(self):
        frame = self.camera.frame
        # x on its shell, at the top, and the plane things are drawn in later
        self.here = np.array([0.0, 0.0, self.SHELL * leaf_count(self.X)])
        self.P = self.here + 0.3 * OUT
        self.beat_table()
        shells = self.beat_shells(frame)
        self.beat_identity(frame, shells)
        self.beat_fold()
        self.beat_merge()
        self.beat_equals()
        self.beat_collapse(frame, shells)

    # 1. table -> R^2 -> no coordinates
    def beat_table(self):
        w, h = 2.6, 2.0
        grid = VGroup(*[Line([-2 * w + w * c, -1.5 * h, 0], [-2 * w + w * c, 1.5 * h, 0])
                        for c in range(5)],
                      *[Line([-2 * w, -1.5 * h + h * r, 0], [2 * w, -1.5 * h + h * r, 0])
                        for r in range(4)])
        grid.set_stroke(GREY_B, 2, opacity=0.6)
        cells = [np.array([-1.5 * w + w * (i % 4), h - h * (i // 4), 0]) for i in range(12)]
        trees = VGroup(*[self.tree(e, layout='top').move_to(c) for e, c in zip(self.TABLE, cells)])
        self.add(grid)
        self.play(LaggedStart(*[FadeIn(t, scale=0.6) for t in trees], lag_ratio=0.12),
                  run_time=2.5)
        self.wait(1.0)
        # the trees lift off the table
        self.play(trees.animate.shift(0.8 * OUT).scale(1.05), FadeOut(grid), run_time=1.5)

        axes = Axes((0, 4.6, 1), (0, 3.6, 1), width=10.5, height=6.4)
        axes.set_stroke(GREY_A, 2, opacity=0.7)
        axes.add_coordinate_labels(font_size=26)
        r2 = Tex(r'\mathbb{R}^2', font_size=48).next_to(axes.c2p(4.6, 3.6), DL, buff=0.1)
        self.play(FadeIn(axes), FadeIn(r2), *[
            t.animate.scale(0.62).move_to(axes.c2p(1 + i % 4, 3 - i // 4))
            for i, t in enumerate(trees)], run_time=2.0)
        self.wait(1.5)
        # the coordinates go; the trees stay
        self.play(FadeOut(axes), FadeOut(r2), run_time=1.5)
        self.wait(0.6)
        # root in the middle: each tree opens out round its root, in R^2
        self.spots = [axes.c2p(1 + i % 4, 3 - i // 4) for i in range(12)]
        self.play(*[Transform(t, self.tree(e).scale(0.8).shift(p))
                    for t, e, p in zip(trees, self.TABLE, self.spots)], run_time=2.5)
        self.wait(1.5)
        self.trees = trees

    # 2. the trees in R^3, then all of them in one space: radius = size
    def beat_shells(self, frame):
        # root in the middle in R^3: every other level turns out of the plane
        orbit = lambda m, dt: m.increment_theta(0.1 * dt)
        self.play(frame.animate.set_euler_angles(theta=-25 * DEGREES, phi=62 * DEGREES)
                  .set_height(9.5),
                  *[Transform(t, self.tree(e, layout='solid').scale(0.8).shift(p))
                    for t, e, p in zip(self.trees, self.TABLE, self.spots)], run_time=3.0)
        frame.add_updater(orbit)
        self.wait(2.0)

        # all of them in one space: an expression of n leaves at radius n
        shells = self.shells()
        sizes = [leaf_count(e) for e in self.TABLE]
        targets = []
        for i, n in enumerate(sizes):
            pts = fibonacci_sphere(self.COUNTS[n - 1], self.SHELL * n)
            targets.append(pts[max(1, (i * 7 + 3) % len(pts))])
        targets[self.TABLE.index(self.X)] = self.here     # x at the top of its shell
        self.play(frame.animate.set_height(11),
                  *[t.animate.scale(0.55).move_to(p) for t, p in zip(self.trees, targets)],
                  run_time=3.0)
        # with every other expression of each size
        for s in shells:
            s.scale(0.02, about_point=ORIGIN)
        self.play(LaggedStart(*[s.animate.scale(50, about_point=ORIGIN) for s in shells],
                              lag_ratio=0.45), run_time=4.0)
        self.wait(3.0)
        frame.clear_updaters()
        return shells

    # 3. one expression x; the identity drawn as an arrow to a copy
    def beat_identity(self, frame, shells):
        here, P = self.here, self.P
        mine = self.TABLE.index(self.X)
        glow = GlowDot(here, radius=0.5, color=WHITE)
        self.play(frame.animate.set_euler_angles(theta=0, phi=0).move_to(P).set_height(8),
                  *[s.animate.set_opacity(0.0) for s in shells[3:]],
                  *[s.animate.set_opacity(0.18) for s in shells[:3]],
                  *[FadeOut(t) for i, t in enumerate(self.trees) if i != mine],
                  FadeIn(glow), run_time=3.0)
        x = self.tree(self.X).move_to(P)
        self.play(ReplacementTransform(self.trees[mine], x), glow.animate.set_opacity(0.35),
                  run_time=1.2)
        name = Tex('x', font_size=40).next_to(x, DOWN, buff=0.3)
        self.play(FadeIn(name), run_time=0.5)

        x2 = x.copy()
        self.play(x2.animate.shift(4.2 * RIGHT), run_time=1.2)
        arrow = Arrow(x.get_right(), x2.get_left(), buff=0.25, color=WHITE)
        label = Tex('I', font_size=44).next_to(arrow, UP, buff=0.15)
        words = VGroup(Text('input', font_size=26).next_to(x, DOWN, buff=0.85),
                       Text('output', font_size=26).next_to(x2, DOWN, buff=0.85))
        self.play(GrowArrow(arrow), FadeIn(label), FadeIn(words), run_time=1.0)
        self.wait(1.0)

        self.play(FadeOut(x), FadeOut(x2), FadeOut(arrow), FadeOut(label),
                  FadeOut(words), FadeOut(name), run_time=1.2)
        self.glow = glow

    # 4. y = x, and the plane folded along its diagonal
    def beat_fold(self):
        from ue_math.manim_render.frozen import FrozenMesh
        P = self.P

        def at(x, y, dz=0.0):
            return P + np.array([x, y, dz])
        L = 3.3
        x_axis = Line(at(-L, 0), at(L, 0), stroke_color=GREY_A, stroke_width=3)
        y_axis = Line(at(0, -L), at(0, L), stroke_color=GREY_A, stroke_width=3)
        diagonal = Line(at(-3, -3), at(3, 3), stroke_color=WHITE, stroke_width=4)
        values = (-2.4, -1.2, 1.2, 2.4)
        ins = VGroup(*[Dot(at(a, 0, 0.02), radius=0.11, color=self.S) for a in values])
        outs = VGroup(*[Dot(at(0, a, 0.02), radius=0.11, color=self.K) for a in values])
        thin = dict(stroke_color=GREY_B, stroke_width=2, stroke_opacity=0.6)
        ups = VGroup(*[Line(at(a, 0), at(a, a), **thin) for a in values])
        acrosses = VGroup(*[Line(at(a, a), at(0, a), **thin) for a in values])
        tri = np.array([at(-L, -L, -0.03), at(L, L, -0.03), at(-L, L, -0.03)])
        paper = Group(
            FrozenMesh(tri, [[0, 1, 2]], hex_to_rgb('#c8ccd6'), opacity=0.14),
            FrozenMesh(tri + 0.01 * IN, [[0, 2, 1]], hex_to_rgb('#c8ccd6'), opacity=0.14))
        x_word = Text('input', font_size=26).set_color(self.S).next_to(at(L, 0), DOWN, buff=0.2)
        y_word = Text('output', font_size=26).set_color(self.K).next_to(at(0, L), LEFT, buff=0.2)
        eq = Tex('y = x', font_size=40).next_to(at(3, 3), RIGHT, buff=0.2)

        self.play(FadeIn(paper), ShowCreation(x_axis), ShowCreation(y_axis), run_time=1.2)
        self.play(ShowCreation(diagonal), FadeIn(eq), run_time=1.0)
        self.play(LaggedStart(*[AnimationGroup(FadeIn(i), ShowCreation(u), ShowCreation(c),
                                               FadeIn(o))
                                for i, u, c, o in zip(ins, ups, acrosses, outs)],
                              lag_ratio=0.25),
                  FadeIn(x_word), FadeIn(y_word), run_time=2.0)
        self.wait(1.5)
        # fold: half a turn about the diagonal takes the y axis onto the x axis
        self.play(FadeOut(x_word), FadeOut(y_word), run_time=0.5)
        flap = Group(paper, y_axis, outs, acrosses)
        self.play(Rotate(flap, PI, axis=normalize(np.array([1.0, 1.0, 0.0])), about_point=P),
                  run_time=3.0)
        self.remove(y_axis, acrosses)
        # every output sits on its input: the graph lies down on the one axis
        self.play(diagonal.animate.put_start_and_end_on(at(-3, 0), at(3, 0)),
                  FadeOut(eq), FadeOut(paper),
                  *[u.animate.put_start_and_end_on(at(a, 0), at(a, 0.02))
                    for u, a in zip(ups, values)], run_time=1.5)
        self.remove(ups)
        one = Text('one space', font_size=30).next_to(at(L, 0), DOWN, buff=0.25)
        self.play(*[o.animate.set_color(WHITE).scale(1.3) for o in outs], FadeIn(one),
                  run_time=0.8)
        self.wait(1.5)
        self.play(FadeOut(Group(x_axis, diagonal, ins, outs, one)), run_time=1.0)

    # 5. two identical trees are one
    def beat_merge(self):
        P = self.P
        a = self.tree(self.X).move_to(P + 2.4 * LEFT)
        b = self.tree(self.X).move_to(P + 2.4 * RIGHT)
        self.play(FadeIn(a), FadeIn(b), run_time=0.8)
        self.wait(0.6)
        self.play(a.animate.move_to(P), b.animate.move_to(P), run_time=2.0)
        # where they overlap they fight, as two surfaces in one place do
        clock = ValueTracker(0.0)
        b.add_updater(lambda m: m.set_opacity(float(int(clock.get_value() * 14) % 2)))
        self.play(clock.animate.set_value(1.3), run_time=1.3, rate_func=linear)
        b.clear_updaters()
        self.remove(b)
        self.play(a.animate.scale(1.15), self.glow.animate.set_opacity(0.9),
                  rate_func=there_and_back, run_time=0.9)
        self.wait(0.6)
        self.play(FadeOut(a), run_time=0.6)

    # 6. x = x: the gap measured, closed, the equals sign crushed into a point
    def beat_equals(self):
        P = self.P
        gap = ValueTracker(2.3)                     # half the distance
        left = self.tree(self.X)
        right = self.tree(self.X)
        left.add_updater(lambda m: m.move_to(P + gap.get_value() * LEFT))
        right.add_updater(lambda m: m.move_to(P + gap.get_value() * RIGHT))
        squeeze = ValueTracker(1.0)                 # 1: an equals sign, 0: a point

        def bar(sign):
            def update(m):
                s = squeeze.get_value()
                half = max(0.36 * s, 0.01)
                y = sign * 0.16 * min(1.0, 2 * s)
                m.put_start_and_end_on(P + np.array([-half, y, 0.06]),
                                       P + np.array([half, y, 0.06]))
            m = Line(P + LEFT, P + RIGHT, stroke_color=WHITE, stroke_width=8)
            update(m)
            m.add_updater(update)
            return m
        bars = VGroup(bar(1), bar(-1))

        low = P + 1.6 * DOWN
        tick = 0.15

        def ruler(m):
            g = max(gap.get_value(), 0.005)
            a, b = low + g * LEFT, low + g * RIGHT
            m.become(VGroup(Line(a, b), Line(a + tick * UP, a + tick * DOWN),
                            Line(b + tick * UP, b + tick * DOWN)).set_stroke(GREY_A, 2))
        dim = VGroup()
        ruler(dim)
        dim.add_updater(ruler)
        d_word = Tex('d =', font_size=36)
        d_num = DecimalNumber(4.6, num_decimal_places=2, font_size=36)
        readout = VGroup(d_word, d_num).arrange(RIGHT, buff=0.15).move_to(low + 0.55 * DOWN)
        d_num.add_updater(lambda m: m.set_value(2 * gap.get_value()))

        self.add(left, right)
        self.play(FadeIn(left), FadeIn(right), FadeIn(bars), FadeIn(dim), FadeIn(readout),
                  run_time=1.0)
        self.wait(1.2)
        self.play(gap.animate.set_value(0.95), run_time=2.0)
        self.play(gap.animate.set_value(0.0), squeeze.animate.set_value(0.0), run_time=2.0)
        for m in (left, right, dim, d_num, *bars):
            m.clear_updaters()
        point = GlowDot(P + 0.06 * OUT, radius=0.4, color=WHITE)
        self.remove(right, *bars)
        self.add(point)
        self.play(point.animate.scale(1.6), rate_func=there_and_back, run_time=0.8)
        self.wait(1.2)
        self.play(FadeOut(dim), FadeOut(readout), FadeOut(point), run_time=0.8)
        self.x = left

    # 7. the arrow shrinks to a loop and is gone; back out, nothing moves
    def beat_collapse(self, frame, shells):
        P, x = self.P, self.x
        far = ValueTracker(3.8)
        x2 = self.tree(self.X).move_to(P + far.get_value() * RIGHT)
        x2.add_updater(lambda m: m.move_to(P + far.get_value() * RIGHT))
        y = x.get_top()[1] + 0.35

        def arrow_update(m):
            u = far.get_value()
            m.become(Arrow(np.array([P[0] + 0.3, y, P[2]]), np.array([P[0] + u - 0.3, y, P[2]]),
                           buff=0, color=WHITE))
        arrow = Arrow(P, P + RIGHT, buff=0, color=WHITE)
        arrow_update(arrow)
        label = Tex('I', font_size=44)
        label.add_updater(lambda m: m.next_to(arrow, UP, buff=0.12))
        self.add(x2)
        self.play(FadeIn(x2), FadeIn(arrow), FadeIn(label), run_time=1.0)
        arrow.add_updater(arrow_update)
        self.wait(0.8)
        self.play(far.animate.set_value(1.3), run_time=2.0)
        arrow.clear_updaters()
        loop = Arc(start_angle=-60 * DEGREES, angle=300 * DEGREES, radius=0.32,
                   stroke_color=WHITE, stroke_width=5)
        loop.add_tip(tip_length=0.18)
        loop.move_to(np.array([P[0], y + 0.35, P[2]]))
        self.play(far.animate.set_value(0.0), ReplacementTransform(arrow, loop), run_time=1.5)
        x2.clear_updaters()
        self.remove(x2)
        label.clear_updaters()
        self.play(loop.animate.scale(0.02), FadeOut(label), run_time=1.0)
        self.remove(loop)
        self.wait(0.8)

        # back out to the whole space
        self.play(FadeOut(x), self.glow.animate.set_opacity(0.9),
                  frame.animate.set_euler_angles(theta=-30 * DEGREES, phi=70 * DEGREES)
                  .move_to(ORIGIN).set_height(11),
                  *[s.animate.set_opacity(o) for s, o in zip(shells, self.OPACITY)],
                  run_time=3.5)
        frame.add_updater(lambda m, dt: m.increment_theta(0.08 * dt))
        self.wait(1.0)
        # nothing moves: every point is where the identity sends it
        self.play(LaggedStart(*[s.animate.set_opacity(min(1.0, o + 0.45))
                                for s, o in zip(shells, self.OPACITY)],
                              lag_ratio=0.18, rate_func=there_and_back), run_time=4.0)
        self.wait(3.0)
        frame.clear_updaters()
