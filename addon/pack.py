# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs in a second Blender without a window: puts everything the scene needs inside the COPY of the file. The file the person works on is never touched.
blender -b copy.blend --python pack.py -- answer.json [frame, for a still picture]"""
import bpy, json, os, sys
A = sys.argv[sys.argv.index("--")+1:]; R = dict(missing=[], fail="")
name = lambda p: p.replace("\\", "/").split("/")[-1]      # not basename: Windows takes "//tree.blend" for a name of a computer
def everything():
    for k in dir(bpy.data):
        c = getattr(bpy.data, k)
        if isinstance(c, bpy.types.bpy_prop_collection) and k not in ("libraries", "window_managers", "screens", "workspaces"): yield from list(c)
try:
    here = bpy.data.filepath
    # a linked file keeps its own relative paths: they must be made absolute while it is known where it lies
    for c in (bpy.data.images, bpy.data.volumes, bpy.data.fonts, bpy.data.sounds):
        for x in c:
            if x.library and x.filepath and not x.filepath.startswith("<"): x["worknet"] = bpy.path.abspath(x.filepath, library=x.library)
    for _ in range(4):
        L = [x for x in everything() if x.library or x.override_library]
        if not L: break
        for x in L:
            try: x.make_local(clear_liboverride=True)
            except (RuntimeError, ReferenceError, AttributeError): pass
    for c in (bpy.data.images, bpy.data.volumes, bpy.data.fonts, bpy.data.sounds):
        for x in c:
            p = x.get("worknet")
            if p and not x.library:
                x.filepath = p; del x["worknet"]
                if hasattr(x, "reload") and c is bpy.data.images: x.reload()
    used = {x.library for x in everything() if x.library}
    for l in list(bpy.data.libraries):
        if l not in used and not l.parent: bpy.data.libraries.remove(l)
    for c in (bpy.data.images, bpy.data.volumes, bpy.data.fonts, bpy.data.sounds):
        for x in c:
            if x.library or not x.users or not getattr(x, "filepath", "") or x.filepath.startswith("<") or x.packed_file: continue
            if c is bpy.data.images and x.source not in ("FILE", "TILED"): continue
            try: x.pack()
            except RuntimeError: pass      # there is no such file: it gets into the list below
    s = bpy.context.scene
    if len(A) > 1: s.frame_start = s.frame_end = int(A[1]); s.frame_step = 1
    M = [name(i.filepath) or i.name for i in bpy.data.images if i.source in ("FILE", "SEQUENCE", "MOVIE", "TILED") and i.users and not i.packed_file and not len(i.packed_files)]
    for c in (bpy.data.libraries, bpy.data.cache_files, [v for v in bpy.data.volumes if v.filepath and not v.packed_file]): M += [name(x.filepath) for x in c]
    R["missing"] = sorted({m for m in M if m})
    bpy.ops.wm.save_as_mainfile(filepath=here, compress=True, check_existing=False)
except Exception as e: R["fail"] = str(e)[:200]
with open(A[0]+".tmp", "w", encoding="utf8") as f: json.dump(R, f)
os.replace(A[0]+".tmp", A[0])
