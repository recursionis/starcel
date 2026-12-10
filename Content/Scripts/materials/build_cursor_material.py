"""
build_cursor_material.py - builds /Game/Materials/M_CursorContrast (editor
only), the material of the text caret (actors.pyactor_cursor.PyActorCursor).

Why: the old caret material (M_Color_Translucent) is one flat colour, so it
vanishes on a background of about that colour. This one is a light core with a
dark outline, like a desktop mouse pointer: the core shows on black, the
outline shows on white, and both show on grey.

The outline is a fixed number of screen pixels wide whatever the caret's size,
scale or distance, measured from the edges of each face of the mesh in its own
space (the -50..50 box of /Engine/BasicShapes/Cube). A face 4 px wide or less
has no room for both (the caret is CURSOR_WIDTH_FRAC = 0.068 of a glyph, often
2-3 px), so it is drawn as light and dark dashes along its length instead,
which also show on any background; 4-5 px blends the two.

Graph
    P, N     = VertexInterpolator(PreSkinnedPosition / PreSkinnedNormal)
    Emissive = Custom EDGE (P, N, Px, Dash, Core = Color, Edge = OutlineColor)
               * Emissive
    Opacity  = Opacity
    unlit, translucent, two-sided

Parameters: Color (core, white), OutlineColor (black), OutlinePixels (1.5),
DashPixels (4, dash length on thin carets),
Emissive (1; raise it if the core looks grey under auto exposure), Opacity (1).

Run once in the editor (not during Play), from the Python console:
    import materials.build_cursor_material as b; b.build()
Running it again rebuilds the graph in place. Until then the caret falls back
to the old material.
"""

PATH = '/Game/Materials/M_CursorContrast'

_MSM_UNLIT = 0
_BLEND_TRANSLUCENT = 2
_CMOT_FLOAT3 = 2                            # ECustomMaterialOutputType

HALF = 50.0                                 # half size of the engine Cube

# Per axis: d = pixels from this pixel to the face's edge, w = outline width,
# px = face size in pixels. The axis the face points along is constant on it
# (fwidth 0), so it is skipped via the normal.
EDGE = '''
float3 fw = max(fwidth(P), 1e-5);
float3 skip = step(0.5, abs(N));
float3 d = (HALF - abs(P)) / fw;
float3 w = min(Px, 0.3 * HALF / fw);
float3 t = max(saturate(d - w + 0.5), skip);
float outlined = min(t.x, min(t.y, t.z));

float3 px = 2.0 * HALF / fw * (1.0 - skip);
float longest = max(px.x, max(px.y, px.z));
float3 thin = px + skip * 1e6;
float narrow = min(thin.x, min(thin.y, thin.z));
float along = dot((HALF + P) / fw, step(longest - 1e-3, px));
float dashed = step(0.5, frac(along / (2.0 * Dash)));

return lerp(Edge, Core, lerp(dashed, outlined, saturate(narrow - 4.0)));
'''.replace('HALF', repr(HALF))

DEFAULTS = dict(OutlinePixels=1.5, DashPixels=4.0, Emissive=1.0, Opacity=1.0)
COLORS = dict(Color=(1.0, 1.0, 1.0), OutlineColor=(0.0, 0.0, 0.0))


def build():
    import unreal_engine as ue
    from unreal_engine import FLinearColor
    from unreal_engine.classes import (
        Material, MaterialFactoryNew, MaterialExpressionCustom,
        MaterialExpressionMultiply, MaterialExpressionPreSkinnedNormal,
        MaterialExpressionPreSkinnedPosition, MaterialExpressionScalarParameter,
        MaterialExpressionVectorParameter, MaterialExpressionVertexInterpolator,
    )
    from unreal_engine.structs import (
        ColorMaterialInput, CustomInput, ExpressionInput, ScalarMaterialInput,
    )

    name = PATH.split('/')[-1]
    try:
        mat = ue.load_object(Material, f'{PATH}.{name}')
    except Exception:
        mat = None
    if mat is None:
        mat = MaterialFactoryNew().factory_create_new(PATH)
    mat.modify()
    nodes = []

    def node(cls, x, y, **inputs):
        n = cls('', mat)
        n.MaterialExpressionEditorX = x
        n.MaterialExpressionEditorY = y
        for k, e in inputs.items():
            setattr(n, k, ExpressionInput(Expression=e))
        nodes.append(n)
        return n

    p = {}
    for i, (param, value) in enumerate(DEFAULTS.items()):
        p[param] = node(MaterialExpressionScalarParameter, -900, 200 + 100 * i)
        p[param].ParameterName = param
        p[param].DefaultValue = value
    for i, (param, rgb) in enumerate(COLORS.items()):
        p[param] = node(MaterialExpressionVectorParameter, -900, -150 + 150 * i)
        p[param].ParameterName = param
        p[param].DefaultValue = FLinearColor(*rgb, 1.0)

    pos = node(MaterialExpressionPreSkinnedPosition, -1150, -450)
    pos = node(MaterialExpressionVertexInterpolator, -900, -450, Input=pos)
    nrm = node(MaterialExpressionPreSkinnedNormal, -1150, -300)
    nrm = node(MaterialExpressionVertexInterpolator, -900, -300, Input=nrm)

    edge = node(MaterialExpressionCustom, -550, -200)
    edge.Description = 'Outline'
    edge.Code = EDGE
    edge.OutputType = _CMOT_FLOAT3
    inputs = dict(P=pos, N=nrm, Px=p['OutlinePixels'], Dash=p['DashPixels'],
                  Core=p['Color'], Edge=p['OutlineColor'])
    edge.Inputs = [CustomInput(InputName=k, Input=ExpressionInput(Expression=e))
                   for k, e in inputs.items()]
    if len(edge.Inputs) != len(inputs):
        raise RuntimeError('build_cursor_material: the inputs of Outline did '
                           'not take; add them by hand')
    glow = node(MaterialExpressionMultiply, -250, -100, A=edge, B=p['Emissive'])

    mat.Expressions = nodes
    mat.EmissiveColor = ColorMaterialInput(Expression=glow)
    mat.Opacity = ScalarMaterialInput(Expression=p['Opacity'])
    mat.BlendMode = _BLEND_TRANSLUCENT
    try:
        mat.ShadingModel = _MSM_UNLIT
    except Exception as e:
        ue.log_warning(f'build_cursor_material: could not set ShadingModel ({e}); '
                       f'set Shading Model = Unlit on {name} by hand')
    mat.TwoSided = True

    mat.post_edit_change()
    mat.save_package()
    ue.log(f'build_cursor_material: saved {PATH}')
    return mat
