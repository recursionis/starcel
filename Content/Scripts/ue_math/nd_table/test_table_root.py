"""
Tests for moving and turning a whole table by its root actor (the gizmo):
unreal_integration's layout space, sheet_selection / resize_controller's
mouse rays, and gizmo_edit_mode's picking. Plain Python, no Unreal. From
Content/Scripts:

    python ue_math/nd_table/test_table_root.py

Actors are stand-ins with just enough of UE's attachment (a child keeps its
transform relative to its parent) to check that the table follows its root.
"""

import os
import sys
import unittest
from unittest import mock

import numpy as np

SCRIPTS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                        '..', '..'))
if os.path.dirname(os.path.abspath(__file__)) in map(os.path.abspath, sys.path[:1]):
    sys.path.pop(0)         # this folder; its modules aren't top-level ones
sys.path.insert(0, SCRIPTS)


class FVector:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)

    def __add__(self, o):
        return FVector(self.x + o.x, self.y + o.y, self.z + o.z)

    def __sub__(self, o):
        return FVector(self.x - o.x, self.y - o.y, self.z - o.z)

    def __mul__(self, k):
        return FVector(self.x * k, self.y * k, self.z * k)

    def __repr__(self):
        return f"FVector({self.x:.2f}, {self.y:.2f}, {self.z:.2f})"


class FRotator:
    """UEPython's argument order: roll, pitch, yaw."""

    def __init__(self, roll=0.0, pitch=0.0, yaw=0.0):
        self.roll, self.pitch, self.yaw = float(roll), float(pitch), float(yaw)


class FTransform:
    def __init__(self, loc, rot, scale):
        self.loc, self.rot, self.scale = loc, rot, scale


ue = mock.MagicMock()
ue.FVector, ue.FRotator, ue.FTransform = FVector, FRotator, FTransform
sys.modules['unreal_engine'] = ue
for _name in ('unreal_engine.classes', 'unreal_engine.structs',
              'unreal_engine.enums', 'unreal_engine_tools'):
    sys.modules[_name] = mock.MagicMock()

from ue_math.nd_table import unreal_integration as ui                  # noqa: E402
from ue_math.nd_table import sheet_selection as ss                     # noqa: E402
from ue_math.nd_table import resize_controller as rc                   # noqa: E402
from ue_math.nd_table.ndtable import Table                             # noqa: E402

R = ui.rotation_matrix


def _a(v):
    return np.array([v.x, v.y, v.z])


def _v(a):
    return FVector(*a)


class Actor:
    """World transform + UE-like attachment (children keep their relative
    transform when the parent moves)."""

    def __init__(self, loc=(0, 0, 0), rot=(0, 0, 0), static=False, extent=(10, 10, 10)):
        self.loc = np.array(loc, float)
        self.M = R(*rot)
        self.rot = FRotator(rot[2], rot[0], rot[1])
        self.parent = None
        self.children = []
        self.rel = None
        self.static = static
        self.extent = FVector(*extent)
        self.RootComponent = mock.MagicMock()

        def set_mobility(mobility):
            self.static = False
        self.RootComponent.SetMobility.side_effect = set_mobility

    def GetActorBounds(self):
        return self.get_actor_location(), self.extent

    def is_valid(self):
        return True

    def get_name(self):
        return 'actor'

    def get_actor_location(self):
        return _v(self.loc)

    def get_actor_rotation(self):
        return self.rot

    def GetActorScale3D(self):
        return FVector(1, 1, 1)

    def GetAttachParentActor(self):
        return self.parent

    def _moved(self):
        for c in self.children:
            rl, rM = c.rel
            c.loc, c.M = self.loc + self.M @ rl, self.M @ rM
            c._moved()

    def _set_world(self, loc=None, M=None):
        if loc is not None:
            self.loc = np.array(loc, float)
        if M is not None:
            self.M = M
        if self.parent is not None:
            p = self.parent
            self.rel = (p.M.T @ (self.loc - p.loc), p.M.T @ self.M)
        self._moved()

    def set_actor_location(self, v):
        self._set_world(loc=_a(v))

    def set_actor_transform(self, t):
        self.rot = t.rot
        self._set_world(_a(t.loc), R(t.rot.pitch, t.rot.yaw, t.rot.roll))

    def turn(self, pitch=0.0, yaw=0.0, roll=0.0, loc=None):
        """What the gizmo does to the root."""
        self.set_actor_transform(FTransform(
            _v(self.loc if loc is None else loc), FRotator(roll, pitch, yaw), None))

    def attach_to_actor(self, parent, socket, loc_rule, rot_rule, scale_rule, weld):
        assert (loc_rule, rot_rule) == (ui._KEEP_WORLD, ui._KEEP_RELATIVE)
        if self.static and not parent.static:
            return          # UE: logs and aborts
        self.parent = parent
        parent.children.append(self)
        # KeepWorld location; KeepRelative rotation: its rotation now counts
        # from the parent's
        self.rel = (parent.M.T @ (self.loc - parent.loc), self.M)
        self.loc, self.M = parent.loc + parent.M @ self.rel[0], parent.M @ self.M
        self._moved()


P0 = np.array([100.0, 200.0, 300.0])


def renderer_with_root():
    r = ui.UnrealTableRenderer(world=None, enable_resize=False)
    root = Actor(P0)
    r.set_root(root)
    return r, root


class RotationMatrixTest(unittest.TestCase):

    def test_ue_conventions(self):
        x, y, z = np.eye(3)
        np.testing.assert_allclose(R(0, 90, 0) @ x, y, atol=1e-12)      # yaw
        np.testing.assert_allclose(R(90, 0, 0) @ x, z, atol=1e-12)      # pitch
        np.testing.assert_allclose(R(0, 0, 90) @ y, -z, atol=1e-12)     # roll

    def test_orthonormal(self):
        m = R(31, -72, 140)
        np.testing.assert_allclose(m.T @ m, np.eye(3), atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(m), 1.0)


class FrameTest(unittest.TestCase):

    def test_identity_without_root(self):
        r = ui.UnrealTableRenderer(world=None, enable_resize=False)
        p = np.array([1.0, 2.0, 3.0])
        np.testing.assert_allclose(r.to_world(p), p)
        np.testing.assert_allclose(r.to_layout(p, real=True), p)
        o, d = r.ray_to_layout(p, np.array([0.0, 1.0, 0.0]))
        np.testing.assert_allclose(d, [0, 1, 0])
        with r._layout_space():
            pass

    def test_identity_where_spawned(self):
        r, root = renderer_with_root()
        p = np.array([5.0, -7.0, 9.0])
        np.testing.assert_allclose(r.to_world(p), p)

    def test_round_trip_when_turned(self):
        r, root = renderer_with_root()
        root.turn(pitch=20, yaw=75, roll=-30, loc=(400, -50, 120))
        p = np.array([150.0, 260.0, 280.0])
        w = r.to_world(p)
        np.testing.assert_allclose(r.to_layout(w), p, atol=1e-9)
        # the root's own place maps to where it was spawned
        np.testing.assert_allclose(r.to_world(P0), root.loc, atol=1e-9)

    def test_layout_space_puts_root_back(self):
        r, root = renderer_with_root()
        cell = Actor((150, 250, 300))
        r.adopt(cell)
        root.turn(yaw=90, loc=(1000, 0, 0))
        world_before = cell.loc.copy()
        with r._layout_space():
            np.testing.assert_allclose(root.loc, P0)
            np.testing.assert_allclose(cell.loc, [150, 250, 300], atol=1e-9)
            p = np.array([1.0, 2.0, 3.0])
            np.testing.assert_allclose(r.to_world(p), p)        # actors: as is
            np.testing.assert_allclose(                         # mouse: real
                r.to_layout(root_loc := np.array([1000.0, 0, 0]), real=True), P0)
            with r._layout_space():                             # nested: no-op
                np.testing.assert_allclose(root.loc, P0)
            cell.set_actor_location(FVector(160, 250, 300))     # a layout move
        np.testing.assert_allclose(root.loc, root_loc)
        # moved by 10 along layout X, which the yaw turned to world Y
        np.testing.assert_allclose(cell.loc, world_before + [0, 10, 0], atol=1e-9)

    def test_layout_space_restores_after_error(self):
        r, root = renderer_with_root()
        root.turn(yaw=45)
        with self.assertRaises(RuntimeError):
            with r._layout_space():
                raise RuntimeError
        self.assertEqual(root.rot.yaw, 45)
        self.assertIsNone(r._real)

    def test_follows_root(self):
        r, root = renderer_with_root()
        cell = Actor((150, 250, 300))
        r.adopt(cell)
        root.turn(pitch=10, yaw=-120, roll=5, loc=(-300, 80, 40))
        np.testing.assert_allclose(cell.loc, r.to_world([150, 250, 300]), atol=1e-9)

    def test_adopt_attaches_the_top_actor_once(self):
        r, root = renderer_with_root()
        host = Actor((0, 0, 0))
        text = Actor((150, 250, 300))
        text.attach_to_actor(host, '', 1, 0, 1, False)
        r.adopt(text)
        self.assertIs(host.parent, root)
        self.assertIs(text.parent, host)
        r.adopt(text)
        r.adopt(host)
        self.assertEqual(root.children, [host])

    def test_selection_box_turns_with_table(self):
        r, root = renderer_with_root()
        root.turn(yaw=90)
        box = Actor()                       # spawned unrotated, anywhere
        r.adopt(box)
        np.testing.assert_allclose(box.M, root.M, atol=1e-12)
        box.set_actor_location(_v(r.to_world([150, 200, 300])))
        np.testing.assert_allclose(box.loc, P0 + [0, 50, 0], atol=1e-9)

    def test_table_root_of(self):
        r, root = renderer_with_root()
        host, text, other = Actor(), Actor(), Actor()
        text.attach_to_actor(host, '', 1, 0, 1, False)
        r.adopt(text)
        self.assertIs(ui.table_root_of(text), root)
        self.assertIs(ui.table_root_of(root), root)
        self.assertIsNone(ui.table_root_of(other))
        self.assertIsNone(ui.table_root_of(None))
        r.clear_root()
        self.assertIsNone(ui.table_root_of(text))


class CellTextTest(unittest.TestCase):
    """A cell's text hangs from its (maybe Static) executor host."""

    def test_text_on_static_host_moves_with_table(self):
        r, root = renderer_with_root()
        host = Actor((0, 0, 0), static=True)
        text = Actor((150, 250, 300))
        text.attach_to_actor(host, '', 1, 0, 1, False)
        r.adopt(text)
        self.assertIs(host.parent, root)
        root.turn(yaw=60, loc=(-400, 10, 20))
        np.testing.assert_allclose(text.loc, r.to_world([150, 250, 300]), atol=1e-9)
        self.assertIs(ui.table_root_of(text), root)

    def test_click_picks_table_even_if_attaching_failed(self):
        r, root = renderer_with_root()
        text = Actor((150, 250, 300))
        text.attach_to_actor = mock.Mock(side_effect=RuntimeError('no'))
        r.adopt(text)
        self.assertIsNone(text.parent)
        self.assertIs(ui.table_root_of(text), root)
        r.clear_root()
        self.assertIsNone(ui.table_root_of(text))


class PivotTest(unittest.TestCase):
    """center_pivot: the root goes to the table's middle, the table stays."""

    def setUp(self):
        self.r, self.root = renderer_with_root()
        r = self.r
        r._last_table = Table(shape=(2, 2))
        # Two cells, laid out (layout space) at the corner and 300 further
        self.layout = {(0, 0): np.array([110.0, 210.0, 290.0]),
                       (1, 1): np.array([110.0, 510.0, 90.0])}
        self.cells = {i: Actor(p) for i, p in self.layout.items()}
        r.cell_actors = dict(self.cells)
        for a in self.cells.values():
            r.adopt(a)

        def layout_now():           # what the real layout does to the cells
            for i, a in self.cells.items():
                a.set_actor_location(_v(r.to_world(self.layout[i])))
        r._layout_now = layout_now
        self.center = np.array([110.0, 360.0, 190.0])

    def world(self):
        return {i: a.loc.copy() for i, a in self.cells.items()}

    def test_center(self):
        np.testing.assert_allclose(self.r.layout_center(), self.center)

    def test_table_stays_root_moves_to_middle(self):
        self.root.turn(pitch=10, yaw=70, roll=-25, loc=(-600, 90, 400))
        before = self.world()
        middle = self.r.to_world(self.center)
        shift = self.r.center_pivot()
        np.testing.assert_allclose(shift, self.center - P0)
        np.testing.assert_allclose(self.root.loc, middle, atol=1e-9)
        for i, p in self.world().items():
            np.testing.assert_allclose(p, before[i], atol=1e-9)
        # still follows, and turns about its middle now
        self.root.turn(yaw=250, loc=middle)
        np.testing.assert_allclose(self.r.to_world(self.center), middle, atol=1e-9)
        for i, a in self.cells.items():
            np.testing.assert_allclose(a.loc, self.r.to_world(self.layout[i]), atol=1e-9)

    def test_second_time_does_nothing(self):
        self.r.center_pivot()
        self.assertIsNone(self.r.center_pivot())

    def test_undo_across_pivot(self):
        import gizmo_edit_mode as gem

        def apply(actor, t):
            (x, y, z), (pitch, yaw, roll), _ = t
            actor.turn(pitch, yaw, roll, loc=(x, y, z))

        def read(actor):
            return tuple(actor.loc), (actor.rot.pitch, actor.rot.yaw,
                                      actor.rot.roll), (1, 1, 1)

        history = gem.TransformHistory(read=read, apply=apply)
        start = self.world()
        t0 = read(self.root)
        self.root.turn(yaw=40, loc=(300, -200, 0))
        history.record(self.root, t0, read(self.root))
        moved = self.world()
        # Selected again: the pivot is centered (the history follows)
        sys.modules['ue_math.nd_table.unreal_integration'] = ui
        gem._center_table_pivot(self.root, history)
        history.undo()
        for i, p in self.world().items():
            np.testing.assert_allclose(p, start[i], atol=1e-9)
        history.redo()
        for i, p in self.world().items():
            np.testing.assert_allclose(p, moved[i], atol=1e-9)

    def tearDown(self):
        self.r.clear_root()


class MouseTest(unittest.TestCase):
    """A ray at a cell hits the same cell however the table is turned."""

    def setUp(self):
        self.r, self.root = renderer_with_root()
        r = self.r
        r._last_table = Table(shape=(3, 4))
        r._last_world_location = _v(P0)
        r.block_offsets = {(): (0.0, 0.0, 0.0)}

    def ray_at(self, pos):
        """World ray from 500 units in front of the cell's centre (wall
        table: rows go down, columns right, layers forward along +X)."""
        row, col = pos
        centre = P0 + np.array([0.0, col * 100 + 50, -(row * 100 + 50)])
        w = self.r.to_world(centre)
        front = self.r.to_world(centre - [500.0, 0, 0])
        d = (w - front) / np.linalg.norm(w - front)
        return front, d

    def test_pick_unturned(self):
        o, d = self.ray_at((2, 1))
        self.assertEqual(ss.pos_at_ray(self.r, o, d)[1], (2, 1))

    def test_pick_turned(self):
        cells = [(0, 0), (2, 1), (1, 3)]
        unturned = [ss.pos_at_ray(self.r, *self.ray_at(pos))[0] for pos in cells]
        self.root.turn(pitch=15, yaw=130, roll=-20, loc=(-900, 40, 75))
        for pos, before in zip(cells, unturned):
            o, d = self.ray_at(pos)
            dist, found = ss.pos_at_ray(self.r, o, d)
            self.assertEqual(found, pos)
            self.assertAlmostEqual(dist, before, places=6)

    def test_unturned_ray_misses_turned_table(self):
        o, d = self.ray_at((1, 1))      # where the cell was before the turn
        self.root.turn(yaw=180, loc=(5000, 0, 0))
        self.assertIsNone(ss.pos_at_ray(self.r, o, d))

    def test_resize_helpers(self):
        self.root.turn(yaw=90)
        o, d = rc._layout_ray(self.r, P0 + [0, 0, 0], np.array([0.0, 1.0, 0.0]))
        np.testing.assert_allclose(d, [1, 0, 0], atol=1e-12)
        np.testing.assert_allclose(rc._dir_to_world(self.r, _v([1, 0, 0])),
                                   [0, 1, 0], atol=1e-12)
        cam = rc._layout_camera(self.r, (P0, np.array([0.0, 1.0, 0]), np.array([0.0, 0, 1])))
        np.testing.assert_allclose(cam[1], [1, 0, 0], atol=1e-12)
        np.testing.assert_allclose(cam[2], [0, 0, 1], atol=1e-12)

    def test_plain_renderers_still_work(self):
        class Plain:
            pass
        o, d = rc._layout_ray(Plain(), FVector(1, 2, 3), FVector(0, 0, 1))
        np.testing.assert_allclose(o, [1, 2, 3])


class GizmoPickTest(unittest.TestCase):

    def test_hit_on_table_stands_for_root(self):
        import gizmo_edit_mode as gem
        r, root = renderer_with_root()
        cell, other = Actor(), Actor()
        r.adopt(cell)
        self.assertIs(gem._resolve_hit(cell), root)
        self.assertIs(gem._table_root(cell), root)
        self.assertIs(gem._resolve_hit(other), other)
        self.assertIsNone(gem._resolve_hit(None))
        r.clear_root()


if __name__ == '__main__':
    unittest.main()
