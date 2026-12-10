"""
build_zoom_materials.py - builds the materials of actors.pyactor_zoom_plot
(editor only):

    /Game/Materials/M_ZoomMandelbrot
        Computes the set. Only drawn into render targets, with
        DrawMaterialToRenderTarget. Writes values, not colours:
            R  smoothed iteration count * G
            G  share of the pixel that is outside the set
    /Game/Materials/M_PlotImage
        Unlit. An image of MathPlotter (heatmap, domain_color) while zoomed.
    /Game/Materials/M_ZoomDisplay
        Unlit. Shows such a target on a plane, coloured through a 1D palette.
        Front and Back say where the view lies in each image.

Run once in the editor (not during Play), from the Python console:
    import materials.build_zoom_materials as b; b.build()
Running it again rebuilds the graphs in place.
"""

import unreal_engine as ue
from unreal_engine import FLinearColor

MANDELBROT = '/Game/Materials/M_ZoomMandelbrot'
DISPLAY = '/Game/Materials/M_ZoomDisplay'
IMAGE = '/Game/Materials/M_PlotImage'
DEFAULT_TEXTURE = '/Engine/EngineResources/DefaultTexture.DefaultTexture'

_UNLIT = 0              # EMaterialShadingModel
_FLOAT3 = 2             # ECustomMaterialOutputType

# View = (centre x, centre y, width, height). Image.x = pixels, Image.y =
# samples per pixel and axis, Image.z = iterations. UV.y runs downwards.
_MANDELBROT_CODE = '''
int samples = (int)Image.y;
int limit = (int)Image.z;
float2 acc = 0;
[loop] for (int s = 0; s < samples * samples; s++)
{
    float2 jitter = (float2(s % samples, s / samples) + 0.5) / samples - 0.5;
    float2 p = UV + jitter / Image.x - 0.5;
    float2 c = View.xy + float2(p.x, -p.y) * View.zw;

    // inside the main cardioid or the period 2 bulb: no need to iterate
    float xq = c.x - 0.25, yy = c.y * c.y;
    float q = xq * xq + yy;
    if (q * (q + xq) <= 0.25 * yy
        || (c.x + 1) * (c.x + 1) + yy <= 0.0625)
        continue;

    float2 z = 0;
    float r2 = 0;
    int n = 0;
    [loop] for (; n < limit && r2 <= 65536.0; n++)
    {
        z = float2(z.x * z.x - z.y * z.y, 2 * z.x * z.y) + c;
        r2 = dot(z, z);
    }
    if (r2 > 65536.0)
        acc += float2(max(n - log2(0.5 * log2(r2)), 0), 1);
}
return float3(acc / (samples * samples), 0);
'''

# Front, Back = (scale, du, dv, pixels); Palette = (offset, 1 / period)
_DISPLAY_CODE = '''
float2 d = UV - 0.5;
float2 a = d * Front.x + 0.5 + float2(Front.y, -Front.z);
float2 b = d * Back.x + 0.5 + float2(Back.y, -Back.z);
float2 va = Texture2DSampleLevel(FrontTex, FrontTexSampler,
    clamp(a, 0.5 / Front.w, 1 - 0.5 / Front.w), 0).rg;
float2 vb = Texture2DSampleLevel(BackTex, BackTexSampler,
    clamp(b, 0.5 / Back.w, 1 - 0.5 / Back.w), 0).rg;
float2 e = abs(a - 0.5);
float2 val = max(e.x, e.y) <= 0.5 ? va : vb;
float outside = saturate(val.y);
float t = (val.x / max(val.y, 1e-4) + Palette.x) * Palette.y;
float3 col = Texture2DSampleLevel(PaletteTex, PaletteTexSampler,
    float2(frac(t), 0.5), 0).rgb;
return lerp(Interior, col, outside);
'''


# Texels sit on the samples: the edge is the centre of the outer texels
_IMAGE_CODE = '''
float2 h = 0.5 / Size.xy;
return Texture2DSampleLevel(Tex, TexSampler, lerp(h, 1 - h, UV), 0).rgb;
'''


class _Graph:
    def __init__(self, path):
        from unreal_engine.classes import Material, MaterialFactoryNew
        name = path.split('/')[-1]
        self.path = path
        try:
            self.mat = ue.load_object(Material, f'{path}.{name}')
        except Exception:
            self.mat = None
        if self.mat is None:
            self.mat = MaterialFactoryNew().factory_create_new(path)
        self.mat.modify()
        self.nodes = []

    def node(self, cls):
        n = cls('', self.mat)
        n.MaterialExpressionEditorX = -700
        n.MaterialExpressionEditorY = 160 * len(self.nodes) - 300
        self.nodes.append(n)
        return n

    def uv(self):
        from unreal_engine.classes import MaterialExpressionTextureCoordinate
        return self._input(self.node(MaterialExpressionTextureCoordinate))

    def vector(self, name, value, alpha=False):
        """RGB of a parameter, or all of it as an append of RGB and A."""
        from unreal_engine.classes import (
            MaterialExpressionAppendVector, MaterialExpressionVectorParameter)
        n = self.node(MaterialExpressionVectorParameter)
        n.ParameterName = name
        n.DefaultValue = FLinearColor(*value)
        rgb = self._input(n, Mask=1, MaskR=1, MaskG=1, MaskB=1)
        if not alpha:
            return rgb
        both = self.node(MaterialExpressionAppendVector)
        both.A = rgb
        both.B = self._input(n, OutputIndex=4, Mask=1, MaskA=1)
        return self._input(both)

    def texture(self, name):
        from unreal_engine.classes import (
            MaterialExpressionTextureObjectParameter, Texture2D)
        n = self.node(MaterialExpressionTextureObjectParameter)
        n.ParameterName = name
        n.Texture = ue.load_object(Texture2D, DEFAULT_TEXTURE)
        return self._input(n)

    @staticmethod
    def _input(node, **kw):
        from unreal_engine.structs import ExpressionInput
        return ExpressionInput(Expression=node, **kw)

    def finish(self, code, inputs):
        """The emissive colour is the custom HLSL *code* of *inputs*."""
        from unreal_engine.classes import MaterialExpressionCustom
        from unreal_engine.structs import ColorMaterialInput, CustomInput
        n = self.node(MaterialExpressionCustom)
        n.MaterialExpressionEditorX = -300
        n.MaterialExpressionEditorY = 0
        n.Code = code
        n.OutputType = _FLOAT3
        n.Inputs = [CustomInput(InputName=k, Input=v) for k, v in inputs.items()]
        self.mat.Expressions = self.nodes
        self.mat.ShadingModel = _UNLIT
        self.mat.TwoSided = True
        self.mat.EmissiveColor = ColorMaterialInput(Expression=n)
        self.mat.post_edit_change()
        self.mat.save_package()
        ue.log(f'build_zoom_materials: saved {self.path}')
        return self.mat


def build_mandelbrot():
    g = _Graph(MANDELBROT)
    return g.finish(_MANDELBROT_CODE, {
        'UV': g.uv(),
        'View': g.vector('View', (-0.7, 0.0, 3.0, 3.0), alpha=True),
        'Image': g.vector('Image', (512.0, 1.0, 200.0, 0.0)),
    })


def build_display():
    g = _Graph(DISPLAY)
    return g.finish(_DISPLAY_CODE, {
        'UV': g.uv(),
        'Front': g.vector('Front', (1.0, 0.0, 0.0, 512.0), alpha=True),
        'Back': g.vector('Back', (1.0, 0.0, 0.0, 512.0), alpha=True),
        'Palette': g.vector('Palette', (100.0, 1 / 60, 0.0, 0.0)),
        'Interior': g.vector('Interior', (0.0, 0.0, 0.0, 1.0)),
        'FrontTex': g.texture('FrontTex'),
        'BackTex': g.texture('BackTex'),
        'PaletteTex': g.texture('PaletteTex'),
    })


def build_image():
    g = _Graph(IMAGE)
    return g.finish(_IMAGE_CODE, {
        'UV': g.uv(),
        'Size': g.vector('Size', (64.0, 64.0, 0.0, 0.0)),
        'Tex': g.texture('Texture'),
    })


def build():
    return build_mandelbrot(), build_display(), build_image()
