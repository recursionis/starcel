"""
Offline tests of note_graph (no Unreal): reading a vault's links and the
3D layout. The real vault is checked too when it is on this machine.

    python -m system_tools.test_note_graph
"""
import os
import tempfile
import unittest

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
