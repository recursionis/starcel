"""
Tests of sphere_buttons, the picker every clickable sphere goes through,
without Unreal: a fake camera at the origin looks along +X (right +Y, up +Z)
at an 800x600 viewport with a 90 degree horizontal field of view, so a sphere
of scale 1 (radius 50 UU) 1000 UU ahead is drawn 20 px across at the centre.

    python -m system_tools.test_sphere_buttons
"""
import math
import sys
import types
import unittest
from unittest import mock

from system_tools import sphere_buttons as sb

W, H = 800, 600
TAN_X, TAN_Y = 1.0, 0.75                # tan(half FOV), square pixels


class V:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)


class FakePC:
    """A player controller: the camera, the cursor and the left button."""

    def __init__(self):
        self.mouse = (W / 2, H / 2)
        self.down = False
        self.bShowMouseCursor = True
        self.mouse_reads = 0

    def GetMousePosition(self):
        self.mouse_reads += 1
        return (True, *self.mouse)

    def GetViewportSize(self):
        return (W, H)

    def DeprojectScreenPositionToWorld(self, x, y):
        sx, sy = (x - W / 2) / (W / 2) * TAN_X, (H / 2 - y) / (H / 2) * TAN_Y
        n = math.sqrt(1 + sx * sx + sy * sy)
        return True, V(), V(1 / n, sx / n, sy / n)

    def is_input_key_down(self, key):
        return key == 'LeftMouseButton' and self.down


class FakeActor:
    def __init__(self, at, scale=1.0, pc=None):
        self.loc, self.scale, self.pc = V(*at), V(scale, scale, scale), pc
        self.dead = False

    def get_actor_location(self):
        if self.dead:
            raise RuntimeError('actor is gone')
        return self.loc

    def get_actor_scale(self):
        return self.scale

    def set_actor_scale(self, s):
        self.scale = s

    def actor_destroy(self):
        self.dead = True

    def get_player_controller(self):
        return self.pc


class FakeMid:
    def __init__(self):
        self.params = {}

    def set_material_vector_parameter(self, name, v):
        self.params[name] = (v.x, v.y, v.z)


class Test(unittest.TestCase):

    def setUp(self):
        self.log = []
        fake_ue = types.SimpleNamespace(
            FVector=V, get_viewport_size=lambda: (W, H),
            log=self.log.append, log_warning=self.log.append)
        patches = [mock.patch.dict(sys.modules, {'unreal_engine': fake_ue}),
                   mock.patch.object(sb, 'ue', fake_ue)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        sb._registry.clear()
        sb._hovered, sb._was_mouse_down, sb._last_pick_time = None, False, 0.0
        self.pc = FakePC()
        self.clicks = []

    def button(self, at=(1000, 0, 0), scale=1.0, label='b', mid=None):
        actor = FakeActor(at, scale, self.pc)
        return sb.SphereButton(actor, label, lambda: self.clicks.append(label), mid)

    def frame(self, *buttons, dt=1 / 60):
        """One frame: every button ticks, as their owners do."""
        sb._last_pick_time = -math.inf
        for b in buttons:
            b.tick(dt)

    def at_gap(self, px):
        """The cursor *px* pixels outside the rim of a 20 px sphere at the centre."""
        self.pc.mouse = (W / 2 + 20 + px, H / 2)

    # hover and click

    def test_hover_shrinks_and_unhover_grows(self):
        b = self.button()
        self.frame(b)
        self.assertIs(sb.hovered(), b)
        for _ in range(60):
            self.frame(b)
        self.assertAlmostEqual(b.uobject.scale.x, 1 - b.SHRINK, places=2)
        self.pc.mouse = (10, 10)
        for _ in range(60):
            self.frame(b)
        self.assertIsNone(sb.hovered())
        self.assertAlmostEqual(b.uobject.scale.x, 1.0, places=2)

    def test_a_press_clicks_once(self):
        b = self.button()
        self.frame(b)
        self.pc.down = True
        for _ in range(5):                  # held: still one click
            self.frame(b)
        self.assertEqual(self.clicks, ['b'])
        self.pc.down = False
        self.frame(b)
        self.pc.down = True
        self.frame(b)
        self.assertEqual(self.clicks, ['b', 'b'])

    def test_a_press_beside_every_sphere_clicks_none(self):
        b = self.button()
        self.pc.mouse = (10, 10)
        self.pc.down = True
        self.frame(b)
        self.assertEqual(self.clicks, [])

    # the pixel margin

    def test_margin_and_sticky_margin(self):
        """12 px beside the rim doesn't start a hover, but keeps one: no
        flicker at the edge. The shrunk sphere (16 px) is 4 px further."""
        b = self.button()
        self.at_gap(12)
        self.frame(b)
        self.assertIsNone(sb.hovered(), 'too far to start hovering')
        self.at_gap(4)
        self.frame(b)
        self.assertIs(sb.hovered(), b)
        self.at_gap(12)
        for _ in range(60):
            self.frame(b)
        self.assertIs(sb.hovered(), b, 'kept, measured from the unshrunk rim')
        self.at_gap(20)
        self.frame(b)
        self.assertIsNone(sb.hovered())

    def test_nearest_to_the_camera_wins_inside_both(self):
        far = self.button((2000, 0, 0), scale=3.0, label='far')   # 30 px
        near = self.button((1000, 0, 0), label='near')            # 20 px
        self.frame(far, near)
        self.assertIs(sb.hovered(), near)

    def test_the_smaller_gap_wins_outside_both(self):
        left = self.button((1000, -60, 0), label='left')   # centre at x=376
        right = self.button((1000, 60, 0), label='right')  # centre at x=424
        self.pc.mouse = (W / 2 + 2, H / 2)                  # gaps 6 and 2 px
        self.frame(left, right)
        self.assertIs(sb.hovered(), right)

    def test_behind_the_camera_is_never_hovered(self):
        b = self.button((-1000, 0, 0))
        self.frame(b)
        self.assertIsNone(sb.hovered())

    def test_hidden_cursor_hovers_nothing(self):
        b = self.button()
        self.frame(b)
        self.pc.bShowMouseCursor = False
        self.pc.down = True
        for _ in range(60):
            self.frame(b)
        self.assertIsNone(sb.hovered())
        self.assertEqual(self.clicks, [])
        self.assertAlmostEqual(b.uobject.scale.x, 1.0, places=2)

    # several owners tick it

    def test_the_picker_runs_once_a_frame(self):
        a, b = self.button(label='a'), self.button((1000, 0, 0), label='b')
        self.pc.down = True
        sb._last_pick_time = -math.inf
        a.tick(1.0)
        b.tick(1.0, self.pc)                # as ga_graph passes its pc
        self.assertEqual(self.pc.mouse_reads, 1)
        self.assertEqual(len(self.clicks), 1)

    def test_other_targets_share_the_picker(self):
        """IconSphere is not a SphereButton; it only has the target interface,
        and its base_scale is None until its first tick."""
        hovers = []
        icon = types.SimpleNamespace(
            uobject=FakeActor((1000, 0, 0)), base_scale=None,
            name=lambda: 'icon', pick_radius=lambda: 50.0,
            set_hovered=hovers.append, on_click=lambda: self.clicks.append('icon'))
        sb.register(icon)
        sb.update(self.pc, 1 / 60)
        self.assertIsNone(sb.hovered(), 'not ready yet')
        icon.base_scale = V(1, 1, 1)
        sb._last_pick_time = -math.inf
        self.pc.down = True
        sb.update(self.pc, 1 / 60)
        self.assertEqual((sb.hovered(), hovers, self.clicks), (icon, [True], ['icon']))

    # the end of a sphere

    def test_destroy_unregisters(self):
        b = self.button()
        self.frame(b)
        b.destroy()
        self.assertTrue(b.uobject.dead)
        self.assertIsNone(sb.hovered())
        self.assertEqual(sb._registry, [])

    def test_a_vanished_actor_is_dropped(self):
        b, other = self.button(), self.button((1000, 200, 0), label='other')
        b.uobject.dead = True               # its world went away
        self.frame(other)
        self.assertEqual(sb._registry, [other])

    # colour

    def test_show_state_colours_the_mid(self):
        mid = FakeMid()
        b = self.button(mid=mid)
        b.show_state('playing')
        self.assertEqual(mid.params['Color'], sb.COLORS['playing'])
        b.set_color((0.1, 0.2, 0.3, 1.0))   # an alpha is ignored
        self.assertEqual(mid.params['Color'], (0.1, 0.2, 0.3))
        self.button(label='plain').show_state('ready')   # no mid: nothing to do

    # the old name

    def test_icon_picker_still_works(self):
        from system_tools import icon_picker
        self.assertIs(icon_picker.maybe_run, sb.update)
        self.assertIs(icon_picker.register, sb.register)
        self.assertIs(icon_picker._viewport_size, sb.viewport_size)
        b = self.button()
        self.assertIsNone(icon_picker._hovered)
        self.frame(b)
        self.assertIs(icon_picker._hovered, b)


if __name__ == '__main__':
    unittest.main()
