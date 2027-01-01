"""§163: two jobs on one rented machine at the same time. Run as root on Linux: WORKNET_RENTED=1 python3 noroom_test.py (net/rented_test.mjs does it)"""
import os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import noroom as B
bad = 0; R = {}
def ok(t, x):
    global bad; bad += not x; print(("YES " if x else "NO  ")+t, flush=True)
def job(name, script):
    j = B.room(); open(os.path.join(j, "in", "scene.blend"), "w").write("the scene of "+name); t = time.time(); r = B.run("/bin/bash", ["-c", script], j); R[name] = dict(job=j, code=r[0], why=r[1], sec=time.time()-t, out={n: B.take(os.path.join(j, "out", n), 1000) for n in os.listdir(os.path.join(j, "out"))}); return R[name]
def alive(): return [p for p in os.listdir("/proc") if p.isdigit() and os.path.exists("/proc/"+p) and os.stat("/proc/"+p).st_uid in B.USERS]
a = threading.Thread(target=job, args=("long", "cat ../in/scene.blend > got; id -u > who; sleep 4; echo done > end")); a.start(); time.sleep(1); first = next(os.path.join("/tmp", d) for d in os.listdir("/tmp") if d.startswith("worknet_"))
b = job("short", f"id -u > who; cat {first}/in/scene.blend > spy 2>/dev/null; cat {first}/out/got >> spy 2>/dev/null; echo x > {first}/out/mark; sleep 100 & exit 0"); between = len(alive()); a.join(); L = R["long"]
ok(f"the long job lives on when the short one ends: code {L['code']}, {L['sec']:.1f} s", L["code"] == 0 and L["out"].get("end") == b"done\n" and L["sec"] > 3.9)
ok("a job reads its own scene", L["out"].get("got") == b"the scene of long"); ok("and cannot read or spoil the other one", b["out"].get("spy") == b"" and "mark" not in L["out"])
ok(f"different users: {L['out']['who'].decode().strip()}, {b['out']['who'].decode().strip()}", L["out"]["who"] != b["out"]["who"] and L["out"]["who"] != b"0\n")
ok(f"what the short one left running is gone, the long one was there: {between}", between >= 1 and b["sec"] < 3 and not alive())
S = [threading.Thread(target=job, args=(f"n{i}", "sleep 1; id -u > who")) for i in range(6)]; [t.start() for t in S]; [t.join() for t in S]; ok("six at once: six users", len({R[f"n{i}"]["out"].get("who") for i in range(6)}) == 6 and all(R[f"n{i}"]["code"] == 0 for i in range(6)))
c = job("wrong", "exit 3"); ok("an error code comes through", c["code"] == 3); [B.leave(r["job"]) for r in R.values()]
print(f"A RENTED MACHINE: PROBLEMS {bad}" if bad else "A RENTED MACHINE: ALL GOOD"); sys.exit(bool(bad))
