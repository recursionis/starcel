"""
ue_math - plotting, geometric algebra and spreadsheets

    ue_math_plotter      2D / 3D / nD plots (create_plotter)
    ue_math_core         sampling and geometry behind it
    ue_math_color        colour maps and colour functions
    plot_color_controls  change plot colours live
    plot_interact        rotate, zoom and move around in plots
    plot_grab            the mouse for that (the wheel: plot_scroll)
    plot_tooltip         what is under the mouse, as a Text3D next to it
    ga_graph             ganja.js style graphs of kingdon multivectors, with examples
    nd_table             n-dimensional spreadsheets (Table, UnrealTableRenderer)
    manim_render         plays manim scenes in the world (package, see there)
    kingdon_fix          makes mv.e13 = x work, see there
    *_examples, test_*   examples and tests

Import from the submodules, always through the package:
    from ue_math.ue_math_plotter import create_plotter
A bare "import ue_math_plotter" would load a second copy with its own state.

Kept free of imports, so that using one part doesn't load the others.
"""
