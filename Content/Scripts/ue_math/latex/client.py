"""
client.py - formulas in Unreal

FormulaMesh shows formulas on an actor. The interaction (clicking a formula to
edit its source) is in actors/pyactor_latex.py.
"""

from __future__ import annotations

from ue_math.latex import mesh, typeset

SIZE = 60.0             # UU per em: about as large as Text3D's characters
COLOR = (0.006, 0.006, 0.008)   # linear; Text3D cells are black, too
EMISSIVE = 0.12         # so that coloured formulas can be read in the dark
PLACEHOLDER = r'\LaTeX'         # shown when there is nothing else to click on
PLACEHOLDER_COLOR = (0.3, 0.3, 0.3)
_QUERY_ONLY, _BLOCK, _IGNORE, _PAWN = 1, 2, 0, 2
_MARGIN = 0.12          # em, around a formula, where clicks count


class FormulaMesh:
    """
    A formula on *actor*, as one section of a ProceduralMeshComponent, and an
    invisible box around it for clicks. Its lower left front corner is at the
    actor's location; anchor 'baseline' puts the first baseline there, 'center'
    the middle of the formula.
    """

    def __init__(self, actor, size=SIZE, depth=None, color=None,
                 anchor='bottom', transform=None):
        from unreal_engine import FTransform
        from unreal_engine.classes import BoxComponent, ProceduralMeshComponent
        from unreal_engine.enums import EComponentMobility
        self.actor, self.size, self.anchor = actor, size, anchor
        self.color = COLOR if color is None else color
        self.depth = mesh.DEPTH * size if depth is None else depth     # UU
        self.errors = []
        self.bounds = (0.0, 0.0, 0.0, 0.0)  # UU, left, bottom, right, top
        self._mid = None
        # A new root starts at the world's origin (and the actor had none)
        if transform is None:
            transform = FTransform(actor.get_actor_location(),
                                   actor.get_actor_rotation(),
                                   actor.get_actor_scale())
        self.comp = actor.add_actor_root_component(ProceduralMeshComponent, 'Formula')
        self.box = actor.add_actor_component(BoxComponent, 'FormulaBox', self.comp)
        for c in (self.comp, self.box):
            c.Mobility = EComponentMobility.Movable
        actor.set_actor_transform(transform)
        self.box.SetCollisionEnabled(_QUERY_ONLY)
        self.box.SetCollisionResponseToAllChannels(_BLOCK)
        self.box.SetCollisionResponseToChannel(_PAWN, _IGNORE)

    def show(self, source):
        """Show LaTeX source. What was wrong with it is in errors afterwards."""
        if source.strip():
            box, self.errors = typeset(source, self.color)
        else:
            box, _ = typeset(PLACEHOLDER, PLACEHOLDER_COLOR)
            self.errors = []
        self._show(box)

    def _show(self, box):
        from unreal_engine import FLinearColor, FVector
        s = self.size
        m = mesh.build(box, depth=self.depth / s)
        x0, y0, x1, y1 = box.ink()
        dy, dz = -x0, {'baseline': 0.0, 'center': -(y0 + y1) / 2}.get(self.anchor, -y0)
        if self.anchor == 'center':
            dy = -(x0 + x1) / 2
        if not len(m.triangles):
            self.comp.ClearAllMeshSections()
        else:
            v = (m.vertices + (0.0, dy, dz)) * s
            self.comp.CreateMeshSection_LinearColor(
                0, [FVector(*p) for p in v.tolist()],
                m.triangles.reshape(-1).tolist(),
                [FVector(*p) for p in m.normals.tolist()], [], [], [], [],
                [FLinearColor(*c, 1.0) for c in m.colors.tolist()], [], False)
            if self._mid is None:
                from ue_math.plot_components import make_mid
                self._mid = make_mid(self.comp, 0, (1.0, 1.0, 1.0))
                self._mid.set_material_scalar_parameter('Emissive', EMISSIVE)
        x0, x1 = (x0 + dy) * s, (x1 + dy) * s
        y0, y1 = (y0 + dz) * s, (y1 + dz) * s
        self.bounds = (x0, y0, x1, y1)
        pad = _MARGIN * s
        self.box.SetBoxExtent(FVector(self.depth / 2 + 1, (x1 - x0) / 2 + pad,
                                      (y1 - y0) / 2 + pad), True)
        self.box.set_relative_location(FVector(self.depth / 2, (x0 + x1) / 2,
                                               (y0 + y1) / 2))
