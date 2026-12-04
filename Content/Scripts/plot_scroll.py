"""
plot_scroll.py - sends the mouse wheel to the plot being pointed at

    register(target) / unregister(target)
    scroll(steps)       one wheel notch (+1 up, -1 down). Returns whether a
                        target took it.

A target has
    hit(origin, direction) -> (distance, info) or None
    on_scroll(info, steps)
    uobject             its actor; hits on it don't count as being in the way,
                        nor on others if owns(actor)

Nothing is bound here: a key binding consumes the key, so a second one for the
wheel would take Ctrl / Shift / Alt + wheel away from the pawns. Whoever has the
wheel (the pawns, HackerMap) calls scroll() when it has no other use for it.
"""

_targets = []


def register(target):
    if target not in _targets:
        _targets.append(target)


def unregister(target):
    if target in _targets:
        _targets.remove(target)


def pointer_ray(pc):
    """(origin, direction) under the cursor, or where the camera looks while
    the cursor is hidden."""
    if pc.bShowMouseCursor:
        ok, origin, direction = pc.DeprojectMousePositionToWorld()
        return (origin, direction) if ok else None
    from unreal_engine.classes import KismetMathLibrary
    cam = pc.PlayerCameraManager
    return (cam.GetCameraLocation(),
            KismetMathLibrary.GetForwardVector(cam.GetCameraRotation()))


def _blocked(target, pc, origin, direction, distance):
    """Is something between the camera and the target?"""
    from unreal_engine import FVector
    from unreal_engine.enums import ECollisionChannel
    d = distance - 1.0
    if d <= 0.0:
        return False
    hit = target.uobject.line_trace_single_by_channel(
        origin, FVector(origin.x + direction.x * d, origin.y + direction.y * d,
                        origin.z + direction.z * d),
        ECollisionChannel.ECC_Visibility)
    if hit is None or hit.actor is None:
        return False
    if hit.actor in (target.uobject, pc.get_controlled_pawn()):
        return False
    return not (hasattr(target, 'owns') and target.owns(hit.actor))


def table_wheel(steps):
    """Offer a wheel notch to a table's cell selection first (it selects
    into the layers while cells are being selected). True when taken; the
    caller then does nothing else with it."""
    import sys
    sheets = sys.modules.get('ue_math.nd_table.sheet_selection')
    if sheets is None:
        return False
    try:
        return bool(sheets.wheel(steps))
    except Exception as e:
        print(f'plot_scroll: cell selection wheel: {e}')
        return False


def scroll(steps, pc=None):
    live = []
    for t in list(_targets):
        try:
            ok = t.grab_valid()
        except Exception:
            ok = False
        if ok:
            live.append(t)
        else:
            unregister(t)               # its world is gone
    if not live:
        return False
    try:
        pc = pc or live[0].uobject.get_player_controller()
        ray = pointer_ray(pc)
        if ray is None:
            return False
        found = []
        for t in live:
            h = t.hit(*ray)
            if h is not None:
                found.append((h[0], h[1], t))
        if not found:
            return False
        distance, info, target = min(found, key=lambda f: f[0])
        if _blocked(target, pc, ray[0], ray[1], distance):
            return False
        target.on_scroll(info, steps)
        return True
    except Exception as e:
        print(f'plot_scroll: {e}')
        return False
