import unreal_engine as ue  # noqa: F401  (PyActor modules are UE-only)


# One per world, spawned by ue_math.ga_graph when the first live graph appears.
# All state lives in ga_graph: UnrealEnginePython reloads this module whenever a
# component using it initialises (see system_tools/sphere_buttons.py).

class PyActorGAGraph:
    """Animates ga_graph graphs and lets the mouse drag their points."""

    def tick(self, dt):
        from ue_math import ga_graph
        ga_graph.world_tick(self.uobject, dt)

    def end_play(self, reason):
        from ue_math import ga_graph
        ga_graph.world_end(self.uobject)
