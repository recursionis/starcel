"""
build_plot_materials.py - builds /Game/Materials/M_PlotColor and
M_PlotColor_Translucent (editor only), the materials of ue_math.plot_components.

Why not M_Color: it ignores vertex colours, which is how one mesh section shows
a colormap, and it isn't flagged for spline meshes. Outside the editor a spline
mesh with an unflagged material is drawn with the default material instead.

Graph
    BaseColor = VertexColor.rgb * Color        (no vertex colours = white)
    Emissive  = BaseColor * Emissive,  Roughness param, two-sided, lit
    Opacity   = Opacity param                  (translucent one only), and with
                HideCaps = 1 nothing where |z| of the unbent mesh is 50: the
                end caps of Cylinder and Cube, which otherwise show as discs
                inside a translucent curve at every joint

Run once in the editor (not during Play), from the Python console:
    import materials.build_plot_materials as b; b.build()
Running it again rebuilds the graphs in place.
"""

import unreal_engine as ue
from unreal_engine import FLinearColor

OPAQUE = '/Game/Materials/M_PlotColor'
TRANSLUCENT = '/Game/Materials/M_PlotColor_Translucent'

_BLEND_TRANSLUCENT = 2
_TLM_SURFACE_PER_PIXEL = 5


def _build(path, translucent):
    from unreal_engine.classes import (
        Material, MaterialFactoryNew, MaterialExpressionAbs,
        MaterialExpressionComponentMask, MaterialExpressionConstant,
        MaterialExpressionIf, MaterialExpressionMultiply,
        MaterialExpressionOneMinus, MaterialExpressionPreSkinnedPosition,
        MaterialExpressionScalarParameter, MaterialExpressionVectorParameter,
        MaterialExpressionVertexColor, MaterialExpressionVertexInterpolator,
    )
    from unreal_engine.structs import (
        ExpressionInput, ColorMaterialInput, ScalarMaterialInput,
    )

    name = path.split('/')[-1]
    try:
        mat = ue.load_object(Material, f'{path}.{name}')
    except Exception:
        mat = None
    if mat is None:
        mat = MaterialFactoryNew().factory_create_new(path)
    mat.modify()

    def node(cls, x, y):
        n = cls('', mat)
        n.MaterialExpressionEditorX = x
        n.MaterialExpressionEditorY = y
        return n

    def scalar(param, value, y):
        n = node(MaterialExpressionScalarParameter, -500, y)
        n.ParameterName = param
        n.DefaultValue = value
        return n

    def rgb(e):
        return ExpressionInput(Expression=e, Mask=1, MaskR=1, MaskG=1, MaskB=1)

    vertex = node(MaterialExpressionVertexColor, -800, -150)
    color = node(MaterialExpressionVectorParameter, -800, 50)
    color.ParameterName = 'Color'
    color.DefaultValue = FLinearColor(1.0, 1.0, 1.0, 1.0)
    base = node(MaterialExpressionMultiply, -500, -100)
    base.A, base.B = rgb(vertex), rgb(color)
    emissive = scalar('Emissive', 0.0, 100)
    glow = node(MaterialExpressionMultiply, -250, 50)
    glow.A = ExpressionInput(Expression=base)
    glow.B = ExpressionInput(Expression=emissive)
    roughness = scalar('Roughness', 0.8, 200)
    nodes = [vertex, color, base, emissive, glow, roughness]

    mat.BaseColor = ColorMaterialInput(Expression=base)
    mat.EmissiveColor = ColorMaterialInput(Expression=glow)
    mat.Roughness = ScalarMaterialInput(Expression=roughness)
    if translucent:
        opacity = scalar('Opacity', 0.5, 300)
        hide = scalar('HideCaps', 0.0, 400)

        def wire(cls, x, y, **inputs):
            n = node(cls, x, y)
            for k, e in inputs.items():
                setattr(n, k, ExpressionInput(Expression=e))
            nodes.append(n)
            return n

        def constant(value, y):
            n = wire(MaterialExpressionConstant, -800, y)
            n.R = value
            return n

        local = wire(MaterialExpressionPreSkinnedPosition, -1400, 500)
        local = wire(MaterialExpressionVertexInterpolator, -1200, 500, Input=local)
        z = wire(MaterialExpressionComponentMask, -1000, 500, Input=local)
        z.R, z.G, z.B, z.A = False, False, True, False
        z = wire(MaterialExpressionAbs, -900, 500, Input=z)
        zero = constant(0.0, 700)
        cap = wire(MaterialExpressionIf, -500, 550, A=z, B=constant(49.95, 600),
                   AGreaterThanB=hide, AEqualsB=zero, ALessThanB=zero)
        shown = wire(MaterialExpressionOneMinus, -350, 550, Input=cap)
        alpha = wire(MaterialExpressionMultiply, -200, 400, A=opacity, B=shown)
        nodes += [opacity, hide]
        mat.Opacity = ScalarMaterialInput(Expression=alpha)
        mat.BlendMode = _BLEND_TRANSLUCENT
        mat.TranslucencyLightingMode = _TLM_SURFACE_PER_PIXEL
    mat.Expressions = nodes
    mat.TwoSided = True
    mat.bUsedWithSplineMeshes = True

    mat.post_edit_change()
    mat.save_package()
    ue.log(f'build_plot_materials: saved {path}')
    return mat


def build():
    return _build(OPAQUE, False), _build(TRANSLUCENT, True)
