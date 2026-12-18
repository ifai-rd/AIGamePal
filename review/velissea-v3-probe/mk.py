import bpy, sys
from mathutils import Vector
src, mode, out = sys.argv[1:4]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
ob = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
me = ob.data
mats = [m.name for m in me.materials]
si = mats.index('Skin')
zs = [v.co.z for v in me.vertices]; zmin, zmax = min(zs), max(zs)
# 头部：skin 面里最高的一团；以 z 阈值区分（身高 80% 以上算头脸）
thr = zmin + (zmax - zmin) * 0.80
uv = me.uv_layers.active.data
head = [p for p in me.polygons if p.material_index == si and p.center.z >= thr]
body = [p for p in me.polygons if p.material_index == si and p.center.z < thr]
print("skin faces head", len(head), "body", len(body), "thr", thr)
if mode == "uv":
    # 头脸 skin 的 UV 质心，身体 skin 全部挪过去（颜色会变成一片肤色，只为看青色还在不在）
    from PIL import Image
    im = Image.open('/tmp/v3chk/basecolor.png').convert('RGB'); W, H = im.size
    best = None
    for p in head:
        for li in p.loop_indices:
            u, v = uv[li].uv
            px = im.getpixel((min(W-1, int(u*W)), min(H-1, int((1-v)*H))))
            d = sum((a-b)**2 for a, b in zip(px, (254, 220, 214)))
            if best is None or d < best[0]: best = (d, Vector((u, v)), px)
    c = best[1]; print("face texel", best[2])
    print("face uv centroid", tuple(c))
    for p in body:
        for li in p.loop_indices: uv[li].uv = c
else:
    m2 = me.materials['Skin'].copy(); m2.name = 'SkinBody'
    me.materials.append(m2); bi = len(me.materials) - 1
    for p in body: p.material_index = bi
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
