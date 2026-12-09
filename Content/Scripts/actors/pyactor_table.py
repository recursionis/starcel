"""
pyactor_table.py — PyActor component hosting an UnrealTableRenderer

Spawn via spawn_table_actor(...) in ue_spawn.py. Dragging gridlines works
without a tick here: resize_controller serves every table.

Pattern mirrors pyactor_gizmo.GizmoController (self-ticking interaction
host) and pyactor_plotter.PyActorPlotter (class-level attribute config).

Usage (PIE console):
    from ue_spawn import spawn_table_actor
    from ue_math.nd_table.ndtable import Table
    t = Table(shape=(3, 3))
    t[(0, 0)] = 'A'; t[(0, 1)] = 'B'; t[(0, 2)] = 'C'
    actor = spawn_table_actor(t, location=FVector(0, 500, 500))

Change the rendered table at runtime:
    actor.get_py_proxy().set_table(new_table)

The whole table is attached to this actor: move or turn the actor (the
gizmo, G) and the table goes with it.
"""

import sys

import unreal_engine as ue
from unreal_engine_tools import get_world


class PyActorTable:
    """
    PyActor that wraps an UnrealTableRenderer. Set attributes post-spawn (orientation, cell_spacing,
    render_gridlines, render_text, enable_resize), then assign a table
    via set_table() to kick off the first render.
    """

    # Class-level defaults — override on the instance after spawn_pyactor
    # returns, before calling set_table().
    orientation = 'wall_table'
    cell_spacing = 100.0
    render_gridlines = True
    render_text = True
    enable_resize = True
    auto_size = True
    editable = True
    table = None
    table_name = None   # registers the table under this name (prices.A1)

    def begin_play(self):
        self.renderer = None
        self._table = self.table        # lock in class attr snapshot
        self._location = self.uobject.get_actor_location()
        # Where the table is laid out from (layout space, see
        # unreal_integration): the actor keeps moving the table from there
        self._origin = self._location

        # If a table was already set as a class-level/instance attribute
        # before begin_play fired, render it now. Otherwise wait for
        # set_table() from the caller.
        if self._table is not None:
            self._render()

    def set_table(self, table, render=True):
        """Swap in a new Table and (optionally) re-render immediately."""
        from ue_math.nd_table.ndtable import register_table, unregister_table
        if self.table_name:
            # Formulas and cells reach it by name: =prices.A1, prices['A1']
            unregister_table(self.table_name, getattr(self, '_table', None))
            try:
                register_table(self.table_name, table)
            except ValueError as e:
                ue.log_warning(f'PyActorTable: {e}')
        self._table = table
        self.table = table
        if render:
            self._render()

    def end_play(self, reason):
        if getattr(self, 'renderer', None) is not None:
            self.renderer.clear_root()
        # Python outlives PIE: a selection left holding the keyboard would
        # take the next session's keys and move whatever reuses its actors.
        module = sys.modules.get('ue_math.nd_table.sheet_selection')
        if module is not None:
            module.forget(getattr(self, 'renderer', None))
        if self.table_name:
            from ue_math.nd_table.ndtable import unregister_table
            unregister_table(self.table_name, getattr(self, '_table', None))

    def save(self, file=None):
        """Save the table to a Zarr file and return its path.
        'budget' -> Saved/Tables/budget.zarr; default: its current file."""
        if self.renderer is not None:
            return self.renderer.save(file)
        return self._table.save(file)

    def load(self, file):
        """Replace the table with one saved earlier."""
        from ue_math.nd_table.ndtable import Table
        self.set_table(Table.load(file))

    def rerender(self):
        """Force a rebuild with the current cached table."""
        if self._table is not None:
            self._render()

    def _render(self):
        from ue_math.nd_table.unreal_integration import UnrealTableRenderer

        # Destroy prior actors on repeat renders
        if self.renderer is not None:
            if self.renderer._last_world_location is not None:
                self._location = self.renderer._last_world_location
            if self.renderer._root_origin is not None:     # see center_pivot
                self._origin = self.renderer._root_origin
            self.renderer.clear_rendering()
            self.renderer.clear_root()
            self.renderer = None

        try:
            self.renderer = UnrealTableRenderer(
                world=get_world(),
                cell_spacing=self.cell_spacing,
                orientation_preset=self.orientation,
                text_mode='3d',
                enable_resize=self.enable_resize,
                auto_size=self.auto_size,
                editable=self.editable,
            )
        except Exception as e:
            ue.log_warning(f'PyActorTable: UnrealTableRenderer init failed: {e}')
            return
        self.renderer.set_root(self.uobject, origin=getattr(self, '_origin', None))

        try:
            self.renderer.render_table(
                self._table,
                world_location=self._location,
                render_gridlines=self.render_gridlines,
                render_text=self.render_text,
            )
        except Exception as e:
            ue.log_warning(f'PyActorTable: render_table failed: {e}')

    # Convenience proxies so callers can treat the PyActor as a renderer

    @property
    def cell_actors(self):
        return self.renderer.cell_actors if self.renderer else {}

    @property
    def gridline_actors(self):
        return self.renderer.gridline_actors if self.renderer else []
