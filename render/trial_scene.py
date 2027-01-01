"""§108: makes render/trial.blend, the scene of the trial task. Every whole number of a frame gives a different picture: the camera and the objects move by noise, without drivers and scripts.
blender -b --factory-startup --python render/trial_scene.py -- render/trial.blend"""
import bpy, sys, math
bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; D = bpy.data
def mat(n, c, rough, metal=0., glass=0.):
    m = D.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Transmission Weight"].default_value = glass; return m
def shake(o, path, size, k):                                  # a curve with one key and noise on top: a value for every frame, however far
    base = list(getattr(o, path)); o.keyframe_insert(path, frame=1)
    for i, c in enumerate([c for c in o.animation_data.action.fcurves if c.data_path == path]):
        n = c.modifiers.new("NOISE"); n.scale = 1.7+.13*i; n.strength = size*2; n.phase = 11.3*k+5.1*i; n.depth = 1
bpy.ops.mesh.primitive_plane_add(size=40); bpy.context.object.data.materials.append(mat("floor", (.5, .48, .45), .55))
L = [mat("red", (.7, .08, .05), .3), mat("blue", (.05, .15, .6), .25), mat("steel", (.7, .7, .72), .18, 1.), mat("glass", (.9, 1, .95), .02, 0., 1.), mat("chalk", (.8, .78, .7), .9)]
for k in range(24):
    a = k*2.399; r = .75*math.sqrt(k+.5); f = (bpy.ops.mesh.primitive_uv_sphere_add, bpy.ops.mesh.primitive_cube_add, bpy.ops.mesh.primitive_torus_add)[k % 3]; f(location=(r*math.cos(a), r*math.sin(a), .75)); o = bpy.context.object; o.scale = (.42, .42, .42); o.data.materials.append(L[k % 5])
    if k % 3 != 1: bpy.ops.object.shade_smooth()
    shake(o, "location", .5, k); shake(o, "rotation_euler", 2., k+50)
bpy.ops.object.light_add(type="AREA", location=(4, -3, 7)); l = bpy.context.object; l.data.energy = 900; l.data.size = 3; l.rotation_euler = (.5, .4, 0); shake(l, "location", 1.5, 90)
w = D.worlds.new("w"); s.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.35, .45, .6, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .5
c = D.objects.new("cam", D.cameras.new("cam")); s.collection.objects.link(c); c.location = (6.5, -6.5, 4.6); t = D.objects.new("aim", None); s.collection.objects.link(t); t.location = (0, 0, .5); q = c.constraints.new("TRACK_TO"); q.target = t; shake(c, "location", 2.5, 70); shake(t, "location", .8, 80); s.camera = c
s.render.engine = "CYCLES"; s.cycles.samples = 1024; s.cycles.use_adaptive_sampling = False; s.cycles.use_denoising = False; s.cycles.use_animated_seed = True; s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1280, 720, 100; s.frame_start, s.frame_end = 1, 250
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--")+1], compress=True)
