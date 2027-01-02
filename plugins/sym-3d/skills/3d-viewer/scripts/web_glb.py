"""blender -b --factory-startup -P web_glb.py -- <in.glb> <out.glb> [target_tris] : light copy of any candidate for the viewer (a GLB with morph targets is copied as is)."""
import bpy, sys, os
a = sys.argv[sys.argv.index("--") + 1:]; src, out = map(os.path.abspath, a[:2]); target = int(a[2]) if len(a) > 2 else 52000
bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True); bpy.context.scene.render.fps = 24
bpy.ops.import_scene.gltf(filepath=src)
arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None) # 小物など、骨のない物は None
ms = [o for o in bpy.data.objects if o.type == "MESH" and (arm is None or o.parent == arm or any(m.type == "ARMATURE" for m in o.modifiers))]
if any(o.data.shape_keys for o in ms): # 補正（モーフ）入りは、読み直して書くと補正の動きと面の向きが抜けるので、軽くせずに写す
    import shutil; shutil.copyfile(src, out); print("WEB モーフ入りなので、そのまま写した", os.path.getsize(out)); sys.exit(0)
n = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons); tot = sum(map(n, ms)); r = target / tot
for o in ms:
    if r < 1 and n(o) > 1500 and not o.data.shape_keys:
        bpy.context.view_layer.objects.active = o
        w = o.modifiers.new("weld", "WELD"); w.merge_threshold = 1e-6; m = o.modifiers.new("dec", "DECIMATE"); m.ratio = max(r, 1500 / n(o))
        for k, x in enumerate(("weld", "dec")): bpy.ops.object.modifier_move_to_index(modifier=x, index=0); bpy.ops.object.modifier_apply(modifier=x)
        o.data.shade_smooth()
bpy.ops.object.select_all(action="DESELECT")
for o in [arm] * bool(arm) + ms: o.select_set(True)
bpy.context.view_layer.objects.active = arm or ms[0]
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="ACTIONS", export_anim_slide_to_zero=True, export_texcoords=any(m.node_tree and any(x.type == "TEX_IMAGE" for x in m.node_tree.nodes) for m in bpy.data.materials))
print("WEB", tot, "->", sum(map(n, ms)), os.path.getsize(out))
