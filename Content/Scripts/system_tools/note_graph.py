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

In play, drag a sphere with the left mouse button (its links and label
follow; the sphere under the cursor grows), and double click one to open the
note in notepad.exe. One PyActorNoteGraph per world (actors/
pyactor_note_graph.py) runs the mouse; Mouse itself knows only rays.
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

    In play, the mouse drags a note's sphere (its links and label follow)
    and a double click opens the note in notepad.exe (see Mouse).
    """

    GROW = 1.4                  # of the sphere under the cursor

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
        # relative to self.origin (UU)
        self.positions = layout_3d(len(vault), vault.edges, seed=seed) * self.size
        self.radii = self.node_size * (1 + np.sqrt(vault.degrees()) / 2)
        self.origin = np.zeros(3)
        self.grown = np.ones(len(vault))
        # the links at each note: [(edge index, other note)]
        self.links_at: List[List[int]] = [[] for _ in range(len(vault))]
        for k, (i, j) in enumerate(vault.edges):
            self.links_at[i].append(k)
            self.links_at[j].append(k)
        self.factory = None
        self.label_actors: List = []        # per note, None if not spawned
        self._nodes: List = []              # per note (component, index) or None
        self._edges: List = []              # per link (component, index) or None
        self.errors: List[str] = []

    def path(self, i: int) -> str:
        return os.path.join(self.vault.root, *self.vault.paths[i].split('/'))

    # Unreal

    def spawn(self, location=None, world=None):
        """Spawn the graph. Returns the UnrealActorFactory holding its actors
        (clear() removes them)."""
        from unreal_engine import FVector
        from ue_math.ue_math_plotter import UnrealActorFactory
        from ue_math.ue_math_color import hex_to_linear
        if world is None:
            from unreal_engine_tools import get_world
            world = get_world()
        if world is None:
            raise RuntimeError('note_graph: no Unreal world')
        if location is None:
            location = FVector(0, 0, 1400)
        self.origin = np.array([location.x, location.y, location.z], float)
        f = self.factory = UnrealActorFactory(world, location)
        node = hex_to_linear(self.node_color) + (1.0,)
        edge = hex_to_linear(self.edge_color) + (1.0,)
        p = [FVector(*map(float, q)) for q in self.positions]

        edges = []
        for i, j in self.vault.edges:
            edges.append(f.spawn_cylinder(p[i], p[j], self.edge_radius, edge))
            if edges[-1] is None:
                self.errors.append(f'link {self.vault.names[i]} - '
                                   f'{self.vault.names[j]} not drawn')
        nodes = []
        for i, q in enumerate(p):
            nodes.append(f.spawn_sphere(q, float(self.radii[i]), node))
            if nodes[-1] is None:
                self.errors.append(f'note {self.vault.names[i]} not drawn')
        self._nodes, self._edges = _instance_slots(nodes), _instance_slots(edges)
        self.label_actors = [None] * len(p)
        if self.labels:
            for i in range(len(p)):
                self.label_actors[i] = f.spawn_text(
                    FVector(*self._label_at(i)), self.vault.names[i],
                    size=self.label_size)
        if _host(world):
            _live.append(self)
        else:
            print(f'{_P}not in play: the nodes can\'t be dragged')
        return f

    def clear(self):
        if self in _live:
            _live.remove(self)
        if self.factory is not None:
            self.factory.destroy_all()
        self.label_actors = []
        self._nodes, self._edges = [], []

    # Moving notes (positions relative to self.origin)

    def _label_at(self, i):
        q = self.positions[i]
        return (float(q[0]), float(q[1]),
                float(q[2] - self.radii[i] * self.grown[i] - 1.5 * self.label_size))

    def move_node(self, i: int, to):
        """Put note *i* at *to* (relative to the origin), with its links and
        label."""
        self.positions[i] = np.asarray(to, float)
        self._place_node(i)
        for k in self.links_at[i]:
            self._place_edge(k)
        a = self.label_actors[i] if i < len(self.label_actors) else None
        if a is not None:
            from unreal_engine import FVector
            try:
                a.set_actor_location(FVector(*(np.array(self._label_at(i)) +
                                              self.origin).tolist()))
            except Exception:                  # gone with its world
                pass

    def grow(self, i: int, k: float):
        """Draw note *i*'s sphere k times its size."""
        self.grown[i] = k
        self._place_node(i)

    def _place_node(self, i):
        slot = self._nodes[i] if i < len(self._nodes) else None
        if slot is None:
            return
        from unreal_engine import FRotator, FTransform, FVector
        s = float(self.radii[i] * self.grown[i]) / 50.0
        _set_instance(slot, FTransform(FVector(*map(float, self.positions[i])),
                                       FRotator(0, 0, 0), FVector(s, s, s)))

    def _place_edge(self, k):
        slot = self._edges[k] if k < len(self._edges) else None
        if slot is None:
            return
        from unreal_engine import FTransform, FVector
        from unreal_engine.classes import KismetMathLibrary
        i, j = self.vault.edges[k]
        a, b = self.positions[i], self.positions[j]
        pa, pb = FVector(*map(float, a)), FVector(*map(float, b))
        rot = KismetMathLibrary.FindLookAtRotation(pa, pb)
        rot.pitch += 90                    # Cylinder.Cylinder points up Z
        r, length = self.edge_radius / 50.0, float(np.linalg.norm(b - a)) / 100.0
        _set_instance(slot, FTransform(FVector(*map(float, (a + b) / 2)), rot,
                                       FVector(r, r, length)))

    # For the mouse

    def pick(self, origin, direction, forward, tolerance):
        """(score, note) of the note the ray points at, score < 1, or None."""
        if not len(self.positions):
            return None
        v = self.positions + self.origin - origin
        depth = v @ forward
        along = v @ direction
        off = np.linalg.norm(v - along[:, None] * direction, axis=1)
        reach = np.maximum(1.3 * self.radii * self.grown, tolerance * depth)
        score = np.where(depth > 1.0, off / reach, np.inf)
        i = int(np.argmin(score))
        return (float(score[i]), i) if score[i] < 1.0 else None


def _instance_slots(instances):
    """[(component, index)] of factory Instances (plot_components.Instance),
    None where one wasn't made."""
    index = {}
    for inst in instances:
        if inst is None or id(inst) in index:
            continue
        try:
            comp, members = inst.batch.groups[inst.key]
        except Exception:                      # not an Instance (instanced=False)
            continue
        for n, m in enumerate(members):
            index[id(m)] = (comp, n, m)
    return [index.get(id(inst)) for inst in instances]


def _set_instance(slot, transform):
    comp, n, inst = slot
    inst.transform = transform                 # what a recolour would re-add
    try:
        comp.UpdateInstanceTransform(n, transform, False, True, True)
    except Exception:                          # gone with its world
        pass


def open_note(path: str):
    """Open *path* in notepad.exe."""
    import subprocess
    print(f'{_P}opening {path}')
    subprocess.Popen(['notepad.exe', path])


class Mouse:
    """Drags notes and opens them on a double click. Knows rays, not Unreal.

    A press on a note grabs it: it then follows the cursor across the plane
    through it facing the camera. A second press on the same note within
    DOUBLE_CLICK seconds opens it (OPEN)."""

    TOLERANCE = 0.012           # radians around the cursor, some 10 pixels
    DOUBLE_CLICK = 0.4          # seconds
    OPEN = staticmethod(open_note)

    def __init__(self):
        self.failed = False
        self.held = self.hover = None          # (graph, note)
        self.was_down = False
        self.last_press = (None, -1e9)         # ((graph, note), time)

    def update(self, graphs, origin, direction, forward, down, now, busy=False):
        """busy: the cursor is on a clickable sphere of another system
        (sphere_buttons.hovered()): a press there is its click."""
        pressed, self.was_down = down and not self.was_down and not busy, down
        if self.held is not None:
            g, i = self.held
            if not down or g not in graphs:
                self.release()
            else:
                hit = self._on_plane(origin - g.origin, direction)
                if hit is not None:
                    new = hit + self.grip
                    if np.abs(new - g.positions[i]).max() > 1e-3:
                        g.move_node(i, new)
                return
        found = self.pick(graphs, origin, direction, forward)
        self._highlight(found)
        if not pressed or found is None:
            return
        g, i = found
        before, then = self.last_press
        self.last_press = (found, now)
        if before == found and now - then <= self.DOUBLE_CLICK:
            self.last_press = (None, -1e9)
            try:
                self.OPEN(g.path(i))
            except Exception as e:
                print(f'{_P}could not open {g.path(i)}: {e}')
            return
        self.normal = forward
        self.point = g.positions[i].copy()
        hit = self._on_plane(origin - g.origin, direction)
        if hit is not None:
            self.held, self.grip = found, self.point - hit

    def pick(self, graphs, origin, direction, forward):
        best = None
        for g in graphs:
            hit = g.pick(origin, direction, forward, self.TOLERANCE)
            if hit is not None and (best is None or hit[0] < best[0]):
                best = (hit[0], (g, hit[1]))
        return None if best is None else best[1]

    def release(self):
        self.held = None
        self._highlight(None)

    def _on_plane(self, origin, direction):
        d = direction @ self.normal
        if abs(d) < 1e-3:
            return None
        t = (self.point - origin) @ self.normal / d
        return origin + t * direction if t > 0 else None

    def _highlight(self, found):
        old, self.hover = self.hover, found
        if old == found:
            return
        for x, k in (old, 1.0), (found, NoteGraph.GROW):
            if x is not None and x[1] < len(x[0].grown):
                x[0].grow(x[1], k)


MOUSE = Mouse()


# LIVE GRAPHS: dragged through one PyActorNoteGraph per world

_live: List[NoteGraph] = []
_host_actor = None


def _host(world) -> bool:
    """Make sure *world* has a PyActorNoteGraph. False if it can't tick one."""
    global _host_actor
    if world is None:
        return False
    from unreal_engine_tools import EWorldType
    if world.get_world_type() not in (EWorldType.Game, EWorldType.PIE):
        return False
    try:
        if _host_actor is not None and _host_actor.is_valid():
            return True
    except Exception:                          # of a play session that has ended
        pass
    _live.clear()
    from ue_spawn import spawn_pyactor
    _host_actor = spawn_pyactor('actors.pyactor_note_graph', 'PyActorNoteGraph')
    return _host_actor is not None


def world_tick(uobject, dt) -> None:
    if not _live:
        return
    try:
        import time
        from system_tools import sphere_buttons
        pc = uobject.get_player_controller()
        ray = _mouse_ray(pc)
        if ray is not None:
            from click_helpers import is_mouse_down
            MOUSE.update(_live, *ray, down=is_mouse_down(pc), now=time.monotonic(),
                         busy=sphere_buttons.hovered() is not None)
    except Exception:
        if not MOUSE.failed:                   # once, not once per frame
            import traceback
            MOUSE.failed = True
            print(_P + 'mouse:\n' + traceback.format_exc())


def world_end(uobject) -> None:
    global _host_actor
    _host_actor = None
    _live.clear()
    MOUSE.release()


def _mouse_ray(pc):
    """(origin, direction, view direction) as arrays, or None. With the cursor
    hidden (mouse look) the ray goes through the middle of the screen."""
    if pc is None:
        return None
    from system_tools.sphere_buttons import viewport_size
    w, h = viewport_size(pc)
    ok, origin, forward = pc.DeprojectScreenPositionToWorld(w / 2, h / 2)
    if not ok:
        return None
    direction = forward
    if pc.bShowMouseCursor:
        ok, x, y = pc.GetMousePosition()
        if not ok:                             # outside the window
            return None
        ok, origin, direction = pc.DeprojectScreenPositionToWorld(x, y)
        if not ok:
            return None
    arr = lambda v: np.array([v.x, v.y, v.z], float)
    return arr(origin), arr(direction), arr(forward)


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
