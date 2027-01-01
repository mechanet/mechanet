"""§79: rendering for the customer's path. One job (JSON) in, one JSON line out. Blender always runs in the locked room (§50).
Frames on disk are float32 numbers (n.f32: h x w x 3, or 9 with the denoising layers): keccak.mjs takes the same numbers into the fingerprint."""
import json, os, re, shutil, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H))
import numpy as np
import work_network_node_core as C
if os.name == "nt": import work_network_node_sandbox as B
elif os.environ.get("WORKNET_RENTED") == "1" or os.environ.get("WORKNET_OWN_SCENES") == "1": import noroom as B
else: import work_network_node_linux as B
BLENDER = os.environ.get("NODE_BLENDER", r"C:\Storage\blender_test\blender-4.5.18-windows-x64\blender.exe")

def room(Q, scene, raws=(), copies=()):
    """Returns (facts, the folder with what Blender wrote). All of it comes from a program that may have been hacked."""
    job = B.room(); I, O = os.path.join(job, "in"), os.path.join(job, "out"); (scene and shutil.copyfile(scene, os.path.join(I, "scene.blend"))); shutil.copyfile(os.path.join(H, "inner.py"), os.path.join(I, "inner.py"))
    for p in copies: shutil.copyfile(p, os.path.join(I, os.path.basename(p)))
    for n, b in raws:
        with open(os.path.join(I, f"{n}.exr"), "wb") as f: f.write(b)
    with open(os.path.join(I, "task.json"), "w") as f: json.dump(dict(Q, scene=os.path.join(I, "scene.blend"), raw=I, out=O), f)
    code, why = B.run(BLENDER, ["-b", "--factory-startup", "-noaudio", "--offline-mode", "--python", os.path.join(I, "inner.py"), "--", os.path.join(I, "task.json")], job, timeout=Q.get("timeout", 850), disk=6 << 30)
    try: m = json.loads(B.take(os.path.join(O, "result.json"), 1 << 20) or b"null")
    except ValueError: m = None
    if why or not isinstance(m, dict): B.leave(job); raise RuntimeError({"took too long": "slow", "wrote too much to the disk": "too much on disk"}.get(why, why) or f"Blender exit code {code:#x}")
    if m.get("fail"): B.leave(job); raise RuntimeError(re.sub(r"[A-Za-z]:[\\/][^'\"\n]*", "(path)", str(m["fail"]))[:200])      # the customer does not need the paths of this computer
    return m, job, O

def main(Q):
    do = Q["do"]; B.allow_program(os.path.dirname(BLENDER)); keep = {k: Q[k] for k in ("do", "frames", "tile", "aux", "device", "cheat", "opt", "size", "fps", "threads", "timeout") if k in Q}
    raws = [(n, C.write_exr(np.fromfile(os.path.join(Q["dir"], f"{n}.f32"), np.float32).reshape(Q["size"][1], Q["size"][0], -1))) for n in Q["frames"]] if do == "finish" else ()
    t = time.time(); m, job, O = room(keep, Q.get("scene"), raws, [os.path.join(Q["dir"], f"{int(n)}.png") for n in Q["frames"]] if do == "clip" else ())
    try:
        if do == "clip":
            b = B.take(os.path.join(O, "clip.mp4"), 300 << 20)
            if not b or b[4:8] != b"ftyp": raise RuntimeError("the film was not saved")
            with open(os.path.join(Q["to"], "clip.mp4"), "wb") as f: f.write(b)
            return dict(sec=[float(x) for x in m["sec"]][:1], all=round(time.time()-t, 2))
        if do == "info":
            b = B.take(os.path.join(O, "scene.blend"), C.MAX_BLEND)
            if not b or b[:7] != b"BLENDER": raise RuntimeError("open")
            with open(Q["to"], "wb") as f: f.write(b)
            return dict(info=m["info"])
        S = [float(x) for x in m["sec"]][:len(Q["frames"])]
        for n in Q["frames"]:
            if do == "finish":
                for e, sig in (("png", b"\x89PNG"), ("exr", b"\x76\x2f\x31\x01")):
                    b = B.take(os.path.join(O, f"{n}.{e}"), 300 << 20)
                    if not b or b[:4] != sig: raise RuntimeError(f"frame {n} was not saved")
                    with open(os.path.join(Q["to"], f"{n}.{e}"), "wb") as f: f.write(b)
            else:
                want = (Q["tile"][2]-Q["tile"][0], Q["tile"][3]-Q["tile"][1]) if do == "tile" else tuple(Q["size"]); a = C.read_exr(B.take(os.path.join(O, f"{n}.exr"), C.MAX_EXR) or b"", want, bool(Q.get("aux")))
                p = os.path.join(Q["dir"], Q.get("name", str(n))+".f32"); a.astype("<f4").tofile(p+".tmp"); os.replace(p+".tmp", p)
        return dict(sec=S, all=round(time.time()-t, 2))
    finally: B.leave(job)

def agree(Q):
    """Two graphics cards rendered one frame: does it match? Otherwise the scene cannot be checked and we do not take the order."""
    a, b = (np.fromfile(p, np.float32).reshape(Q["size"][1], Q["size"][0], -1) for p in Q["files"]); return dict(ok=bool(C.frames_agree(a, b)), same=round(C.same(a, b), 4))

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
    try:
        q = json.loads(sys.stdin.read()); r = agree(q) if q["do"] == "agree" else main(q)
    except (RuntimeError, ValueError, KeyError, IndexError, OSError, B.SandboxError) as e: r = dict(fail=re.sub(r"[A-Za-z]:[\\/][^'\"\n]*", "(path)", str(e))[:200])
    print(json.dumps(r, ensure_ascii=False))
