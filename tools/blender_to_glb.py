"""用 Blender 命令行把 .fbx / .obj / .blend / .dae / .stl 转成 .glb（不用打开界面）。
用法：blender -b -P tools/blender_to_glb.py -- 输入文件 输出.glb
（.blend 文件：blender -b 输入.blend -P tools/blender_to_glb.py -- - 输出.glb）"""
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
src, dst = args[0], args[1]
if src != "-":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = src.rsplit(".", 1)[-1].lower()
    imp = {"fbx": bpy.ops.import_scene.fbx, "obj": bpy.ops.wm.obj_import, "glb": bpy.ops.import_scene.gltf,
           "gltf": bpy.ops.import_scene.gltf, "dae": bpy.ops.wm.collada_import, "stl": bpy.ops.wm.stl_import}.get(ext)
    if not imp:
        sys.exit(f"不认识的格式：{ext}")
    imp(filepath=src)
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_apply=True)
print("已导出", dst)
