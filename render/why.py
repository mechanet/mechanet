"""§89: which part of a scene makes Windows and Linux give different frames. Runs INSIDE Blender: blender -b --factory-startup --python why.py -- scenes folder, out folder, CPU|CUDA, threads"""
import bpy, os, sys
D, O, DEV, TH = sys.argv[sys.argv.index("--")+1:]; os.makedirs(O, exist_ok=True)
def dark(s):                                                                     # the glowing ball goes out
    for m in bpy.data.materials:
        for n in (m.node_tree.nodes if m.use_nodes else ()):
            if n.type == "BSDF_PRINCIPLED": n.inputs["Emission Strength"].default_value = 0
def flat(s):
    for m in bpy.data.materials:
        for n in (list(m.node_tree.nodes) if m.use_nodes else ()):
            if n.type == "BUMP": m.node_tree.nodes.remove(n)
def still(s): s.render.use_motion_blur = False
def tree(s): s.cycles.use_light_tree = False
V = {"as_is": (), "again": (), "no_tree": (tree,), "no_blur": (still,), "no_relief": (flat,), "no_glow": (dark,), "no_blur_no_tree": (still, tree)}
for scene in ("light", "hard"):
    for name, F in V.items():
        if scene == "hard" and name not in ("as_is", "no_tree"): continue
        bpy.ops.wm.open_mainfile(filepath=os.path.join(D, scene+".blend")); s = bpy.context.scene; r = s.render; c = s.cycles; [f(s) for f in F]
        c.device = "CPU"; r.threads_mode = "FIXED"; r.threads = int(TH); c.use_denoising = False; r.use_compositing = False; r.resolution_percentage = 50; i = r.image_settings; i.file_format = "OPEN_EXR"; i.color_mode = "RGB"; i.color_depth = "32"; i.exr_codec = "ZIP"; r.use_file_extension = False
        if DEV != "CPU":
            p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = DEV; p.refresh_devices(); [setattr(d, "use", d.type == DEV) for d in p.devices]; assert p.has_active_device(); c.device = "GPU"
        r.filepath = os.path.join(O, f"{scene}_{name}.exr"); bpy.ops.render.render(write_still=True); print("@@", scene, name, c.samples, "light tree", c.use_light_tree, "objects that shine", sum(o.type == "LIGHT" for o in s.objects), flush=True)
