"""§68: a stranger's computation in a locked room (§50). A permanent servant of the worker: a JSON line in {id, job, bytes}, a line out {id, out} or {id, error}.
Inside the room: Node without network, user files or keys, one process; besides, Node itself has files and starting programs switched off."""
import base64, json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
if os.name == "nt": import work_network_node_sandbox as S
else: import work_network_node_linux as S
sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
NODE = os.environ.get("WORKNET_NODE") or shutil.which("node")
KIT = os.path.join(HERE, "py", "kit")
FILES = {"pyinner.mjs": ("py/pyinner.mjs", "py/pytests.py"), "inner.mjs": ("lang.mjs", "inner.mjs"), "wasminner.mjs": ("py/wasm.mjs", "py/meter.mjs", "py/wasminner.mjs")}
LOCK = None
MENDED = False
def lock():
    """the switch that closes files for Node itself has another name since version 23.5"""
    global LOCK
    if not LOCK: v = [int(x) for x in re.findall(r"\d+", subprocess.run([NODE, "--version"], capture_output=True, text=True, creationflags=0x08000000 if os.name == "nt" else 0).stdout)[:2]]; LOCK = "--permission" if v >= [23, 5] else "--experimental-permission"
    return LOCK
def cause(j):
    """why Node has stopped: the last words of its output, without the names of folders, they may contain the name of the person"""
    try: t = open(os.path.join(j, "log.txt"), encoding="utf-8", errors="replace").read(20000)
    except OSError: return ""
    for d in (KIT, j, os.path.dirname(HERE), os.path.expanduser("~")): t = t.replace(d+os.sep, "").replace(d, "")
    L = [x.strip() for x in t.splitlines() if x.strip(" #\t-")]; return next((x for x in L if re.search(r"rror|E[A-Z]{4,}|memory|denied|failed", x)), L[-1] if L else "")[:160]
def one(job, rows, inner=None, timeout=120, memory=1 << 30, py=False, most=0, test=False):
    """py: Python (§74), the kit is read from one folder and the thread has a large stack. Otherwise the fast language.
    test: our own trial, the reason of a failure is told in full.
    most: the answer is a row of bytes no longer than this (§96), not 24 bytes for every row."""
    global MENDED; inner = inner or ("pyinner.mjs" if py else "inner.mjs"); j = S.room(); more, extra = [], []
    if py: S.allow_program(KIT); more, extra, memory = [f"--allow-fs-read={KIT}{os.sep}*", "--allow-worker"], [KIT], max(memory, 2000 << 20)      # the stack of 900 MB, Python up to 512, its files up to 128, Node itself
    if os.path.dirname(os.path.dirname(NODE)).lower() == os.path.dirname(HERE).lower(): S.allow_program(os.path.dirname(NODE))      # Node installed next to us lies in a personal folder, a locked program cannot read it without permission
    try:
        I, O = os.path.join(j, "in"), os.path.join(j, "out"); [shutil.copy(os.path.join(HERE, f), I) for f in FILES.get(inner, ("lang.mjs", inner))]
        with open(os.path.join(I, "job.json"), "w", encoding="utf-8") as f: f.write(job)
        with open(os.path.join(j, "log.txt"), "wb") as log: code, why = S.run(NODE, ["--preserve-symlinks", "--preserve-symlinks-main", lock(), f"--allow-fs-read={I}{os.sep}*", f"--allow-fs-write={O}{os.sep}*", *more, "--no-warnings", "--max-old-space-size=256", os.path.join(I, inner), *extra, os.path.join(I, "job.json"), os.path.join(O, "out.bin")], j, timeout=timeout, memory=memory, disk=64 << 20, std=log)
        b = S.take(os.path.join(O, "out.bin"), (most or rows*24)+1)
        if code and not why and py and not MENDED and hasattr(S, "repair") and re.search("EPERM|EACCES", cause(j)): MENDED = True; S.repair(KIT); return one(job, rows, inner, timeout, memory, py, most, test)      # once in the life of this servant
        if test and code and not why: why = f"code {code}: {cause(j)}"
        if why or code or b is None or (len(b) > most if most else len(b) != rows*24): raise RuntimeError(why or f"not computed (code {code})")      # the size of the answer is known in advance: one extra byte means refusal
        return b
    finally: S.leave(j)
if __name__ == "__main__":
    for line in sys.stdin:
        q = json.loads(line)
        try: r = dict(id=q["id"], out=base64.b64encode(one(q["job"], q.get("rows", 0), "wasminner.mjs" if q.get("wasm") else None, timeout=600, py=bool(q.get("py")), most=int(q.get("most", 0)), test=bool(q.get("test")))).decode())
        except Exception as e: r = dict(id=q["id"], error=str(e)[:200])
        print(json.dumps(r), flush=True)
