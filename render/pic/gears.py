# The pictures of the main page: a gear train, made for this site. blender -b --factory-startup -P gears.py -- <turn of the first gear, radians> out.png <width> <height> <samples>
# hero: 0 hero.png 2000 1000 160; the strip: turns 0, .06, .12 ... with "close" in the name: the camera looks at the gears only
import bpy, math, sys, random
from math import pi, cos, sin
out, W, H, SPP = sys.argv[-4], int(sys.argv[-3]), int(sys.argv[-2]), int(sys.argv[-1]); random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; col = sc.collection
def metal(name, rgb, rough, aniso=.6, metallic=1):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Metallic"].default_value = metallic; b.inputs["Roughness"].default_value = rough; b.inputs["Anisotropic"].default_value = aniso
    t = m.node_tree; tan = t.nodes.new("ShaderNodeTangent"); tan.direction_type = "RADIAL"; tan.axis = "Z"; t.links.new(tan.outputs[0], b.inputs["Tangent"])
    n = t.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 9; r = t.nodes.new("ShaderNodeMapRange"); r.inputs["To Min"].default_value = rough*.8; r.inputs["To Max"].default_value = rough*1.35; t.links.new(n.outputs[0], r.inputs[0]); t.links.new(r.outputs[0], b.inputs["Roughness"]); return m
STEEL, DARK, BRASS = metal("steel", (.55, .60, .63), .24), metal("dark", (.045, .085, .11), .3), metal("brass", (.86, .50, .13), .2)
def poly(c, pts):
    s = c.splines.new("POLY"); s.points.add(len(pts)-1); s.use_cyclic_u = True
    for p, (x, y) in zip(s.points, pts): p.co = (x, y, 0, 1)
ring = lambda r, n=96, x=0, y=0: [(x+r*cos(2*pi*i/n), y+r*sin(2*pi*i/n)) for i in range(n)]
M = .1
def gear(z, x, y, h, rot, mat, spokes=5, thick=.085):
    R = M*z/2; c = bpy.data.curves.new("gear", "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"; c.extrude = thick; c.bevel_depth = .011; c.bevel_resolution = 3; p = []
    for i in range(z):
        a = 2*pi*i/z; w = 2*pi/z
        for f, r in ((-.27, R-1.15*M), (-.225, R-.45*M), (-.13, R+.62*M), (-.095, R+.86*M), (.095, R+.86*M), (.13, R+.62*M), (.225, R-.45*M), (.27, R-1.15*M)): p.append((r*cos(a+f*w), r*sin(a+f*w)))
    poly(c, p); poly(c, ring(.13)); a0, a1 = .2+.06*z**.5, R-2.6*M
    if a1-a0 > .22:
        for k in range(spokes):
            b, half = 2*pi*k/spokes, pi/spokes; g0, g1 = min(half*.8, .085/a0), .085/a1; n = 14
            poly(c, [(a1*cos(t), a1*sin(t)) for t in [b+g1+(2*half-2*g1)*i/n for i in range(n+1)]]+[(a0*cos(t), a0*sin(t)) for t in [b+2*half-g0-(2*half-2*g0)*i/n for i in range(n+1)]])
    o = bpy.data.objects.new("gear", c); o.location = (x, y, h); o.rotation_euler[2] = rot; c.materials.append(mat); col.objects.link(o)
    bpy.ops.mesh.primitive_cylinder_add(radius=.125, depth=.9, location=(x, y, h-.2), vertices=64); ax = bpy.context.object; ax.data.materials.append(STEEL if mat != STEEL else BRASS); m = ax.modifiers.new("b", "BEVEL"); m.width = .02; m.segments = 3; bpy.ops.object.shade_smooth()
    return dict(z=z, x=x, y=y, h=h, rot=rot)
def mesh(g, z, deg, mat, h=None, **k):
    t = math.radians(deg); d = M*(g["z"]+z)/2; return gear(z, g["x"]+d*cos(t), g["y"]+d*sin(t), g["h"], t+pi+pi/z+(t-g["rot"])*g["z"]/z, mat, **k)
over = lambda g, z, mat, dh=.26, **k: gear(z, g["x"], g["y"], g["h"]+dh, random.random()+g["rot"], mat, **k)
TURN = float(sys.argv[-5]); a = gear(38, 0, 0, 0, TURN, STEEL, 6); b = mesh(a, 17, 18, BRASS); c = mesh(b, 30, -28, DARK); d = mesh(a, 24, 128, DARK); e = mesh(d, 15, 60, STEEL); f = mesh(a, 21, -62, DARK); g = mesh(c, 22, 58, STEEL); j = mesh(f, 32, -140, STEEL, spokes=6); k = mesh(c, 26, -70, STEEL); l = mesh(g, 28, 20, DARK); m = mesh(e, 30, 40, DARK); n = mesh(k, 19, -10, BRASS)
o1 = over(a, 14, DARK); p1 = mesh(o1, 26, 205, BRASS, spokes=5); o2 = over(c, 12, STEEL); p2 = mesh(o2, 20, 80, DARK); o4 = over(m, 13, STEEL); mesh(o4, 17, -100, STEEL)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -.42)); fl = bpy.context.object; fl.data.materials.append(metal("floor", (.012, .026, .034), .42, 0, .6))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.05, .085, .11, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .5
def light(x, y, z, size, power, rgb, sy=None):
    l = bpy.data.lights.new("a", "AREA"); l.energy = power; l.size = size; l.color = rgb
    if sy: l.shape = "RECTANGLE"; l.size_y = sy
    ob = bpy.data.objects.new("a", l); ob.location = (x, y, z); from mathutils import Vector; ob.rotation_euler = (Vector((0, 0, 0))-ob.location).to_track_quat("-Z", "Y").to_euler(); col.objects.link(ob)
light(-5, 4, 5, 1.2, 900, (.80, .92, 1), 7); light(5.5, 2.5, 3.2, 1, 620, (1, .80, .56), 5); light(0, -6, 6, 5, 420, (.85, .95, 1))
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); col.objects.link(co); sc.camera = co; co.location = (-1.75, -6.2, 5.6); from mathutils import Vector; co.rotation_euler = (Vector((-1.8, .35, 0))-co.location).to_track_quat("-Z", "Y").to_euler(); cam.lens = 46; cam.dof.use_dof = True; cam.dof.focus_distance = (Vector((.6, -.5, .2))-co.location).length; cam.dof.aperture_fstop = .8
if "close" in out: co.location = (.1, -5.9, 5.2); co.rotation_euler = (Vector((0, .1, 0))-co.location).to_track_quat("-Z", "Y").to_euler()
sc.render.engine = "CYCLES"; P = bpy.context.preferences.addons["cycles"].preferences; P.compute_device_type = "OPTIX"; P.get_devices(); [setattr(x, "use", x.type == "OPTIX") for x in P.devices]; sc.cycles.device = "GPU"; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.cycles.seed = 3
sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.threads_mode = "FIXED"; sc.render.threads = 4; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.render.filepath = out; bpy.ops.render.render(write_still=True)
