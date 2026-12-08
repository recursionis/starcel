"""
An Obsidian vault as a 3D node graph, like Obsidian's graph view but in the
world: a sphere per note (bigger the more links it has), a thin cylinder per
link, and the note's name under its sphere.

    from system_tools.note_graph import spawn_note_graph
    g = spawn_note_graph(location=FVector(0, 0, 1400))

Reading the vault and the layout are plain Python (offline checks in
system_tools/test_note_graph.py); only NoteGraph.spawn touches Unreal. The
spheres and the cylinders are instances in one actor (UnrealActorFactory), so
the cost is mostly the labels, one Text3D actor each.
"""
import os
import re
import urllib.parse
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

_P = '[note_graph] '

VAULT = r'C:\Users\Nick\Documents\RecursionVault\Recursion'
NODE_COLOR = '#ED7E48'
EDGE_COLOR = '#9A9AA6'

# [[Target]], [[Target|alias]], [[Target#heading]], [[Target^block]], ![[embed]]
_WIKILINK = re.compile(r'\[\[([^\]\|#\^]*)[^\]]*\]\]')
# [text](Some%20Note.md) or [text](Some%20Note.md#heading)
_MDLINK = re.compile(r'\[[^\]]*\]\(([^)\s#]+?\.md)(?:#[^)]*)?\)', re.I)
_FENCED = re.compile(r'^(```|~~~).*?^\1', re.S | re.M)
_INLINE_CODE = re.compile(r'`[^`\n]*`')
_ATTACHMENTS = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.pdf', '.webp', '.bmp',
                '.mp3', '.mp4', '.webm', '.wav', '.ogg', '.canvas', '.css', '.js',
                '.json', '.ico', '.txt', '.csv'}


class Vault:
    """The notes of a vault and the links between them.

    names[i] is note i's name as Obsidian shows it (file name without .md),
    paths[i] its path relative to the vault with '/' separators, and edges the
    (i, j) pairs, i < j, of notes that link to each other either way. Links
    to notes that don't exist, to attachments and to themselves are left
    out; unresolved counts them.
    """

    def __init__(self, root: str):
        self.root = root
        self.paths: List[str] = []
        self.names: List[str] = []
        self.edges: List[Tuple[int, int]] = []
        self.unresolved = 0
        self._read()

    def __len__(self):
        return len(self.paths)

    def degrees(self) -> np.ndarray:
        d = np.zeros(len(self), dtype=int)
        for i, j in self.edges:
            d[i] += 1
            d[j] += 1
        return d

    def _read(self):
        for dirpath, dirnames, filenames in os.walk(self.root):
            # .obsidian (settings, plugins) and .trash aren't notes
            dirnames[:] = sorted(d for d in dirnames if not d.startswith('.'))
            for f in sorted(filenames):
                if f.lower().endswith('.md'):
                    rel = os.path.relpath(os.path.join(dirpath, f), self.root)
                    self.paths.append(rel.replace(os.sep, '/'))
        self.names = [os.path.splitext(p.rsplit('/', 1)[-1])[0] for p in self.paths]

        by_path = {p[:-3].lower(): i for i, p in enumerate(self.paths)}
        by_name: Dict[str, int] = {}
        # like Obsidian, a bare name goes to the note nearest the vault's top
        for i in sorted(range(len(self)), key=lambda i: (self.paths[i].count('/'),
                                                          self.paths[i])):
            by_name.setdefault(self.names[i].lower(), i)

        edges = set()
        for i, rel in enumerate(self.paths):
            for target in self._links(rel):
                j = self._resolve(target, rel, by_path, by_name)
                if j is None:
                    self.unresolved += 1
                elif j != i:
                    edges.add((min(i, j), max(i, j)))
        self.edges = sorted(edges)

    def _links(self, rel: str) -> List[str]:
        try:
            with open(os.path.join(self.root, rel), encoding='utf-8',
                      errors='replace') as fh:
                text = fh.read()
        except OSError as e:
            print(f'{_P}could not read {rel}: {e}')
            return []
        text = _INLINE_CODE.sub('', _FENCED.sub('', text))
        links = [m.strip() for m in _WIKILINK.findall(text)]
        links += [urllib.parse.unquote(m).strip() for m in _MDLINK.findall(text)]
        return [t for t in links if t]

    @staticmethod
    def _resolve(target, rel, by_path, by_name) -> Optional[int]:
        t = target.replace('\\', '/')
        ext = os.path.splitext(t)[1].lower()
        if ext == '.md':
            t = t[:-3]
        elif ext in _ATTACHMENTS:
            return None
        # any other dot is part of the name, like "Version 2.0"
        t = t.strip('/')
        key = t.lower()
        if '/' in key:
            # relative to the linking note, then to the vault
            here = rel.rsplit('/', 1)[0] if '/' in rel else ''
            rel_key = os.path.normpath(os.path.join(here, t)).replace(os.sep, '/')
            for k in (rel_key.lower(), key):
                if k in by_path:
                    return by_path[k]
            key = key.rsplit('/', 1)[-1]
        return by_path.get(key, by_name.get(key))


def read_vault(root: str = VAULT) -> Optional[Vault]:
    """The vault at *root*, or None (and a log line) if there is no such
    folder or it has no notes."""
    if not root or not os.path.isdir(root):
        print(f'{_P}no vault at {root!r}')
        return None
    v = Vault(root)
    if not len(v):
        print(f'{_P}no notes (.md files) in {root!r}')
        return None
    return v


def layout_3d(n: int, edges: Sequence[Tuple[int, int]], iterations: int = 400,
              seed: int = 0) -> np.ndarray:
    """(n, 3) positions, about unit radius, from a force-directed layout:
    every pair of notes pushes apart, every link pulls its ends together,
    and a weak pull to the centre keeps notes without links from drifting
    off (they settle round the outside, as in Obsidian). Same input, same
    result."""
    if n == 0:
        return np.zeros((0, 3))
    if n == 1:
        return np.zeros((1, 3))
    rng = np.random.default_rng(seed)
    # start on a ball, so no two notes coincide
    pos = rng.normal(size=(n, 3))
    pos /= np.linalg.norm(pos, axis=1, keepdims=True)
    pos *= rng.random((n, 1)) ** (1 / 3)

    e = np.asarray(edges, dtype=int).reshape(-1, 2)
    k = 1.0 / n ** (1 / 3)              # ideal spacing in a unit ball
    gravity = 0.3
    step = 0.1
    for it in range(iterations):
        delta = pos[:, None, :] - pos[None, :, :]
        dist2 = np.einsum('ijk,ijk->ij', delta, delta)
        np.fill_diagonal(dist2, np.inf)
        dist2 = np.maximum(dist2, 1e-6)
        force = np.einsum('ijk,ij->ik', delta, k * k / dist2)      # repulsion
        if len(e):
            d = pos[e[:, 1]] - pos[e[:, 0]]
            length = np.linalg.norm(d, axis=1, keepdims=True)
            pull = d * (length / k)                                  # attraction
            np.add.at(force, e[:, 0], pull)
            np.subtract.at(force, e[:, 1], pull)
        force -= gravity * pos * np.linalg.norm(pos, axis=1, keepdims=True) / k
        size = np.linalg.norm(force, axis=1, keepdims=True)
        pos += force / np.maximum(size, 1e-9) * np.minimum(size, step)
        step = max(0.002, step * 0.99)

    pos -= pos.mean(axis=0)
    r = np.percentile(np.linalg.norm(pos, axis=1), 95)
    return pos / (r if r > 0 else 1.0)


class NoteGraph:
    """A vault drawn as a node graph centred on *location*.

    size: radius (UU) that 95% of the notes are within.
    node_size: radius (UU) of a note without links; a note with d links is
        node_size * (1 + sqrt(d) / 2), as Obsidian grows them.
    labels: name each note with a Text3D under its sphere.
    """

    def __init__(self, vault: Vault, size: float = 1200.0, node_size: float = 10.0,
                 edge_radius: float = 1.2, node_color: str = NODE_COLOR,
                 edge_color: str = EDGE_COLOR, labels: bool = True,
                 label_size: float = 8.0, seed: int = 0):
        self.vault = vault
        self.size = float(size)
        self.node_size = float(node_size)
        self.edge_radius = float(edge_radius)
        self.node_color = node_color
        self.edge_color = edge_color
        self.labels = labels
        self.label_size = float(label_size)
        self.positions = layout_3d(len(vault), vault.edges, seed=seed) * self.size
        self.radii = self.node_size * (1 + np.sqrt(vault.degrees()) / 2)
        self.factory = None
        self.label_actors: List = []
        self.errors: List[str] = []

    def spawn(self, location=None, world=None):
        """Spawn the graph. Returns the UnrealActorFactory holding its actors
        (factory.destroy_all() removes them)."""
        from unreal_engine import FVector
        from ue_math.ue_math_plotter import UnrealActorFactory
        from ue_math.ue_math_color import hex_to_linear
        if world is None:
            from unreal_engine_tools import get_world
            world = get_world()
        if world is None:
            raise RuntimeError('note_graph: no Unreal world')
        f = self.factory = UnrealActorFactory(
            world, location if location is not None else FVector(0, 0, 1400))
        node = hex_to_linear(self.node_color) + (1.0,)
        edge = hex_to_linear(self.edge_color) + (1.0,)
        p = [FVector(*map(float, q)) for q in self.positions]

        for i, j in self.vault.edges:
            if f.spawn_cylinder(p[i], p[j], self.edge_radius, edge) is None:
                self.errors.append(f'link {self.vault.names[i]} - '
                                   f'{self.vault.names[j]} not drawn')
        for i, q in enumerate(p):
            if f.spawn_sphere(q, float(self.radii[i]), node) is None:
                self.errors.append(f'note {self.vault.names[i]} not drawn')
        if self.labels:
            for i, q in enumerate(p):
                below = FVector(q.x, q.y, q.z - float(self.radii[i]) - 1.5 * self.label_size)
                a = f.spawn_text(below, self.vault.names[i], size=self.label_size)
                if a is not None:
                    self.label_actors.append(a)
        return f

    def clear(self):
        if self.factory is not None:
            self.factory.destroy_all()
        self.label_actors.clear()


def spawn_note_graph(vault: str = VAULT, location=None, **options) -> Optional[NoteGraph]:
    """Read the vault at *vault* and spawn it (see NoteGraph for *options*).
    None if there is no vault there."""
    v = read_vault(vault)
    if v is None:
        return None
    g = NoteGraph(v, **options)
    g.spawn(location)
    print(f'{_P}{len(v)} notes, {len(v.edges)} links, '
          f'{v.unresolved} links to missing notes or attachments')
    return g
