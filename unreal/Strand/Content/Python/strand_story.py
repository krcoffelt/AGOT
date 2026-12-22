"""Makes the light of the lamps and torches in the last scene. Called by init_unreal.py."""
import unreal

E, P, LIB, TOOLS = unreal, unreal.MaterialProperty, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()

def build():
    path = '/Game/Strand/M_StoryLight'
    if unreal.EditorAssetLibrary.does_asset_exist(path): return
    m = TOOLS.create_asset('M_StoryLight', '/Game/Strand', E.Material, E.MaterialFactoryNew()); m.set_editor_property('shading_model', E.MaterialShadingModel.MSM_UNLIT)
    c = LIB.create_material_expression(m, E.MaterialExpressionConstant3Vector, -400, 0); c.set_editor_property('constant', E.LinearColor(60, 27, 7, 1))      # far brighter than the scene, so that it glows
    LIB.connect_material_property(c, '', P.MP_EMISSIVE_COLOR); LIB.set_material_usage(m, E.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES); LIB.recompile_material(m); unreal.EditorAssetLibrary.save_asset(path)
    unreal.log('Gullmarch Strand: story light ready')
