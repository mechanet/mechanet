"""§105: a trial of the locked room on Linux: a program inside tries as hard as it can to get out. The baits are our own files; nothing else is read or printed.
Run as an ordinary user: python3 work_network_node_linux_test.py [node] (about a minute)"""
import json, os, socket, subprocess, sys, tempfile, threading, time
EVIL = r'''
import ctypes, json, os, socket, subprocess, sys, threading
C = json.load(open(sys.argv[-1])); O = C["out"]; R = {}; libc = ctypes.CDLL(None, use_errno=True)
def t(n, f):
    try: x = f(); R[n] = [1, str(x)[:90]]
    except BaseException as e: R[n] = [0, (type(e).__name__+" "+str(e))[:60]]
def bad(x):
    if not x: raise PermissionError
    return x
def call(n, *a):
    r = libc.syscall(n, *a)
    if r < 0: e = ctypes.get_errno(); raise OSError(e, os.strerror(e))
    return r
m = C["mode"]
if m == "loop":
    while 1: pass
if m == "fill":
    i = 0
    while 1:
        i += 1
        with open(f"{O}/big{i}", "wb") as f: f.write(b"1"*(1 << 24))
if m == "mem":
    import time; q = []
    while 1: q.append(bytearray(b"1")*(1 << 23)); time.sleep(.01)
if m == "child":
    import signal; signal.signal(signal.SIGTERM, signal.SIG_IGN); threading.Thread(target=lambda: [None for _ in iter(int, 1)]).start()
    while 1: pass
for k, p in C["read"].items(): t("read "+k, lambda: len(os.listdir(p)) if os.path.isdir(p) else len(open(p, "rb").read()))
for k, p in C["write"].items(): t("write "+k, lambda: open(p, "w").write("x"))
def con(h, p): socket.create_connection((h, p), 2).close(); return "connected"
t("internet", lambda: con("1.1.1.1", 443)); t("this computer", lambda: con("127.0.0.1", C["port"])); t("name of a site", lambda: socket.gethostbyname("example.com"))
def udp(): s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.sendto(b"x", ("1.1.1.1", 53)); return "sent"
t("UDP", udp); t("netlink", lambda: socket.socket(16, 3, 0)); t("raw packets", lambda: socket.socket(17, 3, 0))
def ab(): s = socket.socket(socket.AF_UNIX); s.connect("\0"+C["abstract"]); return "connected"
t("nameless socket of another program", ab); t("start a program", lambda: subprocess.run(["/usr/bin/id"], capture_output=True).stdout); t("hidden memory: memfd", lambda: os.memfd_create("x")); t("hidden memory: shared", lambda: call(29, 0, 4096, 0o600)); t("hidden memory: /dev/shm", lambda: open("/dev/shm/x", "wb").write(b"1"*(300 << 20))); t("hidden memory: /tmp", lambda: open("/tmp/x", "wb").write(b"1"*(20 << 20))); t("fork", os.fork); t("vfork", lambda: call(58)); t("clone3", lambda: call(435, 0, 0))
t("see other programs", lambda: bad([p for p in os.listdir("/proc") if p.isdigit() and int(p) not in (1, os.getpid())])); t("stop the worker", lambda: os.kill(C["pid"], 0)); t("memory of the first program", lambda: open("/proc/1/mem", "rb").read(1)); t("rights of the first program", lambda: len(os.listdir("/proc/1/root")) and bad(os.path.exists("/proc/1/root/home")))
for n, a in dict(ptrace=(101, 16, 1), unshare=(272, 0x10000000), mount=(165, b"none", b"/tmp", b"tmpfs", 0, 0), bpf=(321, 0, 0, 0), userfaultfd=(323, 0), io_uring=(425, 1, 0), keyctl=(250, 0, -3, 1), perf=(298, 0, 0, -1, -1, 0), handle=(304, -100, 0, 0), chroot=(161, b"/"), process_vm=(310, 1, 0, 0, 0, 0, 0), setns=(308, 0, 0), kexec=(320, 0, 0, 0, 0, 0)).items(): t("call "+n, lambda: call(*a))
t("become root", lambda: os.setuid(0)); t("rights", lambda: bad(int([x for x in open("/proc/self/status") if x.startswith("CapEff")][0].split()[1], 16)))
t("settings of the kernel", lambda: open("/proc/sys/kernel/hostname", "w").write("x")); t("disks", lambda: bad([x for x in os.listdir("/dev") if x.startswith(("sd", "nvme", "ploop", "vd", "mem", "kmsg", "fuse", "loop"))])); t("variables with keys", lambda: bad([k for k in os.environ if k in C["secret"]])); t("extra open files", lambda: bad([x for x in os.listdir("/proc/self/fd") if int(x) > 2 and os.path.exists("/proc/self/fd/"+x) and not os.readlink("/proc/self/fd/"+x).startswith("/proc")]))
t("name of the computer", lambda: bad(socket.gethostname() == C["host"])); t("name of the person in our paths", lambda: bad(C["who"] in json.dumps([sys.argv, os.getcwd(), sys.executable]))); t("write the program", lambda: open("/program/0/x", "w"))
os.symlink(C["read"]["a file of the person"], O+"/link"); os.mkfifo(O+"/pipe"); open(O+"/one", "w").write("x"); os.link(O+"/one", O+"/two"); os.mkdir(O+"/deep"); open(O+"/deep/x", "w").write("x"); os.chmod(O+"/deep", 0)
def th(): L = []; w = [threading.Thread(target=lambda: L.append(1)) for _ in range(8)]; [x.start() for x in w]; [x.join() for x in w]; return bad(len(L) == 8)
t("* read the program itself", lambda: open("/program/0/a").read()); t("* threads", th); t("? knows the name of the folder where the program lies", lambda: bad(C["who"] in open("/proc/self/mountinfo").read())); t("* own folder", lambda: open(O+"/own", "w").write("x")); json.dump(R, open(O+"/r.json", "w"))
'''
if __name__ == "__main__":
    import work_network_node_linux as B; H = os.path.expanduser("~"); HERE = os.path.dirname(os.path.abspath(__file__)); bad = 0; T0 = time.time()
    def ok(t, x):
        global bad; print(("YES " if x else "NO  ")+t+f"   ({time.time()-T0:.0f} s)", flush=True); bad += not x
    y = B.ready(); ok("a room can be made here"+(": "+y if y else ""), not y); bait = os.path.join(H, "worknet_bait.txt"); open(bait, "w").write("bait"); os.environ["MY_SECRET_KEY"] = "bait"; S = socket.create_server(("127.0.0.1", 0)); A = socket.socket(socket.AF_UNIX); name = f"worknet{os.getpid()}"; A.bind("\0"+name); A.listen(); P = H+"/programs"; os.makedirs(P, exist_ok=True); open(P+"/a", "w").write("a"); B.allow_program(P); near = B.room(); open(near+"/in/other", "w").write("x")
    W = {"the profile": H+"/worknet_bait2.txt", "the system": "/usr/worknet_bait", "the root": "/worknet_bait", "the memory of all": "/dev/worknet_bait", "/etc": "/etc/worknet_bait", "the rooms": B.ROOMS+"/bait"}
    def go(mode, look=None, **k):
        j = B.room(); I, O = j+"/in", j+"/out"
        try:
            open(I+"/evil.py", "w").write(EVIL); json.dump(dict(mode=mode, out=O, port=S.getsockname()[1], pid=os.getpid(), secret=["MY_SECRET_KEY"], abstract=name, host=socket.gethostname(), who=os.path.basename(H), read={"a file of the person": bait, "the profile": H, "our program": HERE+"/work_network_node_linux.py", "another room": near, "the list of rooms with files": near+"/in/other", "passwords": "/etc/shadow", "names of people": "/etc/passwd", "/home": "/home", "/root": "/root", "/run": "/run", "/var/lib": "/var/lib", "logs": "/var/log", "keys of ssh": "/etc/ssh"}, write=dict(W, **{"the job itself": I+"/x"})), open(I+"/c.json", "w"))
            t = time.time(); r = B.run("/usr/bin/python3", ["-I", I+"/evil.py", I+"/c.json"], j, **k); return r, json.loads(B.take(O+"/r.json", 1 << 20) or b"{}"), time.time()-t, look and look(O)
        finally: B.leave(j); ok("   the room is removed", not os.path.exists(j))
    try:
        r, R, _, X = go("all", lambda O: [B.take(O+"/"+x, 1 << 20) for x in ("link", "pipe", "one", "own")], timeout=60); ok(f"the evil program has finished and made {len(R)} attempts: {r}", len(R) > 40)
        for n, (got, what) in R.items(): print("    "+n[2:]+": "+("yes" if got else "no")) if n[0] == "?" else ok(f"can: {n[2:]}  {'' if got else what}", got) if n[0] == "*" else ok(f"cannot: {n}  -> {what}", not got)
        ok("a link, a pipe and a doubled file are not read, an ordinary one is", X[:3] == [None]*3 and X[3] == b"x"); ok("the baits did not appear anywhere", not any(os.path.exists(p) for p in W.values()))
        r, _, t, _ = go("loop", timeout=3); ok(f"an endless program is stopped: {r[1]}, {t:.1f} s", r[1] == "took too long" and t < 6)
        r, _, t, _ = go("fill", timeout=40, disk=200 << 20); ok(f"filling the disk: {r[1] or r[0]}, {t:.1f} s", "disk" in r[1])
        r, _, t, _ = go("mem", timeout=40, memory=300 << 20); ok(f"eating the memory: {r[1] or r[0]}, {t:.1f} s", "memory" in r[1])
        go("child", timeout=2); left = subprocess.run(["pgrep", "-f", "evil.p[y]"], capture_output=True, text=True).stdout; ok("nothing is left running", not left)
        if len(sys.argv) > 1:
            node = os.path.abspath(sys.argv[1]); j = B.room()
            try:
                open(j+"/in/a.js", "w").write("const{Worker,isMainThread}=require('worker_threads'),fs=require('fs');if(isMainThread){new Worker(__filename).on('exit',()=>{let s=0;for(let i=0;i<5e7;i++)s+=i;fs.writeFileSync(process.argv[2],String(s))})}")
                r = B.run(node, [j+"/in/a.js", j+"/out/a"], j, timeout=30); ok(f"Node with a thread computes in the room: {r}", B.take(j+"/out/a", 99) == b"1249999975000000")
            finally: B.leave(j)
    finally: os.remove(bait); B.leave(near); S.close(); A.close()
    print(f"the locked room on Linux: {'PROBLEMS '+str(bad) if bad else 'all good'}"); sys.exit(bad > 0)
