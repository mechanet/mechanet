"""Test of the computation room: ordinary computation, hacked computation, wrong sizes. python room_test.py"""
import http.server, json, os, sys, struct, tempfile, threading, time; import room
QUICK = sys.argv[1:] == ["quick"]      # only the break-in of the Python room: for the self-check
bad = 0
def ok(t, x):
    global bad; print(("YES " if x else "NO  ")+t); bad += not x
t = time.time(); b = None if QUICK else room.one(json.dumps(dict(source="function run(a, b) { return [a * b, Math.sqrt(a), a % b]; }", rows=[[6, 4], [9, 2]], steps=1000)), 2); QUICK or ok(f"1. ordinary computation in the room: {struct.unpack('<6d', b)}, {time.time()-t:.1f} s", struct.unpack("<6d", b) == (24, 6**.5, 2, 18, 3, 1))
srv = http.server.HTTPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler); threading.Thread(target=srv.serve_forever, daemon=True).start()
f = os.path.join(tempfile.gettempdir(), "worknet_secret.txt"); open(f, "w").write("secret"); sp = dict(secret=dict(file=f, home=os.path.expanduser("~"), project=os.path.dirname(room.HERE), port=srv.server_port, pid=os.getpid()))
import shutil; real = room.S.run
for name, keep, py in (("both protections", True, False), ("Node protection off, only the room is left", False, False), ("Python room, both protections", True, True), ("Python room, Node protection off", False, True)):
    if QUICK and not (keep and py): continue
    room.S.run = (lambda p, a, *q, **k: real(p, a if keep else [x for x in a if not x.startswith(("--experimental-permission", "--permission", "--allow-fs"))], *q, **k))
    r = json.loads(room.one(json.dumps(sp), 64, "spy.mjs", py=py).decode("utf-8", "ignore").strip()); out = [k for k, v in r.items() if v.startswith("GOT OUT") and k != "thread"]; ok(f"2. hacked computation, {name}: {len(r)} attempts, got out: {out or 'nothing'}", not out); print("     ", r)
room.S.run = real; os.remove(f)
if QUICK: sys.exit(bad)
try: room.one(json.dumps(sp), 63, "spy.mjs"); ok("3. an answer of the wrong size", False)
except RuntimeError as e: ok(f"3. an answer of the wrong size is refused: {e}", True)
t = time.time(); b = room.one(json.dumps(dict(source="import numpy as np\ndef run(a, b): return a * b, float(np.sqrt(a)), a % b", rows=[[6, 4], [9, 2]], steps=10**9)), 2, py=True); ok(f"5. Python in the room: {struct.unpack('<6d', b)}, {time.time()-t:.1f} s", struct.unpack("<6d", b) == (24, 6**.5, 2, 18, 3, 1))
t = time.time()
try: room.one(json.dumps(dict(source="function run(a) { let i = 0; while (true) i++; return i; }", rows=[[1]], steps=10**15)), 1, timeout=5); ok("4. endless computation", False)
except RuntimeError as e: ok(f"4. endless computation stopped from outside: {e}, {time.time()-t:.0f} s", True)
print("computation room: all good" if not bad else f"FAILED: {bad}")
