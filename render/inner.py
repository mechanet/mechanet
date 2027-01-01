"""§79: runs INSIDE Blender, in a locked room (§50). One start, many frames.
do = info: what is in the file, and removal of the user name | frames: frames without denoising | tile: a piece of one frame | finish: denoise and save in the colours of the scene | clip: finished pictures into one film, without a scene"""
import bpy, json, os, re, sys, time
Q = json.load(open(sys.argv[sys.argv.index("--")+1], encoding="utf8")); R = {}; O = Q["out"]; LIMIT = 300 << 20
def done(): json.dump(R, open(os.path.join(O, "r.tmp"), "w", encoding="utf8"), ensure_ascii=False); os.replace(os.path.join(O, "r.tmp"), os.path.join(O, "result.json"))
def missing():
    r = []
    for im in bpy.data.images:
        if im.source in ("FILE", "SEQUENCE", "MOVIE", "TILED") and not im.packed_file and not len(im.packed_files) and im.users: r.append(im.filepath.replace("\\", "/").split("/")[-1] or im.name)
    for L in (bpy.data.libraries, bpy.data.cache_files, [v for v in bpy.data.volumes if not v.packed_file and v.filepath]): r += [x.filepath.replace("\\", "/").split("/")[-1] or x.name for x in L]      # not basename: Windows takes "//tree.blend" for a name of a computer
    return sorted({x for x in r if x})
def clean(src, dst):
    """Erase the user name from paths. The length stays the same, so the file remains intact."""
    b = open(src, "rb").read()
    if b[:4] == b"\x28\xb5\x2f\xfd":
        import io, zstandard
        with zstandard.ZstdDecompressor().stream_reader(io.BytesIO(b), read_across_frames=True) as z: b = z.read(LIMIT+1)
    elif b[:2] == b"\x1f\x8b":
        import gzip
        with gzip.open(src) as z: b = z.read(LIMIT+1)
    if len(b) > LIMIT: raise RuntimeError("unpacked file is larger than 300 MB")
    n = 0
    def f(m): nonlocal n; n += m[2].strip(b"x") != b""; return m[1]+b"x"*len(m[2])
    b = re.sub(rb"((?:[\\/]+Users|/home)[\\/]+)([^\\/\x00-\x1f:*?\"<>|]{1,80})", f, b, flags=re.I); open(dst, "wb").write(b); return n
def device(kind):
    if kind == "CPU": return "CPU"
    p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = kind; p.refresh_devices(); n = 0
    for d in p.devices: d.use = d.type == kind and n == 0; n += d.type == kind
    if not p.has_active_device(): raise RuntimeError("graphics card did not start, update the driver")      # otherwise Blender silently renders on the processor
    return "GPU"
def raw_format(i, multi=False):
    i.file_format = "OPEN_EXR_MULTILAYER" if multi else "OPEN_EXR"; i.color_mode = "RGB"; i.color_depth = "32"; i.exr_codec = "ZIP"
def plain(r):
    r.use_multiview = False; r.use_sequencer = False; r.use_file_extension = False; r.use_border = False
    for a in dir(r):
        if a.startswith("use_stamp"): setattr(r, a, False)

def glows(tree, seen):
    """does this material shine: an emission with a colour and a strength, directly or inside a group"""
    if not tree or tree.name in seen: return False
    seen.add(tree.name)
    for n in tree.nodes:
        if n.mute: continue
        if n.type == "GROUP" and glows(n.node_tree, seen): return True
        if n.type not in ("EMISSION", "BSDF_PRINCIPLED", "PRINCIPLED_VOLUME", "EEVEE_SPECULAR"): continue
        q = [x for x in n.inputs if "strength" in x.name.lower() or "intensity" in x.name.lower()]
        if any(x.is_linked or x.default_value > 0 for x in q if x.type == "VALUE"): return True
    return False
def shining(s):
    """§89: with the light tree such objects give different rays on Windows and on Linux, so the scene must stay within one system. Lamps and the sky are fine"""
    return any(m.material and m.material.use_nodes and glows(m.material.node_tree, set()) for o in s.objects if o.type not in ("LIGHT", "CAMERA") for m in o.material_slots) or any(o.instance_type == "COLLECTION" and o.instance_collection and any(m.material and m.material.use_nodes and glows(m.material.node_tree, set()) for x in o.instance_collection.all_objects for m in x.material_slots) for o in s.objects)

def clip():
    """§110: finished pictures into an MP4 (H.264). Their colours are final, so they go through unchanged; H.264 needs even sides: an odd side loses one pixel"""
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; r = s.render; F = Q["frames"]; f = min(240, max(1, Q["fps"])); n = round(f) if abs(f-round(f)) < 1e-4 else int(f)+1
    ed = s.sequence_editor_create(); S = getattr(ed, "strips", None) or ed.sequences; x = S.new_image("film", os.path.join(Q["raw"], f"{F[0]}.png"), 1, 1, fit_method="ORIGINAL")
    for k in F[1:]: x.elements.append(f"{k}.png")
    x.frame_final_duration = len(F); s.frame_start, s.frame_end = 1, len(F); w, h = x.elements[0].orig_width, x.elements[0].orig_height; r.resolution_x, r.resolution_y, r.resolution_percentage = w//2*2, h//2*2, 100
    s.view_settings.view_transform = "Standard"; s.sequencer_colorspace_settings.name = "sRGB"; plain(r); r.engine = "CYCLES"; r.use_sequencer = True; r.use_compositing = False; r.fps, r.fps_base = n, n/f; r.threads_mode = "FIXED"; r.threads = Q.get("threads") or 6
    r.image_settings.file_format = "FFMPEG"; m = r.ffmpeg; m.format = "MPEG4"; m.codec = "H264"; m.constant_rate_factor = "HIGH"; m.ffmpeg_preset = "GOOD"; m.audio_codec = "NONE"; r.filepath = os.path.join(O, "clip.mp4"); t = time.time(); bpy.ops.render.render(animation=True); R["sec"] = [round(time.time()-t, 2)]

try:
    if Q["do"] == "clip": clip(); done(); sys.exit(0)
    bpy.ops.wm.open_mainfile(filepath=Q["scene"], use_scripts=False, load_ui=False); s = bpy.context.scene; r = s.render; c = s.cycles; i = r.image_settings
    w, h = r.resolution_x*r.resolution_percentage//100, r.resolution_y*r.resolution_percentage//100; V = [v for v in s.view_layers if v.use]
    if Q["do"] == "info":
        ch = []; sm = None
        if c.use_denoising and any(v.cycles.use_denoising for v in V):
            if len(V) != 1: ch.append(["denoise"])
            else: sm = dict(inputs=c.denoising_input_passes, prefilter=c.denoising_prefilter, quality=getattr(c, "denoising_quality", "HIGH"))
        if sm and c.denoiser == "OPTIX": ch.append(["oidn"])
        if c.time_limit: ch.append(["limit"])
        if r.use_compositing and s.use_nodes: ch.append(["comp"])
        if r.use_sequencer and s.sequence_editor and len(s.sequence_editor.strips): ch.append(["seq"])
        if len(bpy.data.scenes) > 1: ch.append(["scene", s.name])
        if r.film_transparent: ch.append(["alpha"])
        if i.file_format not in ("PNG", "OPEN_EXR"): ch.append(["format"])
        hair = any(o.type == "CURVES" or any(m.type == "PARTICLE_SYSTEM" and m.particle_system.settings.type == "HAIR" for m in o.modifiers) for o in s.objects)
        R["info"] = dict(engine=r.engine, w=w, h=h, f0=s.frame_start, f1=s.frame_end, step=s.frame_step, fps=r.fps/r.fps_base, spp=c.samples, smooth=sm, hair=hair, glow=bool(getattr(c, "use_light_tree", False) and shining(s)), missing=missing(), camera=bool(s.camera), changed=ch, names=clean(Q["scene"], os.path.join(O, "scene.blend"))); done(); sys.exit(0)
    plain(r); threads = Q.get("threads"); r.threads_mode = "FIXED" if threads else "AUTO"
    if threads: r.threads = threads
    if Q["do"] == "finish":                                                  # the same library as inside Cycles, and the colours (AgX, Filmic, exposure) of the scene itself
        o = Q.get("opt"); s.use_nodes = True; T = s.node_tree; T.nodes.clear(); out = T.nodes.new("CompositorNodeComposite"); a = T.nodes.new("CompositorNodeImage"); r.use_compositing = True; r.compositor_device = "CPU"; r.film_transparent = False
        r.resolution_x, r.resolution_y = Q["size"]; r.resolution_percentage = 100; R["sec"] = []
        if o:
            d = T.nodes.new("CompositorNodeDenoise"); d.use_hdr = True; d.prefilter = o["prefilter"]; d.quality = o["quality"]; T.links.new(d.outputs[0], out.inputs[0])
        for n in Q["frames"]:
            t = time.time(); a.image = bpy.data.images.load(os.path.join(Q["raw"], f"{n}.exr"))
            if o:
                T.links.new(a.outputs["Combined"], d.inputs["Image"])
                if "ALBEDO" in o["inputs"]: T.links.new(a.outputs["Denoising Albedo"], d.inputs["Albedo"])
                if "NORMAL" in o["inputs"]: T.links.new(a.outputs["Denoising Normal"], d.inputs["Normal"])
            else: T.links.new(a.outputs[0], out.inputs[0])
            bpy.ops.render.render(); z = bpy.data.images["Render Result"]
            i.file_format = "PNG"; i.color_mode = "RGB"; i.color_depth = "8"; i.compression = 30; z.save_render(os.path.join(O, f"{n}.png"), scene=s)
            raw_format(i); i.color_depth = "16"; z.save_render(os.path.join(O, f"{n}.exr"), scene=s); im = a.image; a.image = None; bpy.data.images.remove(im); R["sec"].append(round(time.time()-t, 2))
        done(); sys.exit(0)
    if r.engine != "CYCLES": raise RuntimeError("not Cycles")
    c.device = device(Q["device"]); c.use_denoising = False; c.time_limit = 0; r.use_compositing = False; c.use_auto_tile = True; c.tile_size = 2048; raw_format(i, bool(Q.get("aux"))); r.use_persistent_data = Q["do"] == "frames" and not (getattr(c, "use_light_tree", False) and shining(s))      # §94: with memory between frames a glowing object gives a frame that depends on the frames before it, and a check renders it alone
    if Q.get("aux"):                                                         # besides the frame, only the layers for denoising
        for x in (V[0], V[0].cycles):
            for a in dir(x):
                if a.startswith("use_pass_") and a != "use_pass_combined" and getattr(x, a) is True: setattr(x, a, False)
        for q in (V[0].aovs, V[0].lightgroups):
            for x in list(q): q.remove(x)
        V[0].cycles.denoising_store_passes = True
    if Q.get("cheat"): c.samples = max(1, c.samples//2)                    # for tests only: the cheater renders half of the samples
    if Q["do"] == "tile":
        x0, y0, x1, y1 = Q["tile"]; r.use_border = r.use_crop_to_border = True     # half a pixel inwards, so that rounding does not move the border
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = (x0+.25)/w, (x1+.25)/w, (h-y1+.25)/h, (h-y0+.25)/h
    R["sec"] = []
    for n in Q["frames"]:
        s.frame_set(n); p = os.path.join(O, f"{n}.exr"); r.filepath = p+".part"; t = time.time(); bpy.ops.render.render(write_still=True); R["sec"].append(round(time.time()-t, 3))
        if not os.path.exists(p+".part"): raise RuntimeError("frame was not written")
        os.replace(p+".part", p)
except SystemExit: raise
except Exception as e: R = {"fail": str(e).strip()[:200]}
done()
