"""Runs inside Blender: which graphics card can really render here. For every kind it renders one tiny picture, because a card that is only listed may still refuse to work.
Our own script and an empty scene, so no locked room is needed. Prints one line: CARD {"kind", "name", "sec"} or CARD null.
The same scene is saved to the path after "--": the window then renders it in the locked room, as real work goes."""
import bpy, json, sys, time
s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.samples = 4; s.render.resolution_x = s.render.resolution_y = 64; s.render.resolution_percentage = 100
p = bpy.context.preferences.addons["cycles"].preferences; found = None
for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
    try:
        p.compute_device_type = kind; p.refresh_devices(); n = 0; name = ""
        for d in p.devices:
            d.use = d.type == kind and n == 0
            if d.type == kind: n += 1; name = name or d.name
        if not n or not p.has_active_device(): continue
        s.cycles.device = "GPU"; t = time.time(); r = bpy.ops.render.render()
        if "FINISHED" in r: found = {"kind": kind, "name": name, "sec": round(time.time()-t, 1)}; break
    except Exception as e: print("no", kind, e, file=sys.stderr)      # this kind does not exist on this computer
if found and "--" in sys.argv: s.cycles.device = "CPU"; s.frame_start = s.frame_end = 1; bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--")+1], check_existing=False)
print("CARD "+json.dumps(found), flush=True)
