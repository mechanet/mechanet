"""§49: the first version of the render network, THE CORE: scenes, frames, checks, the account of minutes. Without the site and without Blender.
The rules of exchange are in section 48, the worker's path in section 47. There is no money and no coin here.
Minutes are stored as whole thousandths (min/1000), so the sum of all accounts is always exactly zero."""
import hashlib, json, os, random, re, secrets, sqlite3, struct, threading, time, zlib
import numpy as np

# --- rules (section 48) and numbers of the trial
FEE = .10                 # the collection from every frame
CAP = 3000_000            # save up at most 3000 minutes
DEBT_MAX = 3000_000       # debt at most what has been done and at most 3000 minutes
SEED_PER_USER = 50_000    # the network spends up to 50 minutes per participant on the start
JUDGE_PAY = .05           # to the checker per piece, from the collection
NEWBIE = 5                # the first frames of a newcomer are all checked
CHECK = .20               # then this share; the decision says 5%, the trial has few frames
PASS, GREY = .95, .80     # above PASS - honest; in between - a second piece; below GREY - clearly a different answer
JURY, JURY_MIN, JURY_ALL = 5, 3, 101      # judges in a dispute; fewer than three - nobody to judge; if they disagree we call everybody, up to 101
LEASE = 900               # after how many seconds a job is taken from somebody who vanished
SMOOTH_MP = 50             # denoising: 0.05 minutes per million points of a frame (trial number)
SMOOTH_SIDE = 9_000_000    # with denoising a frame is at most 4K: with three layers the file is three times heavier
ONLINE = 6                # a machine is online if it responded within this many seconds
REF_SEC = 3.0             # the test scene on the reference card, s (for now the reference is the GTX 1060 of this computer)
MAX_BLEND, MAX_EXR, MAX_FRAMES, MAX_SIDE = 300 << 20, 150 << 20, 2000, 4096


# --- EXR frames: a small parser of our own, so as not to open strangers' files with other people's libraries
LAYERS = ((b"Combined", b"RGB"), (b"Denoising Albedo", b"RGB"), (b"Denoising Normal", b"XYZ"))      # the frame and the two layers used for denoising
def read_exr(b, want=None, aux=False):
    """One part, scan lines, float32, no compression / ZIPS / ZIP. want=(w, h), otherwise an error. Returns an array h x w x 3, or h x w x 9 with aux."""
    if b[:4] != b"\x76\x2f\x31\x01" or b[5] not in (0, 4) or b[6:8] != b"\0\0": raise ValueError("не кадр EXR")          # 4 = long names, this is how Blender writes
    p, at = 8, {}
    while b[p] != 0:
        e = b.index(b"\0", p, p+256); n = b[p:e]; p = e+1; e = b.index(b"\0", p, p+256); p = e+1
        z, = struct.unpack_from("<i", b, p); p += 4
        if z < 0 or p+z > len(b): raise ValueError("битый заголовок")
        at[n] = b[p:p+z]; p += z
    p += 1; c = at[b"channels"]; q = 0; ch = []
    while c[q] != 0:
        e = c.index(b"\0", q); t, _, xs, ys = struct.unpack_from("<iiii", c, e+1)
        if t != 2 or xs != 1 or ys != 1: raise ValueError("нужны точки float32")
        ch.append(c[q:e]); q = e+17
    x0, y0, x1, y1 = struct.unpack("<iiii", at[b"dataWindow"]); w, h = x1-x0+1, y1-y0+1
    if not (0 < w <= MAX_SIDE and 0 < h <= MAX_SIDE) or not 3 <= len(ch) <= 16: raise ValueError("не тот размер или каналы")
    if want and (w, h) != tuple(want): raise ValueError(f"размер {w}x{h}, а нужен {want[0]}x{want[1]}")
    lines = {0: 1, 2: 1, 3: 16}.get(at[b"compression"][0])
    if not lines: raise ValueError("незнакомое сжатие")
    n = -(-h//lines); off = struct.unpack_from(f"<{n}Q", b, p); out = np.empty((h, len(ch), w), np.float32); seen = 0
    for o in off:
        y, z = struct.unpack_from("<ii", b, o); y -= y0
        if y < 0 or y >= h or y % lines or z < 0: raise ValueError("битая строка")
        k = min(lines, h-y); size = k*len(ch)*w*4; d = b[o+8:o+8+z]
        if z != size:
            u = zlib.decompressobj(); d = u.decompress(d, size)
            if len(d) != size: raise ValueError("битые данные")
            a = np.frombuffer(d, np.uint8).astype(np.int64); a[1:] -= 128; a = (np.cumsum(a) & 255).astype(np.uint8)
            r = np.empty(size, np.uint8); r[0::2] = a[:(size+1)//2]; r[1::2] = a[(size+1)//2:]; d = r.tobytes()
        out[y:y+k] = np.frombuffer(d, "<f4").reshape(k, len(ch), w); seen += k
    if seen != h: raise ValueError("не все строки")
    if not np.isfinite(out).all(): raise ValueError("в кадре не числа")
    if not aux: I = [ch.index(x) for x in (b"R", b"G", b"B")]
    else:
        I = [[k for k, x in enumerate(ch) if x.endswith(b"."+n+b"."+bytes([c]))] for n, y in LAYERS for c in y]
        if any(len(x) != 1 for x in I): raise ValueError("нет слоёв для сглаживания")
        I = [x[0] for x in I]
    return np.stack([out[:, k] for k in I], 2)


def write_exr(a):
    """Our own EXR frame (float32, ZIP). 3 layers - ordinary RGB, 9 - also surface colour and normals for denoising.
    A received file goes no further: people and other people's Blender get only what we have written ourselves."""
    h, w, k = a.shape; A = lambda n, t, d: n+b"\0"+t+b"\0"+struct.pack("<i", len(d))+d; F = lambda *v: struct.pack(f"<{len(v)}f", *v)
    N = [(b"R", 0), (b"G", 1), (b"B", 2)] if k == 3 else [(b"ViewLayer."+x+b"."+bytes([c]), g*3+q) for g, (x, y) in enumerate(LAYERS) for q, c in enumerate(y)]
    N.sort(); ch = b"".join(n+b"\0"+struct.pack("<iiii", 2, 0, 1, 1) for n, _ in N)+b"\0"; box = struct.pack("<iiii", 0, 0, w-1, h-1)
    H = b"\x76\x2f\x31\x01\x02\0\0\0"+(A(b"BlenderMultiChannel", b"string", b"Blender V2.55.1 and newer") if k > 3 else b"")+A(b"channels", b"chlist", ch)+A(b"compression", b"compression", b"\3")+A(b"dataWindow", b"box2i", box)+A(b"displayWindow", b"box2i", box)
    H += A(b"lineOrder", b"lineOrder", b"\0")+A(b"pixelAspectRatio", b"float", F(1))+A(b"screenWindowCenter", b"v2f", F(0, 0))+A(b"screenWindowWidth", b"float", F(1))+b"\0"
    d = np.ascontiguousarray(a[:, :, [q for _, q in N]].transpose(0, 2, 1), dtype="<f4"); R = []
    for y in range(0, h, 16):
        raw = np.frombuffer(d[y:y+16].tobytes(), np.uint8); z = np.concatenate([raw[0::2], raw[1::2]]); z[1:] = z[1:]-z[:-1]+np.uint8(128); z = zlib.compress(z.tobytes(), 1)
        z = z if len(z) < raw.size else raw.tobytes(); R.append(struct.pack("<ii", y, len(z))+z)
    p = len(H)+8*len(R); off = []
    for x in R: off.append(p); p += len(x)
    return H+struct.pack(f"<{len(R)}Q", *off)+b"".join(R)


def png(a, side=320):
    """Preview: the ordinary sRGB conversion, not Blender's colour management."""
    k = max(1, max(a.shape[:2])//side); a = np.clip(a[::k, ::k, :3], 0, 1); a = np.where(a <= .0031308, a*12.92, 1.055*np.maximum(a, 1e-9)**(1/2.4)-.055)
    a = (a*255+.5).astype(np.uint8); h, w = a.shape[:2]; C = lambda t, d: struct.pack(">I", len(d))+t+d+struct.pack(">I", zlib.crc32(t+d))
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1).tobytes()
    return b"\x89PNG\r\n\x1a\n"+C(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))+C(b"IDAT", zlib.compress(raw, 6))+C(b"IEND", b"")


def same(a, b):
    """share of points matching within 0.1%; with several layers, by the worst layer"""
    if a.shape != b.shape: return 0.0
    return min(near(a[:, :, k:k+3], b[:, :, k:k+3], 1e-3) for k in range(0, a.shape[2], 3))
def near(a, b, eps=1e-2):
    """share of points matching within eps. Denoised frames are compared within 1%: the program is the same, but another processor computes a little differently"""
    return float(np.mean(np.abs(a-b).max(2)/np.maximum(np.abs(a).max(2), 1e-3) < eps)) if a.shape == b.shape else 0.0

def grid(w, h):
    """pieces of about 1% of the frame: (x0, y0, x1, y1), y from top to bottom"""
    nx, ny = max(1, min(10, w//16)), max(1, min(10, h//16)); X = [w*i//nx for i in range(nx+1)]; Y = [h*i//ny for i in range(ny+1)]
    return [(X[i], Y[j], X[i+1], Y[j+1]) for j in range(ny) for i in range(nx)]

def noise(a, t):
    x0, y0, x1, y1 = t; g = a[y0:y1, x0:x1, :3].mean(2)
    return float(np.median(np.abs(g[1:-1, 1:-1]*4-g[:-2, 1:-1]-g[2:, 1:-1]-g[1:-1, :-2]-g[1:-1, 2:]))/max(1e-3, g.mean()))

def pick(a, not_=()):
    """A piece for the check. Clear sky proves nothing, so we take noisy pieces more often; 1 time in 5 any piece."""
    G = [t for t in grid(a.shape[1], a.shape[0]) if t not in not_] or grid(a.shape[1], a.shape[0]); rnd = secrets.SystemRandom()
    N = [t for t in G if noise(a, t) > .002]
    return rnd.choice(N if N and rnd.random() < .8 else G)

def frames_agree(a, b):
    """A test frame of two machines: do almost all noisy pieces match?"""
    if a.shape != b.shape: return False
    T = [t for t in grid(a.shape[1], a.shape[0]) if noise(a, t) > .002] or grid(a.shape[1], a.shape[0])
    return np.mean([same(a[t[1]:t[3], t[0]:t[2]], b[t[1]:t[3], t[0]:t[2]]) < PASS for t in T]) <= .03


SMOOTH_OPT = dict(inputs=("RGB", "RGB_ALBEDO", "RGB_ALBEDO_NORMAL"), prefilter=("NONE", "FAST", "ACCURATE"), quality=("HIGH", "BALANCED", "FAST"))      # denoising settings as Blender knows them

class Err(Exception): pass

SQL = """
create table if not exists users(id integer primary key, name text unique, key text unique, exchange int default 1, banned text, made real);
create table if not exists machines(id integer primary key, user int, name text, device text, trusted int default 0, status text default 'test', speed real default 0, seen real default 0, good int default 0, fails int default 0);
create table if not exists jobs(id integer primary key, user int, name text, sha text, status text, w int, h int, f0 int, f1 int, step int default 1, unit int default 0, note text default '', made real);
create table if not exists frames(job int, n int, status text default 'wait', machine int, tries int default 0, paid int default 0, checks int default 0, primary key(job, n));
create table if not exists tasks(id integer primary key, kind text, job int, n int, machine int, status text default 'open', given real, args text default '{}', result text default '{}', made real);
create table if not exists cases(id integer primary key, kind text, job int, n int, tile text, author int, checker int, afile text, cfile text, grey int default 0, level int default 1, status text default 'open', made real);
create table if not exists ledger(id integer primary key, ts real, user int, delta int, why text, job int, n int);
create table if not exists log(id integer primary key, ts real, text text);
create index if not exists i1 on ledger(user); create index if not exists i2 on tasks(status);
"""
NET = 1                                                            # the account of the network itself


class Net:
    def __init__(s, root):
        s.root = root; s.lock = threading.RLock(); s.D = {}
        for d in ("scenes", "frames", "tiles", "png"): s.D[d] = os.path.join(root, d); os.makedirs(s.D[d], exist_ok=True)
        s.db = sqlite3.connect(os.path.join(root, "net.sqlite"), check_same_thread=False, isolation_level=None); s.db.row_factory = sqlite3.Row
        s.db.executescript("pragma journal_mode=wal;"+SQL)
        for t, c in (("jobs", "smooth text default ''"), ("jobs", "sm int default 0"), ("frames", "sm text default ''"), ("frames", "sm_m int"), ("frames", "sm_paid int default 0")):
            if c.split()[0] not in [r["name"] for r in s.db.execute(f"pragma table_info({t})")]: s.db.execute(f"alter table {t} add column {c}")      # a database of the previous version
        s.x("insert or ignore into users(id, name, key, exchange, made) values(1, 'сеть', ?, 0, ?)", secrets.token_hex(16), time.time())
    # one connection for all threads: reading also only under the lock, otherwise threads spoil each other's answers
    def x(s, q, *a):
        with s.lock: return s.db.execute(q, a)
    def one(s, q, *a):
        with s.lock: return s.db.execute(q, a).fetchone()
    def all(s, q, *a):
        with s.lock: return s.db.execute(q, a).fetchall()
    def say(s, t): s.x("insert into log(ts, text) values(?, ?)", time.time(), t)
    def fp(s, job, n): return os.path.join(s.D["frames"], f"{int(job)}_{int(n)}.exr")
    def final(s, job, n):
        """The file the customer receives: the denoised one if it is ready."""
        f = s.one("select sm from frames where job=? and n=?", job, n); return s.fp(job, n)[:-4]+"_s.exr" if f and f["sm"] == "ok" else s.fp(job, n)
    def uname(s, u): return s.one("select name from users where id=?", u)["name"]

    # --- people and machines
    def join(s, name):
        name = re.sub(r"\s+", " ", str(name)).strip()
        if not 2 <= len(name) <= 24 or not re.fullmatch(r"[\w .-]+", name): raise Err("имя: от 2 до 24 букв и цифр")
        with s.lock:
            if s.one("select 1 from users where name=?", name): raise Err("такое имя уже есть")
            k = secrets.token_hex(16); s.x("insert into users(name, key, made) values(?, ?, ?)", name, k, time.time()); s.say(f"{name} теперь в сети"); return k
    def user(s, key):
        u = s.one("select * from users where key=?", str(key or ""))
        if not u: raise Err("неверный ключ")
        return u
    def machine(s, u, name, device, trusted=False):
        """trusted is set only by the server itself (in the trial, the network's account)."""
        if trusted and u["id"] != NET: raise Err("доверенной может быть только машина сети")
        with s.lock:
            m = s.one("select * from machines where user=? and name=?", u["id"], str(name)[:60])
            if m: s.x("update machines set device=? where id=?", str(device)[:12], m["id"]); return m["id"]
            return s.x("insert into machines(user, name, device, trusted) values(?, ?, ?, ?)", u["id"], str(name)[:60], str(device)[:12], int(trusted)).lastrowid

    # --- minutes
    def bal(s, u): return s.one("select coalesce(sum(delta), 0) q from ledger where user=?", u)["q"]
    def done(s, u): return s.one("select coalesce(sum(delta), 0) q from ledger where user=? and why in ('кадр', 'сглаживание', 'проверка', 'отмена')", u)["q"]
    def move(s, a, b, z, why, job, n):
        """Minutes only MOVE: one loses, another gains. There is no other way to get them."""
        t = time.time()
        for u, d in ((a, -z), (b, z)): s.x("insert into ledger(ts, user, delta, why, job, n) values(?, ?, ?, ?, ?, ?)", t, u, d, "оплата" if d < 0 and why in ("кадр", "сглаживание") else why, job, n)
    def limit(s, u):
        """how many minutes a person can spend right now"""
        if u == NET: line = SEED_PER_USER*(s.one("select count(*) q from users where id<>1 and banned is null")["q"])
        else: line = min(DEBT_MAX, max(0, s.done(u)))
        busy = s.one("select coalesce(sum(case when f.status='ok' then j.sm else j.unit+j.sm end), 0) q from frames f join jobs j on j.id=f.job where j.user=? and (f.status in ('work', 'check') or f.sm in ('wait', 'check'))", u)["q"]
        return s.bal(u)+line-busy

    # --- scenes
    def order(s, u, name, blob_path, sha):
        with s.lock:
            if u["banned"]: raise Err("счёт исключён из сети")
            if s.one("select count(*) q from jobs where user=? and status in ('info', 'probe', 'run')", u["id"])["q"] >= 5: raise Err("не больше 5 сцен сразу")
            j = s.x("insert into jobs(user, name, sha, status, made) values(?, ?, ?, 'info', ?)", u["id"], re.sub(r"[^\w .()-]", "_", str(name))[:60] or "сцена", sha, time.time()).lastrowid
            s.task("info", j); s.say(f"{u['name']}: новая сцена «{s.one('select name from jobs where id=?', j)['name']}»"); return j
    def task(s, kind, job=None, n=None, machine=None, **a):
        return s.x("insert into tasks(kind, job, n, machine, args, made) values(?, ?, ?, ?, ?, ?)", kind, job, n, machine, json.dumps(a), time.time()).lastrowid
    def stop(s, j, status, note):
        s.x("update jobs set status=?, note=? where id=?", status, note, j); s.x("update tasks set status='done' where job=? and status<>'done'", j); s.x("update cases set status='done' where job=?", j)
        s.x("update frames set status='stop' where job=? and status<>'ok'", j); s.say(f"сцена {j}: {note}")

    # --- handing out
    def poll(s, u, mid):
        """A machine asks for work. Returns a job or None."""
        with s.lock:
            m = s.one("select * from machines where id=? and user=?", mid, u["id"]); now = time.time()
            if not m: raise Err("нет такой машины")
            if u["banned"]: raise Err("счёт исключён из сети: "+u["banned"])
            s.x("update machines set seen=? where id=?", now, mid); s.expire(now)
            if m["status"] == "bad": raise Err("кадры этой машины не сходятся с другими")
            t = s.one("select * from tasks where machine=? and status='given'", mid)      # the program was restarted: give the same job again
            if t: return s.pack(t, m)
            if m["status"] == "test":
                if not m["trusted"] and not s.one("select 1 from machines where trusted=1 and status='ok'"): return None
                return s.give(s.task("bench", machine=mid), m)
            for t in s.all("select * from tasks where status='open' and (machine is null or machine=?) order by id", mid):
                a = json.loads(t["args"])
                if t["kind"] in ("info", "probe0") and m["trusted"] or t["kind"] in ("judge", "smoothj") and t["machine"] == mid: return s.give(t["id"], m)
                if t["kind"] == "probe" and not m["trusted"] and u["id"] not in s.owners(t["job"], "probe") and (u["exchange"]): return s.give(t["id"], m)
                if (t["kind"] == "tile" or t["kind"] in ("smooth", "smooth2") and (m["trusted"] or u["exchange"])) and u["id"] not in a["not"]:
                    if not m["trusted"] or (now-t["made"] > 20 and not s.others(a["not"], now)): return s.give(t["id"], m)   # one's own machine only if there is nobody else
            if m["trusted"] or not u["exchange"] or s.bal(u["id"]) >= CAP: return None
            F = s.waiting(u["id"])
            if not F: return None
            # rule 3: whoever has fewer minutes gets work first
            I = [r["user"] for r in s.all("""select distinct m.user from machines m join users u on u.id=m.user where m.trusted=0 and m.status='ok' and m.seen>? and u.exchange=1 and u.banned is null
                 and not exists(select 1 from tasks t where t.machine=m.id and t.status='given')""", now-ONLINE)]
            mine = (s.bal(u["id"]), u["id"])                          # count only those who may be given these frames: otherwise we would wait for the owner of the scene forever
            if sum((s.bal(q), q) < mine and bool(s.waiting(q)) for q in I if q != u["id"]) >= len(F): return None
            f = F[0]; s.x("update frames set status='work', machine=?, tries=tries+1 where job=? and n=?", mid, f["job"], f["n"])
            return s.give(s.task("frame", f["job"], f["n"], mid), m)
    def waiting(s, me):
        """Frames that wait and for which the owner has enough minutes. Nobody computes their own frames.
        First the scenes of people, the network's film last; among people, the scene with fewer machines working on it now."""
        r = []
        for j in s.all("select j.*, (select count(*) from frames f where f.job=j.id and f.status='work') w from jobs j where status='run' and user<>? order by user=1, w, id", me):
            k = s.limit(j["user"])//max(1, j["unit"]+j["sm"])
            if k > 0: r.append(s.all("select * from frames where job=? and status='wait' and (machine is null or machine not in (select id from machines where user=?)) order by n limit ?", j["id"], me, min(k, 50)))
        return [f for g in r for f in g if me not in s.failers(f["job"], f["n"])]
    def owners(s, job, kind):
        return {s.one("select user from jobs where id=?", job)["user"]} | {r["user"] for r in s.all("select m.user from tasks t join machines m on m.id=t.machine where t.job=? and t.kind=?", job, kind)}
    def others(s, no, now):
        return s.one(f"select 1 from machines m join users u on u.id=m.user where m.trusted=0 and m.status='ok' and u.exchange=1 and u.banned is null and m.seen>? and m.user not in ({','.join(str(int(i)) for i in no)})", now-ONLINE)
    def give(s, tid, m):
        s.x("update tasks set status='given', machine=?, given=? where id=?", m["id"], time.time(), tid); return s.pack(s.one("select * from tasks where id=?", tid), m)
    def pack(s, t, m):
        """We do not tell the worker that their frame will be checked, the checker whose frame it is, or the judge that they are a judge."""
        r = {"task": t["id"], "do": {"info": "info", "bench": "frame", "probe": "frame", "probe0": "frame", "frame": "frame", "tile": "tile", "judge": "tile"}.get(t["kind"], "smooth"), "frame": t["n"]}
        if r["do"] == "smooth": j = s.one("select * from jobs where id=?", t["job"]); return dict(r, scene="", size=[j["w"], j["h"]], opt=json.loads(j["smooth"]))      # the scene is not needed for this
        if t["kind"] == "bench": r["scene"] = "bench"
        else: j = s.one("select sha, smooth from jobs where id=?", t["job"]); r["scene"] = j["sha"]; r["aux"] = bool(j["smooth"])
        if r["do"] == "tile": r["tile"] = json.loads(t["args"])["tile"]
        return r
    def expire(s, now):
        for t in s.all("select * from tasks where status='given' and given<?", now-LEASE): s.failed(t, "не ответил вовремя")
        for t in s.all("select t.* from tasks t join machines m on m.id=t.machine where t.status='open' and t.kind in ('judge', 'smoothj') and t.made<? and m.seen<? and not exists(select 1 from tasks q where q.machine=m.id and q.status='given')", now-60, now-60): s.failed(t, "судья пропал")
    def failed(s, t, why):
        s.x("update tasks set status='done', result=? where id=?", json.dumps({"fail": why}, ensure_ascii=False), t["id"])
        if t["kind"] == "frame":
            s.x("update frames set status='wait' where job=? and n=? and status='work'", t["job"], t["n"]); B = s.failers(t["job"], t["n"])
            own = s.one("select user from jobs where id=?", t["job"])["user"]                     # the scene is stopped only if DIFFERENT people failed
            left = {r["user"] for r in s.all("select m.user from machines m join users u on u.id=m.user where m.trusted=0 and m.status='ok' and u.banned is null and u.exchange=1 and m.user<>?", own)}-B
            if len(B) >= 3 or not left: s.stop(t["job"], "bad", f"кадр {t['n']} не смогли посчитать: {why}")
        elif t["kind"] == "bench": s.x("update machines set status='bad' where id=?", t["machine"]) if "вовремя" not in why else None
        elif t["kind"] == "info": s.stop(t["job"], "bad", f"файл не открылся: {why}")
        elif t["kind"] == "probe0": s.stop(t["job"], "bad", f"пробный кадр не посчитался: {why}")
        elif t["kind"] in ("judge", "smoothj"):                        # another random judge instead
            c = s.one("select * from cases where id=?", json.loads(t["args"])["case"])
            if c["status"] == "open": s.jury(c, 1); s.verdict(c["id"])
        else:
            a = json.loads(t["args"]); a["again"] = a.get("again", 0)+1; me = s.one("select user from machines where id=?", t["machine"])["user"]
            if "not" in a and me != NET: a["not"] = sorted({*a["not"], me})
            if a["again"] < 4: s.task(t["kind"], t["job"], t["n"], **a)
            elif t["kind"] == "probe": s.probed(t["job"])
            elif t["kind"] in ("smooth", "smooth2"): s.stop(t["job"], "bad", f"не удалось сгладить кадр {t['n']}")
            else: s.stop(t["job"], "bad", f"не удалось проверить кадр {t['n']}")

    def failers(s, job, n):
        """Who has already taken this frame and failed: they do not get it again."""
        return {r["user"] for r in s.all("select distinct m.user from tasks t join machines m on m.id=t.machine where t.job=? and t.n=? and t.kind='frame' and t.result like '%fail%'", job, n)}
    def fault(s, m):
        """Three failures in a row where others succeeded: the machine is switched off (the person is not excluded)."""
        s.x("update machines set fails=fails+1 where id=?", m); r = s.one("select * from machines where id=?", m)
        if r["fails"] >= 3 and not r["trusted"]: s.x("update machines set status='bad' where id=?", m); s.say(f"{s.uname(r['user'])}, {r['name']}: три провала подряд, машина отключена")

    # --- receiving finished work
    def scene_ok(s, u, sha):
        """Only the one who has a job on the scene receives the scene."""
        return sha == "bench" or bool(s.one("select 1 from tasks t join machines m on m.id=t.machine join jobs j on j.id=t.job where m.user=? and j.sha=? and t.status='given'", u["id"], sha))
    def raw(s, u, tid):
        """A checked frame with layers goes only to the one who was told to denoise it."""
        t = s.one("select t.* from tasks t join machines m on m.id=t.machine where t.id=? and m.user=? and t.status='given' and t.kind like 'smooth%'", tid, u["id"])
        if not t: raise Err("этот кадр вам не выдан")
        with open(s.fp(t["job"], t["n"]), "rb") as f: return f.read()
    def result(s, u, tid, meta, blob=None):
        with s.lock:
            t = s.one("select t.* from tasks t join machines m on m.id=t.machine where t.id=? and m.user=? and t.status='given'", tid, u["id"])
            if not t: raise Err("это задание уже не ваше")
            if u["banned"]: raise Err("счёт исключён из сети")
            j = s.one("select * from jobs where id=?", t["job"]) if t["job"] else None
        if meta.get("fail"):
            with s.lock: s.failed(t, str(meta["fail"])[:200]); return
        a = None
        if t["kind"] != "info":
            if t["kind"] in ("tile", "judge"): b = json.loads(t["args"])["tile"]; want = (b[2]-b[0], b[3]-b[1])
            elif t["kind"] == "bench": want = None
            else: want = (j["w"], j["h"])
            try: a = read_exr(blob or b"", want, bool(j and j["smooth"]) and not t["kind"].startswith("smooth")); blob = write_exr(a)
            except (ValueError, KeyError, IndexError, struct.error, zlib.error) as e:
                with s.lock: s.failed(t, f"негодный кадр: {e}"); s.fault(t["machine"]); return
        with s.lock:
            if s.one("select status from tasks where id=?", tid)["status"] != "given": raise Err("это задание уже не ваше")
            sec = max(.001, float(meta.get("sec", 0) or 0)); s.x("update tasks set status='done', result=? where id=?", json.dumps({"sec": sec}), tid)
            m = s.one("select * from machines where id=?", t["machine"]); getattr(s, "on_"+t["kind"])(t, m, j, a, blob, sec, meta)
    def save(s, path, blob):
        with open(path+".tmp", "wb") as f: f.write(blob)
        os.replace(path+".tmp", path)
    def load(s, job, n):
        return s.mine(s.fp(job, n))[0]
    def mine(s, path):
        """Read a file we have written ourselves: with layers or without."""
        with open(path, "rb") as f: b = f.read()
        return read_exr(b, aux=b"BlenderMultiChannel\0" in b[:64]), b

    def on_bench(s, t, m, j, a, blob, sec, meta):
        """Admission of a machine: a test frame. A trusted machine makes the sample, the others are compared with it."""
        p = os.path.join(s.D["tiles"], "bench.exr"); ok = True
        if m["trusted"]: s.save(p, blob)
        else:
            with open(p, "rb") as f: ok = frames_agree(read_exr(f.read()), a)
        s.x("update machines set status=?, speed=? where id=?", "ok" if ok else "bad", min(100, REF_SEC/sec), m["id"])
        s.say(f"{s.uname(m['user'])}, {m['name']}: " + (f"проверка пройдена, скорость {REF_SEC/sec:.2f} эталона" if ok else "тестовый кадр не сошёлся, машина не принята"))
    def on_info(s, t, m, j, a, blob, sec, meta):
        i = meta.get("info") or {}
        if blob:                                                      # from here on only the cleaned file is handed out, the received one is erased
            if blob[:7] != b"BLENDER" or len(blob) > MAX_BLEND: return s.stop(j["id"], "bad", "файл не открылся")
            sha = hashlib.sha256(blob).hexdigest(); s.save(os.path.join(s.D["scenes"], sha+".blend"), blob); s.x("update jobs set sha=? where id=?", sha, j["id"]); old = os.path.join(s.D["scenes"], j["sha"]+".blend")
            if not s.one("select 1 from jobs where sha=?", j["sha"]) and os.path.exists(old): os.remove(old)
            if i.get("names"): s.say(f"сцена «{j['name']}»: имя пользователя стёрто из путей")
        try: w, h, f0, f1, st = (int(i[k]) for k in ("w", "h", "f0", "f1", "step"))
        except (KeyError, TypeError, ValueError): return s.stop(j["id"], "bad", "файл не открылся")
        n = len(range(f0, f1+1, max(1, st))); no = None
        if i.get("engine") != "CYCLES": no = f"сцена настроена на {i.get('engine')}, а считаем только Cycles"
        elif i.get("missing"): no = "в файле не хватает: "+", ".join(map(str, i["missing"][:5]))+". Упакуйте их в .blend"
        elif not (32 <= w <= MAX_SIDE and 32 <= h <= MAX_SIDE): no = f"размер {w}x{h} не подходит"
        elif not 1 <= n <= MAX_FRAMES: no = f"кадров {n}, можно от 1 до {MAX_FRAMES}"
        q = i.get("smooth"); q = {k: q[k] for k, v in SMOOTH_OPT.items() if q.get(k) in v} if isinstance(q, dict) else {}
        if len(q) == len(SMOOTH_OPT) and w*h > SMOOTH_SIDE: no = no or f"со сглаживанием шума кадр может быть не больше 4K, а здесь {w}x{h}"
        if no: return s.stop(j["id"], "bad", no)
        if len(q) == len(SMOOTH_OPT): s.x("update jobs set smooth=?, sm=? where id=?", json.dumps(q), max(1, round(w*h/1e6*SMOOTH_MP)), j["id"])
        s.x("update jobs set status='probe', w=?, h=?, f0=?, f1=?, step=?, note=? where id=?", w, h, f0, f1, max(1, st), "; ".join(map(str, i.get("changed", [])))[:300], j["id"])
        for k in range(f0, f1+1, max(1, st)): s.x("insert into frames(job, n) values(?, ?)", j["id"], k)
        mid = list(range(f0, f1+1, max(1, st)))[n//2]; s.task("probe0", j["id"], mid)
    def on_probe0(s, t, m, j, a, blob, sec, meta):
        """The test frame of the reception machine is the sample. Then two different participants compute the same; if both differ from it, the scene is not accepted and nobody is punished: this is how we learn the price and whether the scene is suitable."""
        s.save(s.fp(j["id"], t["n"]), blob); s.save(os.path.join(s.D["png"], f"{j['id']}_{t['n']}.png"), png(a))
        s.x("update tasks set result=? where id=?", json.dumps({"min": sec*m["speed"]/60}), t["id"])
        k = s.one("select count(distinct m.user) q from machines m join users u on u.id=m.user where m.trusted=0 and m.status='ok' and u.exchange=1 and u.banned is null and m.user<>?", j["user"])["q"]
        for _ in range(max(1, min(2, k))): s.task("probe", j["id"], t["n"])
    def on_probe(s, t, m, j, a, blob, sec, meta):
        s.x("update tasks set result=? where id=?", json.dumps({"min": sec*m["speed"]/60, "ok": bool(frames_agree(s.load(j["id"], t["n"]), a))}), t["id"]); s.probed(j["id"])
    def probed(s, job):
        if s.one("select 1 from tasks where job=? and kind='probe' and status<>'done'", job): return
        j = s.one("select * from jobs where id=?", job); T = s.all("select * from tasks where job=? and kind='probe'", job); R = [(t, json.loads(t["result"])) for t in T]; R = [(t, r) for t, r in R if "ok" in r]
        r0 = s.one("select * from tasks where job=? and kind='probe0'", job); good = [r["min"] for _, r in R if r["ok"]]
        if not good: return s.stop(job, "bad", "разные машины считают эту сцену по-разному (так бывает с шерстью), проверить её пока нельзя")
        for t, r in R:
            if not r["ok"]:
                m = s.one("select * from machines where id=?", t["machine"]); s.x("update machines set status='bad' where id=?", m["id"]); s.say(f"{s.uname(m['user'])}, {m['name']}: пробный кадр не сошёлся, машина отключена")
        q = sorted(good+[json.loads(r0["result"])["min"]]); unit = max(1, round(q[(len(q)-1)//2]*1000))      # the middle one of three; the smaller one of two
        s.x("update jobs set status='run', unit=? where id=?", unit, job); s.x("update frames set status='ok', paid=?, machine=null where job=? and n=?", unit, job, r0["n"])
        s.move(j["user"], NET, unit, "проба", job, r0["n"])          # the owner pays for the test frame, the network pays those who tried
        for t, r in R:
            if r["ok"]: s.pay(NET, t["machine"], unit, job, t["n"], fee=False)
        s.smooth(j, r0["n"]); s.say(f"сцена «{j['name']}»: кадр стоит {(unit+j['sm'])/1000:.2f} мин{' со сглаживанием' if j['sm'] else ''}, всего {s.one('select count(*) q from frames where job=?', job)['q']} кадров"); s.finish(job)
    def pay(s, payer, machine, unit, job, n, fee=True, why="кадр"):
        u = s.one("select user from machines where id=?", machine)["user"]; f = round(unit*FEE)
        s.move(payer, u, unit-f, why, job, n)
        if fee: s.move(payer, NET, f, "сбор", job, n)

    def on_frame(s, t, m, j, a, blob, sec, meta):
        """The frame is submitted. Only NOW chance decides whether to check it and which piece."""
        s.save(s.fp(j["id"], t["n"]), blob); s.save(os.path.join(s.D["png"], f"{j['id']}_{t['n']}.png"), png(a))
        if m["good"] < NEWBIE or secrets.SystemRandom().random() < CHECK: s.x("update frames set status='check' where job=? and n=?", j["id"], t["n"]); s.ask(j, t["n"], a, m)
        else: s.accept(j, t["n"])
    def ask(s, j, n, a, m):
        b = pick(a); s.x("update frames set checks=checks+1 where job=? and n=?", j["id"], n); s.task("tile", j["id"], n, tile=b, author=m["id"], **{"not": sorted({m["user"], j["user"]})})
    def accept(s, j, n):
        for r in s.all("select distinct machine from tasks where job=? and n=? and kind='frame' and result like '%fail%' and result not like '%негодный%'", j["id"], n): s.fault(r["machine"])
        f = s.one("select * from frames where job=? and n=?", j["id"], n); s.x("update frames set status='ok', paid=? where job=? and n=?", j["unit"], j["id"], n)
        s.pay(j["user"], f["machine"], j["unit"], j["id"], n); s.x("update machines set good=good+1, fails=0 where id=?", f["machine"]); s.smooth(j, n); s.finish(j["id"])
    # --- denoising: a separate step, only for a frame that has been checked. It is checked the same way: another person denoises the same frame again
    def smooth(s, j, n):
        if j["smooth"]: s.x("update frames set sm='wait', sm_m=null, sm_paid=0 where job=? and n=?", j["id"], n); s.task("smooth", j["id"], n, **{"not": [j["user"]]})
    def smoothed(s, j, n, m, a, blob):
        """The denoised frame is accepted."""
        s.save(s.fp(j["id"], n)[:-4]+"_s.exr", blob); s.save(os.path.join(s.D["png"], f"{j['id']}_{n}.png"), png(a)); s.x("update frames set sm='ok', sm_m=?, sm_paid=? where job=? and n=?", m, j["sm"], j["id"], n)
        s.pay(j["user"], m, j["sm"], j["id"], n, why="сглаживание"); s.finish(j["id"])
    def on_smooth(s, t, m, j, a, blob, sec, meta):
        if m["trusted"] or not (m["good"] < NEWBIE or secrets.SystemRandom().random() < CHECK): return s.smoothed(j, t["n"], m["id"], a, blob)
        s.save(os.path.join(s.D["tiles"], f"{t['id']}.exr"), blob); s.x("update frames set sm='check', sm_m=? where job=? and n=?", m["id"], j["id"], t["n"])
        s.task("smooth2", j["id"], t["n"], author=m["id"], file=t["id"], **{"not": sorted({m["user"], j["user"]})})
    def tile(s, n):
        return s.mine(os.path.join(s.D["tiles"], f"{int(n)}.exr"))
    def on_smooth2(s, t, m, j, a, blob, sec, meta):
        g = json.loads(t["args"]); A, b = s.tile(g["file"]); q = near(A, a)
        if q >= PASS:
            if not m["trusted"]: s.move(NET, m["user"], round(j["sm"]*(1-FEE)), "проверка", j["id"], t["n"])
            return s.smoothed(j, t["n"], g["author"], A, b)
        b = min(grid(j["w"], j["h"]), key=lambda b: near(A[b[1]:b[3], b[0]:b[2]], a[b[1]:b[3], b[0]:b[2]]))      # judge by the piece with the largest difference
        s.save(os.path.join(s.D["tiles"], f"{t['id']}.exr"), blob); s.dispute("smoothj", j, t["n"], b, g["author"], m["id"], g["file"], t["id"], q)
    def finish(s, job):
        if not s.one("select 1 from frames where job=? and (status<>'ok' or sm in ('wait', 'check'))", job): s.x("update jobs set status='done' where id=? and status='run'", job); s.say(f"сцена {job} готова")
    def on_tile(s, t, m, j, a, blob, sec, meta):
        """The checker has recomputed the piece."""
        g = json.loads(t["args"]); b = g["tile"]; A = s.load(j["id"], t["n"])[b[1]:b[3], b[0]:b[2]]; q = same(A, a); au = s.one("select * from machines where id=?", g["author"])
        if q >= PASS:
            if not m["trusted"]: s.move(NET, m["user"], round(j["unit"]*JUDGE_PAY), "проверка", j["id"], t["n"])
            return s.accept(j, t["n"])
        s.save(os.path.join(s.D["tiles"], f"{t['id']}.exr"), blob); s.dispute("judge", j, t["n"], b, au["id"], m["id"], "", t["id"], q)

    # --- judges (section 59). No machine punishes anybody alone
    def dispute(s, kind, j, n, tile, author, checker=None, afile="", cfile="", q=None, grey=0):
        c = s.one("select * from cases where id=?", s.x("insert into cases(kind, job, n, tile, author, checker, afile, cfile, grey, made) values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", kind, j["id"], n, json.dumps(tile), author, checker, str(afile), str(cfile), grey, time.time()).lastrowid)
        k = s.jury(c, JURY); w = ("сглаженный кадр" if kind == "smoothj" else "кадр")+f" {n} сцены {j['id']}: "
        s.say(w+(f"двое не сошлись ({q:.0%})" if q is not None else "нужен ещё один кусок")+(f", судей назначено {k}" if k >= JURY_MIN else ""))
        if k < JURY_MIN: s.verdict(c["id"])
    def jury(s, c, k):
        """Appoint up to k new judges: random people online, one machine per person, neither parties of the dispute nor the owner of the scene. A newcomer's chance is 10 times smaller (section 5)."""
        now = time.time(); bar = {NET, s.one("select user from jobs where id=?", c["job"])["user"]} | {r["user"] for r in s.all("select user from machines where id in (?, ?)", c["author"], c["checker"])}
        bar |= {r["user"] for r in s.all("select m.user from tasks t join machines m on m.id=t.machine where t.kind in ('judge', 'smoothj') and t.job=? and t.n=? and json_extract(t.args, '$.case')=?", c["job"], c["n"], c["id"])}; P = {}
        for m in s.all("""select m.* from machines m join users u on u.id=m.user where m.trusted=0 and m.status='ok' and u.exchange=1 and u.banned is null
                          and (m.seen>? or exists(select 1 from tasks t where t.machine=m.id and t.status='given'))""", now-ONLINE):
            if m["user"] not in bar: P.setdefault(m["user"], []).append(m)
        rnd = secrets.SystemRandom(); key = lambda M: rnd.random()**(1 if max(m["good"] for m in M) >= NEWBIE else 10); L = sorted(P.values(), key=key, reverse=True)[:k]      # a weighted draw without replacement
        for M in L: s.task(c["kind"], c["job"], c["n"], rnd.choice(M)["id"], case=c["id"], tile=json.loads(c["tile"]))
        return len(L)
    def on_judge(s, t, m, j, a, blob, sec, meta):
        g = json.loads(t["args"]); s.save(os.path.join(s.D["tiles"], f"{t['id']}.exr"), blob); s.x("update tasks set result=? where id=?", json.dumps({"ok": 1}), t["id"]); s.verdict(g["case"])
    def on_smoothj(s, t, m, j, a, blob, sec, meta):
        b = json.loads(t["args"])["tile"]; s.on_judge(t, m, j, None, write_exr(a[b[1]:b[3], b[0]:b[2]]), sec, meta)
    def verdict(s, cid):
        """Have all judges answered? The truth is the answer the majority agrees with. We punish only if five are unanimous or two thirds of the whole network agree."""
        c = s.one("select * from cases where id=?", cid); mine = "kind in ('judge', 'smoothj') and job=? and n=? and json_extract(args, '$.case')=?"; k3 = (c["job"], c["n"], cid)
        if c["status"] != "open" or s.one(f"select 1 from tasks where {mine} and status<>'done'", *k3): return
        V = [(t["machine"], s.tile(t["id"])[0]) for t in s.all(f"select * from tasks where {mine} and result like '%ok%'", *k3)]
        if len(V) < JURY_MIN: return None if s.jury(c, JURY-len(V)) else s.unsure(c, "судей не набралось")
        j = s.one("select * from jobs where id=?", c["job"]); n = c["n"]; b = json.loads(c["tile"]); soft = c["kind"] == "smoothj"; cmp = near if soft else same
        Q = [[cmp(y, x) for _, y in V] for _, x in V]; i = max(range(len(V)), key=lambda i: sum(q >= PASS for q in Q[i])); T = V[i][1]; yes = sum(q >= PASS for q in Q[i]); no = [m for (m, _), q in zip(V, Q[i]) if q < GREY]
        if c["level"] == 1 and (no or yes*2 <= len(V)):
            s.x("update cases set level=2 where id=?", cid); k = s.jury(c, JURY_ALL-len(V))
            if k: return s.say(f"кадр {n} сцены {j['id']}: судьи разошлись ({yes} из {len(V)}), позваны ещё {k}")
        if yes*2 <= len(V): return s.stop(j["id"], "bad", f"кадр {n} у судей вышел разным: сцену нельзя проверить, никто не наказан")
        if no and yes*3 < len(V)*2: return s.unsure(c, f"голоса почти поровну ({yes} из {len(V)})")
        cut = lambda a: a[b[1]:b[3], b[0]:b[2]]; au = s.one("select * from machines where id=?", c["author"]); ch = s.one("select * from machines where id=?", c["checker"]) if c["checker"] else None; fee = round(j["sm"]*(1-FEE)) if soft else round(j["unit"]*JUDGE_PAY)
        F = None if soft else s.load(j["id"], n); A, blob = s.tile(c["afile"]) if soft else (F, None); qa = cmp(cut(A), T); B = s.tile(c["cfile"])[0] if ch else None; qc = cmp(cut(B) if soft else B, T) if ch else None
        s.x("update cases set status='done' where id=?", cid); s.say(f"кадр {n} сцены {j['id']}: решение судей, {yes} из {len(V)}: {s.uname(au['user'])} "+("прав" if qa >= PASS else "почти прав, проверим другой кусок" if qa >= GREY else "не прав"))
        for (m, _), q in zip(V, Q[i]):
            if q >= PASS: s.move(NET, s.one("select user from machines where id=?", m)["user"], fee, "проверка", j["id"], n)
        if ch and qc >= PASS and not ch["trusted"]: s.move(NET, ch["user"], fee, "проверка", j["id"], n)
        what = "сглаживания кадра" if soft else "кадра"
        # first the fate of the frame, then penalties: exclusion itself cancels and hands out again everything the guilty one did
        if qa >= PASS: s.smoothed(j, n, c["author"], A, blob) if soft else s.accept(j, n)
        elif qa >= GREY and not soft and c["grey"] < 2: s.dispute("judge", j, n, pick(F, [tuple(b)]), c["author"], grey=c["grey"]+1)      # just below the threshold: up to two more pieces before punishing
        elif au["user"] == NET or soft and qa >= GREY: s.again(c)
        else: s.ban(au["user"], f"кадр {n} "+("сглажен" if soft else "посчитан")+f" не честно (совпало {qa:.0%})")
        if ch and qc < GREY and ch["user"] != NET: s.ban(ch["user"], f"солгал при проверке {what} {n} (совпало {qc:.0%})")
        for m in no: s.ban(s.one("select user from machines where id=?", m)["user"], f"солгал как судья {what} {n}")
    def again(s, c):
        """The frame (or the denoising) is credited to nobody and goes to another person."""
        j = s.one("select * from jobs where id=?", c["job"]); u = s.one("select user from machines where id=?", c["author"])["user"]
        if c["kind"] == "smoothj":
            s.x("update frames set sm='wait', sm_m=null, sm_paid=0 where job=? and n=?", j["id"], c["n"]); return s.task("smooth", j["id"], c["n"], **{"not": sorted({j["user"], u}-{NET})})
        s.x("update frames set status='wait' where job=? and n=? and status='check'", j["id"], c["n"])
        if not s.one("select 1 from machines m join users u on u.id=m.user where m.trusted=0 and m.status='ok' and u.banned is null and u.exchange=1 and u.id not in (?, ?)", u, j["user"]): s.stop(j["id"], "bad", f"кадр {c['n']} некому пересчитать: в сети мало людей")
    def unsure(s, c, why):
        """No verdict: nobody is punished or paid, somebody else computes the frame. Both parties are checked on every frame again."""
        s.x("update cases set status='unsure' where id=?", c["id"]); s.x("update machines set good=0 where id in (?, ?) and trusted=0", c["author"], c["checker"]); s.say(f"кадр {c['n']} сцены {c['job']}: {why}, никто не наказан, кадр посчитает другой")
        if s.one("select count(*) q from cases where job=? and n=? and status='unsure'", c["job"], c["n"])["q"] >= 3: return s.stop(c["job"], "bad", f"о кадре {c['n']} трижды не удалось рассудить: в сети мало людей")
        s.again(c)
    def ban(s, u, why):
        """Cheating excludes completely. All their paid frames in unfinished scenes are cancelled and computed again."""
        if s.one("select banned from users where id=?", u)["banned"]: return
        s.x("update users set banned=? where id=?", why, u); s.say(f"ИСКЛЮЧЁН {s.uname(u)}: {why}"); M = [r["id"] for r in s.all("select id from machines where user=?", u)]
        for m in M:
            for t in s.all("select * from tasks where machine=? and status='given'", m): s.failed(t, "исключён")
            for f in s.all("select f.*, j.user owner, j.unit, j.status js from frames f join jobs j on j.id=f.job where f.machine=? and f.status in ('ok', 'check')", m):
                if f["status"] == "ok":
                    z = f["paid"]; q = round(z*FEE); s.move(u, f["owner"], z-q, "отмена", f["job"], f["n"]); s.move(NET, f["owner"], q, "возврат сбора", f["job"], f["n"])
                s.unsmooth(f, u); s.x("update tasks set status='done' where job=? and n=? and kind in ('tile', 'judge') and status<>'done'", f["job"], f["n"]); s.x("update cases set status='done' where job=? and n=? and status='open'", f["job"], f["n"])
                s.x("update frames set status='wait', paid=0, machine=null where job=? and n=?", f["job"], f["n"]); s.x("update jobs set status='run' where id=? and status='done'", f["job"])
            for f in s.all("select f.*, j.user owner from frames f join jobs j on j.id=f.job where f.sm_m=? and f.status='ok' and f.sm in ('ok', 'check')", m):
                s.unsmooth(f, u); s.x("update jobs set status='run' where id=? and status='done'", f["job"]); s.smooth(s.one("select * from jobs where id=?", f["job"]), f["n"])      # the frame itself is honest, denoise it again
    def unsmooth(s, f, u):
        """The denoising is cancelled. The excluded person returns the payment to the owner: it is their fault."""
        if f["sm_paid"]: s.move(u, f["owner"], f["sm_paid"], "отмена", f["job"], f["n"])
        s.x("update tasks set status='done' where job=? and n=? and kind like 'smooth%' and status<>'done'", f["job"], f["n"]); s.x("update cases set status='done' where job=? and n=? and kind='smoothj' and status='open'", f["job"], f["n"]); s.x("update frames set sm='', sm_m=null, sm_paid=0 where job=? and n=?", f["job"], f["n"])

    # --- what the page shows
    def state(s, u):
        with s.lock:
            now = time.time(); J = []
            for j in s.all("select * from jobs where user=? or user=1 order by id desc limit 30", u["id"]):
                c = {r["status"]: r["q"] for r in s.all("select case when status='ok' and sm in ('wait', 'check') then 'smooth' else status end status, count(*) q from frames where job=? group by 1", j["id"])}; w = c.get("wait", 0)
                J.append(dict(id=j["id"], name=j["name"], mine=j["user"] == u["id"], status=j["status"], note=j["note"], w=j["w"], h=j["h"], unit=j["unit"]+j["sm"], smooth=bool(j["smooth"]), count=c, short=j["status"] == "run" and w > 0 and s.limit(j["user"]) < j["unit"]+j["sm"],
                              frames=[[f["n"], f["status"]] for f in s.all("select n, case when status='ok' and sm in ('wait', 'check') then 'smooth' else status end status from frames where job=? order by n limit 400", j["id"])]))
            M = [dict(name=m["name"], device=m["device"], user=m["un"], status="исключён" if m["b"] else m["status"], speed=round(m["speed"], 2), on=now-m["seen"] < ONLINE or bool(m["busy"]), busy=bool(m["busy"]), good=m["good"], mine=m["user"] == u["id"], trusted=m["trusted"])
                 for m in s.all("select m.*, u.name un, u.banned b, exists(select 1 from tasks t where t.machine=m.id and t.status='given') busy from machines m join users u on u.id=m.user order by m.trusted desc, m.id")]
            return dict(me=dict(name=u["name"], exchange=u["exchange"], banned=u["banned"], bal=s.bal(u["id"]), done=s.done(u["id"]), can=max(0, s.limit(u["id"]))), jobs=J, machines=M,
                        ledger=[dict(ts=r["ts"], delta=r["delta"], why=r["why"], job=r["job"], n=r["n"]) for r in s.all("select * from ledger where user=? order by id desc limit 12", u["id"])],
                        log=[[r["ts"], r["text"]] for r in s.all("select * from log order by id desc limit 25")], sum=s.one("select coalesce(sum(delta), 0) q from ledger")["q"])

