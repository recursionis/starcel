import unreal_engine as ue  # noqa: F401  (PyActor modules are UE-only)


# One per world, spawned by ue_math.plot_grab when the first plot appears. All
# state lives there: UnrealEnginePython reloads this module whenever a component
# using it initialises.

class PyActorPlotGrab:
    """Lets the mouse rotate plots by their lines."""

    def tick(self, dt):
        from ue_math import plot_grab
        plot_grab.world_tick(self.uobject, dt)

    def end_play(self, reason):
        from ue_math import plot_grab
        plot_grab.world_end(self.uobject)
