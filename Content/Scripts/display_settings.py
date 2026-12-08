"""
display_settings.py - how 3D text and tables look
=================================================

    display_settings.dark_mode = False   # black text and table walls

dark_mode   True: 3D text (BP_Cell, including the cells spawned with =) and
            table walls are white (M_WhiteUnlit), for dark backgrounds.
            False: black (M_BlackUnlit), the look BP_Cell has by itself.
            Changing it affects text and tables spawned after the change.

Change the default below to keep a choice across launches.
"""

import unreal_engine as ue

dark_mode = True

WHITE = '/Game/Materials/M_WhiteUnlit.M_WhiteUnlit'
BLACK = '/Game/Materials/M_BlackUnlit.M_BlackUnlit'

# Text3D's material UPROPERTYs and the glyph mesh slot each one fills
_TEXT_SLOTS = (('FrontMaterial', 0), ('BevelMaterial', 1),
               ('ExtrudeMaterial', 2), ('BackMaterial', 3))

_loaded = {}


def material_path(dark=None):
    """Path of the text / table wall material for *dark* (None: dark_mode)."""
    return WHITE if (dark_mode if dark is None else dark) else BLACK


def material(dark=None):
    """The text / table wall material (cached), or None if it won't load."""
    path = material_path(dark)
    mat = _loaded.get(path)
    if mat is None:
        from unreal_engine.classes import MaterialInterface
        try:
            mat = ue.load_object(MaterialInterface, path)
        except Exception as e:
            ue.log_warning(f'display_settings: could not load {path}: {e}')
            return None
        _loaded[path] = mat
    return mat


def paint_text(target, dark=None, component_name='Text3DComponent'):
    """Give a Text3D actor (or its Text3DComponent) the dark_mode material.

    Sets the Front/Bevel/Extrude/Back UPROPERTYs, which every later rebuild
    of the glyphs uses, and pushes the material onto the glyphs built so far
    (writing the UPROPERTY alone doesn't reach those). Cheapest when called
    before the text is set, while there are no glyphs yet."""
    if target is None:
        return
    mat = material(dark)
    if mat is None:
        return
    comp = target
    if not hasattr(comp, 'CharacterMeshes'):
        try:
            comp = target.get_actor_component(component_name)
        except Exception:
            comp = None
        if comp is None:
            return
    for prop, _ in _TEXT_SLOTS:
        try:
            setattr(comp, prop, mat)
        except Exception as e:
            ue.log_warning(f'display_settings: {prop} not set: {e}')
    try:
        glyphs = list(comp.CharacterMeshes or [])
    except Exception:
        glyphs = []
    for smc in glyphs:
        for _, slot in _TEXT_SLOTS:
            try:
                smc.set_material(slot, mat)
            except Exception:
                break       # stale glyph from a rebuild
