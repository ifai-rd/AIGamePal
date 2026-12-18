import bpy, numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath="/home/user/aigamepal/assets/pets/velissea/velissea.glb")
obj=[o for o in bpy.context.scene.objects if o.type=="MESH"][0]
m0=obj.data.materials[0]
base=next(n for n in m0.node_tree.nodes if n.type=="TEX_IMAGE").image
W,H=base.size; px=np.array(base.pixels[:],dtype=np.float32).reshape(H,W,4)
nim=bpy.data.images.load("/tmp/lt/flat.png"); nim.colorspace_settings.name="Non-Color"
R={"Skin":(0.65,0.0),"Hair":(0.55,0.0),"Cloth":(1.0,0.0),"Metal":(0.4,1.0)}
mats={}
for nm,(r,mt) in R.items():
    m=m0.copy(); m.name=nm; mats[nm]=m
    nt=m.node_tree; b=next(n for n in nt.nodes if n.type=="BSDF_PRINCIPLED")
    for i in ("Roughness","Metallic"):
        for l in list(b.inputs[i].links): nt.links.remove(l)
    b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=mt
    t=nt.nodes.new("ShaderNodeTexImage"); t.image=nim
    nm_=nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t.outputs["Color"],nm_.inputs["Color"]); nt.links.new(nm_.outputs["Normal"],b.inputs["Normal"])
me=obj.data; me.materials.clear()
order=["Skin","Hair","Cloth","Metal"]
for k in order: me.materials.append(mats[k])
uv=me.uv_layers.active.data
cnt={k:0 for k in order}
for p in me.polygons:
    u=sum(uv[i].uv.x for i in p.loop_indices)/p.loop_total; v=sum(uv[i].uv.y for i in p.loop_indices)/p.loop_total
    x=min(W-1,max(0,int(u*W))); y=min(H-1,max(0,int(v*H)))
    X=u*512; Y=(1-v)*512
    if (X<255 and Y<128) or (95<=X<200 and Y>=415) or (200<=X<300 and 385<=Y<440): k="Skin"
    elif (255<=X<380 and Y<128) or (X>=380 and Y<170) or (X<150 and 130<=Y<245): k="Hair"
    elif 95<=X<200 and 388<=Y<415: k="Metal"
    else: k="Cloth"
    p.material_index=order.index(k); cnt[k]+=1
print("COUNT",cnt)
bpy.ops.export_scene.gltf(filepath="/tmp/lt/Velissea.glb", export_format="GLB")
