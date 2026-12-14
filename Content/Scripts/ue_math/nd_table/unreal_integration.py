"""
Unreal Engine Integration for nD Tables - GetActorBounds() Version

FIXES:
- Uses GetActorBounds() for automatic cell sizing
- Proper min_layer_size respecting actual text thickness
- Back face gridlines fixed by positioning far edges correctly
"""

import contextlib
import numpy as np
from typing import List, Tuple, Optional, Dict
from .ndtable import Table, Axis, CodeResult
from .cell_image import CellImage

import unreal_engine as ue
from unreal_engine import FVector, FRotator, FTransform
from unreal_engine.enums import EComponentMobility
from unreal_engine.classes import (
    StaticMeshActor, StaticMesh, Blueprint,
    InstancedStaticMeshComponent, Actor,
    KismetMathLibrary, KismetSystemLibrary
)
from unreal_engine.structs import InstancedStaticMeshInstanceData
from unreal_engine_tools import get_world, load_blueprint_class


# ---- Table root: move / turn a whole table (gizmo, undo) ----
#
# A table hosted by a PyActorTable has that actor as its root. Every actor
# of the table (cells, gridlines, empty-cell cubes, labels, spheres,
# selection boxes) is attached to it, so moving or turning the root carries
# the whole table along without a relayout.
#
# The layout code still works in "layout space": world space as it would be
# with the root where it was spawned (root_origin) and unrotated. A layout
# runs inside _layout_space(), which puts the root back there for its length;
# outside it, to_world / to_layout convert (mouse rays, the camera,
# selection boxes). Without a root both are the identity.

# Attachment rules (EAttachmentRule)
_KEEP_RELATIVE, _KEEP_WORLD = 0, 1

_ROOTS = {}         # root actor -> its renderer


def rotation_matrix(pitch, yaw, roll):
    """3x3 matrix of an FRotator (degrees) whose columns are its X, Y and Z
    axes: world = M @ local (as UE's FRotationMatrix)."""
    p, y, r = np.radians([pitch, yaw, roll])
    sp, cp = np.sin(p), np.cos(p)
    sy, cy = np.sin(y), np.cos(y)
    sr, cr = np.sin(r), np.cos(r)
    return np.array([
        [cp * cy, cp * sy, sp],
        [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
        [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp],
    ]).T


def _arr3(v):
    if isinstance(v, (np.ndarray, list, tuple)):
        return np.array(v, float)
    return np.array([v.x, v.y, v.z], float)


def _parent_of(actor):
    try:
        return actor.GetAttachParentActor()
    except Exception:
        return None


_OWNERS = {}        # actor of a table -> its root (see adopt)


def table_root_of(actor, depth=4):
    """The root actor of the table that *actor* is part of, or None."""
    for _ in range(depth):
        if actor is None:
            return None
        try:
            if actor in _ROOTS:
                return actor
            root = _OWNERS.get(actor)
        except Exception:
            return None
        if root is not None and root in _ROOTS:
            return root
        actor = _parent_of(actor)
    return None


def renderer_of_root(root):
    return _ROOTS.get(root)


class UnrealAxisPresets:
    """Axis orientation presets"""
    
    @staticmethod
    def get_orientation_vector(preset: str, axis_index: int) -> FVector:
        presets = {
            'wall_table': [
                FVector(0, 0, -1),   # Axis 0 (rows, numbered): DOWN (-Z direction)
                FVector(0, 1, 0),    # Axis 1 (columns, lettered): RIGHT (Y direction)
                FVector(1, 0, 0),    # Axis 2 (layers): FORWARD (X direction)
                FVector(0, 0, -1),   # 4D+: spread downward
            ],
            'ground_table': [
                FVector(1, 0, 0),
                FVector(0, 1, 0),
                FVector(0, 0, 1),
                FVector(0, 0, 1),
            ],
        }
        
        if preset not in presets:
            preset = 'wall_table'
        
        vectors = presets[preset]
        if axis_index < len(vectors):
            return vectors[axis_index]
        else:
            return FVector(0, 1, 0) if axis_index % 2 == 0 else FVector(0, 0, -1)


class UnrealTableRenderer:
    """Render nD tables with GetActorBounds()-based sizing"""

    # Cubes shown in empty cells, to click on
    EMPTY_MATERIAL = '/Game/Materials/M_Color_Translucent.M_Color_Translucent'
    EMPTY_MARGIN = 20.0     # how much smaller than the cell
    EMPTY_DEPTH = 5.0       # in tables without layers
    MAX_EMPTY = 2000        # tables with more empty cells show none

    # All gridlines of a table are instances of one InstancedStaticMeshComponent
    # (one actor, one draw call). The material, M_WhiteUnlit or M_BlackUnlit
    # (display_settings.dark_mode, instances of M_ColorUnlit), needs "Used
    # with Instanced Static Meshes" ticked on its parent.

    LABEL_OFFSET = 100.0    # top of a 4D+ block's label above the block (80 high)

    # Cells holding a CellImage show the picture, on this material's
    # 'Texture' parameter, IMAGE_SCALE UU per pixel (CellImage.size: its
    # longest side in UU instead)
    IMAGE_MATERIAL = '/Game/Materials/M_TexturePicture.M_TexturePicture'
    IMAGE_SCALE = 0.5
    
    def __init__(self,
                 world=None,
                 cell_spacing: float = 100.0,
                 min_layer_size: float = 0.0,
                 padding_x_pos: float = 10.0,
                 padding_x_neg: float = 10.0,
                 padding_y_pos: float = 10.0,
                 padding_y_neg: float = 10.0,
                 padding_z_pos: float = 10.0,
                 padding_z_neg: float = 10.0,
                 orientation_preset: str = 'wall_table',
                 text_mode: str = '3d',
                 debug: bool = False,
                 aggressive_debug: bool = False,
                 enable_resize: bool = True,
                 auto_size: bool = True,
                 gridline_thickness: float = 0.04,
                 editable: bool = True,
                 cube_cells: bool = False):
        self.world = world
        # cube_cells: every row, column (and layer, 3D+) gets the size of the
        # biggest one, so all cells are congruent squares / cubes
        self.cube_cells = cube_cells
        self.base_cell_spacing = cell_spacing
        self.min_layer_size = min_layer_size
        self.padding_x_pos = padding_x_pos
        self.padding_x_neg = padding_x_neg
        self.padding_y_pos = padding_y_pos
        self.padding_y_neg = padding_y_neg
        self.padding_z_pos = padding_z_pos
        self.padding_z_neg = padding_z_neg
        self.orientation_preset = orientation_preset
        self.text_mode = text_mode
        self.debug = debug
        self.aggressive_debug = aggressive_debug
        self.enable_resize = enable_resize
        self.auto_size = auto_size
        self.gridline_thickness = gridline_thickness

        # editable: cells are Text3D executors (click to type, Ctrl+Enter to run)
        self.editable = editable

        self.cell_actors = {}
        # The actor holding the gridline instances ([] or [actor]); instance i
        # draws gridline_segments[i]. gridline_metadata: {i: meta} of the
        # resizable ones. Instances are placed relative to where the actor
        # was when they were drawn (_gridline_drawn_at).
        self.gridline_actors = []
        self.gridline_metadata = {}
        self.gridline_segments = []
        self._gridline_ism = None
        self._gridline_drawn_at = None

        # Executor host of each cell and label actor
        self._executors = {}
        # 4D+ tables: (extra indices, 3D slice, cell actors, label)
        self._blocks = []
        self._label_width = 0.0
        # (actor, where the layout put it), see _refresh_world_location
        self._anchor = None
        # Which way a 4D+ table's blocks go along its grid's 1st, 2nd and 3rd
        # direction (None: the default), and the spheres that turn them
        self.spread_directions = [None, None, None]
        # ... and how much further apart than touching (Shift+drag a sphere)
        self.spread_gaps = [0.0, 0.0, 0.0]
        self.spread_handles = None
        # Where each block starts, from _last_world_location (key: the
        # indices past the third; () for tables up to 3D)
        self.block_offsets = {}
        # Excel-style cell selection (sheet_selection.Sheet), made on the
        # first click; how often each cell was run (see run_cell)
        self.sheet_selection = None
        self.run_counts = {}
        # Per cell index: number format (cell_selection.number_format) and
        # Text3D style flags of the whole cell (bold 1, italic 2, underline
        # 4); saved with the table. show_formulas: Ctrl+~
        self.cell_formats = {}
        self.cell_styles = {}
        self.show_formulas = False

        # Per cell index: actor, the text last written by us, and which cells
        # show code the user typed (those are never overwritten by results).
        self._actor_by_index = {}
        self._shown_text = {}
        self._showing_code = set()

        # Cubes of the empty cells, and cells that were opened by clicking one
        self.empty_cubes = {}
        self._opened = set()
        self._too_many_empty = False

        self.cell_width_per_row = {}
        self.cell_height_per_column = {}
        self.cell_size_per_layer = {}

        self.user_cell_width_per_row = {}
        self.user_cell_height_per_column = {}
        self.user_cell_size_per_layer = {}

        self.cylinder_mesh = None
        self.cube_mesh = None
        self.sphere_mesh = None

        self._last_table = None
        self._last_world_location = None
        self._last_render_gridlines = True
        self._last_render_text = True

        # Table root (see the top of the module): the actor, where layout
        # space has it, and its real (location, rotation matrix) while
        # _layout_space() has moved it
        self._root = None
        self._root_origin = None
        self._real = None
        self._attach_warned = False

        self.resize_controller = None
        if enable_resize:
            try:
                from .resize_controller import GridlineResizeController
                self.resize_controller = GridlineResizeController(self)
            except Exception as e:
                if debug or aggressive_debug:
                    ue.log_warning(f"Resize controller init failed: {e}")

        if world:
            self._load_resources()
    
    def _load_resources(self):
        try:
            self.cube_mesh = ue.load_object(StaticMesh, '/Engine/BasicShapes/Cube')
            self.cylinder_mesh = ue.load_object(StaticMesh, '/Engine/BasicShapes/Cylinder')
            self.sphere_mesh = ue.load_object(StaticMesh, '/Engine/BasicShapes/Sphere')
            if self.aggressive_debug:
                ue.log("Loaded resources")
        except Exception as e:
            if self.aggressive_debug:
                ue.log_warning(f"Resources not loaded: {e}")
    
    # -- table root --

    def set_root(self, actor, origin=None):
        """Attach the table to *actor*, which then moves and turns all of it.
        *origin*: where layout space has the actor (default: where it is,
        taken as unrotated)."""
        self.clear_root()
        if actor is None:
            return
        if origin is None:
            origin = actor.get_actor_location()
        self._root = actor
        self._root_origin = _arr3(origin)
        try:
            actor.RootComponent.SetMobility(EComponentMobility.Movable)
        except Exception as e:
            ue.log_warning(f"Table root mobility: {e}")
        _ROOTS[actor] = self

    def clear_root(self):
        root = self._root
        if root is not None and _ROOTS.get(root) is self:
            del _ROOTS[root]
            for actor in [a for a, r in _OWNERS.items() if r is root]:
                del _OWNERS[actor]
        self._root = None

    @property
    def root(self):
        return self._live_root()

    def _live_root(self):
        root = self._root
        if root is None:
            return None
        try:
            if root.is_valid():
                return root
        except Exception:
            pass
        self.clear_root()
        return None

    def _frame(self, real):
        """(location, rotation matrix) of the root, or None when layout
        space is world space. *real*: where the root really is, even while
        _layout_space() has moved it (for the mouse and the camera); else
        where it is now (for actors, which are moved along with it)."""
        if self._real is not None:
            return self._real if real else None
        root = self._live_root()
        if root is None:
            return None
        try:
            rot = root.get_actor_rotation()
            return (_arr3(root.get_actor_location()),
                    rotation_matrix(rot.pitch, rot.yaw, rot.roll))
        except Exception:
            return None

    def to_world(self, p, real=False):
        """Layout-space point -> world (array)."""
        p = _arr3(p)
        f = self._frame(real)
        return p if f is None else f[0] + f[1] @ (p - self._root_origin)

    def to_layout(self, p, real=False):
        """World point -> layout space (array)."""
        p = _arr3(p)
        f = self._frame(real)
        return p if f is None else self._root_origin + f[1].T @ (p - f[0])

    def dir_to_layout(self, d):
        d = _arr3(d)
        f = self._frame(True)
        return d if f is None else f[1].T @ d

    def dir_to_world(self, d):
        d = _arr3(d)
        f = self._frame(True)
        return d if f is None else f[1] @ d

    def ray_to_layout(self, origin, direction):
        """A world mouse ray (origin, direction) in layout space, as arrays."""
        return self.to_layout(origin, real=True), self.dir_to_layout(direction)

    @contextlib.contextmanager
    def _layout_space(self):
        """Put the root where layout space has it (unrotated) while the
        layout places, measures and attaches actors; then back."""
        root = self._live_root()
        if root is None or self._real is not None:
            yield
            return
        loc, rot = root.get_actor_location(), root.get_actor_rotation()
        self._real = (_arr3(loc), rotation_matrix(rot.pitch, rot.yaw, rot.roll))
        moved = not (np.allclose(self._real[0], self._root_origin, atol=1e-3)
                     and np.allclose(self._real[1], np.eye(3), atol=1e-7))
        try:
            scale = root.GetActorScale3D()
        except Exception:
            scale = FVector(1, 1, 1)
        if moved:
            o = self._root_origin
            root.set_actor_transform(FTransform(
                FVector(float(o[0]), float(o[1]), float(o[2])),
                FRotator(0, 0, 0), scale))
        try:
            yield
        finally:
            # center_pivot may have moved where the root really goes
            real_loc = self._real[0]
            self._real = None
            if moved or not np.allclose(real_loc, _arr3(loc), atol=1e-6):
                root.set_actor_transform(FTransform(
                    FVector(float(real_loc[0]), float(real_loc[1]),
                            float(real_loc[2])), rot, scale))

    def layout_center(self):
        """Middle of everything rendered, in layout space (array), or None."""
        with self._layout_space():
            bounds = self.get_bounds()
        if bounds is None:
            return None
        return (_arr3(bounds[0]) + _arr3(bounds[1])) / 2

    def center_pivot(self):
        """Move the root to the middle of the table, leaving the table where
        it is, so the gizmo sits and turns there. Returns how far the root
        moved in layout space (array), or None if it didn't."""
        root = self._live_root()
        if root is None or self._last_table is None or self._real is not None:
            return None
        center = self.layout_center()
        if center is None:
            return None
        shift = center - self._root_origin
        if np.linalg.norm(shift) < 0.5:
            return None
        with self._layout_space():
            loc, m = self._real
            self._root_origin = center
            # The pieces go along with the root; the layout puts them back
            root.set_actor_location(FVector(*(float(c) for c in center)))
            self._layout_now()
            self._real = (loc + m @ shift, m)
        return shift

    def adopt(self, actor):
        """Attach *actor* (or the actor it hangs from) to the root, keeping
        where it is in the world and its rotation relative to the table."""
        root = self._live_root()
        if root is None or actor is None:
            return
        # Whatever the attaching does, a click on it picks the table
        _OWNERS[actor] = root
        # Walked up each time rather than remembered: a wrapper of a
        # destroyed actor can come back for a new one (see sheet_selection)
        chain = [actor]
        for _ in range(4):
            parent = _parent_of(chain[-1])
            if parent is None:
                break
            if parent == root:
                return          # attached already
            chain.append(parent)
        top = chain[-1]
        if top == root:
            return
        # UE won't attach a Static actor to a Movable one (it logs and
        # aborts): a cell's text hangs from its executor host, whose root
        # may be Static, and then stayed behind when the table moved.
        for a in chain:
            _OWNERS[a] = root
            try:
                a.RootComponent.SetMobility(EComponentMobility.Movable)
            except Exception:
                pass
        try:
            top.attach_to_actor(root, '', _KEEP_WORLD, _KEEP_RELATIVE,
                                _KEEP_WORLD, False)
        except Exception as e:
            ue.log_warning(f"Table root: could not attach {top.get_name()}: {e}")
            return
        if _parent_of(top) != root and not self._attach_warned:
            self._attach_warned = True
            ue.log_warning(f"Table root: {top.get_name()} did not attach; "
                           "it won't move with the table")

    def _adopt_all(self):
        if self._live_root() is None:
            return
        actors = list(self.cell_actors.values()) + list(self.gridline_actors)
        actors += list(self.empty_cubes.values())
        handles = self.spread_handles
        for h in (getattr(handles, 'handles', None) or ()):
            actors += [h.get('actor'), h.get('stem')]
        for actor in actors:
            if actor is not None:
                self.adopt(actor)

    def render_table(self,
                    table: Table,
                    world_location: FVector = None,
                    render_gridlines: bool = True,
                    render_text: bool = True):
        with self._layout_space():
            self._render_table(table, world_location, render_gridlines, render_text)

    def _render_table(self, table, world_location, render_gridlines, render_text):
        if world_location is None:
            world_location = FVector(0, 0, 0)

        if self.aggressive_debug:
            ue.log(f"[RENDER] {table.ndim}D table at {world_location}")

        if table is not self._last_table:
            self.cell_formats = {}
            self.cell_styles = {}
            self._apply_view(table.view)
            self._actor_by_index = {}
            self._shown_text = {}
            self._showing_code = set()
            self._opened = set()

        self._last_table = table
        self._last_world_location = world_location
        self._last_render_gridlines = render_gridlines
        self._last_render_text = render_text

        if render_gridlines:
            self._clear_gridlines()
        self._clear_empty_cubes()

        if table.ndim > 3:
            self._render_nd_table(table, world_location, render_gridlines, render_text)
        else:
            self._render_direct(table, world_location, render_gridlines, render_text)

    def set_user_size(self, axis: int, index, size: float):
        if axis == 0:
            self.user_cell_width_per_row[index] = size
        elif axis == 1:
            self.user_cell_height_per_column[index] = size
        elif axis == 2:
            self.user_cell_size_per_layer[index] = size

    def get_effective_size(self, axis: int, index) -> float:
        if axis == 0:
            return self.user_cell_width_per_row.get(
                index, self.cell_width_per_row.get(index, self.base_cell_spacing)
            )
        if axis == 1:
            return self.user_cell_height_per_column.get(
                index, self.cell_height_per_column.get(index, self.base_cell_spacing)
            )
        if axis == 2:
            return self.user_cell_size_per_layer.get(
                index, self.cell_size_per_layer.get(index, self.base_cell_spacing)
            )
        return self.base_cell_spacing

    def _refresh_world_location(self):
        """Re-anchor _last_world_location after a possible world origin rebase.

        UE rebases actor world coords transparently when the player gets far
        from origin, but our cached FVector floats don't update. How far an
        actor is from where the layout put it recovers the difference.
        """
        if self._anchor is None:
            return
        actor, pos = self._anchor
        try:
            cur = actor.get_actor_location()
        except Exception:
            return
        if self._root is not None:     # moves of the root aren't rebasing
            p = self.to_layout(cur)
            cur = FVector(float(p[0]), float(p[1]), float(p[2]))
        loc = self._last_world_location
        self._last_world_location = FVector(
            loc.x + cur.x - pos.x, loc.y + cur.y - pos.y, loc.z + cur.z - pos.z)
        self._anchor = (actor, cur)

    def _table_cells(self):
        """cell_actors without the labels of 4D+ blocks."""
        return {i: a for i, a in self.cell_actors.items() if isinstance(i, tuple)}

    def _layout(self):
        """Put cells, labels and gridlines where the cell sizes say."""
        with self._layout_space():
            self._layout_now()
            self._adopt_all()

    def _layout_now(self):
        table, location = self._last_table, self._last_world_location
        self._count_empty()
        if table.ndim > 3:
            segments = self._layout_blocks(table, location)
        else:
            self.block_offsets = {(): (0.0, 0.0, 0.0)}
            if self.spread_handles is not None:
                self.spread_handles.clear()
            origin_cell = self._get_origin_cell(table)
            self._reposition_actors(table, self._table_cells(), location, origin_cell)
            segments = self._compute_gridline_segments(table, location, origin_cell)
            self._layout_empty(table, location, origin_cell)
        anchor = next(iter(self._table_cells().values()), None)
        self._anchor = None if anchor is None else (anchor, anchor.get_actor_location())
        if self._last_render_gridlines:
            self._show_gridlines(segments)
        if self.sheet_selection is not None:
            try:
                self.sheet_selection.layout_changed()
            except Exception as e:
                ue.log_warning(f"Cell selection: {e!r}")

    def recompute_layout(self):
        """Re-measure existing cell actors and reposition them in place.

        Use after external edits to cell content (e.g. Text3D text changes
        from typing) so the table fits the new content without destroying
        cell actors. Keeps the cell sizes when ``auto_size`` is False.
        """
        if self.auto_size:
            self.rerender_last()
        elif self._last_table is not None:
            self._refresh_world_location()
            self._layout()

    def rerender_last(self):
        """Re-apply layout for the last-rendered table, in place: external
        references to the cells (text-edit watch dicts, hover bookkeeping,
        etc.) stay valid."""
        if self._last_table is None:
            return
        # Measured unrotated: the sizes come from world bounds
        with self._layout_space():
            if self.cell_actors:
                self._refresh_world_location()
                self._measure_and_size_cells(self._last_table, {
                    i: a for i, a in self._table_cells().items()
                    if not self._is_empty(i)})
            self._layout()

    # Empty cells

    def _is_empty(self, index) -> bool:
        """Is nothing shown in a cell (never filled, or emptied by the user)?"""
        actor = self._actor_by_index.get(index)
        if actor is None:
            return True
        if index not in self._opened and index not in self._showing_code:
            return False
        try:
            return not self._cell_text(actor)[1].strip()
        except Exception:
            return False    # destroyed

    def _shows_cubes(self) -> bool:
        return (self.editable and self.text_mode == '3d' and self.cube_mesh is not None
                and self._last_render_gridlines and self._last_render_text)

    def _count_empty(self):
        if not self._shows_cubes():
            return
        total = 1
        for axis in self._last_table.axes:
            total *= len(axis)
        too_many = total - len(self._actor_by_index) > self.MAX_EMPTY
        if too_many and not self._too_many_empty:
            ue.log_warning(f"Table has over {self.MAX_EMPTY} empty cells: "
                           "they are not shown")
            self._clear_empty_cubes()
        self._too_many_empty = too_many

    def _layout_empty(self, table: Table, location: FVector, origin_cell,
                      extra: Tuple[int, ...] = ()):
        """Show a cube in every empty cell of *table* (see _spawn_text_actors
        for *extra*), and remove those of cells no longer empty."""
        if not self._shows_cubes() or self._too_many_empty:
            return
        import itertools
        from actors.pyactor_global_click import PyActorGlobalClick
        focused = PyActorGlobalClick.get_focused_actor()
        orient = [UnrealAxisPresets.get_orientation_vector(self.orientation_preset, i)
                  for i in range(3)]
        for idx in itertools.product(*(axis.indices for axis in table.axes)):
            index = idx + extra
            cube = self.empty_cubes.get(index)
            if not self._is_empty(index):
                if cube is not None:
                    self._destroy_actors([self.empty_cubes.pop(index)])
                continue
            if cube is None:
                cube = self._spawn_empty_cube(index)
            corner = self._get_cell_world_position(table, idx, location, origin_cell)
            center = [corner.x, corner.y, corner.z]
            size = [0.0, 0.0, 0.0]
            for axis in range(3):
                cell = self.get_effective_size(axis, idx[axis] if axis < len(idx) else 0)
                if axis == 2 and table.ndim < 3:
                    cell = self.EMPTY_DEPTH + self.EMPTY_MARGIN
                span = max(cell - self.EMPTY_MARGIN, 4.0)
                d = orient[axis]
                for k, component in enumerate((d.x, d.y, d.z)):
                    center[k] += component * cell / 2
                    size[k] += abs(component) * span / 100.0
            cube.set_actor_location(FVector(*center))
            cube.set_actor_scale(FVector(*size))
            actor = self._actor_by_index.get(index)
            cube.SetActorHiddenInGame(actor is not None and actor is focused)

    def _spawn_empty_cube(self, index):
        from unreal_engine.classes import Material
        from unreal_engine.enums import (
            ECollisionChannel, ECollisionEnabled, ECollisionResponse)
        cube = self.world.actor_spawn(StaticMeshActor)
        mesh = cube.StaticMeshComponent
        mesh.Mobility = EComponentMobility.Movable
        mesh.SetStaticMesh(self.cube_mesh)
        # Only for the mouse: nothing bumps into it
        mesh.SetCollisionEnabled(ECollisionEnabled.QueryOnly)
        mesh.SetCollisionResponseToAllChannels(ECollisionResponse.ECR_Ignore)
        mesh.SetCollisionResponseToChannel(
            ECollisionChannel.ECC_Visibility, ECollisionResponse.ECR_Block)
        mesh.SetCastShadow(False)
        try:
            mesh.set_material(0, ue.load_object(Material, self.EMPTY_MATERIAL))
        except Exception as e:
            ue.log_warning(f"Empty cell material: {e}")
        cube.empty_cell = (self, index)
        self.empty_cubes[index] = cube
        return cube

    def _clear_empty_cubes(self):
        self._destroy_actors(list(self.empty_cubes.values()))
        self.empty_cubes = {}

    def open_cell(self, index):
        """The cell's actor, which is spawned for a cell that was empty."""
        actor = self._actor_by_index.get(index)
        if actor is not None:
            return actor
        table = self._last_table
        try:
            value = table[index]
        except Exception:
            value = None
        if isinstance(value, CellImage) and self.set_picture(index, value):
            return self._actor_by_index.get(index)
        text = table.get_code(index)
        shown = self._display_text(table, index)
        if not text.strip() and shown is not None:
            text = shown
        elif text.strip() and shown is None:
            self._showing_code.add(index)
        else:
            text = text if shown is None else shown
        actor = self._spawn_text(None, 'Text3DComponent', text, FVector(0, 0, 0))
        if actor is None:
            return None
        self._opened.add(index)
        self.cell_actors[index] = actor
        self._attach_cell_data(actor, table, index, text)
        for extra_combo, _, actors, _ in self._blocks:
            if index[3:] == extra_combo:
                actors[index[:3]] = actor
        cube = self.empty_cubes.get(index)
        # Unrotated, so the new cell joins a turned table the right way round
        with self._layout_space():
            if cube is not None:        # until the layout runs
                loc = cube.get_actor_location()
                actor.set_actor_location(loc)
            self.adopt(actor)
        return actor

    # Pictures (CellImage cells)

    @staticmethod
    def is_picture(actor) -> bool:
        """Does *actor* show a picture rather than text?"""
        try:
            return getattr(actor, 'cell_picture', None) is not None
        except Exception:
            return False

    def set_picture(self, index, image) -> bool:
        """Put CellImage *image* into cell *index* and show it there instead
        of whatever the cell showed. False (nothing changed) if the picture
        can't be shown."""
        table = self._last_table
        # Unrotated, so the new actor joins a turned table the right way round
        with self._layout_space():
            old = self._actor_by_index.get(index) or self.empty_cubes.get(index)
            location = old.get_actor_location() if old is not None else FVector(0, 0, 0)
            actor = self._spawn_image(image, location)
            if actor is None:
                return False
            table[index] = CodeResult(str(image), image)
            self.drop_cell(index)
            self.cell_actors[index] = actor
            self._attach_cell_data(actor, table, index, str(image))
            for extra_combo, _, actors, _ in self._blocks:
                if index[3:] == extra_combo:
                    actors[index[:3]] = actor
            self.adopt(actor)
        return True

    def drop_cell(self, index):
        """Destroy the actor showing cell *index* (its data stays)."""
        actor = self._actor_by_index.pop(index, None)
        if actor is None:
            return
        if self.cell_actors.get(index) is actor:
            del self.cell_actors[index]
        for extra_combo, _, actors, _ in self._blocks:
            if index[3:] == extra_combo and actors.get(index[:3]) is actor:
                del actors[index[:3]]
        self._shown_text.pop(index, None)
        self._showing_code.discard(index)
        self._opened.discard(index)
        self._destroy_actors([actor])

    def edit_empty_cell(self, index):
        """Open an empty cell and move the keyboard focus into it."""
        from actors.pyactor_text3d import PyActorText3D
        actor = self.open_cell(index)
        if actor is None:
            return None
        PyActorText3D._set_focused_actor(actor)
        self._refresh_world_location()
        self._layout()
        PyActorText3D.focus_at_end(actor)
        return actor

    def begin_resize(self):
        self._refresh_world_location()

    def resize(self, axis: int, index, size: float, location: FVector = None):
        """Set the size of a row, column or layer (kept when the table refits)
        and, optionally, move the table. Everything is moved in place."""
        self.set_user_size(axis, index, size)
        (self.cell_width_per_row, self.cell_height_per_column,
         self.cell_size_per_layer)[axis][index] = size
        if location is not None:
            self._last_world_location = location
        self._layout()

    def spread_direction(self, axis: int) -> np.ndarray:
        """Unit vector along which a 4D+ table's blocks go, for the grid's
        *axis* (0, 1, 2: across, sideways, downwards by default)."""
        from .spread_handles import DEFAULT_DIRECTIONS
        d = self.spread_directions[axis]
        return DEFAULT_DIRECTIONS[axis].copy() if d is None else np.array(d, float)

    def set_spread_direction(self, axis: int, direction):
        """Turn the blocks of a 4D+ table (None: back to the default)."""
        if direction is not None:
            direction = np.asarray(direction, float)
            direction = direction / np.linalg.norm(direction)
        self.spread_directions[axis] = direction
        self._relayout_blocks()

    def set_spread_gap(self, axis: int, gap: float):
        """Move a 4D+ table's blocks further apart along the grid's *axis*:
        *gap* is the distance added to the closest they can be (>= 0)."""
        self.spread_gaps[axis] = max(0.0, float(gap))
        self._relayout_blocks()

    def _relayout_blocks(self):
        if self._last_table is not None and self._last_table.ndim > 3:
            self._refresh_world_location()
            self._layout()

    def _destroy_actors(self, actors):
        for actor in actors:
            if actor is None:
                continue
            _OWNERS.pop(actor, None)
            host = self._executors.pop(actor, None)
            if host is not None:
                _OWNERS.pop(host, None)
                try:
                    host.actor_destroy()
                except Exception:
                    pass    # already gone
            try:
                actor.actor_destroy()
            except Exception:
                try:
                    actor.destroy_actor()
                except Exception:
                    pass
    
    def _apply_view(self, view):
        """Display a loaded table the way it was when saved."""
        if not view:
            return
        self.orientation_preset = view.get('orientation', self.orientation_preset)
        self.base_cell_spacing = view.get('cell_spacing', self.base_cell_spacing)
        for axis, sizes in enumerate(view.get('sizes', ())):
            for index, size in sizes:
                self.set_user_size(axis, index, size)
        for axis, d in enumerate(view.get('spread', ())):
            self.spread_directions[axis] = None if d is None else np.array(d, float)
        for axis, gap in enumerate(view.get('spread_gap', ())):
            self.spread_gaps[axis] = float(gap)
        self.cell_formats = {tuple(i): f for i, f in view.get('formats', ())}
        self.cell_styles = {tuple(i): int(s) for i, s in view.get('styles', ())}

    def save(self, file=None) -> str:
        """Save the table, with what is typed in its cells and how it is
        displayed. Returns the path (see Table.save)."""
        for actor in self._actor_by_index.values():
            try:
                self.sync_cell_code(actor)
            except Exception:
                pass    # destroyed actor
        view = {
            'orientation': self.orientation_preset,
            'cell_spacing': float(self.base_cell_spacing),
            'sizes': [[[int(i), float(size)] for i, size in sizes.items()]
                      for sizes in (self.user_cell_width_per_row,
                                    self.user_cell_height_per_column,
                                    self.user_cell_size_per_layer)],
            'spread': [None if d is None else [float(c) for c in d]
                       for d in self.spread_directions],
            'spread_gap': [float(g) for g in self.spread_gaps],
            'formats': [[[int(i) for i in index], f]
                        for index, f in self.cell_formats.items()],
            'styles': [[[int(i) for i in index], int(s)]
                       for index, s in self.cell_styles.items() if s],
        }
        path = self._last_table.save(file, view=view)
        self._last_table.view = view
        ue.log(f"Table saved to {path}")
        return path

    def _cell_text(self, actor):
        """(text component, current text) of a cell actor."""
        name = 'NewTextRenderComponent' if self.text_mode == '2d' else 'Text3DComponent'
        component = actor.get_actor_component(name)
        return component, str(component.Text or '')

    def sync_cell_code(self, actor):
        """Store the text typed into a cell as its code, without running it."""
        data = getattr(actor, 'cell_data', None)
        if data is None or data.index not in self._shown_text:
            return
        _, text = self._cell_text(actor)
        if text != self._shown_text[data.index]:
            data.table.set_code(data.index, text)
            self._shown_text[data.index] = text
            self._showing_code.add(data.index)

    def run_cell(self, actor, refresh=True):
        """Run the code of a cell and store the result in its data.

        Code starting with '=' is a table formula, shown as its result.
        Anything else is Python,
        run by the Text3D executor with cell references (A1, B3𝒟) available
        as variables. Text that isn't code ('Hello') is its own result.
        Returns the CellData, or None if the actor isn't one of our cells.
        With *refresh* False nothing is logged or redrawn (for running many
        cells, then refresh_results once).
        """
        data = getattr(actor, 'cell_data', None)
        if data is None:
            return None
        self.sync_cell_code(actor)
        code = data.code
        table, index = data.table, data.index
        self.run_counts[index] = self.run_counts.get(index, 0) + 1

        try:
            if code.startswith('=') or index in self.cell_formats:
                self._showing_code.discard(index)   # shows its result
            if code.startswith('='):
                table[index] = code
            elif code.strip():
                table[index] = self._execute(code, data, actor)
            else:
                table[index] = CodeResult(code)
        except Exception as e:
            # e.g. a circular reference, or a result the store can't hold
            cell = (table.cells or {}).get(index)
            if cell is not None:
                cell.error = f"{type(e).__name__}: {e}"

        if not refresh:
            return data
        if data.error:
            ue.log_warning(f"{data.position}: {data.error}")
        else:
            ue.log(f"{data.position} = {data.result!r}")
        self.refresh_results()
        return data

    # Formula cells show their result, and their code while edited

    def shows_formula_result(self, actor) -> bool:
        """Is *actor* a formula cell showing its result?"""
        data = getattr(actor, 'cell_data', None)
        if data is None or data.index in self._showing_code:
            return False
        if not data.code.startswith('=') and data.index not in self.cell_formats:
            return False
        try:
            _, text = self._cell_text(actor)
        except Exception:
            return False
        return text == self._shown_text.get(data.index) and text != data.code

    def show_code(self, actor) -> bool:
        """Show a formula cell's formula instead of its result."""
        if not self.shows_formula_result(actor):
            return False
        component, _ = self._cell_text(actor)
        code = actor.cell_data.code
        component.Text = code
        self._shown_text[actor.cell_data.index] = code
        self.restyle(actor.cell_data.index)
        return True

    def show_result(self, actor):
        """Back to the result when a formula cell is left unchanged (edited
        code stays until it is run)."""
        data = getattr(actor, 'cell_data', None)
        if data is None or data.index not in self._shown_text:
            return
        self.sync_cell_code(actor)
        if data.index in self._showing_code:
            return
        component, text = self._cell_text(actor)
        new_text = self._display_text(self._last_table, data.index)
        if new_text is not None and new_text != text:
            component.Text = new_text
            self._shown_text[data.index] = new_text
            self.restyle(data.index)

    # Whole-cell bold / italic / underline (Text3D character styles)

    STYLE_ALL = 1 | 2 | 4

    def restyle(self, index, force=False):
        """Give every character of a cell its cell_styles flags (after its
        text changed: Text3D keeps styles per character). Unstyled cells
        are left alone unless *force* (their style was just taken off)."""
        actor = self._actor_by_index.get(index)
        flags = self.cell_styles.get(index, 0)
        if actor is None or self.text_mode != '3d' or not (flags or force):
            return
        try:
            component, text = self._cell_text(actor)
            n = len(text)
            if not n:
                return
            if all(component.GetCharacterStyle(i) == flags for i in range(n)):
                return      # already so (setting it rebuilds the text)
            component.SetCharacterStyle(0, n, self.STYLE_ALL, False)
            if flags:
                component.SetCharacterStyle(0, n, flags, True)
        except Exception as e:
            ue.log_warning(f"Cell style not applied to {index}: {e!r}")

    def text_cell(self, ref):
        """PyActorTextCell of a rendered cell, by reference ('B3𝒟') or
        index; None if it isn't shown."""
        index = self._last_table.cell_data(ref).index
        actor = self._actor_by_index.get(index)
        return getattr(actor, 'text3d_executor', None)

    @staticmethod
    def _execute(code, data, actor) -> CodeResult:
        from actors.pyactor_text3d_executor import (
            execute_code, is_plain_text, cli_names, cli_result)

        # Shell commands (ls(), git.status()) and named tables first, so
        # the names below win
        env = {**cli_names(), **Table._global_tables}
        env.update({'__name__': '__main__', 'ue': ue, 'np': np,
                    'actor': actor, 'cell': data, 'table': data.table})
        for name, ref in data.table.refs_in(code).items():
            if ref != data.index:
                try:
                    env[name] = data.table[ref]
                except Exception:
                    pass    # failed cell: the code gets a NameError
        if 'camera_settings' in code:
            try:
                from camera_settings import camera_settings   # the camera table
                env['camera_settings'] = camera_settings
            except Exception as e:
                ue.log_warning(f"camera_settings not available: {e}")
        if 'constants' in code:
            try:
                import constants    # constants.combinator_table() without importing
                env['constants'] = constants
            except Exception as e:
                ue.log_warning(f"constants not available: {e}")
        import cell_context     # spawn() without location= lands at this cell
        with cell_context.running(actor):
            result, error = execute_code(code, env)
        if error is None:
            return CodeResult(code, cli_result(code, result))
        if is_plain_text(code, error):
            return CodeResult(code, code)
        return CodeResult(code, error=f"{type(error).__name__}: {error}")

    def refresh_results(self):
        """Redraw cells whose displayed result is out of date."""
        for index, actor in self._actor_by_index.items():
            if index in self._showing_code:
                continue
            try:
                component, text = self._cell_text(actor)
                if text != self._shown_text[index]:
                    continue    # being edited
                new_text = self._display_text(self._last_table, index)
                if new_text is not None and new_text != text:
                    component.Text = new_text
                    self._shown_text[index] = new_text
                    self.restyle(index)
            except Exception as e:
                if self.aggressive_debug:
                    ue.log_warning(f"Refresh failed for {index}: {e}")

        # Empty cells that were given a value
        filled = [i for i in self.empty_cubes if i not in self._actor_by_index
                  and self._display_text(self._last_table, i) is not None]
        for index in filled:
            self.open_cell(index)
        if filled:
            self.recompute_layout()

        # Formulas typed outside the table ('=B3' next to it)
        try:
            from actors.pyactor_text_cell import refresh_loose_formulas
            refresh_loose_formulas(self)
        except Exception as e:
            ue.log_warning(f"Loose formulas not refreshed: {e}")

    def _display_text(self, table, index):
        """What a cell shows: its result in its number format; its formula
        while all formulas are shown (Ctrl+~)."""
        try:
            value = table[index]
        except Exception:
            return "#ERROR"
        if value is None:
            return None
        if self.show_formulas:
            try:
                code = table.get_code(index) or ''
            except Exception:
                code = ''
            if code.startswith('='):
                return code
        fmt = self.cell_formats.get(index)
        if fmt:
            from .cell_selection import number_format
            return number_format(value, fmt)
        return str(value)

    def _render_direct(self, table: Table, world_location: FVector,
                      render_gridlines: bool, render_text: bool):
        if render_text:
            actors = self._spawn_text_actors(table, table, ())
            self._measure_and_size_cells(table, actors)
            self.cell_actors.update(actors)
        self._layout()

    def _get_origin_cell(self, table: Table) -> Tuple[int, ...]:
        origin = tuple(axis.indices[0] for axis in table.axes)
        if self.aggressive_debug:
            ue.log(f"[ORIGIN] {origin}")
        return origin
    
    def _spawn_text_actors(self, table: Table, source: Table,
                           extra: Tuple[int, ...]) -> Dict:
        """Spawn one actor per cell of *table*. Cell data comes from *source*,
        the table the user sees (differs from *table* for 4D+ blocks, where
        *extra* holds the indices past the third)."""
        if self.text_mode == '2d':
            blueprint_path = '/Game/Blueprints/Assets/BP_Cell2D.BP_Cell2D'
            component_name = 'NewTextRenderComponent'
        else:
            blueprint_path = '/Game/Blueprints/Assets/BP_Cell.BP_Cell'
            component_name = 'Text3DComponent'
        
        try:
            cell_bp = load_blueprint_class(blueprint_path)
        except Exception as e:
            if self.aggressive_debug:
                ue.log_warning(f"Could not load blueprint: {e}")
            return {}
        
        actors = {}
        temp_pos = FVector(0, 0, 0)
        
        for idx, cell in table.cells.items():
            try:
                value = table[idx]
            except Exception as e:
                if self.aggressive_debug:
                    ue.log_warning(f"Error evaluating {idx}: {e}")
                value = "#ERROR"
            
            if value is None:
                continue

            if isinstance(value, CellImage):
                cell_actor = self._spawn_image(value, temp_pos)
                if cell_actor is not None:
                    actors[idx] = cell_actor
                    self._attach_cell_data(cell_actor, source, idx + extra, str(value))
                    continue        # else the cell shows the path

            fmt = self.cell_formats.get(idx + extra)
            if fmt:
                from .cell_selection import number_format
                text = number_format(value, fmt)
            else:
                text = str(value)
            cell_actor = self._spawn_text(cell_bp, component_name, text, temp_pos)
            if cell_actor is None:
                continue

            actors[idx] = cell_actor
            self._attach_cell_data(cell_actor, source, idx + extra, text)

        if self.aggressive_debug:
            ue.log(f"Spawned {len(actors)} text actors")
        
        return actors
    
    def _spawn_text(self, cell_bp, component_name: str, text: str, location: FVector):
        """Text actor of a cell or label: a Text3D executor when editable."""
        if self.editable and self.text_mode == '3d':
            from actors.pyactor_text3d import PyActorText3D
            from ue_spawn import spawn_text3d_pyactor
            host = spawn_text3d_pyactor(
                'actors.pyactor_text_cell', 'PyActorTextCell',
                text=text, location=location, name='TableCell')
            actor = getattr(host, 'text3d_actor', None)
            if actor is None:
                if host is not None:
                    host.actor_destroy()
                return None
            actor.text3d_executor = host.get_py_proxy()
            self._executors[actor] = host
            PyActorText3D.register_actor(actor, renderer=self)
            PyActorText3D._ensure_global_typing()
            return actor

        actor = self.world.actor_spawn(cell_bp)
        actor.set_actor_location(location)
        try:
            text_component = actor.get_actor_component(component_name)
            if text_component:
                if self.text_mode == '3d':
                    import display_settings
                    display_settings.paint_text(text_component)
                text_component.Text = text
        except Exception as e:
            if self.aggressive_debug:
                ue.log_warning(f"Failed to set text: {e}")
        return actor

    def _spawn_image(self, image, location: FVector):
        """Actor of a cell holding a CellImage: the picture as a flat quad in
        the plane of the text (facing -X, both sides drawn), its pivot at the
        cell's top-left corner like a text cell's, inset by the paddings.
        None if the picture can't be shown."""
        try:
            from unreal_engine import FVector2D
            from unreal_engine.classes import (
                Actor, MaterialInterface, ProceduralMeshComponent)
            from unreal_engine_tools import pil_image_to_texture
            picture = image.pil()
            k = (image.size / max(picture.width, picture.height) if image.size
                 else self.IMAGE_SCALE)
            w, h = picture.width * k, picture.height * k
            y0, z0 = self.padding_y_neg, -self.padding_z_pos
            y1, z1 = y0 + w, z0 - h
            corners = [FVector(0, y0, z0), FVector(0, y1, z0),
                       FVector(0, y1, z1), FVector(0, y0, z1)]
            uvs = [FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1)]
            # Unreal's front faces wind against cross(v1 - v0, v2 - v0):
            # 0 2 1 / 0 3 2 face -X (the viewer), 4 5 6 / 4 6 7 face +X
            triangles = [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7]
            normals = [FVector(-1, 0, 0)] * 4 + [FVector(1, 0, 0)] * 4

            actor = self.world.actor_spawn(Actor)
            comp = actor.add_actor_root_component(ProceduralMeshComponent, 'Picture')
            comp.Mobility = EComponentMobility.Movable
            comp.CreateMeshSection_LinearColor(
                0, corners + corners, triangles, normals, uvs + uvs,
                [], [], [], [], [], True)
            mid = comp.create_material_instance_dynamic(
                ue.load_object(MaterialInterface, self.IMAGE_MATERIAL))
            mid.set_material_texture_parameter('Texture', pil_image_to_texture(picture))
            comp.set_material(0, mid)
            # After add_actor_root_component, which resets the transform
            actor.set_actor_location(location)
            actor.cell_picture = image          # see is_picture
            return actor
        except Exception as e:
            ue.log_warning(f"Picture {image} not shown: {e!r}")
            return None

    def _attach_cell_data(self, actor, source: Table, index, text: str):
        try:
            actor.cell_data = source.cell_data(index)
            self._actor_by_index[index] = actor
            self._shown_text[index] = text
            self.restyle(index)
            cell = getattr(actor, 'text3d_executor', None)
            if hasattr(cell, 'bind'):
                cell.bind(self, index, actor)
        except Exception as e:
            ue.log_warning(f"Could not attach data to cell {index}: {e}")

    def _measure_and_size_cells(self, table: Table, actors: Dict):
        self.cell_width_per_row.clear()
        self.cell_height_per_column.clear()
        self.cell_size_per_layer.clear()
        
        max_width_per_row = {}
        max_height_per_column = {}
        max_size_per_layer = {}

        # How far a cell reaches along each table axis: its world-space
        # bounds (and padding) projected onto that axis's direction. In
        # wall_table rows go down (text height), columns go right (text
        # width) and layers go forward (text depth).
        orient = [UnrealAxisPresets.get_orientation_vector(self.orientation_preset, a)
                  for a in range(3)]

        def along(axis, x, y, z):
            o = orient[axis]
            return abs(o.x) * x + abs(o.y) * y + abs(o.z) * z

        for idx, actor in actors.items():
            try:
                origin, box_extent = actor.GetActorBounds()
                ex, ey, ez = box_extent.x * 2, box_extent.y * 2, box_extent.z * 2

                width = along(0, ex, ey, ez)        # extent along axis 0 (rows)
                height = along(1, ex, ey, ez)       # extent along axis 1 (columns)
                layer_size = along(2, ex, ey, ez)   # extent along axis 2 (layers)

                if self.aggressive_debug:
                    ue.log(f"Cell {idx} bounds: box_extent=({box_extent.x}, {box_extent.y}, {box_extent.z})")
                    ue.log(f"Cell {idx} calculated: row={width}, col={height}, layer_size={layer_size}")

                row_idx = idx[0] if len(idx) > 0 else 0
                if row_idx not in max_width_per_row:
                    max_width_per_row[row_idx] = width
                else:
                    max_width_per_row[row_idx] = max(max_width_per_row[row_idx], width)

                col_idx = idx[1] if len(idx) > 1 else 0
                if col_idx not in max_height_per_column:
                    max_height_per_column[col_idx] = height
                else:
                    max_height_per_column[col_idx] = max(max_height_per_column[col_idx], height)

                layer_idx = idx[2] if len(idx) > 2 else 0
                if layer_idx not in max_size_per_layer:
                    max_size_per_layer[layer_idx] = layer_size
                else:
                    max_size_per_layer[layer_idx] = max(max_size_per_layer[layer_idx], layer_size)

            except Exception as e:
                if self.aggressive_debug:
                    ue.log_warning(f"Error measuring {idx}: {e}")

        # Padding along each axis, from the world X/Y/Z paddings
        pads = [along(a, self.padding_x_pos + self.padding_x_neg,
                      self.padding_y_pos + self.padding_y_neg,
                      self.padding_z_pos + self.padding_z_neg) for a in range(3)]

        for row_idx, width in max_width_per_row.items():
            self.cell_width_per_row[row_idx] = width + pads[0]

        for col_idx, height in max_height_per_column.items():
            self.cell_height_per_column[col_idx] = height + pads[1]

        for layer_idx, layer_size in max_size_per_layer.items():
            actual_size = max(self.min_layer_size, layer_size) if self.min_layer_size > 0 else layer_size
            self.cell_size_per_layer[layer_idx] = actual_size + pads[2]

        if self.cube_cells:
            sizes = [self.cell_width_per_row, self.cell_height_per_column]
            if table.ndim >= 3:
                sizes.append(self.cell_size_per_layer)
            side = max((s for d in sizes for s in d.values()),
                       default=self.base_cell_spacing)
            for axis, d in enumerate(sizes):
                # empty rows/columns too, not just the measured ones
                indices = set(d)
                if axis < len(table.axes):
                    indices.update(table.axes[axis].indices)
                for k in indices:
                    d[k] = side

        self.cell_width_per_row.update(self.user_cell_width_per_row)
        self.cell_height_per_column.update(self.user_cell_height_per_column)
        self.cell_size_per_layer.update(self.user_cell_size_per_layer)

        if self.aggressive_debug:
            ue.log(f"Row widths (Y): {self.cell_width_per_row}")
            ue.log(f"Column heights (Z): {self.cell_height_per_column}")
            ue.log(f"Layer sizes (X): {self.cell_size_per_layer}")
            ue.log(f"Padding - X:{self.padding_x_pos}/{self.padding_x_neg}, Y:{self.padding_y_pos}/{self.padding_y_neg}, Z:{self.padding_z_pos}/{self.padding_z_neg}")
    
    def _reposition_actors(self, table: Table, actors: Dict, 
                          world_location: FVector, origin_cell: Tuple[int, ...]):
        for idx, actor in actors.items():
            pos = self._get_cell_world_position(table, idx, world_location, origin_cell)
            actor.set_actor_location(pos)
    
    def _get_cell_world_position(self, table: Table, idx: Tuple[int, ...],
                                 world_location: FVector,
                                 origin_cell: Tuple[int, ...]) -> FVector:
        offset = []
        
        for axis_idx, (cell_idx, origin_idx) in enumerate(zip(idx, origin_cell)):
            axis_indices = list(table.axes[axis_idx].indices)
            
            if cell_idx == origin_idx:
                offset.append(0.0)
            else:
                start = min(origin_idx, cell_idx)
                end = max(origin_idx, cell_idx)
                
                cumulative = 0.0
                for i in axis_indices:
                    if i < start:
                        continue
                    if i >= end:
                        break
                    
                    if axis_idx == 0:
                        spacing = self.cell_width_per_row.get(i, self.base_cell_spacing)
                    elif axis_idx == 1:
                        spacing = self.cell_height_per_column.get(i, self.base_cell_spacing)
                    else:
                        spacing = self.cell_size_per_layer.get(i, self.base_cell_spacing)
                    
                    cumulative += spacing
                
                if cell_idx < origin_idx:
                    cumulative = -cumulative
                
                offset.append(cumulative)
        
        while len(offset) < 3:
            offset.append(0)
        
        orient = []
        for i in range(3):
            orient.append(UnrealAxisPresets.get_orientation_vector(self.orientation_preset, i))
        
        world_offset = FVector(
            offset[0] * orient[0].x + offset[1] * orient[1].x + offset[2] * orient[2].x,
            offset[0] * orient[0].y + offset[1] * orient[1].y + offset[2] * orient[2].y,
            offset[0] * orient[0].z + offset[1] * orient[1].z + offset[2] * orient[2].z,
        )
        
        return FVector(
            world_location.x + world_offset.x,
            world_location.y + world_offset.y,
            world_location.z + world_offset.z
        )
    
    def _clear_gridlines(self):
        self._destroy_actors(self.gridline_actors)
        self.gridline_actors = []
        self._gridline_ism = None
        self._gridline_drawn_at = None
        self.gridline_metadata = {}
        self.gridline_segments = []
        if self.resize_controller is not None:
            self.resize_controller.gridlines_removed()

    @property
    def gridline_count(self):
        """How many gridlines are drawn."""
        return len(self.gridline_segments) if self.gridline_actors else 0

    def _show_gridlines(self, segments: List[Dict]):
        """Draw the gridlines as instances of one mesh, moving the ones
        already there when the number of lines is unchanged."""
        segments = [s for s in segments
                    if KismetMathLibrary.Vector_Distance(s['start'], s['end']) >= 0.01]
        ism = self._gridline_component() if segments else None
        if ism is None:
            self._clear_gridlines()
            segments = []
        else:
            at = self.gridline_actors[0].get_actor_location()
            self._gridline_drawn_at = at
            transforms = [self._gridline_transform(s, at) for s in segments]
            if ism.GetInstanceCount() == len(transforms):
                last = len(transforms) - 1
                for i, t in enumerate(transforms):
                    ism.UpdateInstanceTransform(i, t, False, i == last, True)
            else:
                ism.ClearInstances()
                for t in transforms:
                    ism.AddInstance(t)
        self.gridline_segments = segments
        self.gridline_metadata = {
            i: s['meta'] for i, s in enumerate(segments) if s['meta'] is not None}

        if self.resize_controller is not None:
            self.resize_controller.gridlines_changed()
            if self.gridline_actors:
                from .resize_controller import watch
                watch(self.resize_controller)

        if self.aggressive_debug:
            ue.log(f"Rendered {self.gridline_count} gridlines "
                   f"({len(self.gridline_metadata)} resizable)")

    def _gridline_component(self):
        """The InstancedStaticMeshComponent of the gridlines, made on first use."""
        if self.gridline_actors:
            try:
                if self.gridline_actors[0].is_valid():
                    return self._gridline_ism
            except Exception:
                pass        # destroyed
            self._clear_gridlines()
        if not self.cylinder_mesh or self.world is None:
            return None
        # MaterialInterface: the wall material is a material instance, which
        # load_object(Material, ...) refuses to load
        from unreal_engine.classes import MaterialInterface
        actor = self.world.actor_spawn(Actor)
        ism = actor.add_actor_root_component(InstancedStaticMeshComponent, 'Gridlines')
        ism.Mobility = EComponentMobility.Movable
        ism.SetStaticMesh(self.cylinder_mesh)
        try:
            import display_settings
            ism.set_material(0, ue.load_object(MaterialInterface,
                                               display_settings.material_path()))
        except Exception as e:
            ue.log_warning(f"Gridline material: {e}")
        # After add_actor_root_component, which resets the transform
        if self._last_world_location is not None:
            actor.set_actor_location(self._last_world_location)
        self.gridline_actors = [actor]
        self._gridline_ism = ism
        return ism

    def _gridline_transform(self, segment, at, factor=1.0):
        """Transform of a gridline instance, relative to the actor at *at*."""
        start, end = segment['start'], segment['end']
        mid = FVector((start.x + end.x) / 2 - at.x, (start.y + end.y) / 2 - at.y,
                      (start.z + end.z) / 2 - at.z)
        rotation = KismetMathLibrary.FindLookAtRotation(start, end)
        rotation.pitch += 90
        length = KismetMathLibrary.Vector_Distance(start, end)
        t = self.gridline_thickness * factor
        return FTransform(mid, rotation, FVector(t, t, length / 100.0))

    def set_gridline_thickness(self, line, factor):
        """Draw gridline *line* *factor* times as thick (1: normal)."""
        ism = self._gridline_ism
        if (ism is None or self._gridline_drawn_at is None
                or not 0 <= line < len(self.gridline_segments)):
            return
        try:
            ism.UpdateInstanceTransform(
                line, self._gridline_transform(self.gridline_segments[line],
                                               self._gridline_drawn_at, factor),
                False, True, True)
        except Exception:
            pass            # destroyed with the table

    def _compute_gridline_segments(self, table: Table, world_location: FVector,
                                   origin_cell: Tuple[int, ...]) -> List[Dict]:
        segments = []
        num_visual_dims = min(3, table.ndim)

        orient = []
        for i in range(3):
            orient.append(UnrealAxisPresets.get_orientation_vector(self.orientation_preset, i))

        def _seg(start, end, meta=None):
            return {'start': start, 'end': end, 'meta': meta}

        def _neg(v):
            return FVector(-v.x, -v.y, -v.z)

        def _boundary(axis, p, indices):
            """Resizing of the cell before boundary *p* of *axis* (the first
            cell, from its leading side, for p == 0)."""
            if not indices:
                return None
            if p > 0:
                return {'axis': axis, 'resize_target_index': indices[p - 1],
                        'direction': orient[axis]}
            return {'axis': axis, 'resize_target_index': indices[0],
                    'direction': _neg(orient[axis]), 'leading': True}

        def _either(*options):
            """A 3D gridline separates cells along two axes: which one it
            resizes depends on the view (resize_controller picks)."""
            return [m for m in options if m is not None] or None

        if num_visual_dims == 1:
            axis0_indices = list(table.axes[0].indices)

            start = self._get_cell_world_position(
                table, (axis0_indices[0],), world_location, origin_cell)
            widths = [self.get_effective_size(0, i) for i in axis0_indices]
            height = self.get_effective_size(1, 0)

            def _at(along, down):
                return FVector(*(
                    getattr(start, k) + getattr(orient[0], k) * along
                    + getattr(orient[1], k) * down for k in 'xyz'))

            # The two long edges resize the height
            segments.append(_seg(_at(0, 0), _at(sum(widths), 0), {
                'axis': 1, 'resize_target_index': 0,
                'direction': _neg(orient[1]), 'leading': True}))
            segments.append(_seg(_at(0, height), _at(sum(widths), height), {
                'axis': 1, 'resize_target_index': 0, 'direction': orient[1]}))

            # The ends and what separates the cells resize the widths
            for i in range(len(widths) + 1):
                along = sum(widths[:i])
                if i > 0:
                    meta = {'axis': 0, 'resize_target_index': axis0_indices[i - 1],
                            'direction': orient[0]}
                else:
                    meta = {'axis': 0, 'resize_target_index': axis0_indices[0],
                            'direction': _neg(orient[0]), 'leading': True}
                segments.append(_seg(_at(along, 0), _at(along, height), meta))

        elif num_visual_dims == 2:
            axis0_indices = list(table.axes[0].indices)
            axis1_indices = list(table.axes[1].indices)

            n_rows = len(axis0_indices)
            n_cols = len(axis1_indices)

            total_row_span = sum(self.cell_width_per_row.get(i, self.base_cell_spacing) for i in axis0_indices)
            total_col_span = sum(self.cell_height_per_column.get(j, self.base_cell_spacing) for j in axis1_indices)

            # HORIZONTAL (n_rows + 1) — separate rows; drag along axis 0 resizes row above
            for i in range(n_rows + 1):
                cumulative_row = sum(self.cell_width_per_row.get(axis0_indices[k], self.base_cell_spacing)
                                   for k in range(i) if k < n_rows)

                ref_idx = (axis0_indices[0], axis1_indices[0])
                start_pos = self._get_cell_world_position(table, ref_idx, world_location, origin_cell)

                row_shift = FVector(orient[0].x * cumulative_row, orient[0].y * cumulative_row, orient[0].z * cumulative_row)
                col_extend = FVector(orient[1].x * total_col_span, orient[1].y * total_col_span, orient[1].z * total_col_span)

                line_start = FVector(start_pos.x + row_shift.x, start_pos.y + row_shift.y, start_pos.z + row_shift.z)
                line_end = FVector(line_start.x + col_extend.x, line_start.y + col_extend.y, line_start.z + col_extend.z)

                meta = None
                if i > 0:
                    meta = {
                        'axis': 0,
                        'resize_target_index': axis0_indices[i - 1],
                        'direction': orient[0],
                    }
                elif n_rows > 0:
                    # Top/leading edge — resize first row with inverted direction
                    meta = {
                        'axis': 0,
                        'resize_target_index': axis0_indices[0],
                        'direction': _neg(orient[0]), 'leading': True,
                    }
                segments.append(_seg(line_start, line_end, meta))

            # VERTICAL (n_cols + 1) — separate columns; drag along axis 1 resizes column left
            for j in range(n_cols + 1):
                cumulative_col = sum(self.cell_height_per_column.get(axis1_indices[k], self.base_cell_spacing)
                                   for k in range(j) if k < n_cols)

                ref_idx = (axis0_indices[0], axis1_indices[0])
                start_pos = self._get_cell_world_position(table, ref_idx, world_location, origin_cell)

                col_shift = FVector(orient[1].x * cumulative_col, orient[1].y * cumulative_col, orient[1].z * cumulative_col)
                row_extend = FVector(orient[0].x * total_row_span, orient[0].y * total_row_span, orient[0].z * total_row_span)

                line_start = FVector(start_pos.x + col_shift.x, start_pos.y + col_shift.y, start_pos.z + col_shift.z)
                line_end = FVector(line_start.x + row_extend.x, line_start.y + row_extend.y, line_start.z + row_extend.z)

                meta = None
                if j > 0:
                    meta = {
                        'axis': 1,
                        'resize_target_index': axis1_indices[j - 1],
                        'direction': orient[1],
                    }
                elif n_cols > 0:
                    # Left/leading edge — resize first column with inverted direction
                    meta = {
                        'axis': 1,
                        'resize_target_index': axis1_indices[0],
                        'direction': _neg(orient[1]), 'leading': True,
                    }
                segments.append(_seg(line_start, line_end, meta))

        elif num_visual_dims == 3:
            axis0_indices = list(table.axes[0].indices)
            axis1_indices = list(table.axes[1].indices)
            axis2_indices = list(table.axes[2].indices)

            n0, n1, n2 = len(axis0_indices), len(axis1_indices), len(axis2_indices)

            total_row = sum(self.cell_width_per_row.get(i, self.base_cell_spacing) for i in axis0_indices)
            total_col = sum(self.cell_height_per_column.get(j, self.base_cell_spacing) for j in axis1_indices)
            total_layer = sum(self.cell_size_per_layer.get(k, self.base_cell_spacing) for k in axis2_indices)

            if self.aggressive_debug:
                ue.log(f"3D spans - row:{total_row}, col:{total_col}, layer:{total_layer}")
                ue.log(f"Expected gridlines: {(n1+1)*(n2+1)} + {(n0+1)*(n2+1)} + {(n0+1)*(n1+1)} = {(n1+1)*(n2+1) + (n0+1)*(n2+1) + (n0+1)*(n1+1)}")

            # Lines parallel to axis 0 (run along row direction, vary over (j, k))
            # Each resizes the column or the layer it bounds, whichever the view favours
            for j in range(n1 + 1):
                cum_col = sum(self.cell_height_per_column.get(axis1_indices[k], self.base_cell_spacing)
                           for k in range(min(j, n1)))

                for k in range(n2 + 1):
                    cum_layer = sum(self.cell_size_per_layer.get(axis2_indices[m], self.base_cell_spacing)
                                 for m in range(min(k, n2)))

                    ref_idx = (axis0_indices[0], axis1_indices[0], axis2_indices[0])
                    start_pos = self._get_cell_world_position(table, ref_idx, world_location, origin_cell)

                    shifts = FVector(
                        orient[1].x * cum_col + orient[2].x * cum_layer,
                        orient[1].y * cum_col + orient[2].y * cum_layer,
                        orient[1].z * cum_col + orient[2].z * cum_layer
                    )
                    extend = FVector(orient[0].x * total_row, orient[0].y * total_row, orient[0].z * total_row)

                    line_start = FVector(start_pos.x + shifts.x, start_pos.y + shifts.y, start_pos.z + shifts.z)
                    line_end = FVector(line_start.x + extend.x, line_start.y + extend.y, line_start.z + extend.z)

                    meta = _either(_boundary(1, j, axis1_indices),
                                   _boundary(2, k, axis2_indices))
                    segments.append(_seg(line_start, line_end, meta))

            # Lines parallel to axis 1 (run along column direction, vary over (i, k))
            # Each resizes the row or the layer it bounds, whichever the view favours
            for i in range(n0 + 1):
                cum_row = sum(self.cell_width_per_row.get(axis0_indices[k], self.base_cell_spacing)
                           for k in range(min(i, n0)))

                for k in range(n2 + 1):
                    cum_layer = sum(self.cell_size_per_layer.get(axis2_indices[m], self.base_cell_spacing)
                                 for m in range(min(k, n2)))

                    ref_idx = (axis0_indices[0], axis1_indices[0], axis2_indices[0])
                    start_pos = self._get_cell_world_position(table, ref_idx, world_location, origin_cell)

                    shifts = FVector(
                        orient[0].x * cum_row + orient[2].x * cum_layer,
                        orient[0].y * cum_row + orient[2].y * cum_layer,
                        orient[0].z * cum_row + orient[2].z * cum_layer
                    )
                    extend = FVector(orient[1].x * total_col, orient[1].y * total_col, orient[1].z * total_col)

                    line_start = FVector(start_pos.x + shifts.x, start_pos.y + shifts.y, start_pos.z + shifts.z)
                    line_end = FVector(line_start.x + extend.x, line_start.y + extend.y, line_start.z + extend.z)

                    meta = _either(_boundary(0, i, axis0_indices),
                                   _boundary(2, k, axis2_indices))
                    segments.append(_seg(line_start, line_end, meta))

            # Lines parallel to axis 2 (run along layer direction, vary over (i, j))
            # Each resizes the row or the column it bounds, whichever the view favours
            for i in range(n0 + 1):
                cum_row = sum(self.cell_width_per_row.get(axis0_indices[k], self.base_cell_spacing)
                           for k in range(min(i, n0)))

                for j in range(n1 + 1):
                    cum_col = sum(self.cell_height_per_column.get(axis1_indices[k], self.base_cell_spacing)
                               for k in range(min(j, n1)))

                    ref_idx = (axis0_indices[0], axis1_indices[0], axis2_indices[0])
                    start_pos = self._get_cell_world_position(table, ref_idx, world_location, origin_cell)

                    shifts = FVector(
                        orient[0].x * cum_row + orient[1].x * cum_col,
                        orient[0].y * cum_row + orient[1].y * cum_col,
                        orient[0].z * cum_row + orient[1].z * cum_col
                    )
                    extend = FVector(orient[2].x * total_layer, orient[2].y * total_layer, orient[2].z * total_layer)

                    line_start = FVector(start_pos.x + shifts.x, start_pos.y + shifts.y, start_pos.z + shifts.z)
                    line_end = FVector(line_start.x + extend.x, line_start.y + extend.y, line_start.z + extend.z)

                    meta = _either(_boundary(0, i, axis0_indices),
                                   _boundary(1, j, axis1_indices))
                    segments.append(_seg(line_start, line_end, meta))

        return segments
    
    def _render_nd_table(self, table: Table, base_location: FVector,
                        render_gridlines: bool, render_text: bool):
        if self.aggressive_debug:
            ue.log(f"[RENDER nD] Spreading {table.ndim}D  "
                   f"extra_dims={table.ndim - 3}")
        
        extra_dims = table.ndim - 3
        
        import itertools
        extra_axes = [table.axes[3 + i].indices for i in range(extra_dims)]
        combinations = list(itertools.product(*extra_axes))
        
        # Spawn every block's text first: the blocks share one set of cell
        # sizes, and how far apart they go depends on it.
        slice_shape = tuple(len(table.axes[i]) for i in range(3))
        blocks = []
        all_actors = {}
        label_width = 0.0
        for extra_combo in combinations:
            slice_3d = Table(shape=slice_shape)
            for cell_idx in table.cells.keys():
                if cell_idx[3:] == extra_combo:
                    slice_3d[cell_idx[:3]] = table[cell_idx]

            actors = {}
            if render_text:
                actors = self._spawn_text_actors(slice_3d, table, extra_combo)
                all_actors.update({i + extra_combo: a for i, a in actors.items()})

            label = self._spawn_text_label(
                " | ".join(f"D{4+i}={val}" for i, val in enumerate(extra_combo)),
                base_location)
            if label is not None:
                _, box = label.GetActorBounds()
                label_width = max(label_width, box.y * 2)
            blocks.append((extra_combo, slice_3d, actors, label))

        if render_text:
            self._measure_and_size_cells(table, all_actors)
            self.cell_actors.update(all_actors)
        self._blocks = blocks
        self._label_width = label_width
        self._layout()

    def _layout_blocks(self, table: Table, base_location: FVector) -> List[Dict]:
        """Put the blocks of a 4D+ table in place. Returns their gridlines."""
        blocks, label_width = self._blocks, self._label_width
        extra_dims = table.ndim - 3
        slice_shape = tuple(len(table.axes[i]) for i in range(3))
        segments = []

        total_slices = len(blocks)
        
        if table.ndim == 4:
            grid_cols, grid_rows, grid_layers = total_slices, 1, 1
        elif table.ndim == 5:
            grid_cols = int(np.ceil(np.sqrt(total_slices)))
            grid_rows = int(np.ceil(total_slices / grid_cols))
            grid_layers = 1
        else:
            grid_cols = int(np.ceil(total_slices ** (1/3)))
            grid_rows = int(np.ceil(np.sqrt(total_slices / grid_cols)))
            grid_layers = int(np.ceil(total_slices / (grid_cols * grid_rows)))
        
        has_negative = any(min(table.axes[3 + i].indices) < 0 for i in range(extra_dims))

        # World size of one block
        size = [0.0, 0.0, 0.0]
        for axis in range(3):
            span = sum(self.get_effective_size(axis, i) for i in range(slice_shape[axis]))
            d = UnrealAxisPresets.get_orientation_vector(self.orientation_preset, axis)
            for k, component in enumerate((d.x, d.y, d.z)):
                size[k] += abs(component) * span

        gap = self.base_cell_spacing
        closest = max(slice_shape) * self.base_cell_spacing
        spacing_x = max(closest * 1.5, size[0] + gap)
        spacing_y = max(closest * 1.5, size[1] + gap, label_width + gap)
        spacing_z = max(closest * 2.0, size[2] + self.LABEL_OFFSET + gap)

        if self.aggressive_debug:
            ue.log(f"[RENDER nD] {table.ndim}D → {total_slices} slices  "
                   f"grid=({grid_cols}x{grid_rows}x{grid_layers})  "
                   f"block=({size[0]:.0f}, {size[1]:.0f}, {size[2]:.0f})  "
                   f"spacing=({spacing_x:.0f}, {spacing_y:.0f}, {spacing_z:.0f})")

        # The grid's directions (spread_handles turns them) and how far apart
        # blocks go along each
        from .spread_handles import step
        spacing = (spacing_x, spacing_y, spacing_z)
        directions = [self.spread_direction(axis) for axis in range(3)]
        steps = [step(d, spacing) + gap for d, gap in zip(directions, self.spread_gaps)]
        turned = any(d is not None for d in self.spread_directions)
        base = np.array([base_location.x, base_location.y, base_location.z])
        self.block_offsets = {}

        for idx, (extra_combo, slice_3d, actors, label) in enumerate(blocks):
            col = idx % grid_cols
            row = (idx // grid_cols) % grid_rows
            layer = idx // (grid_cols * grid_rows)

            where = base + sum(n * s * d for n, s, d in
                               zip((col, row, layer), steps, directions))
            # Negative indices step up and down, unless layers need the height
            if has_negative and grid_layers == 1 and not turned:
                where[2] += sum(extra_combo) * spacing_z / (extra_dims + 1)
            slice_location = FVector(*(float(c) for c in where))
            self.block_offsets[tuple(extra_combo)] = tuple(float(c) for c in where - base)
            if idx == 0:
                first_location = where

            if self.aggressive_debug:
                ue.log(f"[RENDER nD] slice {idx}/{total_slices}  "
                       f"extra={extra_combo}  col={col} row={row} layer={layer}  "
                       f"loc=({slice_location.x:.0f}, {slice_location.y:.0f}, {slice_location.z:.0f})")

            origin_cell = self._get_origin_cell(slice_3d)
            self._reposition_actors(slice_3d, actors, slice_location, origin_cell)
            segments += self._compute_gridline_segments(
                slice_3d, slice_location, origin_cell)
            self._layout_empty(slice_3d, slice_location, origin_cell, extra_combo)
            if label is not None:
                label.set_actor_location(FVector(
                    slice_location.x, slice_location.y,
                    slice_location.z + self.LABEL_OFFSET))

        if blocks and self.editable and self._last_render_gridlines:
            self._layout_spread_handles(first_location, slice_shape, spacing,
                                        (grid_cols, grid_rows, grid_layers))
        elif self.spread_handles is not None:
            self.spread_handles.clear()
        return segments

    def _layout_spread_handles(self, first_location, slice_shape, spacing, counts):
        """A sphere beside the first block for each direction it spreads in."""
        center = np.array(first_location, float)
        for axis in range(3):
            span = sum(self.get_effective_size(axis, i) for i in range(slice_shape[axis]))
            d = UnrealAxisPresets.get_orientation_vector(self.orientation_preset, axis)
            center += np.array([d.x, d.y, d.z]) * span / 2
        if self.spread_handles is None:
            from .spread_handles import SpreadHandles
            self.spread_handles = SpreadHandles(self)
        self.spread_handles.layout(
            center, [axis for axis in range(3) if counts[axis] > 1], spacing)

    def get_bounds(self):
        """(min, max) corners of everything rendered, or None."""
        low, high = None, None
        for actor in list(self.cell_actors.values()) + self.gridline_actors:
            o, e = actor.GetActorBounds()
            lo, hi = (o.x - e.x, o.y - e.y, o.z - e.z), (o.x + e.x, o.y + e.y, o.z + e.z)
            low = lo if low is None else tuple(map(min, low, lo))
            high = hi if high is None else tuple(map(max, high, hi))
        return None if low is None else (FVector(*low), FVector(*high))

    def _spawn_text_label(self, text: str, position: FVector):
        blueprint_path = '/Game/Blueprints/Assets/BP_Cell.BP_Cell' if self.text_mode == '3d' else '/Game/Blueprints/Assets/BP_Cell2D.BP_Cell2D'
        component_name = 'Text3DComponent' if self.text_mode == '3d' else 'NewTextRenderComponent'
        
        try:
            cell_bp = load_blueprint_class(blueprint_path)
            label_actor = self._spawn_text(cell_bp, component_name, text, position)
            if label_actor is None:
                return None
            self.cell_actors[f"label_{text}"] = label_actor
            return label_actor
        except Exception as e:
            if self.aggressive_debug:
                ue.log_warning(f"Failed label: {e}")
    
    def clear_rendering(self):
        if self.sheet_selection is not None:
            self.sheet_selection.destroy()
            self.sheet_selection = None
        self._destroy_actors(list(self.cell_actors.values()))
        self._clear_gridlines()
        self._clear_empty_cubes()
        if self.spread_handles is not None:
            self.spread_handles.clear()
        self._opened = set()
        self.cell_actors.clear()
        self._blocks = []
        self._anchor = None


class TableAnimator:
    def __init__(self, renderer):
        self.renderer = renderer

class TableMouseHandler:
    def __init__(self, renderer):
        self.renderer = renderer
