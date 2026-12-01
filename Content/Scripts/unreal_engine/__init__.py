# IDE stub. Unreal's own unreal_engine is built in and never loads this file.
# Outside Unreal, fail the way a missing module does: callers test ImportError.
from typing import TYPE_CHECKING
if not TYPE_CHECKING:
    raise ImportError('unreal_engine is only available inside Unreal')

# UE4.27 Constants Stub
# Class Flags (CLASS_*)
CLASS_NONE: int
CLASS_ABSTRACT: int
CLASS_DEFAULT_CONFIG: int
CLASS_CONFIG: int
CLASS_TRANSIENT: int
CLASS_OPTIONAL: int
CLASS_CONFIG_DO_NOT_CHECK_DEFAULTS: int

# Property Flags (CPF_*)
CPF_NONE: int
CPF_EDIT: int
CPF_CONSTPARM: int
CPF_BLUEPRINT_VISIBLE: int
CPF_EXPORT_OBJECT: int
CPF_BLUEPRINT_READ_ONLY: int
CPF_NET: int
CPF_EDIT_FIXED_SIZE: int
CPF_PARM: int
CPF_OUT_PARM: int
CPF_ZERO_CONSTRUCTOR: int
CPF_RETURN_PARM: int
CPF_DISABLE_EDIT_ON_TEMPLATE: int
CPF_NON_NULLABLE: int
CPF_TRANSIENT: int
CPF_CONFIG: int
CPF_REQUIRED_PARM: int
CPF_DISABLE_EDIT_ON_INSTANCE: int
CPF_EDIT_CONST: int
CPF_GLOBAL_CONFIG: int
CPF_INSTANCED_REFERENCE: int
CPF_EXPERIMENTAL_EXTERNAL_OBJECTS: int
CPF_DUPLICATE_TRANSIENT: int
CPF_SAVE_GAME: int
CPF_NO_CLEAR: int
CPF_VIRTUAL: int
CPF_REFERENCE_PARM: int
CPF_BLUEPRINT_ASSIGNABLE: int
CPF_DEPRECATED: int
CPF_IS_PLAIN_OLD_DATA: int
CPF_REP_SKIP: int
CPF_REP_NOTIFY: int
CPF_INTERP: int
CPF_NON_TRANSACTIONAL: int
CPF_EDITOR_ONLY: int
CPF_NO_DESTRUCTOR: int
CPF_AUTO_WEAK: int
CPF_CONTAINS_INSTANCED_REFERENCE: int
CPF_ASSET_REGISTRY_SEARCHABLE: int
CPF_SIMPLE_DISPLAY: int
CPF_ADVANCED_DISPLAY: int
CPF_PROTECTED: int
CPF_BLUEPRINT_CALLABLE: int
CPF_BLUEPRINT_AUTHORITY_ONLY: int
CPF_TEXT_EXPORT_TRANSIENT: int
CPF_NON_PIE_DUPLICATE_TRANSIENT: int
CPF_EXPOSE_ON_SPAWN: int
CPF_PERSISTENT_INSTANCE: int
CPF_UOBJECT_WRAPPER: int
CPF_HAS_GET_VALUE_TYPE_HASH: int
CPF_NATIVE_ACCESS_SPECIFIER_PUBLIC: int
CPF_NATIVE_ACCESS_SPECIFIER_PROTECTED: int
CPF_NATIVE_ACCESS_SPECIFIER_PRIVATE: int
CPF_SKIP_SERIALIZATION: int
CPF_TOBJECT_PTR: int
CPF_EXPERIMENTAL_OVERRIDABLE_LOGIC: int
CPF_EXPERIMENTAL_ALWAYS_OVERRIDEN: int
CPF_EXPERIMENTAL_NEVER_OVERRIDEN: int
CPF_ALLOW_SELF_REFERENCE: int

# Object Flags (RF_*)
RF_NO_FLAGS: int
RF_PUBLIC: int
RF_STANDALONE: int
RF_MARK_AS_NATIVE: int
RF_TRANSACTIONAL: int
RF_CLASS_DEFAULT_OBJECT: int
RF_ARCHETYPE_OBJECT: int
RF_TRANSIENT: int
RF_MARK_AS_ROOT_SET: int
RF_TAG_GARBAGE_TEMP: int
RF_NEED_INITIALIZATION: int
RF_NEED_LOAD: int
RF_KEEP_FOR_COOKER: int
RF_NEED_POST_LOAD: int
RF_NEED_POST_LOAD_SUBOBJECTS: int
RF_NEWER_VERSION_EXISTS: int
RF_BEGIN_DESTROYED: int
RF_FINISH_DESTROYED: int
RF_BEING_REGENERATED: int
RF_DEFAULT_SUB_OBJECT: int
RF_WAS_LOADED: int
RF_TEXT_EXPORT_TRANSIENT: int
RF_LOAD_COMPLETED: int
RF_INHERITABLE_COMPONENT_TEMPLATE: int
RF_DUPLICATE_TRANSIENT: int
RF_STRONG_REF_ON_FRAME: int
RF_DYNAMIC: int
RF_WILL_BE_LOADED: int
RF_HAS_EXTERNAL_PACKAGE: int
RF_ALL_FLAGS: int


# Freeform Methods
# Generated from built-in function add_asset_view_context_menu_extension using pystubgen

def add_asset_view_context_menu_extension(__unknown_params__):
    pass

# Generated from built-in function add_component_to_blueprint using pystubgen

def add_component_to_blueprint(__unknown_params__):
    pass

# Generated from built-in function add_level_to_world using pystubgen

def add_level_to_world(__unknown_params__):
    pass

# Generated from built-in function add_menu_bar_extension using pystubgen

def add_menu_bar_extension(__unknown_params__):
    pass

# Generated from built-in function add_menu_extension using pystubgen

def add_menu_extension(__unknown_params__):
    pass

# Generated from built-in function add_on_screen_debug_message using pystubgen

def add_on_screen_debug_message(__unknown_params__):
    pass

# Generated from built-in function add_ticker using pystubgen

def add_ticker(__unknown_params__):
    pass

# Generated from built-in function add_tool_bar_extension using pystubgen

def add_tool_bar_extension(__unknown_params__):
    pass

# Generated from built-in function all_classes using pystubgen

def all_classes(__unknown_params__):
    pass

# Generated from built-in function all_viewport_clients using pystubgen

def all_viewport_clients(__unknown_params__):
    pass

# Generated from built-in function all_worlds using pystubgen

def all_worlds(__unknown_params__):
    pass

# Generated from built-in function allow_actor_script_execution_in_editor using pystubgen

def allow_actor_script_execution_in_editor(__unknown_params__):
    pass

# Generated from built-in function begin_transaction using pystubgen

def begin_transaction(__unknown_params__):
    pass

# Generated from built-in function blueprint_add_event_dispatcher using pystubgen

def blueprint_add_event_dispatcher(__unknown_params__):
    pass

# Generated from built-in function blueprint_add_function using pystubgen

def blueprint_add_function(__unknown_params__):
    pass

# Generated from built-in function blueprint_add_member_variable using pystubgen

def blueprint_add_member_variable(__unknown_params__):
    pass

# Generated from built-in function blueprint_add_new_timeline using pystubgen

def blueprint_add_new_timeline(__unknown_params__):
    pass

# Generated from built-in function blueprint_add_ubergraph_page using pystubgen

def blueprint_add_ubergraph_page(__unknown_params__):
    pass

# Generated from built-in function blueprint_get_all_graphs using pystubgen

def blueprint_get_all_graphs(__unknown_params__):
    pass

# Generated from built-in function blueprint_mark_as_structurally_modified using pystubgen

def blueprint_mark_as_structurally_modified(__unknown_params__):
    pass

# Generated from built-in function blueprint_set_variable_visibility using pystubgen

def blueprint_set_variable_visibility(__unknown_params__):
    pass

# Generated from built-in function cancel_transaction using pystubgen

def cancel_transaction(__unknown_params__):
    pass

# Generated from built-in function clipboard_copy using pystubgen

def clipboard_copy(__unknown_params__):
    pass

# Generated from built-in function clipboard_paste using pystubgen

def clipboard_paste(__unknown_params__):
    pass

# Generated from built-in function close_all_asset_editors using pystubgen

def close_all_asset_editors(__unknown_params__):
    pass

# Generated from built-in function close_editor_for_asset using pystubgen

def close_editor_for_asset(__unknown_params__):
    pass

# Generated from built-in function compile_blueprint using pystubgen

def compile_blueprint(__unknown_params__):
    pass

# Generated from built-in function compress_image_array using pystubgen

def compress_image_array(__unknown_params__):
    pass

# Generated from built-in function console_exec using pystubgen

def console_exec(__unknown_params__):
    pass

# Generated from built-in function convert_relative_path_to_full using pystubgen

def convert_relative_path_to_full(__unknown_params__):
    pass

# Generated from built-in function copy_properties_for_unrelated_objects using pystubgen

def copy_properties_for_unrelated_objects(__unknown_params__):
    pass

# Generated from built-in function create_and_dispatch_when_ready using pystubgen

def create_and_dispatch_when_ready(__unknown_params__):
    pass

# Generated from built-in function create_asset using pystubgen

def create_asset(__unknown_params__):
    pass

# Generated from built-in function create_blueprint using pystubgen

def create_blueprint(__unknown_params__):
    pass

# Generated from built-in function create_blueprint_from_actor using pystubgen

def create_blueprint_from_actor(__unknown_params__):
    pass

# Generated from built-in function create_checkerboard_texture using pystubgen

def create_checkerboard_texture(__unknown_params__):
    pass

# Generated from built-in function create_detail_view using pystubgen

def create_detail_view(__unknown_params__):
    pass

# Generated from built-in function create_material_instance using pystubgen

def create_material_instance(__unknown_params__):
    pass

# Generated from built-in function create_modal_save_asset_dialog using pystubgen

def create_modal_save_asset_dialog(__unknown_params__):
    pass

# Generated from built-in function create_new_graph using pystubgen

def create_new_graph(__unknown_params__):
    pass

# Generated from built-in function create_package using pystubgen

def create_package(__unknown_params__):
    pass

# Generated from built-in function create_property_view using pystubgen

def create_property_view(__unknown_params__):
    pass

# Generated from built-in function create_structure_detail_view using pystubgen

def create_structure_detail_view(__unknown_params__):
    pass

# Generated from built-in function create_texture using pystubgen

def create_texture(__unknown_params__):
    pass

# Generated from built-in function create_transient_texture using pystubgen

def create_transient_texture(__unknown_params__):
    pass

# Generated from built-in function create_transient_texture_render_target2d using pystubgen

def create_transient_texture_render_target2d(__unknown_params__):
    pass

# Generated from built-in function create_world using pystubgen

def create_world(__unknown_params__):
    pass

# Generated from built-in function create_wrapper_from_pyswidget using pystubgen

def create_wrapper_from_pyswidget(__unknown_params__):
    pass

# Generated from built-in function delete_asset using pystubgen

def delete_asset(__unknown_params__):
    pass

# Generated from built-in function delete_object using pystubgen

def delete_object(__unknown_params__):
    pass

# Generated from built-in function destroy_color_picker using pystubgen

def destroy_color_picker(__unknown_params__):
    pass

# Generated from built-in function duplicate_asset using pystubgen

def duplicate_asset(__unknown_params__):
    pass

# Generated from built-in function editor_command_build using pystubgen

def editor_command_build(__unknown_params__):
    pass

# Generated from built-in function editor_command_build_lighting using pystubgen

def editor_command_build_lighting(__unknown_params__):
    pass

# Generated from built-in function editor_command_save_all_levels using pystubgen

def editor_command_save_all_levels(__unknown_params__):
    pass

# Generated from built-in function editor_command_save_current_level using pystubgen

def editor_command_save_current_level(__unknown_params__):
    pass

# Generated from built-in function editor_deselect_actors using pystubgen

def editor_deselect_actors(__unknown_params__):
    pass

# Generated from built-in function editor_get_active_viewport_screenshot using pystubgen

def editor_get_active_viewport_screenshot(__unknown_params__):
    pass

# Generated from built-in function editor_get_active_viewport_size using pystubgen

def editor_get_active_viewport_size(__unknown_params__):
    pass

# Generated from built-in function editor_get_pie_viewport_screenshot using pystubgen

def editor_get_pie_viewport_screenshot(__unknown_params__):
    pass

# Generated from built-in function editor_get_pie_viewport_size using pystubgen

def editor_get_pie_viewport_size(__unknown_params__):
    pass

# Generated from built-in function editor_get_selected_actors using pystubgen

def editor_get_selected_actors(__unknown_params__):
    pass

# Generated from built-in function editor_on_asset_post_import using pystubgen

def editor_on_asset_post_import(__unknown_params__):
    pass

# Generated from built-in function editor_play using pystubgen

def editor_play(__unknown_params__):
    pass

# Generated from built-in function editor_play_in_viewport using pystubgen

def editor_play_in_viewport(__unknown_params__):
    pass

# Generated from built-in function editor_redo using pystubgen

def editor_redo(__unknown_params__):
    pass

# Generated from built-in function editor_save_all using pystubgen

def editor_save_all(__unknown_params__):
    pass

# Generated from built-in function editor_select_actor using pystubgen

def editor_select_actor(__unknown_params__):
    pass

# Generated from built-in function editor_set_camera_speed using pystubgen

def editor_set_camera_speed(__unknown_params__):
    pass

# Generated from built-in function editor_set_view_location using pystubgen

def editor_set_view_location(__unknown_params__):
    pass

# Generated from built-in function editor_set_view_mode using pystubgen

def editor_set_view_mode(__unknown_params__):
    pass

# Generated from built-in function editor_set_view_rotation using pystubgen

def editor_set_view_rotation(__unknown_params__):
    pass

# Generated from built-in function editor_take_high_res_screen_shots using pystubgen

def editor_take_high_res_screen_shots(__unknown_params__):
    pass

# Generated from built-in function editor_tick using pystubgen

def editor_tick(__unknown_params__):
    pass

# Generated from built-in function editor_undo using pystubgen

def editor_undo(__unknown_params__):
    pass

# Generated from built-in function end_transaction using pystubgen

def end_transaction(__unknown_params__):
    pass

# Generated from built-in function engine_tick using pystubgen

def engine_tick(__unknown_params__):
    pass

# Generated from built-in function exec using pystubgen

def exec(__unknown_params__):
    pass

# Generated from built-in function export_assets using pystubgen

def export_assets(__unknown_params__):
    pass

# Generated from built-in function find_asset using pystubgen

def find_asset(__unknown_params__):
    pass

# Generated from built-in function find_class using pystubgen

def find_class(__unknown_params__):
    pass

# Generated from built-in function find_editor_for_asset using pystubgen

def find_editor_for_asset(__unknown_params__):
    pass

# Generated from built-in function find_enum using pystubgen

def find_enum(__unknown_params__):
    pass

# Generated from built-in function find_icon_for_class using pystubgen

def find_icon_for_class(__unknown_params__):
    pass

# Generated from built-in function find_object using pystubgen

def find_object(__unknown_params__):
    pass

# Generated from built-in function find_plugin using pystubgen

def find_plugin(__unknown_params__):
    pass

# Generated from built-in function find_slate_style using pystubgen

def find_slate_style(__unknown_params__):
    pass

# Generated from built-in function find_struct using pystubgen

def find_struct(__unknown_params__):
    pass

# Generated from built-in function get_all_edited_assets using pystubgen

def get_all_edited_assets(__unknown_params__):
    pass

# Generated from built-in function get_asset using pystubgen

def get_asset(__unknown_params__):
    pass

# Generated from built-in function get_asset_dependencies using pystubgen

def get_asset_dependencies(__unknown_params__):
    pass

# Generated from built-in function get_asset_identifier_referencers using pystubgen

def get_asset_identifier_referencers(__unknown_params__):
    pass

# Generated from built-in function get_asset_referencers using pystubgen

def get_asset_referencers(__unknown_params__):
    pass

# Generated from built-in function get_assets using pystubgen

def get_assets(__unknown_params__):
    pass

# Generated from built-in function get_assets_by_class using pystubgen

def get_assets_by_class(__unknown_params__):
    pass

# Generated from built-in function get_assets_by_filter using pystubgen

def get_assets_by_filter(__unknown_params__):
    pass

# Generated from built-in function get_base_filename using pystubgen

def get_base_filename(__unknown_params__):
    pass

# Generated from built-in function get_blueprint_components using pystubgen

def get_blueprint_components(__unknown_params__):
    pass

# Generated from built-in function get_blueprint_hierarchy_from_class using pystubgen

def get_blueprint_hierarchy_from_class(__unknown_params__):
    pass

# Generated from built-in function get_content_dir using pystubgen

def get_content_dir(__unknown_params__):
    pass

# Generated from built-in function get_delta_time using pystubgen

def get_delta_time(__unknown_params__):
    pass

# Generated from built-in function get_discovered_plugins using pystubgen

def get_discovered_plugins(__unknown_params__):
    pass

# Generated from built-in function get_editor_pie_game_viewport_client using pystubgen

def get_editor_pie_game_viewport_client(__unknown_params__):
    pass

# Generated from built-in function get_editor_window using pystubgen

def get_editor_window(__unknown_params__):
    pass

# Generated from built-in function get_editor_world using pystubgen

def get_editor_world(__unknown_params__):
    pass

# Generated from built-in function get_enabled_plugins using pystubgen

def get_enabled_plugins(__unknown_params__):
    pass

# Generated from built-in function get_engine_defined_action_mappings using pystubgen

def get_engine_defined_action_mappings(__unknown_params__):
    pass

# Generated from built-in function get_forward_vector using pystubgen

def get_forward_vector(__unknown_params__):
    pass

# Generated from built-in function get_game_saved_dir using pystubgen

def get_game_saved_dir(__unknown_params__):
    pass

# Generated from built-in function get_game_user_developer_dir using pystubgen

def get_game_user_developer_dir(__unknown_params__):
    pass

# Generated from built-in function get_game_viewport_client using pystubgen

def get_game_viewport_client(__unknown_params__):
    pass

# Generated from built-in function get_game_viewport_size using pystubgen

def get_game_viewport_size(__unknown_params__):
    pass

# Generated from built-in function get_long_package_asset_name using pystubgen

def get_long_package_asset_name(__unknown_params__):
    pass

# Generated from built-in function get_long_package_path using pystubgen

def get_long_package_path(__unknown_params__):
    pass

# Generated from built-in function get_mutable_default using pystubgen

def get_mutable_default(__unknown_params__):
    pass

# Generated from built-in function get_or_create_package using pystubgen

def get_or_create_package(__unknown_params__):
    pass

# Generated from built-in function get_package_filename using pystubgen

def get_package_filename(__unknown_params__):
    pass

# Generated from built-in function get_path using pystubgen

def get_path(__unknown_params__):
    pass

# Generated from built-in function get_resolution using pystubgen

def get_resolution(__unknown_params__):
    pass

# Generated from built-in function get_right_vector using pystubgen

def get_right_vector(__unknown_params__):
    pass

# Generated from built-in function get_selected_assets using pystubgen

def get_selected_assets(__unknown_params__):
    pass

# Generated from built-in function get_swidget_from_wrapper using pystubgen

def get_swidget_from_wrapper(__unknown_params__):
    pass

# Generated from built-in function get_transaction_name using pystubgen

def get_transaction_name(__unknown_params__):
    pass

# Generated from built-in function get_transient_package using pystubgen

def get_transient_package(__unknown_params__):
    pass

# Generated from built-in function get_up_vector using pystubgen

def get_up_vector(__unknown_params__):
    pass

# Generated from built-in function get_viewport_screenshot using pystubgen

def get_viewport_screenshot(__unknown_params__):
    pass

# Generated from built-in function get_viewport_size using pystubgen

def get_viewport_size(__unknown_params__):
    pass

# Generated from built-in function guid_to_string using pystubgen

def guid_to_string(__unknown_params__):
    pass

# Generated from built-in function heightmap_expand using pystubgen

def heightmap_expand(__unknown_params__):
    pass

# Generated from built-in function heightmap_import using pystubgen

def heightmap_import(__unknown_params__):
    pass

# Generated from built-in function import_asset using pystubgen

def import_asset(__unknown_params__):
    pass

# Generated from built-in function in_editor_capture using pystubgen

def in_editor_capture(__unknown_params__):
    pass

# Generated from built-in function invoke_tab using pystubgen

def invoke_tab(__unknown_params__):
    pass

# Generated from built-in function is_loading_assets using pystubgen

def is_loading_assets(__unknown_params__):
    pass

# Generated from built-in function is_transaction_active using pystubgen

def is_transaction_active(__unknown_params__):
    pass

# Generated from built-in function load_class using pystubgen

def load_class(__unknown_params__):
    pass

# Generated from built-in function load_enum using pystubgen

def load_enum(__unknown_params__):
    pass

# Generated from built-in function load_object using pystubgen

def load_object(__unknown_params__):
    pass

# Generated from built-in function load_package using pystubgen

def load_package(__unknown_params__):
    pass

# Generated from built-in function load_struct using pystubgen

def load_struct(__unknown_params__):
    pass

# Generated from built-in function log using pystubgen

def log(__unknown_params__):
    pass

# Generated from built-in function log_error using pystubgen

def log_error(__unknown_params__):
    pass

# Generated from built-in function log_warning using pystubgen

def log_warning(__unknown_params__):
    pass

# Generated from built-in function message_dialog_open using pystubgen

def message_dialog_open(__unknown_params__):
    pass

# Generated from built-in function move_actor_to_level using pystubgen

def move_actor_to_level(__unknown_params__):
    pass

# Generated from built-in function move_selected_actors_to_level using pystubgen

def move_selected_actors_to_level(__unknown_params__):
    pass

# Generated from built-in function new_class using pystubgen

def new_class(__unknown_params__):
    pass

# Generated from built-in function new_guid using pystubgen

def new_guid(__unknown_params__):
    pass

# Generated from built-in function new_object using pystubgen

def new_object(__unknown_params__):
    pass

# Generated from built-in function object_path_to_package_name using pystubgen

def object_path_to_package_name(__unknown_params__):
    pass

# Generated from built-in function on_main_frame_creation_finished using pystubgen

def on_main_frame_creation_finished(__unknown_params__):
    pass

# Generated from built-in function open_color_picker using pystubgen

def open_color_picker(__unknown_params__):
    pass

# Generated from built-in function open_directory_dialog using pystubgen

def open_directory_dialog(__unknown_params__):
    pass

# Generated from built-in function open_editor_for_asset using pystubgen

def open_editor_for_asset(__unknown_params__):
    pass

# Generated from built-in function open_file_dialog using pystubgen

def open_file_dialog(__unknown_params__):
    pass

# Generated from built-in function open_font_dialog using pystubgen

def open_font_dialog(__unknown_params__):
    pass

# Generated from built-in function play_preview_sound using pystubgen

def play_preview_sound(__unknown_params__):
    pass

# Generated from built-in function play_sound using pystubgen

def play_sound(__unknown_params__):
    pass

# Generated from built-in function print_string using pystubgen

def print_string(__unknown_params__):
    pass

# Generated from built-in function py_exec using pystubgen

def py_exec(__unknown_params__):
    pass

# Generated from built-in function py_gc using pystubgen

def py_gc(__unknown_params__):
    pass

# Generated from built-in function redo_transaction using pystubgen

def redo_transaction(__unknown_params__):
    pass

# Generated from built-in function redraw_all_viewports using pystubgen

def redraw_all_viewports(__unknown_params__):
    pass

# Generated from built-in function register_nomad_tab_spawner using pystubgen

def register_nomad_tab_spawner(__unknown_params__):
    pass

# Generated from built-in function register_settings using pystubgen

def register_settings(__unknown_params__):
    pass

# Generated from built-in function reload_blueprint using pystubgen

def reload_blueprint(__unknown_params__):
    pass

# Generated from built-in function remove_component_from_blueprint using pystubgen

def remove_component_from_blueprint(__unknown_params__):
    pass

# Generated from built-in function remove_ticker using pystubgen

def remove_ticker(__unknown_params__):
    pass

# Generated from built-in function rename_asset using pystubgen

def rename_asset(__unknown_params__):
    pass

# Generated from built-in function replace_blueprint using pystubgen

def replace_blueprint(__unknown_params__):
    pass

# Generated from built-in function request_play_session using pystubgen

def request_play_session(__unknown_params__):
    pass

# Generated from built-in function reset_transaction using pystubgen

def reset_transaction(__unknown_params__):
    pass

# Generated from built-in function save_file_dialog using pystubgen

def save_file_dialog(__unknown_params__):
    pass

# Generated from built-in function set_brutal_finalize using pystubgen

def set_brutal_finalize(__unknown_params__):
    pass

# Generated from built-in function set_fbx_import_option using pystubgen

def set_fbx_import_option(__unknown_params__):
    pass

# Generated from built-in function set_random_seed using pystubgen

def set_random_seed(__unknown_params__):
    pass

# Generated from built-in function show_viewer using pystubgen

def show_viewer(__unknown_params__):
    pass

# Generated from built-in function shutdown using pystubgen

def shutdown(__unknown_params__):
    pass

# Generated from built-in function slate_tick using pystubgen

def slate_tick(__unknown_params__):
    pass

# Generated from built-in function string_to_guid using pystubgen

def string_to_guid(__unknown_params__):
    pass

# Generated from built-in function sync_browser_to_assets using pystubgen

def sync_browser_to_assets(__unknown_params__):
    pass

# Generated from built-in function tick_rendering_tickables using pystubgen

def tick_rendering_tickables(__unknown_params__):
    pass

# Generated from built-in function tobject_iterator using pystubgen

def tobject_iterator(__unknown_params__):
    pass

# Generated from built-in function transactions using pystubgen

def transactions(__unknown_params__):
    pass

# Generated from built-in function unload_package using pystubgen

def unload_package(__unknown_params__):
    pass

# Generated from built-in function unregister_nomad_tab_spawner using pystubgen

def unregister_nomad_tab_spawner(__unknown_params__):
    pass

# Generated from built-in function unregister_settings using pystubgen

def unregister_settings(__unknown_params__):
    pass

# Generated from built-in function update_ui using pystubgen

def update_ui(__unknown_params__):
    pass

# Generated from built-in function wait_for_assets using pystubgen

def wait_for_assets(__unknown_params__):
    pass


# Fixed Unreal module stubs
# Generated from built-in module unreal_engine using pystubgen

class Callable(object):
    """
    Unreal Engine Python Callable
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class ESlateEnums(object):
    """
    Unreal Engine ESlateEnums
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    EUserInterfaceActionType.Button = "<unreal_engine.ESlateEnums object at 0x0000011B5C40EBD0>" # DATA

    EUserInterfaceActionType.Check = "<unreal_engine.ESlateEnums object at 0x0000011B5C40EC30>" # DATA

    EUserInterfaceActionType.CollapsedButton = "<unreal_engine.ESlateEnums object at 0x0000011B5C40EC50>" # DATA

    # EUserInterfaceActionType.None = "<unreal_engine.ESlateEnums object at 0x0000011B5C40EBB0>" # DATA

    EUserInterfaceActionType.RadioButton = "<unreal_engine.ESlateEnums object at 0x0000011B5C40EC10>" # DATA

    EUserInterfaceActionType.ToggleButton = "<unreal_engine.ESlateEnums object at 0x0000011B5C40EBF0>" # DATA

    val = "<attribute 'val' of 'unreal_engine.ESlateEnums' objects>" # DATA


class EdGraphPin(object):
    """
    Unreal Engine Editor GraphPin
    """
    def __str__(self):
        """
        Return str(self).
        """

    def break_all_pin_links(self, *args, **kwargs):
        pass

    def break_link_to(self, *args, **kwargs):
        pass

    def connect(self, *args, **kwargs):
        pass

    def get_linked_to(self, *args, **kwargs):
        pass

    def make_link_to(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    category = "<attribute 'category' of 'unreal_engine.EdGraphPin' objects>" # DATA

    default_object = "<attribute 'default_object' of 'unreal_engine.EdGraphPin' objects>" # DATA

    default_text_value = "<attribute 'default_text_value' of 'unreal_engine.EdGraphPin' objects>" # DATA

    default_value = "<attribute 'default_value' of 'unreal_engine.EdGraphPin' objects>" # DATA

    direction = "<attribute 'direction' of 'unreal_engine.EdGraphPin' objects>" # DATA

    name = "<attribute 'name' of 'unreal_engine.EdGraphPin' objects>" # DATA

    sub_category = "<attribute 'sub_category' of 'unreal_engine.EdGraphPin' objects>" # DATA


class EnumsImporter(object):
    """
    Unreal Engine Enums Importer
    """
    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FARFilter(object):
    """
    Unreal Engine FARFilter
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def append(self, *args, **kwargs):
        pass

    def clear(self, *args, **kwargs):
        pass

    def is_empty(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    class_names = "<member 'class_names' of 'unreal_engine.FARFilter' objects>" # DATA
    """
    class_names
    """

    include_only_on_disk_assets = "<attribute 'include_only_on_disk_assets' of 'unreal_engine.FARFilter' objects>" # DATA

    object_paths = "<member 'object_paths' of 'unreal_engine.FARFilter' objects>" # DATA
    """
    object_paths
    """

    package_names = "<member 'package_names' of 'unreal_engine.FARFilter' objects>" # DATA
    """
    package_names
    """

    package_paths = "<member 'package_paths' of 'unreal_engine.FARFilter' objects>" # DATA
    """
    package_paths
    """

    recursive_classes = "<attribute 'recursive_classes' of 'unreal_engine.FARFilter' objects>" # DATA

    recursive_classes_exclusion_set = "<member 'recursive_classes_exclusion_set' of 'unreal_engine.FARFilter' objects>" # DATA
    """
    recursive_classes_exclusion_set
    """

    recursive_paths = "<attribute 'recursive_paths' of 'unreal_engine.FARFilter' objects>" # DATA

    tags_and_values = "<member 'tags_and_values' of 'unreal_engine.FARFilter' objects>" # DATA
    """
    tags_and_values
    """


class FAssetData(object):
    """
    Unreal Engine FAssetData
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_asset(self, *args, **kwargs):
        pass

    def get_thumbnail(self, *args, **kwargs):
        pass

    def has_cached_thumbnail(self, *args, **kwargs):
        pass

    def has_custom_thumbnail(self, *args, **kwargs):
        pass

    def is_asset_loaded(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    asset_class = "<attribute 'asset_class' of 'unreal_engine.FAssetData' objects>" # DATA
    """
    asset_class
    """

    asset_name = "<attribute 'asset_name' of 'unreal_engine.FAssetData' objects>" # DATA
    """
    asset_name
    """

    object_path = "<attribute 'object_path' of 'unreal_engine.FAssetData' objects>" # DATA
    """
    object_path
    """

    package_flags = "<attribute 'package_flags' of 'unreal_engine.FAssetData' objects>" # DATA
    """
    package_flags
    """

    package_name = "<attribute 'package_name' of 'unreal_engine.FAssetData' objects>" # DATA
    """
    package_name
    """

    package_path = "<attribute 'package_path' of 'unreal_engine.FAssetData' objects>" # DATA
    """
    package_path
    """

    tags_and_values = "<attribute 'tags_and_values' of 'unreal_engine.FAssetData' objects>" # DATA
    """
    tags_and_values
    """


class FCharacterEvent(FInputEvent):
    """
    Unreal Engine FCharacterEvent
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_character(self, *args, **kwargs):
        pass


class FColor(object):
    """
    Unreal Engine FColor
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __getitem__(self, key):
        """
        Return self[key].
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __len__(self):
        """
        Return len(self).
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def to_hex(self, *args, **kwargs):
        pass

    def to_linear(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    Black = "<unreal_engine.FColor object at 0x0000011B5C36D990>" # DATA

    Blue = "<unreal_engine.FColor object at 0x0000011B5C36DBF0>" # DATA

    Cyan = "<unreal_engine.FColor object at 0x0000011B5C36DC10>" # DATA

    Emerald = "<unreal_engine.FColor object at 0x0000011B5C36DC30>" # DATA

    Green = "<unreal_engine.FColor object at 0x0000011B5C36DC50>" # DATA

    Magenta = "<unreal_engine.FColor object at 0x0000011B5C36DC70>" # DATA

    Orange = "<unreal_engine.FColor object at 0x0000011B5C36DC90>" # DATA

    Purple = "<unreal_engine.FColor object at 0x0000011B5C36DCB0>" # DATA

    Red = "<unreal_engine.FColor object at 0x0000011B5C36DCD0>" # DATA

    Silver = "<unreal_engine.FColor object at 0x0000011B5C36DCF0>" # DATA

    Turquoise = "<unreal_engine.FColor object at 0x0000011B5C36DD10>" # DATA

    White = "<unreal_engine.FColor object at 0x0000011B5C36DD30>" # DATA

    Yellow = "<unreal_engine.FColor object at 0x0000011B5C36DD50>" # DATA

    a = "<attribute 'a' of 'unreal_engine.FColor' objects>" # DATA

    b = "<attribute 'b' of 'unreal_engine.FColor' objects>" # DATA

    g = "<attribute 'g' of 'unreal_engine.FColor' objects>" # DATA

    r = "<attribute 'r' of 'unreal_engine.FColor' objects>" # DATA


class FDelegateHandle(object):
    """
    Unreal Engine FDelegateHandle
    """
    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FEditorViewportClient(FViewportClient):
    """
    Unreal Engine FEditorViewportClient
    """
    def __str__(self):
        """
        Return str(self).
        """

    def get_camera_speed(self, *args, **kwargs):
        pass

    def get_look_at_location(self, *args, **kwargs):
        pass

    def get_scene_depth_at_location(self, *args, **kwargs):
        pass

    def get_view_location(self, *args, **kwargs):
        pass

    def get_view_rotation(self, *args, **kwargs):
        pass

    def get_viewport_dimensions(self, *args, **kwargs):
        pass

    def is_visible(self, *args, **kwargs):
        pass

    def set_look_at_location(self, *args, **kwargs):
        pass

    def set_realtime(self, *args, **kwargs):
        pass

    def set_view_location(self, *args, **kwargs):
        pass

    def set_view_rotation(self, *args, **kwargs):
        pass

    def take_high_res_screen_shot(self, *args, **kwargs):
        pass

    def tick(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FFieldClass(object):
    """
    Unreal Engine FFieldClass wrapper
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __delattr__(self, name):
        """
        Implement delattr(self, name).
        """

    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __setattr__(self, name, value):
        """
        Implement setattr(self, name, value).
        """

    def __str__(self):
        """
        Return str(self).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FFrameNumber(object):
    """
    Unreal Engine FFrameNumber
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FGeometry(object):
    """
    Unreal Engine FGeometry
    """
    def __str__(self):
        """
        Return str(self).
        """

    def absolute_to_local(self, *args, **kwargs):
        pass

    def get_absolute_position(self, *args, **kwargs):
        pass

    def get_local_size(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FHitResult(object):
    """
    Unreal Engine FHitResult
    """
    def __str__(self):
        """
        Return str(self).
        """

    def get_reversed_hit(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    actor = "<attribute 'actor' of 'unreal_engine.FHitResult' objects>" # DATA

    bone_name = "<attribute 'bone_name' of 'unreal_engine.FHitResult' objects>" # DATA

    distance = "<attribute 'distance' of 'unreal_engine.FHitResult' objects>" # DATA

    impact_normal = "<attribute 'impact_normal' of 'unreal_engine.FHitResult' objects>" # DATA

    impact_point = "<attribute 'impact_point' of 'unreal_engine.FHitResult' objects>" # DATA

    location = "<attribute 'location' of 'unreal_engine.FHitResult' objects>" # DATA

    normal = "<attribute 'normal' of 'unreal_engine.FHitResult' objects>" # DATA

    time = "<attribute 'time' of 'unreal_engine.FHitResult' objects>" # DATA


class FInputEvent(object):
    """
    Unreal Engine FInputEvent
    """
    def __str__(self):
        """
        Return str(self).
        """

    def get_user_index(self, *args, **kwargs):
        pass

    def is_alt_down(self, *args, **kwargs):
        pass

    def is_command_down(self, *args, **kwargs):
        pass

    def is_control_down(self, *args, **kwargs):
        pass

    def to_text(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FKeyEvent(FInputEvent):
    """
    Unreal Engine FKeyEvent
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_key(self, *args, **kwargs):
        pass

    def get_key_name(self, *args, **kwargs):
        pass


class FLinearColor(object):
    """
    Unreal Engine FLinearColor
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __getitem__(self, key):
        """
        Return self[key].
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __len__(self):
        """
        Return len(self).
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def to_fcolor(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    Black = "<unreal_engine.FLinearColor object at 0x0000011B5C36DD90>" # DATA

    Blue = "<unreal_engine.FLinearColor object at 0x0000011B5C36DDB0>" # DATA

    Gray = "<unreal_engine.FLinearColor object at 0x0000011B5C36DDD0>" # DATA

    Green = "<unreal_engine.FLinearColor object at 0x0000011B5C36DDF0>" # DATA

    Red = "<unreal_engine.FLinearColor object at 0x0000011B5C36DE10>" # DATA

    White = "<unreal_engine.FLinearColor object at 0x0000011B5C36DE30>" # DATA

    Yellow = "<unreal_engine.FLinearColor object at 0x0000011B5C36DE50>" # DATA

    a = "<attribute 'a' of 'unreal_engine.FLinearColor' objects>" # DATA

    b = "<attribute 'b' of 'unreal_engine.FLinearColor' objects>" # DATA

    g = "<attribute 'g' of 'unreal_engine.FLinearColor' objects>" # DATA

    r = "<attribute 'r' of 'unreal_engine.FLinearColor' objects>" # DATA


class FMaterialEditorUtilities(object):
    """
    Unreal Engine MaterialEditorUtilities
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    @classmethod
    def command_apply(self, *args, **kwargs):
        pass

    @classmethod
    def paste_nodes_here(self, *args, **kwargs):
        pass

    @classmethod
    def update_material_after_graph_change(self, *args, **kwargs):
        pass


class FMenuBuilder(object):
    """
    Unreal Engine FMenuBuilder
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def add_asset_actions(self, *args, **kwargs):
        pass

    def add_menu_entry(self, *args, **kwargs):
        pass

    def add_menu_separator(self, *args, **kwargs):
        pass

    def add_search_widget(self, *args, **kwargs):
        pass

    def add_sub_menu(self, *args, **kwargs):
        pass

    def begin_section(self, *args, **kwargs):
        pass

    def end_section(self, *args, **kwargs):
        pass

    def make_widget(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FMeshDescription(object):
    """
    Unreal Engine FMeshDesription
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_polygons(self, *args, **kwargs):
        pass

    def get_polygons_num(self, *args, **kwargs):
        pass

    def get_triangles(self, *args, **kwargs):
        pass

    def get_triangles_num(self, *args, **kwargs):
        pass

    def get_vertex_instances(self, *args, **kwargs):
        pass

    def get_vertex_positions(self, *args, **kwargs):
        pass

    def get_vertices(self, *args, **kwargs):
        pass

    def get_vertices_num(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FModifierKeysState(object):
    """
    Unreal Engine FModifierKeysState
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def are_caps_locked(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FMorphTargetDelta(object):
    """
    Unreal Engine FMorphTargetDelta
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    position_delta = "<attribute 'position_delta' of 'unreal_engine.FMorphTargetDelta' objects>" # DATA

    source_idx = "<attribute 'source_idx' of 'unreal_engine.FMorphTargetDelta' objects>" # DATA

    tangent_z_delta = "<attribute 'tangent_z_delta' of 'unreal_engine.FMorphTargetDelta' objects>" # DATA


class FObjectThumbnail(object):
    """
    Unreal Engine FObjectThumbnail
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def compress_image_data(self, *args, **kwargs):
        pass

    def get_compressed_data_size(self, *args, **kwargs):
        pass

    def get_image_height(self, *args, **kwargs):
        pass

    def get_image_width(self, *args, **kwargs):
        pass

    def get_uncompressed_image_data(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FPaintContext(object):
    """
    Unreal Engine FPaintContext
    """
    def __str__(self):
        """
        Return str(self).
        """

    def draw_box(self, *args, **kwargs):
        pass

    def draw_line(self, *args, **kwargs):
        pass

    def draw_lines(self, *args, **kwargs):
        pass

    def draw_spline(self, *args, **kwargs):
        pass

    def draw_text(self, *args, **kwargs):
        pass

    def get_geometry(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FPointerEvent(FInputEvent):
    """
    Unreal Engine FPointerEvent
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_cursor_delta(self, *args, **kwargs):
        pass

    def get_effecting_button(self, *args, **kwargs):
        pass

    def get_effecting_button_name(self, *args, **kwargs):
        pass

    def get_screen_space_position(self, *args, **kwargs):
        pass

    def get_wheel_delta(self, *args, **kwargs):
        pass


class FProperty(object):
    """
    Unreal Engine FProperty wrapper
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __delattr__(self, name):
        """
        Implement delattr(self, name).
        """

    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __setattr__(self, name, value):
        """
        Implement setattr(self, name, value).
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_metadata(self, *args, **kwargs):
        pass

    def has_metadata(self, *args, **kwargs):
        pass

    def set_metadata(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FPythonOutputDevice(object):
    """
    Unreal Engine FPythonOutputDevice
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FQuat(object):
    """
    Unreal Engine FQuat
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __divmod__(self, value):
        """
        Return divmod(self, value).
        """

    def __getitem__(self, key):
        """
        Return self[key].
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __len__(self):
        """
        Return len(self).
        """

    def __mul__(self, value):
        """
        Return self*value.
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def __rdivmod__(self, value):
        """
        Return divmod(value, self).
        """

    def __rmul__(self, value):
        """
        Return value*self.
        """

    def __rsub__(self, value):
        """
        Return value-self.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def __sub__(self, value):
        """
        Return self-value.
        """

    def angular_distance(self, *args, **kwargs):
        pass

    def euler(self, *args, **kwargs):
        pass

    def get_axis_x(self, *args, **kwargs):
        pass

    def get_axis_y(self, *args, **kwargs):
        pass

    def get_axis_z(self, *args, **kwargs):
        pass

    def get_forward_vector(self, *args, **kwargs):
        pass

    def get_normalized(self, *args, **kwargs):
        pass

    def get_right_vector(self, *args, **kwargs):
        pass

    def get_up_vector(self, *args, **kwargs):
        pass

    def inverse(self, *args, **kwargs):
        pass

    def rotator(self, *args, **kwargs):
        pass

    def vector(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    w = "<attribute 'w' of 'unreal_engine.FQuat' objects>" # DATA

    x = "<attribute 'x' of 'unreal_engine.FQuat' objects>" # DATA

    y = "<attribute 'y' of 'unreal_engine.FQuat' objects>" # DATA

    z = "<attribute 'z' of 'unreal_engine.FQuat' objects>" # DATA


class FRandomStream(object):
    """
    Unreal Engine FRandomStream
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def frand(self, *args, **kwargs):
        pass

    def frand_range(self, *args, **kwargs):
        pass

    def generate_new_seed(self, *args, **kwargs):
        pass

    def get_current_seed(self, *args, **kwargs):
        pass

    def get_fraction(self, *args, **kwargs):
        pass

    def get_initial_seed(self, *args, **kwargs):
        pass

    def get_unit_vector(self, *args, **kwargs):
        pass

    def get_unsigned_int(self, *args, **kwargs):
        pass

    def initialize(self, *args, **kwargs):
        pass

    def rand_helper(self, *args, **kwargs):
        pass

    def rand_range(self, *args, **kwargs):
        pass

    def reset(self, *args, **kwargs):
        pass

    def vrand(self, *args, **kwargs):
        pass

    def vrand_cone(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FRawAnimSequenceTrack(object):
    """
    Unreal Engine FRawAnimSequenceTrack
    """
    def __str__(self):
        """
        Return str(self).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    pos_keys = "<attribute 'pos_keys' of 'unreal_engine.FRawAnimSequenceTrack' objects>" # DATA

    rot_keys = "<attribute 'rot_keys' of 'unreal_engine.FRawAnimSequenceTrack' objects>" # DATA

    scale_keys = "<attribute 'scale_keys' of 'unreal_engine.FRawAnimSequenceTrack' objects>" # DATA


class FRawMesh(object):
    """
    Unreal Engine FRawMesh
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_face_material_indices(self, *args, **kwargs):
        pass

    def get_vertex_positions(self, *args, **kwargs):
        pass

    def get_wedge_colors(self, *args, **kwargs):
        pass

    def get_wedge_indices(self, *args, **kwargs):
        pass

    def get_wedge_position(self, *args, **kwargs):
        pass

    def get_wedge_tangent_x(self, *args, **kwargs):
        pass

    def get_wedge_tangent_y(self, *args, **kwargs):
        pass

    def get_wedge_tangent_z(self, *args, **kwargs):
        pass

    def get_wedge_tex_coords(self, *args, **kwargs):
        pass

    def get_wedges_num(self, *args, **kwargs):
        pass

    def save_to_static_mesh_source_model(self, *args, **kwargs):
        pass

    def set_face_material_indices(self, *args, **kwargs):
        pass

    def set_vertex_positions(self, *args, **kwargs):
        pass

    def set_wedge_colors(self, *args, **kwargs):
        pass

    def set_wedge_indices(self, *args, **kwargs):
        pass

    def set_wedge_tangent_x(self, *args, **kwargs):
        pass

    def set_wedge_tangent_y(self, *args, **kwargs):
        pass

    def set_wedge_tangent_z(self, *args, **kwargs):
        pass

    def set_wedge_tex_coords(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FRotator(object):
    """
    Unreal Engine FRotator
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __divmod__(self, value):
        """
        Return divmod(self, value).
        """

    def __getitem__(self, key):
        """
        Return self[key].
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __len__(self):
        """
        Return len(self).
        """

    def __mul__(self, value):
        """
        Return self*value.
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def __rdivmod__(self, value):
        """
        Return divmod(value, self).
        """

    def __rmul__(self, value):
        """
        Return value*self.
        """

    def __rsub__(self, value):
        """
        Return value-self.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def __sub__(self, value):
        """
        Return self-value.
        """

    def get_euler(self, *args, **kwargs):
        pass

    def get_vector(self, *args, **kwargs):
        pass

    def inversed(self, *args, **kwargs):
        pass

    def normalized(self, *args, **kwargs):
        pass

    def quaternion(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    pitch = "<attribute 'pitch' of 'unreal_engine.FRotator' objects>" # DATA

    roll = "<attribute 'roll' of 'unreal_engine.FRotator' objects>" # DATA

    yaw = "<attribute 'yaw' of 'unreal_engine.FRotator' objects>" # DATA


class FSlateApplication(object):
    """
    Unreal Engine SlateApplication
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    @classmethod
    def create(self, *args, **kwargs):
        pass

    @classmethod
    def get_active_top_level_window(self, *args, **kwargs):
        pass

    @classmethod
    def get_average_delta_time(self, *args, **kwargs):
        pass

    @classmethod
    def get_cursor_radius(self, *args, **kwargs):
        pass

    @classmethod
    def get_delta_time(self, *args, **kwargs):
        pass

    @classmethod
    def get_modifier_keys(self, *args, **kwargs):
        pass

    @classmethod
    def goto_line_in_source(self, *args, **kwargs):
        pass

    @classmethod
    def is_gamepad_attached(self, *args, **kwargs):
        pass

    @classmethod
    def is_mouse_attached(self, *args, **kwargs):
        pass

    @classmethod
    def process_key_char_event(self, *args, **kwargs):
        pass

    @classmethod
    def process_key_down_event(self, *args, **kwargs):
        pass

    @classmethod
    def set_all_user_focus(self, *args, **kwargs):
        pass

    @classmethod
    def set_application_scale(self, *args, **kwargs):
        pass

    @classmethod
    def set_cursor_pos(self, *args, **kwargs):
        pass


class FSlateIcon(object):
    """
    Unreal Engine FSlateIcon
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_icon(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FSlateStyleSet(object):
    """
    Unreal Engine FSlateStyleSet
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get(self, *args, **kwargs):
        pass

    def register(self, *args, **kwargs):
        pass

    def set(self, *args, **kwargs):
        pass

    def set_content_root(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FSlowTask(object):
    """
    Unreal Engine FSlowTask
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def destroy(self, *args, **kwargs):
        pass

    def enter_progress_frame(self, *args, **kwargs):
        pass

    def get_current_message(self, *args, **kwargs):
        pass

    def initialize(self, *args, **kwargs):
        pass

    def make_dialog(self, *args, **kwargs):
        pass

    def make_dialog_delayed(self, *args, **kwargs):
        pass

    def received_user_cancel(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FSocket(object):
    """
    Unreal Engine FSocket
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def close(self, *args, **kwargs):
        pass

    def start_receiver(self, *args, **kwargs):
        pass

    def stop_receiver(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FStringAssetReference(object):
    """
    Unreal Engine FStringAssetReference
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_asset_name(self, *args, **kwargs):
        pass

    def get_long_package_name(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FSoftSkinVertex(object):
    """
    Unreal Engine FSoftSkinVertex
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def copy(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    color = "<attribute 'color' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    influence_bones = "<attribute 'influence_bones' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    influence_weights = "<attribute 'influence_weights' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    material_index = "<attribute 'material_index' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    position = "<attribute 'position' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    smoothing_group = "<attribute 'smoothing_group' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    tangent_x = "<attribute 'tangent_x' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    tangent_y = "<attribute 'tangent_y' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    tangent_z = "<attribute 'tangent_z' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA

    uvs = "<attribute 'uvs' of 'unreal_engine.FSoftSkinVertex' objects>" # DATA


class FStringAssetReference(object):
    """
    Unreal Engine FStringAssetReference
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_asset_name(self, *args, **kwargs):
        pass

    def get_long_package_name(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FTabManager(object):
    """
    Unreal Engine FTabManager
    """
    def __str__(self):
        """
        Return str(self).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FTabSpawnerEntry(object):
    """
    Unreal Engine FTabSpawnerEntry
    """
    def __str__(self):
        """
        Return str(self).
        """

    def set_display_name(self, *args, **kwargs):
        pass

    def set_tooltip_text(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FTimerHandle(object):
    """
    Unreal Engine FTimerHandle
    """
    def clear(self, *args, **kwargs):
        pass

    def pause(self, *args, **kwargs):
        pass

    def unpause(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FToolBarBuilder(object):
    """
    Unreal Engine FToolBarBuilder
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def add_separator(self, *args, **kwargs):
        pass

    def add_tool_bar_button(self, *args, **kwargs):
        pass

    def begin_block_group(self, *args, **kwargs):
        pass

    def begin_section(self, *args, **kwargs):
        pass

    def end_block_group(self, *args, **kwargs):
        pass

    def end_section(self, *args, **kwargs):
        pass

    def make_widget(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FTransform(object):
    """
    Unreal Engine FTransform
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __mul__(self, value):
        """
        Return self*value.
        """

    def __rmul__(self, value):
        """
        Return value*self.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_matrix(self, *args, **kwargs):
        pass

    def get_relative_transform(self, *args, **kwargs):
        pass

    def inverse(self, *args, **kwargs):
        pass

    def normalize_rotation(self, *args, **kwargs):
        pass

    def transform_position(self, *args, **kwargs):
        pass

    def transform_position_no_scale(self, *args, **kwargs):
        pass

    def transform_rotation(self, *args, **kwargs):
        pass

    def transform_vector(self, *args, **kwargs):
        pass

    def transform_vector_no_scale(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    quaternion = "<attribute 'quaternion' of 'unreal_engine.FTransform' objects>" # DATA

    rotation = "<attribute 'rotation' of 'unreal_engine.FTransform' objects>" # DATA

    scale = "<attribute 'scale' of 'unreal_engine.FTransform' objects>" # DATA

    translation = "<attribute 'translation' of 'unreal_engine.FTransform' objects>" # DATA


class FVector(object):
    """
    Unreal Engine FVector
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __eq__(self, value):
        """
        Return self==value.
        """

    def __floordiv__(self, value):
        """
        Return self//value.
        """

    def __ge__(self, value):
        """
        Return self>=value.
        """

    def __getitem__(self, key):
        """
        Return self[key].
        """

    def __gt__(self, value):
        """
        Return self>value.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __le__(self, value):
        """
        Return self<=value.
        """

    def __len__(self):
        """
        Return len(self).
        """

    def __lt__(self, value):
        """
        Return self<value.
        """

    def __mul__(self, value):
        """
        Return self*value.
        """

    def __ne__(self, value):
        """
        Return self!=value.
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def __rfloordiv__(self, value):
        """
        Return value//self.
        """

    def __rmul__(self, value):
        """
        Return value*self.
        """

    def __rsub__(self, value):
        """
        Return value-self.
        """

    def __rtruediv__(self, value):
        """
        Return value/self.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def __sub__(self, value):
        """
        Return self-value.
        """

    def __truediv__(self, value):
        """
        Return self/value.
        """

    def cross(self, *args, **kwargs):
        pass

    def dot(self, *args, **kwargs):
        pass

    def length(self, *args, **kwargs):
        pass

    def length_squared(self, *args, **kwargs):
        pass

    def normalized(self, *args, **kwargs):
        pass

    def project_on_to(self, *args, **kwargs):
        pass

    def project_on_to_normal(self, *args, **kwargs):
        pass

    def rotation(self, *args, **kwargs):
        pass

    def size(self, *args, **kwargs):
        pass

    def size_squared(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    __hash__ = "None" # DATA

    forward = "<unreal_engine.FVector object at 0x0000011B5C36DA50>" # DATA

    right = "<unreal_engine.FVector object at 0x0000011B5C36DA10>" # DATA

    up = "<unreal_engine.FVector object at 0x0000011B5C36DA90>" # DATA

    x = "<attribute 'x' of 'unreal_engine.FVector' objects>" # DATA

    y = "<attribute 'y' of 'unreal_engine.FVector' objects>" # DATA

    z = "<attribute 'z' of 'unreal_engine.FVector' objects>" # DATA


class FVector2D(object):
    """
    Unreal Engine FVector2D
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __eq__(self, value):
        """
        Return self==value.
        """

    def __floordiv__(self, value):
        """
        Return self//value.
        """

    def __ge__(self, value):
        """
        Return self>=value.
        """

    def __getitem__(self, key):
        """
        Return self[key].
        """

    def __gt__(self, value):
        """
        Return self>value.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __le__(self, value):
        """
        Return self<=value.
        """

    def __len__(self):
        """
        Return len(self).
        """

    def __lt__(self, value):
        """
        Return self<value.
        """

    def __mul__(self, value):
        """
        Return self*value.
        """

    def __ne__(self, value):
        """
        Return self!=value.
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def __rfloordiv__(self, value):
        """
        Return value//self.
        """

    def __rmul__(self, value):
        """
        Return value*self.
        """

    def __rsub__(self, value):
        """
        Return value-self.
        """

    def __rtruediv__(self, value):
        """
        Return value/self.
        """

    def __str__(self):
        """
        Return str(self).
        """

    def __sub__(self, value):
        """
        Return self-value.
        """

    def __truediv__(self, value):
        """
        Return self/value.
        """

    def cross(self, *args, **kwargs):
        pass

    def dot(self, *args, **kwargs):
        pass

    def length(self, *args, **kwargs):
        pass

    def length_squared(self, *args, **kwargs):
        pass

    def normalized(self, *args, **kwargs):
        pass

    def size(self, *args, **kwargs):
        pass

    def size_squared(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    __hash__ = "None" # DATA

    x = "<attribute 'x' of 'unreal_engine.FVector2D' objects>" # DATA

    y = "<attribute 'y' of 'unreal_engine.FVector2D' objects>" # DATA


class FViewportClient(object):
    """
    Unreal Engine FViewportClient
    """
    def __str__(self):
        """
        Return str(self).
        """

    def get_world(self, *args, **kwargs):
        pass

    def is_in_game_view(self, *args, **kwargs):
        pass

    def is_ortho(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxIOSettings(object):
    """
    Unreal Engine FbxIOSettings
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxImporter(object):
    """
    Unreal Engine FbxImporter
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def _import(self, *args, **kwargs):
        pass

    def get_anim_stack_count(self, *args, **kwargs):
        pass

    def get_take_local_time_span(self, *args, **kwargs):
        pass

    def initialize(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxManager(object):
    """
    Unreal Engine FbxManager
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def create_missing_bind_poses(self, *args, **kwargs):
        pass

    def set_io_settings(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxMesh(object):
    """
    Unreal Engine FbxMesh
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_control_points(self, *args, **kwargs):
        pass

    def get_control_points_count(self, *args, **kwargs):
        pass

    def get_name(self, *args, **kwargs):
        pass

    def get_polygon_count(self, *args, **kwargs):
        pass

    def get_polygon_vertex_count(self, *args, **kwargs):
        pass

    def get_polygon_vertex_normals(self, *args, **kwargs):
        pass

    def get_polygon_vertex_uvs(self, *args, **kwargs):
        pass

    def get_polygon_vertices(self, *args, **kwargs):
        pass

    def get_uv_set_names(self, *args, **kwargs):
        pass

    def remove_bad_polygons(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxNode(object):
    """
    Unreal Engine FbxNode
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def evaluate_global_transform(self, *args, **kwargs):
        pass

    def evaluate_local_transform(self, *args, **kwargs):
        pass

    def get_child(self, *args, **kwargs):
        pass

    def get_child_count(self, *args, **kwargs):
        pass

    def get_local_rotation(self, *args, **kwargs):
        pass

    def get_local_scaling(self, *args, **kwargs):
        pass

    def get_local_translation(self, *args, **kwargs):
        pass

    def get_mesh(self, *args, **kwargs):
        pass

    def get_name(self, *args, **kwargs):
        pass

    def get_node_attribute(self, *args, **kwargs):
        pass

    def get_node_attribute_by_index(self, *args, **kwargs):
        pass

    def get_node_attribute_count(self, *args, **kwargs):
        pass

    def get_parent(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxObject(object):
    """
    Unreal Engine FbxObject
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_channel_name(self, *args, **kwargs):
        pass

    def get_channels_count(self, *args, **kwargs):
        pass

    def get_class_name(self, *args, **kwargs):
        pass

    def get_curve(self, *args, **kwargs):
        pass

    def get_curve_count(self, *args, **kwargs):
        pass

    def get_first_property(self, *args, **kwargs):
        pass

    def get_member(self, *args, **kwargs):
        pass

    def get_member_count(self, *args, **kwargs):
        pass

    def get_name(self, *args, **kwargs):
        pass

    def get_next_property(self, *args, **kwargs):
        pass

    def key_get_count(self, *args, **kwargs):
        pass

    def key_get_interp_mode(self, *args, **kwargs):
        pass

    def key_get_left_tangent(self, *args, **kwargs):
        pass

    def key_get_right_tangent(self, *args, **kwargs):
        pass

    def key_get_seconds(self, *args, **kwargs):
        pass

    def key_get_tangent_mode(self, *args, **kwargs):
        pass

    def key_get_value(self, *args, **kwargs):
        pass

    def to_node(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxPose(object):
    """
    Unreal Engine FbxPose
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def find(self, *args, **kwargs):
        pass

    def get_count(self, *args, **kwargs):
        pass

    def get_name(self, *args, **kwargs):
        pass

    def get_node(self, *args, **kwargs):
        pass

    def get_transform(self, *args, **kwargs):
        pass

    def is_bind_pose(self, *args, **kwargs):
        pass

    def is_rest_pose(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxProperty(object):
    """
    Unreal Engine FbxProperty
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_bool(self, *args, **kwargs):
        pass

    def get_curve_node(self, *args, **kwargs):
        pass

    def get_double3(self, *args, **kwargs):
        pass

    def get_int(self, *args, **kwargs):
        pass

    def get_name(self, *args, **kwargs):
        pass

    def get_string(self, *args, **kwargs):
        pass

    def is_valid(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FbxScene(object):
    """
    Unreal Engine FbxScene
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def convert(self, *args, **kwargs):
        pass

    def get_pose(self, *args, **kwargs):
        pass

    def get_pose_count(self, *args, **kwargs):
        pass

    def get_root_node(self, *args, **kwargs):
        pass

    def get_src_object(self, *args, **kwargs):
        pass

    def get_src_object_count(self, *args, **kwargs):
        pass

    def triangulate(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class FFoliageInstance(object):
    """
    Unreal Engine FFoliageInstance
    """
    def __str__(self):
        """
        Return str(self).
        """

    def align_to_normal(self, *args, **kwargs):
        pass

    def get_instance_world_transform(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    base_component = "<attribute 'base_component' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    base_id = "<attribute 'base_id' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    draw_scale3d = "<attribute 'draw_scale3d' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    flags = "<attribute 'flags' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    guid = "<attribute 'guid' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    instance_id = "<attribute 'instance_id' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    location = "<attribute 'location' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    pre_align_rotation = "<attribute 'pre_align_rotation' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    procedural_guid = "<attribute 'procedural_guid' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    rotation = "<attribute 'rotation' of 'unreal_engine.FFoliageInstance' objects>" # DATA

    zoffset = "<attribute 'zoffset' of 'unreal_engine.FFoliageInstance' objects>" # DATA


class IAssetEditorInstance(object):
    """
    Unreal Engine IAssetEditorInstance
    """
    def __str__(self):
        """
        Return str(self).
        """

    def close_window(self, *args, **kwargs):
        pass

    def focus_window(self, *args, **kwargs):
        pass

    def get_editor_name(self, *args, **kwargs):
        pass

    def get_last_activation_time(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class ICollectionManager(object):
    """
    Unreal Engine CollectionManager Interface
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    @classmethod
    def add_to_collection(self, *args, **kwargs):
        pass

    @classmethod
    def collection_exists(self, *args, **kwargs):
        pass

    @classmethod
    def create_collection(self, *args, **kwargs):
        pass

    @classmethod
    def create_dynamic_collection(self, *args, **kwargs):
        pass

    @classmethod
    def create_static_collection(self, *args, **kwargs):
        pass

    @classmethod
    def create_unique_collection_name(self, *args, **kwargs):
        pass

    @classmethod
    def destroy_collection(self, *args, **kwargs):
        pass

    @classmethod
    def empty_collection(self, *args, **kwargs):
        pass

    @classmethod
    def get_assets_in_collection(self, *args, **kwargs):
        pass

    @classmethod
    def get_child_collections(self, *args, **kwargs):
        pass

    @classmethod
    def get_classes_in_collection(self, *args, **kwargs):
        pass

    @classmethod
    def get_collection_names(self, *args, **kwargs):
        pass

    @classmethod
    def get_collections(self, *args, **kwargs):
        pass

    @classmethod
    def get_dynamic_query_text(self, *args, **kwargs):
        pass

    @classmethod
    def get_objects_in_collection(self, *args, **kwargs):
        pass

    @classmethod
    def get_parent_collection(self, *args, **kwargs):
        pass

    @classmethod
    def get_root_collection_names(self, *args, **kwargs):
        pass

    @classmethod
    def get_root_collections(self, *args, **kwargs):
        pass

    @classmethod
    def has_collections(self, *args, **kwargs):
        pass

    @classmethod
    def remove_from_collection(self, *args, **kwargs):
        pass

    @classmethod
    def rename_collection(self, *args, **kwargs):
        pass

    @classmethod
    def reparent_collection(self, *args, **kwargs):
        pass

    @classmethod
    def set_dynamic_query_text(self, *args, **kwargs):
        pass


class IConsoleManager(object):
    """
    Unreal Engine ConsoleManager Interface
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    @classmethod
    def add_history_entry(self, *args, **kwargs):
        pass

    @classmethod
    def get_float(self, *args, **kwargs):
        pass

    @classmethod
    def get_help(self, *args, **kwargs):
        pass

    @classmethod
    def get_history(self, *args, **kwargs):
        pass

    @classmethod
    def get_int(self, *args, **kwargs):
        pass

    @classmethod
    def get_objects(self, *args, **kwargs):
        pass

    @classmethod
    def get_objects_containing(self, *args, **kwargs):
        pass

    @classmethod
    def get_objects_starting_with(self, *args, **kwargs):
        pass

    @classmethod
    def get_string(self, *args, **kwargs):
        pass

    @classmethod
    def is_command(self, *args, **kwargs):
        pass

    @classmethod
    def is_name_registered(self, *args, **kwargs):
        pass

    @classmethod
    def is_variable(self, *args, **kwargs):
        pass

    @classmethod
    def is_variable_float(self, *args, **kwargs):
        pass

    @classmethod
    def is_variable_int(self, *args, **kwargs):
        pass

    @classmethod
    def is_variable_string(self, *args, **kwargs):
        pass

    @classmethod
    def register_command(self, *args, **kwargs):
        pass

    @classmethod
    def register_variable_float(self, *args, **kwargs):
        pass

    @classmethod
    def register_variable_int(self, *args, **kwargs):
        pass

    @classmethod
    def register_variable_string(self, *args, **kwargs):
        pass

    @classmethod
    def set_float(self, *args, **kwargs):
        pass

    @classmethod
    def set_help(self, *args, **kwargs):
        pass

    @classmethod
    def set_int(self, *args, **kwargs):
        pass

    @classmethod
    def set_string(self, *args, **kwargs):
        pass

    @classmethod
    def unregister_object(self, *args, **kwargs):
        pass


class IDetailsView(SCompoundWidget):
    """
    Unreal Engine IDetailsView
    """
    def set_object(self, *args, **kwargs):
        pass


class IHttpBase(object):
    """
    Unreal Engine HttpBase Interface
    """
    def __str__(self):
        """
        Return str(self).
        """

    def get_all_headers(self, *args, **kwargs):
        pass

    def get_content(self, *args, **kwargs):
        pass

    def get_content_length(self, *args, **kwargs):
        pass

    def get_content_type(self, *args, **kwargs):
        pass

    def get_header(self, *args, **kwargs):
        pass

    def get_url(self, *args, **kwargs):
        pass

    def get_url_parameter(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class IHttpRequest(IHttpBase):
    """
    Unreal Engine HttpRequest Interface
    """
    def __delattr__(self, name):
        """
        Implement delattr(self, name).
        """

    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __setattr__(self, name, value):
        """
        Implement setattr(self, name, value).
        """

    def __str__(self):
        """
        Return str(self).
        """

    def append_to_header(self, *args, **kwargs):
        pass

    def bind_on_process_request_complete(self, *args, **kwargs):
        pass

    def bind_on_request_progress(self, *args, **kwargs):
        pass

    def cancel_request(self, *args, **kwargs):
        pass

    def get_elapsed_time(self, *args, **kwargs):
        pass

    def get_response(self, *args, **kwargs):
        pass

    def get_status(self, *args, **kwargs):
        pass

    def get_verb(self, *args, **kwargs):
        pass

    def process_request(self, *args, **kwargs):
        pass

    def set_content(self, *args, **kwargs):
        pass

    def set_header(self, *args, **kwargs):
        pass

    def set_url(self, *args, **kwargs):
        pass

    def set_verb(self, *args, **kwargs):
        pass

    def tick(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class IHttpResponse(IHttpBase):
    """
    Unreal Engine HttpResponse Interface
    """
    def __str__(self):
        """
        Return str(self).
        """

    def get_content_as_string(self, *args, **kwargs):
        pass

    def get_response_code(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class IPlugin(object):
    """
    Unreal Engine Editor IPlugin
    """
    def __str__(self):
        """
        Return str(self).
        """

    def can_contain_content(self, *args, **kwargs):
        pass

    def from_json(self, *args, **kwargs):
        pass

    def get_base_dir(self, *args, **kwargs):
        pass

    def get_content_dir(self, *args, **kwargs):
        pass

    def get_descriptor_file_name(self, *args, **kwargs):
        pass

    def get_mounted_asset_path(self, *args, **kwargs):
        pass

    def get_name(self, *args, **kwargs):
        pass

    def is_enabled(self, *args, **kwargs):
        pass

    def to_json(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    category = "<attribute 'category' of 'unreal_engine.IPlugin' objects>" # DATA

    created_by = "<attribute 'created_by' of 'unreal_engine.IPlugin' objects>" # DATA

    created_by_url = "<attribute 'created_by_url' of 'unreal_engine.IPlugin' objects>" # DATA

    description = "<attribute 'description' of 'unreal_engine.IPlugin' objects>" # DATA

    docs_url = "<attribute 'docs_url' of 'unreal_engine.IPlugin' objects>" # DATA

    enabled_by_default = "<attribute 'enabled_by_default' of 'unreal_engine.IPlugin' objects>" # DATA

    file_version = "<attribute 'file_version' of 'unreal_engine.IPlugin' objects>" # DATA

    friendly_name = "<attribute 'friendly_name' of 'unreal_engine.IPlugin' objects>" # DATA

    installed = "<attribute 'installed' of 'unreal_engine.IPlugin' objects>" # DATA

    is_beta_version = "<attribute 'is_beta_version' of 'unreal_engine.IPlugin' objects>" # DATA

    marketplace_url = "<attribute 'marketplace_url' of 'unreal_engine.IPlugin' objects>" # DATA

    requires_build_platform = "<attribute 'requires_build_platform' of 'unreal_engine.IPlugin' objects>" # DATA

    support_url = "<attribute 'support_url' of 'unreal_engine.IPlugin' objects>" # DATA

    version = "<attribute 'version' of 'unreal_engine.IPlugin' objects>" # DATA

    version_name = "<attribute 'version_name' of 'unreal_engine.IPlugin' objects>" # DATA


class IStructureDetailsView(object):
    """
    Unreal Engine IStructureDetailsView
    """
    def __delattr__(self, name):
        """
        Implement delattr(self, name).
        """

    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __setattr__(self, name, value):
        """
        Implement setattr(self, name, value).
        """

    def __str__(self):
        """
        Return str(self).
        """

    def get_widget(self, *args, **kwargs):
        pass

    def set_structure_data(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class IVoiceCapture(object):
    """
    Unreal Engine VoiceCapture Interface
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_capture_state(self, *args, **kwargs):
        pass

    def get_voice_data(self, *args, **kwargs):
        pass

    def init(self, *args, **kwargs):
        pass

    def is_capturing(self, *args, **kwargs):
        pass

    def shutdown(self, *args, **kwargs):
        pass

    def start(self, *args, **kwargs):
        pass

    def stop(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class SAssetDropTarget(SCompoundWidget):
    """
    Unreal Engine SAssetDropTarget
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SBorder(SCompoundWidget):
    """
    Unreal Engine SBorder
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def clear_content(self, *args, **kwargs):
        pass

    def set_border_image(self, *args, **kwargs):
        pass

    def set_content(self, *args, **kwargs):
        pass

    def set_h_align(self, *args, **kwargs):
        pass

    def set_padding(self, *args, **kwargs):
        pass

    def set_v_align(self, *args, **kwargs):
        pass


class SBox(SPanel):
    """
    Unreal Engine SBox
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def set_content(self, *args, **kwargs):
        pass

    def set_height_override(self, *args, **kwargs):
        pass

    def set_width_override(self, *args, **kwargs):
        pass


class SBoxPanel(SPanel):
    """
    Unreal Engine SBoxPanel
    """
    def clear_children(self, *args, **kwargs):
        pass


class SButton(SBorder):
    """
    Unreal Engine SButton
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def bind_on_clicked(self, *args, **kwargs):
        pass

    def is_pressed(self, *args, **kwargs):
        pass


class SCanvas(SPanel):
    """
    Unreal Engine SCanvas
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def add_slot(self, *args, **kwargs):
        pass

    def clear_children(self, *args, **kwargs):
        pass


class SCheckBox(SCompoundWidget):
    """
    Unreal Engine SCheckBox
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def is_checked(self, *args, **kwargs):
        pass

    def set_content(self, *args, **kwargs):
        pass

    def set_is_checked(self, *args, **kwargs):
        pass


class SColorBlock(SLeafWidget):
    """
    Unreal Engine SColorBlock
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SCompoundWidget(SWidget):
    """
    Unreal Engine SCompoundWidget
    """
    def get_color_and_opacity(self, *args, **kwargs):
        pass

    def set_color_and_opacity(self, *args, **kwargs):
        pass


class SDirectoryPicker(SCompoundWidget):
    """
    Unreal Engine SDirectoryPicker
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_directory(self, *args, **kwargs):
        pass

    def get_file_path(self, *args, **kwargs):
        pass


class SDockTab(SBorder):
    """
    Unreal Engine SDockTab
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def new_tab_manager(self, *args, **kwargs):
        pass

    def request_close_tab(self, *args, **kwargs):
        pass

    def set_label(self, *args, **kwargs):
        pass


class SDropTarget(SCompoundWidget):
    """
    Unreal Engine SDropTarget
    """
    pass


class SEditableTextBox(SBorder):
    """
    Unreal Engine SEditableTextBox
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def clear_selection(self, *args, **kwargs):
        pass

    def get_selected_text(self, *args, **kwargs):
        pass

    def get_text(self, *args, **kwargs):
        pass

    def select_all_text(self, *args, **kwargs):
        pass

    def set_text(self, *args, **kwargs):
        pass


class SEditorViewport(SCompoundWidget):
    """
    Unreal Engine SEditorViewport
    """
    def enable_stereo_rendering(self, *args, **kwargs):
        pass


class SFilePathPicker(SCompoundWidget):
    """
    Unreal Engine SFilePathPicker
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SGraphEditor(SCompoundWidget):
    """
    Unreal Engine SGraphEditor
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SGraphPanel(SNodePanel):
    """
    Unreal Engine SGraphPanel
    """
    pass


class SGridPanel(SPanel):
    """
    Unreal Engine SGridPanel
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def add_slot(self, *args, **kwargs):
        pass

    def clear_children(self, *args, **kwargs):
        pass


class SHeaderRow(SBorder):
    """
    Unreal Engine SHeaderRow
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def add_column(self, *args, **kwargs):
        pass


class SHorizontalBox(SBoxPanel):
    """
    Unreal Engine SHorizontalBox
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def add_slot(self, *args, **kwargs):
        pass

    def num_slots(self, *args, **kwargs):
        pass


class SImage(SLeafWidget):
    """
    Unreal Engine SImage
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def set_brush(self, *args, **kwargs):
        pass

    def set_image(self, *args, **kwargs):
        pass

    def set_texture(self, *args, **kwargs):
        pass


class SLeafWidget(SWidget):
    """
    Unreal Engine SLeafWidget
    """
    pass


class SLevelViewport(SEditorViewport):
    """
    Unreal Engine SLevelViewport
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_world(self, *args, **kwargs):
        pass

    def set_exposure_settings(self, *args, **kwargs):
        pass

    def set_show_bounds(self, *args, **kwargs):
        pass

    def set_show_stats(self, *args, **kwargs):
        pass

    def set_view_mode(self, *args, **kwargs):
        pass


class SListView(STableViewBase):
    """
    Unreal Engine SListView
    """
    pass


class SMultiLineEditableText(SWidget):
    """
    Unreal Engine SMultiLineEditableText
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def clear_selection(self, *args, **kwargs):
        pass

    def get_plain_text(self, *args, **kwargs):
        pass

    def get_selected_text(self, *args, **kwargs):
        pass

    def get_text(self, *args, **kwargs):
        pass

    def select_all_text(self, *args, **kwargs):
        pass

    def set_text(self, *args, **kwargs):
        pass


class SNodePanel(SPanel):
    """
    Unreal Engine SNode Panel
    """
    pass


class SNumericEntryBox(SCompoundWidget):
    """
    Unreal Engine SNumericEntryBox
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SObjectPropertyEntryBox(SCompoundWidget):
    """
    Unreal Engine SObjectPropertyEntryBox
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SOverlay(SPanel):
    """
    Unreal Engine SOverlay
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def add_slot(self, *args, **kwargs):
        pass

    def get_num_widgets(self, *args, **kwargs):
        pass


class SPanel(SWidget):
    """
    Unreal Engine SPanel
    """
    pass


class SProgressBar(SLeafWidget):
    """
    Unreal Engine SProgressBar
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def set_percent(self, *args, **kwargs):
        pass


class SPythonComboBox(SPanel):
    """
    Unreal Engine SPythonComboBox
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def clear_selection(self, *args, **kwargs):
        pass

    def get_selected_item(self, *args, **kwargs):
        pass

    def set_selected_item(self, *args, **kwargs):
        pass


class SPythonEditorViewport(SEditorViewport):
    """
    Unreal Engine SPythonEditorViewport
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_editor_viewport_client(self, *args, **kwargs):
        pass

    def get_light(self, *args, **kwargs):
        pass

    def get_world(self, *args, **kwargs):
        pass

    def set_exposure_settings(self, *args, **kwargs):
        pass

    def set_light_brightness(self, *args, **kwargs):
        pass

    def set_light_color(self, *args, **kwargs):
        pass

    def set_light_direction(self, *args, **kwargs):
        pass

    def set_show_bounds(self, *args, **kwargs):
        pass

    def set_show_stats(self, *args, **kwargs):
        pass

    def set_sky_brightness(self, *args, **kwargs):
        pass

    def set_view_location(self, *args, **kwargs):
        pass

    def set_view_mode(self, *args, **kwargs):
        pass

    def set_view_rotation(self, *args, **kwargs):
        pass

    def simulate(self, *args, **kwargs):
        pass


class SPythonListView(SListView):
    """
    Unreal Engine SPythonListView
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def clear_selection(self, *args, **kwargs):
        pass

    def get_num_items_selected(self, *args, **kwargs):
        pass

    def get_selected_items(self, *args, **kwargs):
        pass

    def set_header_row(self, *args, **kwargs):
        pass

    def update_item_source_list(self, *args, **kwargs):
        pass


class SPythonMultiColumnTableRow(SCompoundWidget):
    """
    Unreal Engine SPythonMultiColumnTableRow
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SPythonShelf(SCompoundWidget):
    """
    Unreal Engine SPythonShelf
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SPythonTreeView(STreeView):
    """
    Unreal Engine SPythonTreeView
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def set_item_expansion(self, *args, **kwargs):
        pass


class SPythonWidget(SCompoundWidget):
    """
    Unreal Engine SPythonWidget
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def clear_content(self, *args, **kwargs):
        pass

    def set_active(self, *args, **kwargs):
        pass

    def set_content(self, *args, **kwargs):
        pass


class SRotatorInputBox(SCompoundWidget):
    """
    Unreal Engine SRotatorInputBox
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SScrollBox(SCompoundWidget):
    """
    Unreal Engine SScrollBox
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def add_slot(self, *args, **kwargs):
        pass

    def clear_children(self, *args, **kwargs):
        pass


class SSlider(SLeafWidget):
    """
    Unreal Engine SSlider
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_value(self, *args, **kwargs):
        pass

    def set_value(self, *args, **kwargs):
        pass


class SSpacer(SLeafWidget):
    """
    Unreal Engine SSpacer
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SSplitter(SPanel):
    """
    Unreal Engine SSplitter
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def add_slot(self, *args, **kwargs):
        pass


class STableViewBase(SCompoundWidget):
    """
    Unreal Engine STableViewBase
    """
    def request_list_refresh(self, *args, **kwargs):
        pass

    def set_item_height(self, *args, **kwargs):
        pass

    def set_item_width(self, *args, **kwargs):
        pass


class STextBlock(SLeafWidget):
    """
    Unreal Engine STextBlock
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def get_text(self, *args, **kwargs):
        pass

    def set_color_and_opacity(self, *args, **kwargs):
        pass

    def set_text(self, *args, **kwargs):
        pass


class STreeView(SListView):
    """
    Unreal Engine STreeView
    """
    def clear_expanded_items(self, *args, **kwargs):
        pass

    def request_tree_refresh(self, *args, **kwargs):
        pass


class SVectorInputBox(SCompoundWidget):
    """
    Unreal Engine SVectorInputBox
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """


class SVerticalBox(SBoxPanel):
    """
    Unreal Engine SVerticalBox
    """
    def __add__(self, value):
        """
        Return self+value.
        """

    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __radd__(self, value):
        """
        Return value+self.
        """

    def add_slot(self, *args, **kwargs):
        pass

    def num_slots(self, *args, **kwargs):
        pass


class SViewport(SCompoundWidget):
    """
    Unreal Engine SViewport
    """
    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def enable_stereo_rendering(self, *args, **kwargs):
        pass


class SWidget(object):
    """
    Unreal Engine SWidget
    """
    def __str__(self):
        """
        Return str(self).
        """

    def assign(self, *args, **kwargs):
        pass

    def bind_on_mouse_button_down(self, *args, **kwargs):
        pass

    def bind_on_mouse_button_up(self, *args, **kwargs):
        pass

    def bind_on_mouse_double_click(self, *args, **kwargs):
        pass

    def bind_on_mouse_move(self, *args, **kwargs):
        pass

    def get_cached_geometry(self, *args, **kwargs):
        pass

    def get_children(self, *args, **kwargs):
        pass

    def get_shared_reference_count(self, *args, **kwargs):
        pass

    def get_type(self, *args, **kwargs):
        pass

    def has_keyboard_focus(self, *args, **kwargs):
        pass

    def invalidate(self, *args, **kwargs):
        pass

    def new_ref(self, *args, **kwargs):
        pass

    def on_mouse_button_down(self, *args, **kwargs):
        pass

    def on_mouse_button_up(self, *args, **kwargs):
        pass

    def set_cursor(self, *args, **kwargs):
        pass

    def set_enabled(self, *args, **kwargs):
        pass

    def set_keyboard_focus(self, *args, **kwargs):
        pass

    def set_tooltip_text(self, *args, **kwargs):
        pass

    def set_visibility(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class SWindow(SCompoundWidget):
    """
    Unreal Engine SWindow
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __lshift__(self, value):
        """
        Return self<<value.
        """

    def __rlshift__(self, value):
        """
        Return value<<self.
        """

    def add_child(self, *args, **kwargs):
        pass

    def add_modal(self, *args, **kwargs):
        pass

    def bring_to_front(self, *args, **kwargs):
        pass

    def get_child_windows(self, *args, **kwargs):
        pass

    def get_handle(self, *args, **kwargs):
        pass

    def get_title(self, *args, **kwargs):
        pass

    def minimize(self, *args, **kwargs):
        pass

    def request_destroy(self, *args, **kwargs):
        pass

    def resize(self, *args, **kwargs):
        pass

    def set_as_owner(self, *args, **kwargs):
        pass

    def set_client_size(self, *args, **kwargs):
        pass

    def set_content(self, *args, **kwargs):
        pass

    def set_sizing_rule(self, *args, **kwargs):
        pass

    def set_title(self, *args, **kwargs):
        pass


class UClassesImporter(object):
    """
    Unreal Engine UClasses Importer
    """
    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class UObject(object):
    """
    Unreal Engine UObject wrapper
    """
    def __call__(self, *args, **kwargs):
        """
        Call self as a function.
        """

    def __delattr__(self, name):
        """
        Implement delattr(self, name).
        """

    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __setattr__(self, name, value):
        """
        Implement setattr(self, name, value).
        """

    def __str__(self):
        """
        Return str(self).
        """

    def actor_begin_play(self, *args, **kwargs):
        pass

    def actor_create_default_subobject(self, *args, **kwargs):
        pass

    def actor_destroy(self, *args, **kwargs):
        pass

    def actor_destroy_component(self, *args, **kwargs):
        pass

    def actor_has_component_of_type(self, *args, **kwargs):
        pass

    def actor_has_tag(self, *args, **kwargs):
        pass

    def actor_set_level_sequence(self, *args, **kwargs):
        pass

    def actor_spawn(self, *args, **kwargs):
        pass

    def add_actor_component(self, *args, **kwargs):
        pass

    def add_actor_local_offset(self, *args, **kwargs):
        pass

    def add_actor_local_rotation(self, *args, **kwargs):
        pass

    def add_actor_root_component(self, *args, **kwargs):
        pass

    def add_actor_world_offset(self, *args, **kwargs):
        pass

    def add_actor_world_rotation(self, *args, **kwargs):
        pass

    def add_angular_impulse(self, *args, **kwargs):
        pass

    def add_anim_composite_section(self, *args, **kwargs):
        pass

    def add_controller_pitch_input(self, *args, **kwargs):
        pass

    def add_controller_roll_input(self, *args, **kwargs):
        pass

    def add_controller_yaw_input(self, *args, **kwargs):
        pass

    def add_foliage_asset(self, *args, **kwargs):
        pass

    def add_force(self, *args, **kwargs):
        pass

    def add_function(self, *args, **kwargs):
        pass

    def add_impulse(self, *args, **kwargs):
        pass

    def add_instance_component(self, *args, **kwargs):
        pass

    def add_key_to_sequence(self, *args, **kwargs):
        pass

    def add_movement_input(self, *args, **kwargs):
        pass

    def add_new_raw_track(self, *args, **kwargs):
        pass

    def add_property(self, *args, **kwargs):
        pass

    def add_property_flags(self, *args, **kwargs):
        pass

    def add_python_component(self, *args, **kwargs):
        pass

    def add_to_root(self, *args, **kwargs):
        pass

    def add_torque(self, *args, **kwargs):
        pass

    def add_viewport_widget_content(self, *args, **kwargs):
        pass

    def all_actors(self, *args, **kwargs):
        pass

    def all_objects(self, *args, **kwargs):
        pass

    def anim_get_skeleton(self, *args, **kwargs):
        pass

    def anim_set_skeleton(self, *args, **kwargs):
        pass

    def apply_raw_anim_changes(self, *args, **kwargs):
        pass

    def as_dict(self, *args, **kwargs):
        pass

    def asset_can_reimport(self, *args, **kwargs):
        pass

    def asset_import_data(self, *args, **kwargs):
        pass

    def asset_import_data_set_sources(self, *args, **kwargs):
        pass

    def asset_reimport(self, *args, **kwargs):
        pass

    def attach_to_actor(self, *args, **kwargs):
        pass

    def attach_to_component(self, *args, **kwargs):
        pass

    def auto_root(self, *args, **kwargs):
        pass

    def bind_action(self, *args, **kwargs):
        pass

    def bind_axis(self, *args, **kwargs):
        pass

    def bind_event(self, *args, **kwargs):
        pass

    def bind_input_axis(self, *args, **kwargs):
        pass

    def bind_key(self, *args, **kwargs):
        pass

    def bind_pressed_key(self, *args, **kwargs):
        pass

    def bind_released_key(self, *args, **kwargs):
        pass

    def broadcast(self, *args, **kwargs):
        pass

    def call(self, *args, **kwargs):
        pass

    def call_function(self, *args, **kwargs):
        pass

    def can_crouch(self, *args, **kwargs):
        pass

    def can_jump(self, *args, **kwargs):
        pass

    def can_modify(self, *args, **kwargs):
        pass

    def capture_initialize(self, *args, **kwargs):
        pass

    def capture_load_from_config(self, *args, **kwargs):
        pass

    def capture_start(self, *args, **kwargs):
        pass

    def capture_stop(self, *args, **kwargs):
        pass

    def class_generated_by(self, *args, **kwargs):
        pass

    def class_get_config_name(self, *args, **kwargs):
        pass

    def class_get_flags(self, *args, **kwargs):
        pass

    def class_set_config_name(self, *args, **kwargs):
        pass

    def class_set_flags(self, *args, **kwargs):
        pass

    def clear_obj_flags(self, *args, **kwargs):
        pass

    def component_has_tag(self, *args, **kwargs):
        pass

    def component_is_registered(self, *args, **kwargs):
        pass

    def component_type_registry_invalidate_class(self, *args, **kwargs):
        pass

    def components(self, *args, **kwargs):
        pass

    def conditional_begin_destroy(self, *args, **kwargs):
        pass

    def create_default_subobject(self, *args, **kwargs):
        pass

    def create_landscape_info(self, *args, **kwargs):
        pass

    def create_material_instance_dynamic(self, *args, **kwargs):
        pass

    def create_player(self, *args, **kwargs):
        pass

    def create_widget(self, *args, **kwargs):
        pass

    def crouch(self, *args, **kwargs):
        pass

    def data_table_add_row(self, *args, **kwargs):
        pass

    def data_table_as_dict(self, *args, **kwargs):
        pass

    def data_table_as_json(self, *args, **kwargs):
        pass

    def data_table_find_row(self, *args, **kwargs):
        pass

    def data_table_get_all_rows(self, *args, **kwargs):
        pass

    def data_table_remove_row(self, *args, **kwargs):
        pass

    def data_table_rename_row(self, *args, **kwargs):
        pass

    def delegate_bind_ufunction(self, *args, **kwargs):
        pass

    def destroy_actor_component(self, *args, **kwargs):
        pass

    def destroy_component(self, *args, **kwargs):
        pass

    def destructible_apply_damage(self, *args, **kwargs):
        pass

    def disown(self, *args, **kwargs):
        pass

    def draw_debug_line(self, *args, **kwargs):
        pass

    def duplicate(self, *args, **kwargs):
        pass

    def enable_click_events(self, *args, **kwargs):
        pass

    def enable_input(self, *args, **kwargs):
        pass

    def enable_mouse_over_events(self, *args, **kwargs):
        pass

    def enum_names(self, *args, **kwargs):
        pass

    def enum_user_defined_names(self, *args, **kwargs):
        pass

    def enum_values(self, *args, **kwargs):
        pass

    def export_to_file(self, *args, **kwargs):
        pass

    def extract_bone_transform(self, *args, **kwargs):
        pass

    def extract_root_motion(self, *args, **kwargs):
        pass

    def factory_create_new(self, *args, **kwargs):
        pass

    def factory_import_object(self, *args, **kwargs):
        pass

    def find_actor_by_label(self, *args, **kwargs):
        pass

    def find_function(self, *args, **kwargs):
        pass

    def find_object(self, *args, **kwargs):
        pass

    def from_bytes(self, *args, **kwargs):
        pass

    def functions(self, *args, **kwargs):
        pass

    def game_viewport_client_get_window(self, *args, **kwargs):
        pass

    def game_viewport_client_set_rendering_flag(self, *args, **kwargs):
        pass

    def get_actor_bounds(self, *args, **kwargs):
        pass

    def get_actor_component(self, *args, **kwargs):
        pass

    def get_actor_component_by_class(self, *args, **kwargs):
        pass

    def get_actor_component_by_type(self, *args, **kwargs):
        pass

    def get_actor_components(self, *args, **kwargs):
        pass

    def get_actor_components_by_class(self, *args, **kwargs):
        pass

    def get_actor_components_by_tag(self, *args, **kwargs):
        pass

    def get_actor_components_by_type(self, *args, **kwargs):
        pass

    def get_actor_forward(self, *args, **kwargs):
        pass

    def get_actor_label(self, *args, **kwargs):
        pass

    def get_actor_location(self, *args, **kwargs):
        pass

    def get_actor_right(self, *args, **kwargs):
        pass

    def get_actor_root_component(self, *args, **kwargs):
        pass

    def get_actor_rotation(self, *args, **kwargs):
        pass

    def get_actor_scale(self, *args, **kwargs):
        pass

    def get_actor_transform(self, *args, **kwargs):
        pass

    def get_actor_up(self, *args, **kwargs):
        pass

    def get_actor_velocity(self, *args, **kwargs):
        pass

    def get_all_child_actors(self, *args, **kwargs):
        pass

    def get_anim_instance(self, *args, **kwargs):
        pass

    def get_archetype(self, *args, **kwargs):
        pass

    def get_archetype_instances(self, *args, **kwargs):
        pass

    def get_attached_actors(self, *args, **kwargs):
        pass

    def get_available_audio_byte_count(self, *args, **kwargs):
        pass

    def get_blend_parameter(self, *args, **kwargs):
        pass

    def get_bone_transform(self, *args, **kwargs):
        pass

    def get_cdo(self, *args, **kwargs):
        pass

    def get_class(self, *args, **kwargs):
        pass

    def get_component(self, *args, **kwargs):
        pass

    def get_component_by_class(self, *args, **kwargs):
        pass

    def get_component_by_type(self, *args, **kwargs):
        pass

    def get_components(self, *args, **kwargs):
        pass

    def get_components_by_class(self, *args, **kwargs):
        pass

    def get_components_by_tag(self, *args, **kwargs):
        pass

    def get_components_by_type(self, *args, **kwargs):
        pass

    def get_control_rotation(self, *args, **kwargs):
        pass

    def get_controlled_pawn(self, *args, **kwargs):
        pass

    def get_controller(self, *args, **kwargs):
        pass

    def get_current_level(self, *args, **kwargs):
        pass

    def get_display_name(self, *args, **kwargs):
        pass

    def get_editor_world_counterpart_actor(self, *args, **kwargs):
        pass

    def get_folder_path(self, *args, **kwargs):
        pass

    def get_foliage_instances(self, *args, **kwargs):
        pass

    def get_foliage_types(self, *args, **kwargs):
        pass

    def get_forward_vector(self, *args, **kwargs):
        pass

    def get_fproperty(self, *args, **kwargs):
        pass

    def get_full_name(self, *args, **kwargs):
        pass

    def get_game_viewport(self, *args, **kwargs):
        pass

    def get_hit_result_under_cursor(self, *args, **kwargs):
        pass

    def get_hud(self, *args, **kwargs):
        pass

    def get_inner(self, *args, **kwargs):
        pass

    def get_input_axis(self, *args, **kwargs):
        pass

    def get_instanced_foliage_actor_for_current_level(self, *args, **kwargs):
        pass

    def get_instanced_foliage_actor_for_level(self, *args, **kwargs):
        pass

    def get_key_prop(self, *args, **kwargs):
        pass

    def get_landscape_info(self, *args, **kwargs):
        pass

    def get_level_script_blueprint(self, *args, **kwargs):
        pass

    def get_levels(self, *args, **kwargs):
        pass

    def get_material_graph(self, *args, **kwargs):
        pass

    def get_material_scalar_parameter(self, *args, **kwargs):
        pass

    def get_material_static_switch_parameter(self, *args, **kwargs):
        pass

    def get_material_texture_parameter(self, *args, **kwargs):
        pass

    def get_material_vector_parameter(self, *args, **kwargs):
        pass

    def get_metadata(self, *args, **kwargs):
        pass

    def get_metadata_tag(self, *args, **kwargs):
        pass

    def get_name(self, *args, **kwargs):
        pass

    def get_num_players(self, *args, **kwargs):
        pass

    def get_num_spectators(self, *args, **kwargs):
        pass

    def get_obj_flags(self, *args, **kwargs):
        pass

    def get_outer(self, *args, **kwargs):
        pass

    def get_outermost(self, *args, **kwargs):
        pass

    def get_overlapping_actors(self, *args, **kwargs):
        pass

    def get_owner(self, *args, **kwargs):
        pass

    def get_path_name(self, *args, **kwargs):
        pass

    def get_pawn(self, *args, **kwargs):
        pass

    def get_physics_angular_velocity(self, *args, **kwargs):
        pass

    def get_physics_linear_velocity(self, *args, **kwargs):
        pass

    def get_player_camera_manager(self, *args, **kwargs):
        pass

    def get_player_controller(self, *args, **kwargs):
        pass

    def get_player_hud(self, *args, **kwargs):
        pass

    def get_player_pawn(self, *args, **kwargs):
        pass

    def get_property(self, *args, **kwargs):
        pass

    def get_property_array_dim(self, *args, **kwargs):
        pass

    def get_property_class(self, *args, **kwargs):
        pass

    def get_property_flags(self, *args, **kwargs):
        pass

    def get_property_struct(self, *args, **kwargs):
        pass

    def get_py_proxy(self, *args, **kwargs):
        pass

    def get_raw_animation_data(self, *args, **kwargs):
        pass

    def get_raw_animation_track(self, *args, **kwargs):
        pass

    def get_raw_mesh(self, *args, **kwargs):
        pass

    def get_relative_location(self, *args, **kwargs):
        pass

    def get_relative_rotation(self, *args, **kwargs):
        pass

    def get_relative_scale(self, *args, **kwargs):
        pass

    def get_relative_transform(self, *args, **kwargs):
        pass

    def get_right_vector(self, *args, **kwargs):
        pass

    def get_socket_actor_transform(self, *args, **kwargs):
        pass

    def get_socket_location(self, *args, **kwargs):
        pass

    def get_socket_rotation(self, *args, **kwargs):
        pass

    def get_socket_transform(self, *args, **kwargs):
        pass

    def get_socket_world_transform(self, *args, **kwargs):
        pass

    def get_spline_length(self, *args, **kwargs):
        pass

    def get_static_mesh_bounds(self, *args, **kwargs):
        pass

    def get_super_class(self, *args, **kwargs):
        pass

    def get_thumbnail(self, *args, **kwargs):
        pass

    def get_up_vector(self, *args, **kwargs):
        pass

    def get_value_prop(self, *args, **kwargs):
        pass

    def get_world(self, *args, **kwargs):
        pass

    def get_world_delta_seconds(self, *args, **kwargs):
        pass

    def get_world_location(self, *args, **kwargs):
        pass

    def get_world_location_at_distance_along_spline(self, *args, **kwargs):
        pass

    def get_world_rotation(self, *args, **kwargs):
        pass

    def get_world_scale(self, *args, **kwargs):
        pass

    def get_world_transform(self, *args, **kwargs):
        pass

    def get_world_type(self, *args, **kwargs):
        pass

    def graph_add_node(self, *args, **kwargs):
        pass

    def graph_add_node_call_function(self, *args, **kwargs):
        pass

    def graph_add_node_custom_event(self, *args, **kwargs):
        pass

    def graph_add_node_dynamic_cast(self, *args, **kwargs):
        pass

    def graph_add_node_event(self, *args, **kwargs):
        pass

    def graph_add_node_variable_get(self, *args, **kwargs):
        pass

    def graph_add_node_variable_set(self, *args, **kwargs):
        pass

    def graph_get_good_place_for_new_node(self, *args, **kwargs):
        pass

    def graph_reconstruct_node(self, *args, **kwargs):
        pass

    def graph_remove_node(self, *args, **kwargs):
        pass

    def has_metadata(self, *args, **kwargs):
        pass

    def has_metadata_tag(self, *args, **kwargs):
        pass

    def has_property(self, *args, **kwargs):
        pass

    def has_world(self, *args, **kwargs):
        pass

    def hud_draw_2d_line(self, *args, **kwargs):
        pass

    def hud_draw_line(self, *args, **kwargs):
        pass

    def hud_draw_rect(self, *args, **kwargs):
        pass

    def hud_draw_text(self, *args, **kwargs):
        pass

    def hud_draw_texture(self, *args, **kwargs):
        pass

    def import_custom_properties(self, *args, **kwargs):
        pass

    def input_axis(self, *args, **kwargs):
        pass

    def input_key(self, *args, **kwargs):
        pass

    def is_a(self, *args, **kwargs):
        pass

    def is_action_pressed(self, *args, **kwargs):
        pass

    def is_action_released(self, *args, **kwargs):
        pass

    def is_child_of(self, *args, **kwargs):
        pass

    def is_crouched(self, *args, **kwargs):
        pass

    def is_falling(self, *args, **kwargs):
        pass

    def is_flying(self, *args, **kwargs):
        pass

    def is_input_key_down(self, *args, **kwargs):
        pass

    def is_jumping(self, *args, **kwargs):
        pass

    def is_owned(self, *args, **kwargs):
        pass

    def is_rooted(self, *args, **kwargs):
        pass

    def is_valid(self, *args, **kwargs):
        pass

    def jump(self, *args, **kwargs):
        pass

    def landscape_export_to_mesh_description(self, *args, **kwargs):
        pass

    def landscape_import(self, *args, **kwargs):
        pass

    def launch(self, *args, **kwargs):
        pass

    def line_trace_multi_by_channel(self, *args, **kwargs):
        pass

    def line_trace_single_by_channel(self, *args, **kwargs):
        pass

    def make_unique_object_name(self, *args, **kwargs):
        pass

    def metadata_tags(self, *args, **kwargs):
        pass

    def modify(self, *args, **kwargs):
        pass

    def morph_target_get_deltas(self, *args, **kwargs):
        pass

    def morph_target_populate_deltas(self, *args, **kwargs):
        pass

    def node_allocate_default_pins(self, *args, **kwargs):
        pass

    def node_create_pin(self, *args, **kwargs):
        pass

    def node_find_pin(self, *args, **kwargs):
        pass

    def node_function_entry_set_pure(self, *args, **kwargs):
        pass

    def node_get_title(self, *args, **kwargs):
        pass

    def node_pin_default_value_changed(self, *args, **kwargs):
        pass

    def node_pin_type_changed(self, *args, **kwargs):
        pass

    def node_pins(self, *args, **kwargs):
        pass

    def node_reconstruct(self, *args, **kwargs):
        pass

    def node_set_purity(self, *args, **kwargs):
        pass

    def own(self, *args, **kwargs):
        pass

    def package_get_filename(self, *args, **kwargs):
        pass

    def package_is_dirty(self, *args, **kwargs):
        pass

    def play(self, *args, **kwargs):
        pass

    def play_sound_at_location(self, *args, **kwargs):
        pass

    def posses(self, *args, **kwargs):
        pass

    def post_edit_change(self, *args, **kwargs):
        pass

    def post_edit_change_property(self, *args, **kwargs):
        pass

    def pre_edit_change(self, *args, **kwargs):
        pass

    def project_world_location_to_screen(self, *args, **kwargs):
        pass

    def properties(self, *args, **kwargs):
        pass

    def queue_audio(self, *args, **kwargs):
        pass

    def quit_game(self, *args, **kwargs):
        pass

    def register_component(self, *args, **kwargs):
        pass

    def remove_all_viewport_widgets(self, *args, **kwargs):
        pass

    def remove_from_root(self, *args, **kwargs):
        pass

    def remove_metadata_tag(self, *args, **kwargs):
        pass

    def remove_viewport_widget_content(self, *args, **kwargs):
        pass

    def render_target_get_data(self, *args, **kwargs):
        pass

    def render_target_get_data_to_buffer(self, *args, **kwargs):
        pass

    def render_thumbnail(self, *args, **kwargs):
        pass

    def reset_audio(self, *args, **kwargs):
        pass

    def reset_obj_flags(self, *args, **kwargs):
        pass

    def restart_level(self, *args, **kwargs):
        pass

    def save_config(self, *args, **kwargs):
        pass

    def save_package(self, *args, **kwargs):
        pass

    def sequencer_add_actor(self, *args, **kwargs):
        pass

    def sequencer_add_actor_component(self, *args, **kwargs):
        pass

    def sequencer_add_camera(self, *args, **kwargs):
        pass

    def sequencer_add_camera_cut_track(self, *args, **kwargs):
        pass

    def sequencer_add_master_track(self, *args, **kwargs):
        pass

    def sequencer_add_possessable(self, *args, **kwargs):
        pass

    def sequencer_add_track(self, *args, **kwargs):
        pass

    def sequencer_changed(self, *args, **kwargs):
        pass

    def sequencer_create_folder(self, *args, **kwargs):
        pass

    def sequencer_find_possessable(self, *args, **kwargs):
        pass

    def sequencer_find_spawnable(self, *args, **kwargs):
        pass

    def sequencer_folders(self, *args, **kwargs):
        pass

    def sequencer_get_camera_cut_track(self, *args, **kwargs):
        pass

    def sequencer_get_display_name(self, *args, **kwargs):
        pass

    def sequencer_get_playback_range(self, *args, **kwargs):
        pass

    def sequencer_get_selection_range(self, *args, **kwargs):
        pass

    def sequencer_import_fbx_transform(self, *args, **kwargs):
        pass

    def sequencer_make_new_spawnable(self, *args, **kwargs):
        pass

    def sequencer_master_tracks(self, *args, **kwargs):
        pass

    def sequencer_possessable_tracks(self, *args, **kwargs):
        pass

    def sequencer_possessables(self, *args, **kwargs):
        pass

    def sequencer_possessables_guid(self, *args, **kwargs):
        pass

    def sequencer_remove_camera_cut_track(self, *args, **kwargs):
        pass

    def sequencer_remove_master_track(self, *args, **kwargs):
        pass

    def sequencer_remove_possessable(self, *args, **kwargs):
        pass

    def sequencer_remove_spawnable(self, *args, **kwargs):
        pass

    def sequencer_remove_track(self, *args, **kwargs):
        pass

    def sequencer_section_add_key(self, *args, **kwargs):
        pass

    def sequencer_sections(self, *args, **kwargs):
        pass

    def sequencer_set_display_name(self, *args, **kwargs):
        pass

    def sequencer_set_playback_range(self, *args, **kwargs):
        pass

    def sequencer_set_section_camera_guid(self, *args, **kwargs):
        pass

    def sequencer_set_section_range(self, *args, **kwargs):
        pass

    def sequencer_set_view_range(self, *args, **kwargs):
        pass

    def sequencer_set_working_range(self, *args, **kwargs):
        pass

    def sequencer_track_add_section(self, *args, **kwargs):
        pass

    def sequencer_track_sections(self, *args, **kwargs):
        pass

    def set_actor_hidden_in_game(self, *args, **kwargs):
        pass

    def set_actor_label(self, *args, **kwargs):
        pass

    def set_actor_location(self, *args, **kwargs):
        pass

    def set_actor_rotation(self, *args, **kwargs):
        pass

    def set_actor_scale(self, *args, **kwargs):
        pass

    def set_actor_transform(self, *args, **kwargs):
        pass

    def set_blend_parameter(self, *args, **kwargs):
        pass

    def set_current_level(self, *args, **kwargs):
        pass

    def set_folder_path(self, *args, **kwargs):
        pass

    def set_level_sequence_asset(self, *args, **kwargs):
        pass

    def set_material(self, *args, **kwargs):
        pass

    def set_material_by_name(self, *args, **kwargs):
        pass

    def set_material_parent(self, *args, **kwargs):
        pass

    def set_material_scalar_parameter(self, *args, **kwargs):
        pass

    def set_material_static_switch_parameter(self, *args, **kwargs):
        pass

    def set_material_texture_parameter(self, *args, **kwargs):
        pass

    def set_material_vector_parameter(self, *args, **kwargs):
        pass

    def set_metadata(self, *args, **kwargs):
        pass

    def set_metadata_tag(self, *args, **kwargs):
        pass

    def set_name(self, *args, **kwargs):
        pass

    def set_obj_flags(self, *args, **kwargs):
        pass

    def set_outer(self, *args, **kwargs):
        pass

    def set_physics_angular_velocity(self, *args, **kwargs):
        pass

    def set_physics_linear_velocity(self, *args, **kwargs):
        pass

    def set_player_hud(self, *args, **kwargs):
        pass

    def set_property(self, *args, **kwargs):
        pass

    def set_property_flags(self, *args, **kwargs):
        pass

    def set_relative_location(self, *args, **kwargs):
        pass

    def set_relative_rotation(self, *args, **kwargs):
        pass

    def set_relative_scale(self, *args, **kwargs):
        pass

    def set_relative_transform(self, *args, **kwargs):
        pass

    def set_simulate_physics(self, *args, **kwargs):
        pass

    def set_skeletal_mesh(self, *args, **kwargs):
        pass

    def set_slate_widget(self, *args, **kwargs):
        pass

    def set_timer(self, *args, **kwargs):
        pass

    def set_view_target(self, *args, **kwargs):
        pass

    def set_world_location(self, *args, **kwargs):
        pass

    def set_world_rotation(self, *args, **kwargs):
        pass

    def set_world_scale(self, *args, **kwargs):
        pass

    def set_world_transform(self, *args, **kwargs):
        pass

    def show_mouse_cursor(self, *args, **kwargs):
        pass

    def simple_move_to_location(self, *args, **kwargs):
        pass

    def skeletal_mesh_build_lod(self, *args, **kwargs):
        pass

    def skeletal_mesh_get_active_bone_indices(self, *args, **kwargs):
        pass

    def skeletal_mesh_get_bone_map(self, *args, **kwargs):
        pass

    def skeletal_mesh_get_lod(self, *args, **kwargs):
        pass

    def skeletal_mesh_get_raw_indices(self, *args, **kwargs):
        pass

    def skeletal_mesh_get_required_bones(self, *args, **kwargs):
        pass

    def skeletal_mesh_get_soft_vertices(self, *args, **kwargs):
        pass

    def skeletal_mesh_lods_num(self, *args, **kwargs):
        pass

    def skeletal_mesh_register_morph_target(self, *args, **kwargs):
        pass

    def skeletal_mesh_sections_num(self, *args, **kwargs):
        pass

    def skeletal_mesh_set_active_bone_indices(self, *args, **kwargs):
        pass

    def skeletal_mesh_set_bone_map(self, *args, **kwargs):
        pass

    def skeletal_mesh_set_required_bones(self, *args, **kwargs):
        pass

    def skeletal_mesh_set_skeleton(self, *args, **kwargs):
        pass

    def skeletal_mesh_set_soft_vertices(self, *args, **kwargs):
        pass

    def skeletal_mesh_to_import_vertex_map(self, *args, **kwargs):
        pass

    def skeleton_add_bone(self, *args, **kwargs):
        pass

    def skeleton_bones_get_num(self, *args, **kwargs):
        pass

    def skeleton_find_bone_index(self, *args, **kwargs):
        pass

    def skeleton_get_bone_name(self, *args, **kwargs):
        pass

    def skeleton_get_parent_index(self, *args, **kwargs):
        pass

    def skeleton_get_ref_bone_pose(self, *args, **kwargs):
        pass

    def sound_get_data(self, *args, **kwargs):
        pass

    def sound_set_data(self, *args, **kwargs):
        pass

    def static_mesh_build(self, *args, **kwargs):
        pass

    def static_mesh_create_body_setup(self, *args, **kwargs):
        pass

    def static_mesh_generate_kdop10x(self, *args, **kwargs):
        pass

    def static_mesh_generate_kdop10y(self, *args, **kwargs):
        pass

    def static_mesh_generate_kdop10z(self, *args, **kwargs):
        pass

    def static_mesh_generate_kdop18(self, *args, **kwargs):
        pass

    def static_mesh_generate_kdop26(self, *args, **kwargs):
        pass

    def static_mesh_import_lod(self, *args, **kwargs):
        pass

    def static_mesh_set_collision_for_lod(self, *args, **kwargs):
        pass

    def static_mesh_set_shadow_for_lod(self, *args, **kwargs):
        pass

    def stop_jumping(self, *args, **kwargs):
        pass

    def struct_add_variable(self, *args, **kwargs):
        pass

    def struct_get_variables(self, *args, **kwargs):
        pass

    def struct_move_variable_down(self, *args, **kwargs):
        pass

    def struct_move_variable_up(self, *args, **kwargs):
        pass

    def struct_remove_variable(self, *args, **kwargs):
        pass

    def take_widget(self, *args, **kwargs):
        pass

    def texture_get_data(self, *args, **kwargs):
        pass

    def texture_get_height(self, *args, **kwargs):
        pass

    def texture_get_source_data(self, *args, **kwargs):
        pass

    def texture_get_width(self, *args, **kwargs):
        pass

    def texture_has_alpha_channel(self, *args, **kwargs):
        pass

    def texture_set_data(self, *args, **kwargs):
        pass

    def texture_set_source_data(self, *args, **kwargs):
        pass

    def texture_update_resource(self, *args, **kwargs):
        pass

    def to_bytearray(self, *args, **kwargs):
        pass

    def to_bytes(self, *args, **kwargs):
        pass

    def unbind_event(self, *args, **kwargs):
        pass

    def uncrouch(self, *args, **kwargs):
        pass

    def unposses(self, *args, **kwargs):
        pass

    def unregister_component(self, *args, **kwargs):
        pass

    def update_raw_track(self, *args, **kwargs):
        pass

    def vlog(self, *args, **kwargs):
        pass

    def vlog_cylinder(self, *args, **kwargs):
        pass

    def was_input_key_just_pressed(self, *args, **kwargs):
        pass

    def was_input_key_just_released(self, *args, **kwargs):
        pass

    def world_create_folder(self, *args, **kwargs):
        pass

    def world_delete_folder(self, *args, **kwargs):
        pass

    def world_exec(self, *args, **kwargs):
        pass

    def world_folders(self, *args, **kwargs):
        pass

    def world_rename_folder(self, *args, **kwargs):
        pass

    def world_tick(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class UScriptStruct(object):
    """
    Unreal Engine Editor UScriptStruct
    """
    def __delattr__(self, name):
        """
        Implement delattr(self, name).
        """

    def __eq__(self, value):
        """
        Return self==value.
        """

    def __ge__(self, value):
        """
        Return self>=value.
        """

    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    def __gt__(self, value):
        """
        Return self>value.
        """

    def __init__(self, *args, **kwargs):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    def __le__(self, value):
        """
        Return self<=value.
        """

    def __lt__(self, value):
        """
        Return self<value.
        """

    def __ne__(self, value):
        """
        Return self!=value.
        """

    def __setattr__(self, name, value):
        """
        Implement setattr(self, name, value).
        """

    def __str__(self):
        """
        Return str(self).
        """

    def as_dict(self, *args, **kwargs):
        pass

    def clone(self, *args, **kwargs):
        pass

    def fields(self, *args, **kwargs):
        pass

    def get_field(self, *args, **kwargs):
        pass

    def get_field_array_dim(self, *args, **kwargs):
        pass

    def get_struct(self, *args, **kwargs):
        pass

    def ref(self, *args, **kwargs):
        pass

    def set_field(self, *args, **kwargs):
        pass

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """

    __hash__ = "None" # DATA


class UStructsImporter(object):
    """
    Unreal Engine UStructs Importer
    """
    def __getattribute__(self, name):
        """
        Return getattr(self, name).
        """

    @staticmethod
    def __new__(type, *args, **kwargs):
        """
        Create and return a new object.  See help(type) for accurate signature.
        """


class event(object):
    def __call__(self, f):
        """
        Call self as a function.
        """

    def __init__(self, event_signature):
        """
        Initialize self.  See help(type(self)) for accurate signature.
        """

    __module__ = '__main__' # DATA


