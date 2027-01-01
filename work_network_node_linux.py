"""§105: THE LOCKED ROOM ON LINUX. The same promises as work_network_node_sandbox.py gives on Windows, the same functions.
bubblewrap makes a world of its own for one program: no internet, no other programs, no files but the system libraries, the program itself and one job. A filter of system calls takes away the rest: starting other programs, rare parts of the kernel where holes are usually found.
Cannot do: hide the model of the processor and of the card; protect from a hole in the driver of the card (its device must be open to Blender)."""
import glob, os, platform, re, shutil, signal, stat, struct, subprocess, sys, tempfile, time
class SandboxError(Exception): pass
if platform.machine() != "x86_64": raise SystemExit('{"fail": "the locked room is made for x86_64 only"}')
BWRAP = "/usr/bin/bwrap"; ROOMS = f"/var/tmp/worknet-{os.getuid()}"; OPEN = []
def ready():
    """'' or why there can be no room here. Nothing of strangers is started before this answer."""
    if os.getuid() == 0: return "do not start the worker as root"
    if not os.path.exists(BWRAP): return "install the program bubblewrap"
    try: r = subprocess.run([BWRAP, *walls(), "--", "/usr/bin/true"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as e: return str(e)
    return "" if r.returncode == 0 else "the system does not let bubblewrap make a room: "+r.stderr.strip()[:200]
def allow_program(folder):
    """locked programs may READ this folder; inside it has another name, the path of the person is not visible"""
    real = os.path.realpath(folder)
    if real in ("/", os.path.realpath(os.path.expanduser("~"))): raise SandboxError("this folder is too wide for the room")
    if (folder, real) not in OPEN: OPEN.append((folder, real))
def room():
    """A folder for one job. It also removes what was left by programs that closed suddenly."""
    os.makedirs(ROOMS, 0o700, exist_ok=True); q = os.lstat(ROOMS)
    if not stat.S_ISDIR(q.st_mode) or q.st_uid != os.getuid() or q.st_mode & 0o077: raise SandboxError("the folder of the rooms belongs to somebody else")
    for d in os.listdir(ROOMS):
        try:
            if time.time()-os.lstat(os.path.join(ROOMS, d)).st_mtime > 7200: leave(os.path.join(ROOMS, d))
        except OSError: pass
    j = tempfile.mkdtemp(prefix="worknet_", dir=ROOMS); [os.mkdir(os.path.join(j, x)) for x in ("in", "out")]; return j
def leave(job):
    for d, dd, ff in os.walk(job):      # the program may have taken the rights away from its own folders
        for x in dd:
            if not os.path.islink(os.path.join(d, x)): os.chmod(os.path.join(d, x), 0o700)
    shutil.rmtree(job, ignore_errors=True)
def take(path, limit):
    """Read what the program has left. A link instead of a file is an attempt to slip in somebody else's file, we do not open it."""
    try: f = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError: return None
    with open(f, "rb") as f:
        q = os.fstat(f.fileno()); return f.read(limit) if stat.S_ISREG(q.st_mode) and q.st_nlink == 1 and q.st_size <= limit else None

# --- the filter of system calls (classic BPF, x86_64)
EPERM, ENOSYS = 0x50001, 0x50026; ALLOW, KILL = 0x7fff0000, 0x80000000
NEVER = dict(fork=57, vfork=58, ptrace=101, syslog=103, personality=135, pivot_root=155, chroot=161, acct=163, mount=165, umount2=166, swapon=167, reboot=169, init_module=175, delete_module=176, quotactl=179, add_key=248, request_key=249, keyctl=250, unshare=272, perf_event_open=298, fanotify_init=300, open_by_handle_at=304, setns=308, process_vm_readv=310, process_vm_writev=311, kcmp=312, finit_module=313, kexec_file_load=320, bpf=321, userfaultfd=323, open_tree=428, move_mount=429, fsopen=430, fsconfig=431, fsmount=432, fspick=433, pidfd_getfd=438, mount_setattr=442)
GONE = dict(io_uring_setup=425, io_uring_enter=426, io_uring_register=427, clone3=435, memfd_create=319, memfd_secret=447, shmget=29)      # "there is no such call": the libraries know another way. The last three give memory that is not counted as memory of the program
def rules():
    B = []; add = lambda c, k, t=0, f=0: B.append((c, t, f, k)); LD, EQ, GE, SET, RET = 0x20, 0x15, 0x35, 0x45, 0x06
    add(LD, 4); add(EQ, 0xC000003E, 1, 0); add(RET, KILL)                       # only programs of this processor
    add(LD, 0); add(GE, 0x40000000, 0, 1); add(RET, KILL)                       # the second table of calls (x32)
    for L, r in ((NEVER, EPERM), (GONE, ENOSYS)):
        for n in L.values(): add(EQ, n, 0, 1); add(RET, r)
    add(EQ, 56, 0, 4); add(LD, 16); add(SET, 0x00010000, 1, 0); add(RET, EPERM); add(RET, ALLOW)      # clone: a thread - yes, a new process - no
    add(EQ, 41, 0, 4); add(LD, 16); add(EQ, 1, 1, 0); add(RET, EPERM); add(RET, ALLOW)                  # socket: only inside the room
    add(RET, ALLOW); return b"".join(struct.pack("HBBI", c, t, f, k) for c, t, f, k in B)

def check():
    """once, when the program that uses the room starts"""
    y = ready()
    if y: raise SandboxError(y)
def walls():
    L = ["--unshare-user", "--unshare-all", "--disable-userns", "--uid", "65534", "--gid", "65534", "--cap-drop", "ALL", "--die-with-parent", "--new-session", "--hostname", "room", "--clearenv", "--ro-bind", "/usr", "/usr"]
    for d in ("bin", "lib", "lib64", "sbin"):
        if os.path.islink("/"+d): L += ["--symlink", "usr/"+d, "/"+d]
        elif os.path.isdir("/"+d): L += ["--ro-bind", "/"+d, "/"+d]
    L += ["--tmpfs", "/usr/local"]; [L.extend(["--ro-bind-try", x, x]) for x in ("/etc/ld.so.cache", "/etc/OpenCL/vendors", "/sys/devices/system/cpu")]
    L += ["--proc", "/proc", "--dev", "/dev"]
    for x in sorted(glob.glob("/dev/nvidia*")+glob.glob("/dev/dri/renderD*")+glob.glob("/dev/kfd")): L += ["--dev-bind-try", x, x]
    if glob.glob("/dev/dri/renderD*"): L += ["--ro-bind-try", "/sys/dev/char", "/sys/dev/char", "--ro-bind-try", "/sys/devices", "/sys/devices", "--ro-bind-try", "/sys/class/kfd", "/sys/class/kfd"]      # cards of AMD and Intel are found there
    return L
def inside(path):
    """the names of files in a word of the command, as the locked program sees them"""
    for i, L in enumerate(OPEN):
        for f in sorted(set(L), key=len, reverse=True): path = re.sub(re.escape(f)+r"(?=/|$)", lambda _: f"/program/{i}", path)
    return path
def half_memory(): return max(1 << 30, os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")//2)
def free_memory():
    with open("/proc/meminfo") as f: m = {x.split(":")[0]: int(x.split()[1]) << 10 for x in f}
    return m["MemAvailable"], m["MemTotal"]
def family(pid):
    """all processes that began from this one, with their memory"""
    up = {}
    for p in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{p}/stat") as f: up.setdefault(int(f.read().rsplit(")", 1)[1].split()[1]), []).append(int(p))
        except OSError: pass
    n, todo = 0, [pid]
    while todo:
        p = todo.pop(); todo += up.get(p, [])
        try:
            with open(f"/proc/{p}/statm") as f: n += int(f.read().split()[1])*os.sysconf("SC_PAGE_SIZE")
        except OSError: pass
    return n
def size(folder):
    n = 0
    for d, dd, ff in os.walk(folder):
        for f in ff:
            try: n += os.lstat(os.path.join(d, f)).st_blocks*512
            except OSError: pass
    return n
def run(program, args, job, timeout=850, memory=None, disk=2 << 30, std=None):
    """Start program in the room. job is a folder from room(). Returns (code, the reason of the stop or '').
    std is a file we have opened for writing: the output of the program. Only this one file is passed inside, nothing else."""
    memory = memory or half_memory(); I, O = os.path.join(job, "in"), os.path.join(job, "out"); allow = os.path.realpath(program)
    if not allow.startswith("/usr/") or allow.startswith("/usr/local/"): allow_program(os.path.dirname(allow))
    env = dict(PATH="/usr/bin:/bin", HOME=O, TMPDIR=O, LANG="C.UTF-8", BLENDER_USER_RESOURCES=O+"/user", CUDA_CACHE_PATH=O+"/cc", OPTIX_CACHE_PATH=O+"/oc", XDG_CACHE_HOME=O+"/cache", PYTHONDONTWRITEBYTECODE="1"); r, w = os.pipe()
    try:
        os.write(w, rules()); os.close(w); w = None; L = [BWRAP, *walls()]
        for i, (_, f) in enumerate(OPEN): L += ["--ro-bind", f, f"/program/{i}"]
        L += ["--size", str(16 << 20), "--tmpfs", "/tmp", "--size", str(256 << 20), "--tmpfs", "/dev/shm", "--ro-bind", I, I, "--bind", O, O, "--remount-ro", "/dev", "--remount-ro", "/usr/local", "--remount-ro", "/", "--chdir", O, "--seccomp", str(r)]
        for k, v in env.items(): L += ["--setenv", k, v]
        import resource; hard = lambda: (resource.setrlimit(resource.RLIMIT_CORE, (0, 0)), resource.setrlimit(resource.RLIMIT_FSIZE, (disk, disk)), resource.setrlimit(resource.RLIMIT_NOFILE, (4096, 4096)), os.nice(10))
        p = subprocess.Popen([*L, "--", inside(allow), *map(inside, args)], stdin=subprocess.DEVNULL, stdout=std or subprocess.DEVNULL, stderr=std or subprocess.DEVNULL, pass_fds=(r,), preexec_fn=hard, env={}); t = time.time(); why = ""; k = 0
        try:
            while p.poll() is None:
                time.sleep(.1); k += 1; free, all_ = free_memory()
                if time.time()-t > timeout: why = "took too long"
                elif family(p.pid) > memory or free < all_*.1: why = "took too much memory"
                elif k % 8 == 0 and size(O) > disk: why = "wrote too much to the disk"
                if why: break
        finally:
            if p.poll() is None: p.send_signal(signal.SIGKILL); p.wait(10)      # --die-with-parent and a world of processes of its own: nothing outlives it
        return p.returncode, why
    finally:
        os.close(r)
        if w is not None: os.close(w)
