# SPDX-License-Identifier: GPL-3.0-or-later
"""One button: a copy of the scene goes to the network, the price comes back, finished frames land in a folder.
The wallet is never here. The add-on has a pass that allows it to send scenes and to take frames, nothing else; paying and accepting happen in the browser.
There is not a single thread here: whatever is slow runs in other programs (courier.py talks to the site, pack.py packs a copy of the scene), this one only looks at their answers twice a second."""
import atexit, bpy, bpy.utils.previews, hashlib, json, os, re, secrets, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
def read(p, default):
    try:
        with open(p, encoding="utf8") as f: return json.load(f)
    except (OSError, ValueError): return default
TEXTS = read(os.path.join(HERE, "texts.json"), {"en": {}}); SITE = read(os.path.join(HERE, "site.json"), {}).get("site", "https://work.cqr3d.ru")

# --- texts: the same templates as on the pages. {x} value, {x:$} dollars, {x:t} duration, {n|frame|frames} word form
def lang():
    l = (bpy.app.translations.locale or "en")[:2]; return l if l in TEXTS else "en"
def form(n, F, l):
    if l == "ru": i = 0 if n % 10 == 1 and n % 100 != 11 else 1 if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else 2
    else: i = 0 if n == 1 or n == 0 and l in ("fr", "pt") else 1
    return F[min(i, len(F)-1)]
def t(key, **a):
    l = lang(); s = TEXTS[l].get(key) or TEXTS["en"].get(key) or key
    def put(m):
        x = a.get(m[1], "")
        if m[3]: return form(x, m[3][1:].split("|"), l)
        if m[2] == "$": return f"${x:.4f}" if 0 < x < .01 else f"${x:.2f}"
        if m[2] == "t": return t("time.s", n=max(1, round(x))) if x < 90 else t("time.m", n=round(x/60)) if x < 5400 else t("time.h", n=round(x/3600, 1))
        return f"{x:g}" if isinstance(x, float) else str(x)
    return re.sub(r"\{(\w+)(?::([$td]))?((?:\|[^|}]*)*)\}", put, s)

class Refused(Exception):
    def __init__(self, e, args=None): super().__init__(e); self.e = e; self.a = args or {}
    def words(self): return t(self.e if self.e.startswith("b.") else "e."+self.e, **self.a)

# --- the courier: another program that waits for the network
def quiet(): return dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
def python():
    """Blender carries its own Python with it. A Blender built without it can run the same file itself"""
    for d in (os.path.join(sys.prefix, "bin"), sys.prefix):
        for n in ("python.exe", f"python{sys.version_info[0]}.{sys.version_info[1]}", "python3"):
            if os.path.isfile(os.path.join(d, n)): return [os.path.join(d, n), "-I"]
    return None
class Courier:
    def __init__(self): self.p = None; self.n = 0; self.at = 0; self.dir = None; self.waits = False
    def ask(self, **q):
        if not self.p or self.p.poll() is not None:
            self.end(); self.dir = tempfile.mkdtemp(prefix="worknet_"); f = os.path.join(HERE, "courier.py"); out = os.path.join(self.dir, "answer.json"); P = python()
            self.p = subprocess.Popen([*P, f, out] if P else [bpy.app.binary_path, "-b", "--factory-startup", "--online-mode", "--python-expr", f"import runpy, sys; sys.path.insert(0, {HERE!r}); import courier; courier.main({out!r})"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **quiet())
        self.n += 1; self.at = 0; self.waits = True; self.p.stdin.write((json.dumps(dict(q, n=self.n, dir=self.dir))+"\n").encode()); self.p.stdin.flush()
    def news(self):
        """the latest answer, if it has changed since the last time"""
        if not self.waits: return None
        try: at = os.stat(os.path.join(self.dir, "answer.json")).st_mtime_ns
        except OSError: at = 0
        if at and at != self.at:
            a = read(os.path.join(self.dir, "answer.json"), None)
            if a and a["n"] == self.n: self.at = at; self.waits = not a["done"]; return a
        if self.p.poll() is not None: self.waits = False; return dict(done=True, err=["crash", {"x": "courier"}])
    def end(self):
        if self.p:
            self.p.kill(); self.p.wait()
            for f in (self.p.stdin,):
                try: f.close()
                except OSError: pass
            shutil.rmtree(self.dir, ignore_errors=True)
        self.p = None; self.waits = False

# --- what is remembered between the starts of Blender: the pass of every site and what was sent from here
def store():
    d = bpy.utils.extension_path_user(__package__, create=True); return os.path.join(d, "state.json")
class Mind:
    def __init__(self): self.reset()
    def reset(self): self.keys = {}; self.jobs = {}; self.view = None; self.seen = 0; self.err = ""; self.stage = ""; self.part = 0; self.wait = ""; self.drawn = 0; self.child = None; self.shot = {}; self.eye = Courier(); self.post = Courier(); self.sent = None
    def load(self): x = read(store(), {}); self.keys = x.get("keys", {}); self.jobs = x.get("jobs", {})
    def save(self):
        p = store()
        with open(os.open(p+".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf8") as f: json.dump(dict(keys=self.keys, jobs=self.jobs), f)
        os.replace(p+".tmp", p)
M = Mind(); pics = None
def prefs(): return bpy.context.preferences.addons[__package__].preferences
def site(): return prefs().site.rstrip("/")
def online(): return getattr(bpy.app, "online_access", True)
def code(secret): return hashlib.sha256(secret.encode()).hexdigest()
def visit(path=""): l = lang(); bpy.ops.wm.url_open(url=site()+("/" if l == "en" else "/"+l)+path)
def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            for g in a.regions:
                if (a.type, g.type) in (("PROPERTIES", "WINDOW"), ("VIEW_3D", "UI")): g.tag_redraw()

def mine(tag): return M.jobs.get(tag, {}).get("site") == site()
def order(tag): return next((o for o in (M.view or {}).get("orders", []) if o.get("tag") == tag), None)
def scene(tag): return next((s for s in (M.view or {}).get("scenes", []) if s.get("tag") == tag), None)
def left(tag):
    """frames that are ready on the site and not yet here. v grows when a batch is counted anew by somebody else"""
    j, o = M.jobs[tag], order(tag); return [(n, v) for n, st, v, *_ in o["frames"] if st in ("ok", "here") and j["got"].get(str(n)) != v]+([("film", o["film"])] if o.get("film") and j["got"].get("film") != o["film"] else []) if o else []
def moving(tag):
    """is there anything to wait for"""
    o, s = order(tag), scene(tag); return bool(left(tag)) or bool(o and (o.get("film") == 0 or not o.get("over") and not o.get("ready"))) or not o and (s is None or s["st"] in ("info", "probe", "ready"))

def beat():
    """the pulse: asks the site only while something is awaited and the panel or an order needs it"""
    try:
        if M.child: packed()
        if M.stage == "up": sending()
        a = M.eye.news()
        if a: seen(a)
        key = M.keys.get(site()); awaited = M.wait or any(mine(x) and moving(x) for x in M.jobs); shown = time.time()-M.drawn < 5; pause = 2 if M.wait or shown and awaited else 15 if awaited else 60
        if online() and key and not M.eye.waits and not M.stage and (awaited or shown) and time.time()-M.seen > pause:
            M.eye.ask(do="look", site=site(), key=key, jobs={x: dict(kind=j["kind"], folder=j["folder"], got=j["got"], shot=x in M.shot) for x, j in M.jobs.items() if mine(x)})
    except Exception as e: M.err = Refused("crash", {"x": f"{type(e).__name__} {e}"[:80]}); M.seen = time.time()
    return .5
def seen(a):
    if a.get("view"):
        M.view = a["view"]
        if M.view.get("me"): M.wait = ""
    M.shot.update({k: p for k, p in a.get("shot", {}).items() if k not in M.shot}); new = False
    for tag, got in a.get("got", {}).items():
        if tag in M.jobs and any(M.jobs[tag]["got"].get(n) != v for n, v in got.items()): M.jobs[tag]["got"].update(got); new = True
    if new: M.save()
    if a["done"]: M.seen = time.time(); M.err = Refused(*a["err"]) if a.get("err") else ""
    redraw()

# --- sending: a copy of what is open now, unsaved changes included -> a second Blender packs it -> the site
def trouble(c, still):
    """what can be said at once, without sending anything"""
    s = c.scene; r = s.render; L = (M.view or {}).get("limits") or dict(frames=250, side=1920*1080); w, h = r.resolution_x*r.resolution_percentage//100, r.resolution_y*r.resolution_percentage//100; n = 1 if still else len(range(s.frame_start, s.frame_end+1, s.frame_step))
    if r.engine != "CYCLES": return Refused("engine", {"x": r.engine.replace("BLENDER_", "").replace("_NEXT", "")})
    if not s.camera: return Refused("camera")
    if w < 64 or h < 64 or w*h > L["side"]: return Refused("size", {"w": w, "h": h})
    if not 0 < n <= L["frames"]: return Refused("count", {"n": n, "max": L["frames"]})
    lost = sorted({i.filepath.replace("\\", "/").split("/")[-1] for i in bpy.data.images if i.source == "FILE" and i.users and not i.packed_file and i.filepath and not os.path.exists(bpy.path.abspath(i.filepath, library=i.library))})
    return Refused("b.missing", {"x": ", ".join(lost[:5])}) if lost else None
def folder(name):
    d = prefs().folder
    if d.startswith("//") and not bpy.data.filepath: d = os.path.join(os.path.expanduser("~"), "network_render")
    return os.path.join(os.path.normpath(bpy.path.abspath(d)), name)
def packed():
    p, d, name, started = M.child
    if p.poll() is None:
        if time.time()-started > 900: p.kill()
        return
    M.child = None; R = read(os.path.join(d, "answer.json"), None); f = os.path.join(d, "scene.blend"); limit = ((M.view or {}).get("limits") or {}).get("file", 300 << 20)
    e = Refused("open") if not R or R["fail"] else Refused("b.outside", {"x": ", ".join(R["missing"][:5])}) if R["missing"] else Refused("big", {"n": limit >> 20}) if os.path.getsize(f) > limit else None
    if e: M.err = e; M.stage = ""; shutil.rmtree(d, ignore_errors=True); redraw(); return
    M.stage = "up"; M.part = 0; M.sent = dict(site=site(), name=name, kind=prefs().kind, root=folder(""), d=d); M.post.ask(do="send", site=site(), key=M.keys.get(site(), ""), file=f, name=name)
def sending():
    a = M.post.news()
    if not a: return
    M.part = a.get("part", M.part); redraw()
    if not a["done"]: return
    j = M.sent; M.err = Refused(*a["err"]) if a.get("err") else ""
    if a.get("tag"): tag = a["tag"]; clean = re.sub(r"[^\w .()-]", "_", j["name"]).strip(" .")[:50] or "scene"; M.jobs[tag] = dict(site=j["site"], name=j["name"], kind=j["kind"], folder=os.path.join(j["root"], f"{clean}_{re.sub(r'[^a-z0-9_]', '', tag)}"), got={}, t=time.time()); M.save()
    halt()
def halt():
    M.post.end(); M.stage = ""; M.seen = 0
    if M.child: M.child[0].kill(); M.child[0].wait(); shutil.rmtree(M.child[1], ignore_errors=True); M.child = None
    if M.sent: shutil.rmtree(M.sent["d"], ignore_errors=True); M.sent = None

class WORKNET_OT_connect(bpy.types.Operator):
    bl_idname = "worknet.connect"; bl_label = "Connect"; bl_description = "Opens the browser: allow the add-on there"
    def execute(self, c):
        s = secrets.token_hex(32); M.keys[site()] = s; M.view = None; M.err = ""; M.wait = code(s)[:6]; M.seen = 0; M.save(); visit("#pass="+code(s)); return {"FINISHED"}
class WORKNET_OT_leave(bpy.types.Operator):
    bl_idname = "worknet.leave"; bl_label = "Disconnect"; bl_description = "Forgets the pass on this computer"
    def execute(self, c): M.keys.pop(site(), None); M.view = None; M.wait = ""; M.err = ""; M.save(); return {"FINISHED"}
class WORKNET_OT_send(bpy.types.Operator):
    bl_idname = "worknet.send"; bl_label = "Send to the network"; bl_description = "Sends a copy of the scene. Test frames and the price are free"
    @classmethod
    def poll(cls, c): return online() and bool((M.view or {}).get("me")) and not M.stage
    def execute(self, c):
        still = c.window_manager.worknet_what == "STILL"; e = trouble(c, still)
        if e: M.err = e; self.report({"ERROR"}, e.words()); return {"CANCELLED"}
        d = tempfile.mkdtemp(prefix="worknet_"); f = os.path.join(d, "scene.blend")
        try: bpy.ops.wm.save_as_mainfile(filepath=f, copy=True, compress=False, relative_remap=True, check_existing=False)
        except RuntimeError as x: shutil.rmtree(d, ignore_errors=True); M.err = Refused("crash", {"x": str(x)[:80]}); return {"CANCELLED"}
        name = os.path.splitext(os.path.basename(bpy.data.filepath))[0] or c.scene.name
        with open(os.path.join(d, "log.txt"), "wb") as log: p = subprocess.Popen([bpy.app.binary_path, "-b", "--factory-startup", "--offline-mode", "--disable-autoexec", "-noaudio", f, "--python", os.path.join(HERE, "pack.py"), "--", os.path.join(d, "answer.json"), *([str(c.scene.frame_current)] if still else [])], stdin=subprocess.DEVNULL, stdout=log, stderr=log, **quiet())
        M.child = (p, d, name, time.time()); M.stage = "pack"; M.err = ""; return {"FINISHED"}
class WORKNET_OT_stop(bpy.types.Operator):
    bl_idname = "worknet.stop"; bl_label = "Cancel"
    def execute(self, c):
        halt(); return {"FINISHED"}
class WORKNET_OT_page(bpy.types.Operator):
    bl_idname = "worknet.page"; bl_label = "Open in the browser"; tag: bpy.props.StringProperty()
    def execute(self, c): visit("#scene="+self.tag if self.tag else ""); return {"FINISHED"}
class WORKNET_OT_folder(bpy.types.Operator):
    bl_idname = "worknet.folder"; bl_label = "Open the folder"; tag: bpy.props.StringProperty()
    def execute(self, c):
        d = M.jobs[self.tag]["folder"]
        if os.path.isdir(d): bpy.ops.wm.path_open(filepath=d)
        return {"FINISHED"}
class WORKNET_OT_hide(bpy.types.Operator):
    bl_idname = "worknet.hide"; bl_label = "Remove from the list"; bl_description = "The order and the files stay where they are"; tag: bpy.props.StringProperty()
    def execute(self, c):
        M.jobs.pop(self.tag, None); M.save()
        return {"FINISHED"}

def lines(l, text, c, icon="NONE", alert=False):
    """labels do not wrap by themselves"""
    wide = max(14, int((c.region.width/bpy.context.preferences.system.ui_scale-60)/6.4)); L = [""]
    for w in re.findall(r"[\u3040-\u9fff\uff00-\uffef]|[^\s\u3040-\u9fff\uff00-\uffef]+\s*|\s+", text):
        z = lambda s: sum(2 if ord(x) > 0x2fff else 1 for x in s)
        if z(L[-1])+z(w) > wide and L[-1]: L.append("")
        L[-1] += w
    k = l.column(align=True); k.alert = alert
    for i, x in enumerate(L): k.label(text=x, icon=icon if i == 0 else "BLANK1" if icon != "NONE" else "NONE", translate=False)
def button(l, op, text, icon="NONE", tag=None):
    b = l.operator(op, text=text, icon=icon, translate=False)
    if tag is not None: b.tag = tag
def job(l, tag, c):
    j, o, s = M.jobs[tag], order(tag), scene(tag); b = l.box(); h = b.row(); h.label(text=j["name"], icon="RENDER_ANIMATION", translate=False); q = h.row(); q.alignment = "RIGHT"; button(q, "worknet.hide", "", "X", tag)
    if o:
        n = len(o["frames"]); ok, here = (sum(f[1] == k for f in o["frames"]) for k in ("ok", "here")); got = len(j["got"])-("film" in j["got"])
        if hasattr(b, "progress"): b.progress(factor=(ok+here*.5)/max(1, n), text=f"{ok} / {n}")
        if o.get("over"): lines(b, t("c.o."+o.get("over"), x=o.get("back") or 0), c)
        elif o.get("disputed") and any(p.get("claim") for p in o.get("packs") or []): lines(b, t("c.o.judged"), c)      # an ordinary blind check opens a case too, that is no dispute
        elif o.get("ready"): lines(b, t("c.o.ready"), c, "CHECKMARK")
        else: lines(b, t("c.o.going", a=ok, b=n)+(" "+t("c.o.here", n=here) if here else ""), c, "TIME")
        lines(b, t("b.got", a=got, b=n), c, "IMPORT"); r = b.column() if c.region.width < 420*bpy.context.preferences.system.ui_scale else b.row()
        if got: button(r, "worknet.folder", t("b.open"), "FILE_FOLDER", tag)
        if o.get("ready") and not o.get("over"): button(r, "worknet.page", t("b.accept"), "URL", tag)
    elif not s: lines(b, t("b.lost") if M.view and time.time()-j["t"] > 20 else t("c.info"), c, "INFO")
    elif s["st"] in ("info", "probe"): lines(b, t("c."+s["st"]), c, "TIME")
    elif s["st"] == "bad": lines(b, t("e."+s["why"]["e"], **s["why"]["args"]), c, "ERROR", True); lines(b, t("c.nomoney"), c)
    else:
        p = M.shot.get(tag)
        if p and pics is not None:
            if tag not in pics: pics.load(tag, p, "IMAGE")
            b.template_icon(icon_value=pics[tag].icon_id, scale=9)
        for q in s["offers"]: lines(b, t("b.price", x=q["total"], a=q["net"])+(" · "+t("c.free") if q.get("free") else ""), c)
        for k, *a in s.get("notes") or []: lines(b, t("c.note."+k, name=a[0] if a else ""), c, "INFO")
        k = b.row(); k.scale_y = 1.4; button(k, "worknet.page", t("b.pay"), "URL", tag)

class Both:
    """the same panel lives in two places: Render Properties, where Blender puts it last, and a tab beside the 3D view, where it is always in sight. The tab has one name in all languages: the page tells people to look for it"""
    bl_label = "Network render"
    def draw(self, c):
        l = self.layout; M.drawn = time.time(); me = (M.view or {}).get("me"); has = M.keys.get(site())
        if not online(): return lines(l, t("b.offline"), c, "ERROR", True)
        if M.wait:
            lines(l, t("b.code", x=M.wait), c, "KEYINGSET"); return button(l, "worknet.leave", t("b.cancel"), "X")
        if not has or M.view and not me:
            lines(l, t("b.connectask"), c); k = l.row(); k.scale_y = 1.4; button(k, "worknet.connect", t("b.connect"), "LINKED")
            if M.err: lines(l, M.err.words(), c, "ERROR", True)
            return
        if M.stage:
            if M.stage == "pack": lines(l, t("b.pack"), c, "PACKAGE")
            elif hasattr(l, "progress"): l.progress(factor=M.part, text=t("b.up", p=round(M.part*100)))
            else: lines(l, t("b.up", p=round(M.part*100)), c)
            button(l, "worknet.stop", t("b.cancel"), "X")
        else:
            still = c.window_manager.worknet_what == "STILL"; l.row().prop(c.window_manager, "worknet_what", expand=True); s = c.scene; r = s.render; e = trouble(c, still); n = 1 if still else len(range(s.frame_start, s.frame_end+1, s.frame_step))
            lines(l, t("c.facts", w=r.resolution_x*r.resolution_percentage//100, h=r.resolution_y*r.resolution_percentage//100, n=n, spp=s.cycles.samples if hasattr(s, "cycles") else 0), c)
            if e: lines(l, e.words(), c, "ERROR", True)
            v = ((M.view or {}).get("limits") or {}).get("blender")
            if v and bpy.app.version[:2] != tuple(int(x) for x in v.split(".")): lines(l, t("b.newer", a=v, b=bpy.app.version_string), c, "INFO")
            k = l.row(); k.scale_y = 1.5; k.enabled = not e; button(k, "worknet.send", t("b.send"), "EXPORT"); lines(l, t("b.free"), c)
        if M.err: lines(l, M.err.words(), c, "ERROR", True)
        for tag in sorted((x for x in M.jobs if mine(x)), key=lambda x: -M.jobs[x]["t"])[:6]: job(l, tag, c)

class WORKNET_PT_panel(Both, bpy.types.Panel): bl_idname = "WORKNET_PT_panel"; bl_space_type = "PROPERTIES"; bl_region_type = "WINDOW"; bl_context = "render"
class WORKNET_PT_side(Both, bpy.types.Panel): bl_idname = "WORKNET_PT_side"; bl_space_type = "VIEW_3D"; bl_region_type = "UI"; bl_category = "Network render"

class WorknetPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    site: bpy.props.StringProperty(name="Site", default=SITE)
    folder: bpy.props.StringProperty(name="Folder", subtype="DIR_PATH", default="//network_render/")
    kind: bpy.props.EnumProperty(name="Format", items=[("png", "PNG", ""), ("exr", "EXR", "")], default="png")
    def draw(self, c):
        for k, x in (("folder", "b.folder"), ("kind", "b.format"), ("site", "b.site")): self.layout.prop(self, k, text=t(x), translate=False)
        if M.keys.get(site()): button(self.layout, "worknet.leave", t("b.off"), "UNLINKED")
def what(self, c):
    what.keep = [("ANIM", t("b.anim"), ""), ("STILL", t("b.still"), "")]; return what.keep      # Blender does not keep these strings itself
def menu(self, c):
    if (M.view or {}).get("me") and not M.stage: self.layout.separator(); button(self.layout, "worknet.send", t("b.send"), "EXPORT")

ALL = (WorknetPreferences, WORKNET_OT_connect, WORKNET_OT_leave, WORKNET_OT_send, WORKNET_OT_stop, WORKNET_OT_page, WORKNET_OT_folder, WORKNET_OT_hide, WORKNET_PT_panel, WORKNET_PT_side)
def register():
    global pics
    atexit.register(leave)
    WORKNET_PT_panel.bl_label = WORKNET_PT_side.bl_label = t("b.title")
    for k in ALL: bpy.utils.register_class(k)
    bpy.types.WindowManager.worknet_what = bpy.props.EnumProperty(items=what); bpy.types.TOPBAR_MT_render.append(menu); pics = bpy.utils.previews.new(); M.reset(); M.load(); bpy.app.timers.register(beat, first_interval=1, persistent=True)
def leave():
    try: halt(); M.eye.end()      # Blender is closing: nothing of ours stays behind
    except Exception: pass
def unregister():
    global pics
    leave(); atexit.unregister(leave)
    if bpy.app.timers.is_registered(beat): bpy.app.timers.unregister(beat)
    bpy.types.TOPBAR_MT_render.remove(menu); del bpy.types.WindowManager.worknet_what; bpy.utils.previews.remove(pics); pics = None
    for k in reversed(ALL): bpy.utils.unregister_class(k)
