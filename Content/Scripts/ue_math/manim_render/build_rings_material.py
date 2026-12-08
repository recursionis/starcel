"""
build_rings_material.py - builds /Game/Materials/M_ManimRings (editor only),
the material that bends and colours the mesh of a PowerRings (see rings.py)
on the GPU.

Graph
    Pos      = PreSkinnedPosition: where rings.ring_mesh() put the vertex
    Moved    = Custom WARP (Pos, N, Unit, Rings, Radius, Scale, Shift, Turn,
               Limit, HalfWidth): how far the vertex goes, in the mesh's own space
    WorldPositionOffset = Moved, turned and scaled Local -> World
    Here     = VertexInterpolator(Pos + Moved): each pixel in the mesh's space
    Opacity  = Opacity * Custom CLIP (Here, X0, Y0, X1, Y1): 0 out of the box
    Emissive = VertexInterpolator(Custom COLOR (Pos, Unit, Rings, Radius,
               Scale, HueOffset, HuePerUnit, Saturation, Lightness)) * Emissive
    unlit, translucent, two-sided

Its scalar parameters are actors.RING_PARAMS, which stage.Rings sets every
frame that they change, and Emissive (1). WARP and COLOR are rings.warp() and
rings.colors() in HLSL: change one, change the other.

Run once in the editor (not during Play), from the Python console:
    import ue_math.manim_render.build_rings_material as b; b.build()
Running it again rebuilds the graph in place. Until then stage.Rings shows the
rings unbent (plain circles) and logs a warning.
"""

PATH = '/Game/Materials/M_ManimRings'

_MSM_UNLIT = 0
_BLEND_TRANSLUCENT = 2
_CMOT_FLOAT1, _CMOT_FLOAT3 = 0, 2           # ECustomMaterialOutputType
_SOURCE_LOCAL, _TO_WORLD = 1, 2             # EMaterialVectorCoordTransform(Source)

# The mesh's own space is Unreal's: (y, z) / 100 are manim's (x, y), see
# geometry.py. m is in manim units, z, r and w in units of the plane.
DECODE = '''
float2 m = Pos.yz / 100.0;
float2 z = m / Unit;
float rho = length(z);
float gap = Radius / Rings;
float r0 = clamp(round(rho / gap), 1.0, Rings) * gap;
float r = r0 * Scale;
'''

WARP = DECODE + '''
float side = rho >= r0 ? 1.0 : -1.0;
float t = atan2(z.y, z.x);
float c = cos(t);
float s = sin(t);
float rn = pow(abs(r), Power);
float ca = cos(Power * t);
float sa = sin(Power * t);
float2 w = float2(r * c - rn * sa, r * s + rn * ca - Shift);
float2 d = float2(-r * s - Power * rn * ca, r * c - Power * rn * sa);
float ct = cos(Turn);
float st = sin(Turn);
w = float2(w.x * ct + w.y * st, w.y * ct - w.x * st);
d = float2(d.x * ct + d.y * st, d.y * ct - d.x * st);
float lw = length(w);
if (lw > Limit) w *= Limit / lw;
float dl = length(d);
float2 across = dl > 1e-6 ? float2(-d.y, d.x) / dl : float2(0.0, 0.0);
float2 moved = w * Unit + side * HalfWidth * across - m;
return float3(0.0, moved.x * 100.0, moved.y * 100.0);
'''

# HSL -> sRGB as manim's Color(hsl=...), then linear for Unreal
COLOR = DECODE + '''
float h = frac(HueOffset + HuePerUnit * r);
float3 pure = clamp(abs(fmod(h * 6.0 + float3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0);
float3 srgb = Lightness + Saturation * (pure - 0.5) * (1.0 - abs(2.0 * Lightness - 1.0));
return lerp(srgb / 12.92, pow(max((srgb + 0.055) / 1.055, 0.0), 2.4), step(0.04045, srgb));
'''

CLIP = '''
float2 m = Here.yz / 100.0;
return (m.x >= X0 && m.x <= X1 && m.y >= Y0 && m.y <= Y1) ? 1.0 : 0.0;
'''

DEFAULTS = dict(N=0.0, Unit=1.0, Rings=1.0, Radius=1.0, Scale=1.0, Shift=0.0, Turn=0.0,
                Limit=12.0,
                HalfWidth=0.01, Opacity=0.5, X0=-1e5, Y0=-1e5, X1=1e5, Y1=1e5,
                HueOffset=0.0, HuePerUnit=-1.0, Saturation=0.6, Lightness=0.62,
                Emissive=1.0)


def build():
    import unreal_engine as ue
    from unreal_engine.classes import (
        Material, MaterialFactoryNew, MaterialExpressionAdd,
        MaterialExpressionCustom, MaterialExpressionMultiply,
        MaterialExpressionPreSkinnedPosition, MaterialExpressionScalarParameter,
        MaterialExpressionTransform, MaterialExpressionVertexInterpolator,
    )
    from unreal_engine.structs import (
        ColorMaterialInput, CustomInput, ExpressionInput, ScalarMaterialInput,
        VectorMaterialInput,
    )
    from ue_math.manim_render.actors import RING_PARAMS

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

    def custom(description, code, output, x, y, **inputs):
        n = node(MaterialExpressionCustom, x, y)
        n.Description = description
        n.Code = code
        n.OutputType = output
        n.Inputs = [CustomInput(InputName=k, Input=ExpressionInput(Expression=e))
                    for k, e in inputs.items()]
        if len(n.Inputs) != len(inputs):
            raise RuntimeError(f'build_rings_material: the inputs of {description} '
                               'did not take; add them by hand')
        return n

    p = {}
    for i, param in enumerate(RING_PARAMS + ('Emissive',)):
        p[param] = node(MaterialExpressionScalarParameter, -1500, -700 + 90 * i)
        p[param].ParameterName = param
        p[param].DefaultValue = DEFAULTS[param]
    shape = {k: p[k] for k in ('Unit', 'Rings', 'Radius', 'Scale')}

    pos = node(MaterialExpressionPreSkinnedPosition, -1150, -850)
    moved = custom('Warp', WARP, _CMOT_FLOAT3, -900, -600, Pos=pos, Power=p['N'],
                   Shift=p['Shift'], Turn=p['Turn'], Limit=p['Limit'],
                   HalfWidth=p['HalfWidth'], **shape)
    offset = node(MaterialExpressionTransform, -550, -600, Input=moved)
    offset.TransformSourceType = _SOURCE_LOCAL
    offset.TransformType = _TO_WORLD

    here = node(MaterialExpressionAdd, -900, -150, A=pos, B=moved)
    here = node(MaterialExpressionVertexInterpolator, -750, -150, Input=here)
    inside = custom('Clip', CLIP, _CMOT_FLOAT1, -550, -100, Here=here,
                    **{k: p[k] for k in ('X0', 'Y0', 'X1', 'Y1')})
    alpha = node(MaterialExpressionMultiply, -250, -100, A=inside, B=p['Opacity'])

    color = custom('Color', COLOR, _CMOT_FLOAT3, -900, 300, Pos=pos, **shape,
                   **{k: p[k] for k in ('HueOffset', 'HuePerUnit', 'Saturation',
                                        'Lightness')})
    color = node(MaterialExpressionVertexInterpolator, -650, 300, Input=color)
    glow = node(MaterialExpressionMultiply, -250, 300, A=color, B=p['Emissive'])

    mat.Expressions = nodes
    mat.EmissiveColor = ColorMaterialInput(Expression=glow)
    mat.Opacity = ScalarMaterialInput(Expression=alpha)
    mat.WorldPositionOffset = VectorMaterialInput(Expression=offset)
    mat.BlendMode = _BLEND_TRANSLUCENT
    try:
        mat.ShadingModel = _MSM_UNLIT
    except Exception as e:
        ue.log_warning(f'build_rings_material: could not set ShadingModel ({e}); '
                       f'set Shading Model = Unlit on {name} by hand')
    mat.TwoSided = True

    mat.post_edit_change()
    mat.save_package()
    ue.log(f'build_rings_material: saved {PATH}')
    return mat
