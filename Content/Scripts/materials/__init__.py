"""
materials - editor-only scripts that build the /Game/Materials assets

Run one in the editor, e.g.
    import materials.build_plot_materials as b; b.build()

    build_cursor_material   M_CursorContrast (actors.pyactor_cursor)
    build_hacker_material   HackerMap glow materials (maps.hacker_map)
    build_rice_material     M_RiceIcon (maps.rice_bowl)
    build_water_material    M_MovingWater (maps.watermap)
    build_plot_materials    M_PlotColor and friends (ue_math plots)
    build_zoom_materials    materials of actors.pyactor_zoom_plot
    build_rings_material    M_ManimRings (ue_math.manim_render)
"""
