r"""
latex - LaTeX as solid 3D characters, without a LaTeX installation

    from ue_spawn import spawn_latex
    spawn_latex(r'\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}')

    parse     LaTeX source -> tree of Nodes. Never fails: what it can't read it
              reports in errors and shows in red
    layout    tree -> Box, with TeX's rules and font dimensions
    fonts     glyph outlines (Computer Modern and STIX, shipped with matplotlib)
    mesh      outlines -> bevelled, extruded triangles
    client    meshes -> Unreal. Nothing else here imports it

Lengths are in em (the size of the font), x to the right and y up.
"""


def typeset(source, color=(1.0, 1.0, 1.0)):
    """(Box, errors) of LaTeX source. color: linear RGB."""
    from ue_math.latex.layout import layout
    from ue_math.latex.parse import parse
    tree, errors = parse(source)
    return layout(tree, color), errors
