bl_info = {
    "name": "DentalCore CAD",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "category": "Import-Export",
    "location": "Vista 3D > Barra lateral > DentalCore CAD",
}

import bpy
from bpy_extras.io_utils import ExportHelper, ImportHelper


class DentalCoreImportar(bpy.types.Operator, ImportHelper):
    bl_idname = "dentalcore.importar"
    bl_label = "Importar STL en mm"
    bl_options = {'UNDO'}
    filename_ext = ".stl"
    filter_glob: bpy.props.StringProperty(default="*.stl", options={'HIDDEN'})

    def execute(self, context):
        return bpy.ops.wm.stl_import(
            filepath=self.filepath, use_scene_unit=False,
            global_scale=0.001 / context.scene.unit_settings.scale_length,
        )


class DentalCoreExportar(bpy.types.Operator, ExportHelper):
    bl_idname = "dentalcore.exportar"
    bl_label = "Exportar selección en mm"
    filename_ext = ".stl"

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and bool(context.selected_objects) and all(
            obj.type == 'MESH' for obj in context.selected_objects
        )

    def execute(self, context):
        return bpy.ops.wm.stl_export(
            filepath=self.filepath, export_selected_objects=True,
            use_scene_unit=False, apply_modifiers=True,
            global_scale=1000 * context.scene.unit_settings.scale_length,
        )


class DentalCorePanel(bpy.types.Panel):
    bl_idname = "VIEW3D_PT_dentalcore"
    bl_label = "DentalCore CAD"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "DentalCore CAD"

    def draw(self, context):
        self.layout.operator("dentalcore.importar")
        self.layout.operator("dentalcore.exportar")
        self.layout.label(text="Solo mallas en modo Objeto")


CLASES = (DentalCoreImportar, DentalCoreExportar, DentalCorePanel)


def register():
    for clase in CLASES:
        bpy.utils.register_class(clase)


def unregister():
    for clase in reversed(CLASES):
        bpy.utils.unregister_class(clase)
