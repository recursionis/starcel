import unreal_engine as ue  # noqa: F401  (PyActor modules are UE-only)


# One per world, spawned by system_tools.note_graph when the first graph appears.
# All state lives in note_graph: UnrealEnginePython reloads this module whenever a
# component using it initialises (see system_tools/sphere_buttons.py).

class PyActorNoteGraph:
    """Lets the mouse drag note_graph nodes and open notes with a double click."""

    def tick(self, dt):
        from system_tools import note_graph
        note_graph.world_tick(self.uobject, dt)

    def end_play(self, reason):
        from system_tools import note_graph
        note_graph.world_end(self.uobject)
