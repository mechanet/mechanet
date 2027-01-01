# SPDX-License-Identifier: GPL-3.0-or-later
"""Everything that waits for the network, in a program of its own: Python threads inside Blender can bring Blender down, a separate process cannot.
Orders come as lines of JSON into stdin, answers are written into one small file that is replaced as a whole. When Blender ends, stdin closes and this program ends too. No bpy here."""
import http.client, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

class Refused(Exception):
    def __init__(self, e, args=None): super().__init__(e); self.e = e; self.a = args or {}
class Stay(urllib.request.HTTPRedirectHandler):
    """no redirects: the pass must not travel to another address"""
    def redirect_request(self, *a): return None
class Counted:
    """a file that tells how much of it has gone"""
    def __init__(self, path, tell): self.f = open(path, "rb"); self.n = os.path.getsize(path); self.k = 0; self.tell = tell
    def read(self, z=-1): b = self.f.read(1 << 18 if z < 0 or z > 1 << 18 else z); self.k += len(b); self.tell(self.k/max(1, self.n)); return b
def good(site):
    u = urllib.parse.urlsplit(site); return u.scheme == "https" and u.hostname or u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")
def ask(q, path, body=None, name=None, big=False):
    if not good(q["site"]): raise Refused("nethttps")
    h = {"x-pass": q["key"], "User-Agent": "worknet-addon/1"}
    if body is not None: h.update({"x-net": "1", "content-length": str(body.n), "x-name": urllib.parse.quote(name or "scene")})
    try:
        with urllib.request.build_opener(Stay).open(urllib.request.Request(q["site"].rstrip("/")+path, data=body, headers=h, method="GET" if body is None else "POST"), timeout=900 if body is not None else 60) as r: b = r.read(1 << 30)
    except urllib.error.HTTPError as e:
        try: j = json.loads(e.read(1 << 16)); raise Refused(j["e"], j.get("args"))
        except (ValueError, KeyError, TypeError): raise Refused("offline")
    except (OSError, http.client.HTTPException): raise Refused("offline")
    return b if big else json.loads(b)
def put(path, b):
    """a file appears only whole. Blender may be reading the old one at this very moment, then Windows asks to wait"""
    with open(path+".part", "wb") as f: f.write(b)
    for i in range(50):
        try: return os.replace(path+".part", path)
        except PermissionError:
            if i == 49: raise
            time.sleep(.02)
plain = lambda s: re.sub(r"[^a-z0-9_]", "", str(s))

def look(q, tell):
    """the state of the orders, a test frame of every scene and all frames that are ready and not here yet. v grows when a batch is counted anew by somebody else"""
    A = dict(view=ask(q, "/state"), shot={}, got={}); tell(A); V = A["view"]
    for tag, j in q["jobs"].items():
        s = next((s for s in V.get("scenes", []) if s.get("tag") == tag), None); o = next((o for o in V.get("orders", []) if o.get("tag") == tag), None)
        if s and s["st"] == "ready" and not j["shot"]:
            p = os.path.join(q["dir"], plain(tag)+".png"); put(p, ask(q, f"/shot/{int(s['id'])}/{int(s['shots'][len(s['shots'])//2])}", big=True)); A["shot"][tag] = p; tell(A)
        for n, st, v, *_ in o["frames"] if o else []:
            if st not in ("ok", "here") or j["got"].get(str(n)) == v: continue
            b = ask(q, f"/{'exr' if j['kind'] == 'exr' else 'png'}/{int(o['id'])}/{int(n)}", big=True)
            if b[:4] != (b"\x89PNG" if j["kind"] == "png" else b"\x76\x2f\x31\x01"): raise Refused("offline")
            try: os.makedirs(j["folder"], exist_ok=True); put(os.path.join(j["folder"], f"frame_{int(n):04d}.{j['kind']}"), b)
            except OSError: raise Refused("b.write", {"x": j["folder"]})
            A["got"].setdefault(tag, {})[str(n)] = v; tell(A)
        if o and o.get("film") and j["got"].get("film") != o["film"]:
            b = ask(q, f"/clip/{int(o['id'])}", big=True)
            if b[4:8] != b"ftyp": raise Refused("offline")
            try: os.makedirs(j["folder"], exist_ok=True); put(os.path.join(j["folder"], "film.mp4"), b)
            except OSError: raise Refused("b.write", {"x": j["folder"]})
            A["got"].setdefault(tag, {})["film"] = o["film"]; tell(A)
    return A
def send(q, tell):
    last = [0]
    def part(x):
        if time.time()-last[0] > .3: last[0] = time.time(); tell(dict(part=x))
    c = Counted(q["file"], part)
    try: return dict(tag=ask(q, "/scene", c, q["name"])["tag"])
    finally: c.f.close()

def main(out):
    for line in sys.stdin:
        q = json.loads(line); A = {}
        def tell(x, done=False, err=None): A.clear(); A.update(x); put(out, json.dumps(dict(x, n=q["n"], done=done, err=err)).encode())
        try: tell({"look": look, "send": send}[q["do"]](q, tell), True)
        except Refused as e: tell(dict(A), True, [e.e, e.a])
        except Exception as e: tell(dict(A), True, ["crash", {"x": f"{type(e).__name__} {e}"[:80]}])
if __name__ == "__main__": main(sys.argv[1])
