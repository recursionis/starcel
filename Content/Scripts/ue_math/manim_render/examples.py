"""
examples.py - manim scenes for the math tests (test_spawn.test_manim).

Only the worker imports this file; Unreal reads EXAMPLES with client.example_names().
"""

from manimlib import *
from manimlib.mobject.boolean_ops import Union as UnionShape      # manimlib's own
from manimlib.mobject.boolean_ops import Difference, Exclusion, Intersection

EXAMPLES = (
    'FourierEpicycles', 'RiemannSums', 'ComplexMaps', 'LinearMap',
    'TaylorSeries', 'VectorFieldFlow', 'DoublePendulumChaos', 'HilbertCurve',
    'LorenzAttractor', 'SurfaceMorph', 'HopfFibration', 'BooleanAndText',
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
