"""
manim_render - Starcel as a renderer for manim (manimgl, 3b1b's version)

    compat      makes manimgl 1.6.1 work with current numpy, and without LaTeX
    actors      mobjects -> cylinders, splines, spheres, cones, letters ...
    geometry    meshes for what has no simple actor
    recorder    a manim Camera that records frames instead of drawing them
    worker      runs scenes in an external Python (importing manim takes ~4 s)
    stage       in Unreal: the actors, and moving them
    client      in Unreal: starts the worker, plays what it records
    examples    scenes for the math tests (test_spawn.test_manim)

In Unreal:
    from ue_spawn import spawn_manim
    spawn_manim('LorenzAttractor')                        # from examples.py
    spawn_manim('MyScene', path='C:/scenes/mine.py')
    spawn_manim('MyScene', code='from manimlib import *\\nclass MyScene(Scene): ...')
Click the sphere next to the scene to play it.

Scenes are written for manimgl, not for the manim community edition:
ShowCreation, Tex and axes.get_graph rather than Create, MathTex and axes.plot.

Only compat, recorder, worker and examples import manim. This file imports
nothing, as in the rest of ue_math.
"""
