"""
Offline tests of note_graph (no Unreal): reading a vault's links and the
3D layout. The real vault is checked too when it is on this machine.

    python -m system_tools.test_note_graph
"""
import math
import os
import sys
import types
import tempfile
import unittest
from unittest import mock

import numpy as np

from system_tools import note_graph as ng


def _vault(files):
    root = tempfile.mkdtemp(prefix='vault_')
    for rel, text in files.items():
        path = os.path.join(root, *rel.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
    return root


class ReadVault(unittest.TestCase):

    def setUp(self):
        self.v = ng.read_vault(_vault({
            'A.md': 'See [[B]], [[c|alias]], [[B#Heading]] and [[A]].\n'
                    '![[pic.png]] [[Missing]] `[[InCode]]`\n'
                    '```\n[[Fenced]]\n```\n',
            'Sub/B.md': 'Back to [A](../A.md) and [[Sub/Deep/D]].',
            'Sub/Deep/D.md': '[[C^block]]',
            'C.md': '[[Version 2.0]]',
            'Version 2.0.md': '',
            'Lonely.md': 'no links',
            '.obsidian/Ignored.md': '[[A]]',
            '.trash/Old.md': '[[A]]',
            'InCode.md': '', 'Fenced.md': '',
            'pic.png': 'not a note',
        }))
        self.ix = {n: i for i, n in enumerate(self.v.names)}

    def edge(self, a, b):
        i, j = sorted((self.ix[a], self.ix[b]))
        return (i, j) in self.v.edges

    def test_notes(self):
        self.assertEqual(sorted(self.v.names),
                         ['A', 'B', 'C', 'D', 'Fenced', 'InCode', 'Lonely',
                          'Version 2.0'])

    def test_links(self):
        self.assertTrue(self.edge('A', 'B'))          # once, though linked 3 ways
        self.assertTrue(self.edge('A', 'C'))          # alias, other case
        self.assertTrue(self.edge('B', 'D'))          # path link
        self.assertTrue(self.edge('D', 'C'))          # block link
        self.assertTrue(self.edge('C', 'Version 2.0'))
        self.assertEqual(len(self.v.edges), 5)        # no self link, none from code
        self.assertEqual(self.v.unresolved, 2)        # [[Missing]] and the png
        self.assertEqual(self.v.degrees()[self.ix['Lonely']], 0)

    def test_missing_vault(self):
        self.assertIsNone(ng.read_vault(os.path.join(tempfile.gettempdir(),
                                                     'no_such_vault_here')))
        self.assertIsNone(ng.read_vault(''))
        self.assertIsNone(ng.read_vault(_vault({'x.txt': ''})))     # no notes


class Layout(unittest.TestCase):

    def test_shape(self):
        edges = [(i, i + 1) for i in range(19)] + [(0, 19)]
        p = ng.layout_3d(30, edges)
        self.assertEqual(p.shape, (30, 3))
        self.assertTrue(np.isfinite(p).all())
        self.assertTrue(np.allclose(p, ng.layout_3d(30, edges)))   # repeatable
        r = np.linalg.norm(p, axis=1)
        self.assertAlmostEqual(np.percentile(r, 95), 1.0)
        d = np.linalg.norm(p[:, None] - p[None], axis=2)
        e = np.array(edges)
        linked = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1).mean()
        self.assertLess(linked, d[np.triu_indices(30, 1)].mean() / 2)
        # the 10 notes without links are further out than the ring
        self.assertGreater(r[20:].mean(), r[:20].mean())

    def test_tiny(self):
        self.assertEqual(ng.layout_3d(0, []).shape, (0, 3))
        self.assertTrue(np.allclose(ng.layout_3d(1, []), 0))


class _V:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)


class _Rot:
    def __init__(self, *a):
        self.pitch = self.yaw = self.roll = 0.0


class _Kismet:
    @staticmethod
    def FindLookAtRotation(a, b):
        r = _Rot()
        d = (b.x - a.x, b.y - a.y, b.z - a.z)
        r.yaw = math.degrees(math.atan2(d[1], d[0]))
        r.pitch = math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
        return r


class _Comp:
    def __init__(self):
        self.moves = {}

    def UpdateInstanceTransform(self, n, t, world, dirty, teleport):
        self.moves[n] = t


class _Label:
    def __init__(self):
        self.at = None

    def set_actor_location(self, v):
        self.at = (v.x, v.y, v.z)


def _fake_unreal():
    ue = types.ModuleType('unreal_engine')
    ue.FVector, ue.FRotator = _V, _Rot
    ue.FTransform = lambda loc, rot, scale: (loc, rot, scale)
    classes = types.ModuleType('unreal_engine.classes')
    classes.KismetMathLibrary = _Kismet
    ue.classes = classes
    return {'unreal_engine': ue, 'unreal_engine.classes': classes}


class Interaction(unittest.TestCase):
    """The mouse, against a graph 'spawned' into fake components. The camera
    is at (-2000, 0, 0) looking along +X."""

    CAM = np.array([-2000.0, 0, 0])
    FWD = np.array([1.0, 0, 0])

    def setUp(self):
        patcher = mock.patch.dict(sys.modules, _fake_unreal())
        patcher.start()
        self.addCleanup(patcher.stop)
        v = ng.read_vault(_vault({'A.md': '[[B]] [[C]]', 'B.md': '', 'C.md': '[[B]]'}))
        self.g = g = ng.NoteGraph(v, size=500)
        g.origin = np.array([0.0, 100, 50])
        self.nodes, self.edges = _Comp(), _Comp()
        g._nodes = [(self.nodes, i, types.SimpleNamespace()) for i in range(3)]
        g._edges = [(self.edges, k, types.SimpleNamespace()) for k in range(3)]
        g.label_actors = [_Label() for _ in range(3)]
        self.opened = []
        self.mouse = ng.Mouse()
        self.mouse.OPEN = self.opened.append
        self.a = v.names.index('A')

    def ray_to(self, world_point):
        d = np.asarray(world_point, float) - self.CAM
        return self.CAM, d / np.linalg.norm(d), self.FWD

    def at(self, i):
        return self.g.positions[i] + self.g.origin

    def step(self, target, down, now):
        self.mouse.update([self.g], *self.ray_to(target), down=down, now=now)

    def test_pick(self):
        self.assertEqual(self.mouse.pick([self.g], *self.ray_to(self.at(self.a))),
                         (self.g, self.a))
        far = self.at(self.a) + [0, 0, 3000]
        self.assertIsNone(self.mouse.pick([self.g], *self.ray_to(far)))

    def test_hover_grows(self):
        self.step(self.at(self.a), False, 0.0)
        self.assertEqual(self.g.grown[self.a], ng.NoteGraph.GROW)
        loc, _, scale = self.nodes.moves[self.a]
        self.assertAlmostEqual(scale.x, self.g.radii[self.a] * ng.NoteGraph.GROW / 50)
        self.step(self.at(self.a) + [0, 0, 3000], False, 0.1)
        self.assertEqual(self.g.grown[self.a], 1.0)

    def test_drag(self):
        start = self.at(self.a).copy()
        self.step(start, True, 0.0)                        # press on A
        self.step(start + [0, 200, -100], True, 0.1)       # drag
        moved = self.g.positions[self.a] + self.g.origin
        # moved across the plane facing the camera, by the cursor's offset
        self.assertTrue(np.allclose(moved, start + [0, 200, -100], atol=1e-6))
        loc, _, _ = self.nodes.moves[self.a]
        self.assertTrue(np.allclose([loc.x, loc.y, loc.z], self.g.positions[self.a]))
        # both of A's links were redrawn to its new place
        for k in self.g.links_at[self.a]:
            i, j = self.g.vault.edges[k]
            loc, rot, scale = self.edges.moves[k]
            mid = (self.g.positions[i] + self.g.positions[j]) / 2
            self.assertTrue(np.allclose([loc.x, loc.y, loc.z], mid))
            length = np.linalg.norm(self.g.positions[i] - self.g.positions[j])
            self.assertAlmostEqual(scale.z, length / 100)
        label = np.array(self.g.label_actors[self.a].at)
        self.assertTrue(np.allclose(label[:2], moved[:2]))
        self.assertLess(label[2], moved[2])                # under its sphere
        # released: further moves don't drag it
        self.step(start + [0, 200, -100], False, 0.2)
        self.step(start + [0, 900, 0], False, 0.3)
        self.assertTrue(np.allclose(self.g.positions[self.a] + self.g.origin, moved))
        self.assertEqual(self.opened, [])

    def test_double_click_opens(self):
        p = self.at(self.a)
        for now, down in (0.0, True), (0.05, False), (0.2, True), (0.25, False):
            self.step(p, down, now)
        self.assertEqual(self.opened, [self.g.path(self.a)])
        self.assertTrue(os.path.isfile(self.opened[0]))

    def test_slow_clicks_dont_open(self):
        p = self.at(self.a)
        for now, down in (0.0, True), (0.05, False), (1.0, True), (1.05, False):
            self.step(p, down, now)
        self.assertEqual(self.opened, [])

    def test_busy_press_is_not_ours(self):
        p = self.at(self.a)
        for now in (0.0, 0.2):
            self.mouse.update([self.g], *self.ray_to(p), down=True, now=now, busy=True)
            self.mouse.update([self.g], *self.ray_to(p), down=False, now=now + 0.05,
                              busy=True)
        self.assertIsNone(self.mouse.held)
        self.assertEqual(self.opened, [])


@unittest.skipUnless(os.path.isdir(ng.VAULT), 'the Recursion vault is not here')
class RealVault(unittest.TestCase):

    def test_real(self):
        v = ng.read_vault()
        self.assertGreater(len(v), 100)
        self.assertGreater(len(v.edges), 100)
        g = ng.NoteGraph(v)
        self.assertEqual(g.positions.shape, (len(v), 3))
        d = np.linalg.norm(g.positions[:, None] - g.positions[None], axis=2)
        np.fill_diagonal(d, np.inf)
        # spheres don't overlap much
        self.assertGreater(d.min(), g.radii.max())


if __name__ == '__main__':
    unittest.main()
