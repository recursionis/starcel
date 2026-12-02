"""
build_anim.py - makes Content/Models/marcus/ABP_marcus (editor only)

The animation blueprint body.py plays Marcus's clips through: they cross-fade
in its DefaultSlot over his Idle loop. After the slot, four Transform (Modify)
Bone nodes turn his head and eyes, on top of whatever clip plays. Each adds a
rotation in component space (the mesh's own space, where he looks along +Y),
read from a variable body.py sets every frame:

    HeadTurn    Head
    EyeTurn     LeftEye, RightEye (the eyes), LeftEye2, RightEye2 (their pupils)

With an editor open, from its Python console:
    import importlib, marcus_ai.build_anim as b; importlib.reload(b); b.build()
It replaces the asset, so close anything that uses it first.
"""

import unreal_engine as ue

PATH = '/Game/Models/marcus/ABP_marcus'
SKELETON = '/Game/Models/marcus/SKEL_marcus_neon.SKEL_marcus_neon'
IDLE = '/Game/Models/marcus/animations/neon_mo_Idle.neon_mo_Idle'
BONES = [('Head', 'HeadTurn'), ('LeftEye', 'EyeTurn'), ('RightEye', 'EyeTurn'),
         ('LeftEye2', 'EyeTurn'), ('RightEye2', 'EyeTurn')]
VARIABLES = ('HeadTurn', 'EyeTurn')
ADDITIVE, IGNORE = 2, 0         # EBoneModificationMode
COMPONENT_SPACE = 1             # EBoneControlSpace


def _pin(node, name):
    pin = node.node_find_pin(name)
    if pin is None:
        raise RuntimeError(f'build_anim: {node.get_name()} has no pin {name}, only '
                           f'{[p.name for p in node.node_pins()]}')
    return pin


def _output(node):
    """The pose a node puts out."""
    pins = [p for p in node.node_pins() if p.direction == 1]     # EGPD_Output
    if len(pins) != 1:
        raise RuntimeError(f'build_anim: {node.get_name()} has outputs '
                           f'{[p.name for p in pins]}')
    return pins[0]


def build():
    from unreal_engine.classes import (
        AnimBlueprintFactory, AnimGraphNode_ComponentToLocalSpace, AnimGraphNode_LocalToComponentSpace,
        AnimGraphNode_ModifyBone, AnimGraphNode_SequencePlayer, AnimGraphNode_Slot,
        AnimInstance, AnimSequence, EditorAssetLibrary, Skeleton)
    from unreal_engine.structs import BoneReference, EdGraphPinType

    if EditorAssetLibrary.DoesAssetExist(PATH):
        if not EditorAssetLibrary.DeleteAsset(PATH):
            raise RuntimeError(f'build_anim: could not delete {PATH}; is it open somewhere?')
    factory = AnimBlueprintFactory()
    factory.TargetSkeleton = ue.load_object(Skeleton, SKELETON)
    factory.ParentClass = AnimInstance
    bp = factory.factory_create_new(PATH)

    rotator = ue.find_object('Rotator')
    for name in VARIABLES:
        ue.blueprint_add_member_variable(
            bp, name, EdGraphPinType(PinCategory='struct', PinSubCategoryObject=rotator))
    ue.compile_blueprint(bp)

    graph = [g for g in bp.FunctionGraphs if g.get_name() == 'AnimGraph'][0]
    root = graph.Nodes[0]

    idle = graph.graph_add_node(AnimGraphNode_SequencePlayer, -1600, 0)
    node = idle.Node
    node.set_field('Sequence', ue.load_object(AnimSequence, IDLE))
    slot = graph.graph_add_node(AnimGraphNode_Slot, -1300, 0)
    to_component = graph.graph_add_node(AnimGraphNode_LocalToComponentSpace, -1050, 0)
    chain = [(slot, 'Source'), (to_component, 'LocalPose')]
    for i, (bone, variable) in enumerate(BONES):
        modify = graph.graph_add_node(AnimGraphNode_ModifyBone, -800 + 260 * i, 0)
        # modify.Node is the node's own struct: set its fields, never assign it
        # (that, or node_reconstruct(), loses them)
        node = modify.Node
        node.set_field('BoneToModify', BoneReference(BoneName=bone))
        node.set_field('RotationMode', ADDITIVE)
        node.set_field('RotationSpace', COMPONENT_SPACE)
        node.set_field('TranslationMode', IGNORE)
        node.set_field('ScaleMode', IGNORE)
        if modify.Node.get_field('BoneToModify').get_field('BoneName') != bone:
            raise RuntimeError(f'build_anim: could not set the bone of {modify.get_name()}')
        get = graph.graph_add_node_variable_get(variable, None, -800 + 260 * i, 250)
        _pin(get, variable).make_link_to(_pin(modify, 'Rotation'))
        chain.append((modify, 'ComponentPose'))
    to_local = graph.graph_add_node(AnimGraphNode_ComponentToLocalSpace, 600, 0)
    chain.append((to_local, 'ComponentPose'))

    _output(idle).make_link_to(_pin(slot, 'Source'))
    for (a, _), (b, into) in zip(chain, chain[1:]):
        _output(a).make_link_to(_pin(b, into))
    _output(to_local).make_link_to(_pin(root, 'Result'))

    ue.compile_blueprint(bp)
    if bp.Status != 3:                  # BS_UpToDate
        raise RuntimeError(f'build_anim: {PATH} did not compile (status {bp.Status})')
    if not EditorAssetLibrary.SaveLoadedAsset(bp, False):
        raise RuntimeError(f'build_anim: could not save {PATH}')
    ue.log(f'build_anim: built and saved {PATH}')
    return bp
