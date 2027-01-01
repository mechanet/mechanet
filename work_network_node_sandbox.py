"""§50: a locked room for the worker's Blender (Windows, without administrator rights).
A stranger's scene may be harmful, so Blender is started as if it had already been hacked:
- an AppContainer without a single permission: no network, no user files; every job gets a new room that is erased afterwards;
- reduced user rights: the user's registry is closed too (keys are sometimes kept there), the AppContainer alone is not enough for this;
- a separate empty desktop: otherwise a screenshot could be taken and carried out inside a frame, because the frame goes to the customer;
- it sees only the Blender folder (read), the job folder in (read) and out (write);
- the environment is empty: keys and passwords from environment variables do not get inside;
- no other programs can be started; memory, time and disk space are limited; when the worker closes, Blender closes too."""
import ctypes, os, shutil, stat, subprocess, tempfile, time
from ctypes import wintypes as W

K, U, A, D = (ctypes.WinDLL(x, use_last_error=True) for x in ("kernel32", "userenv", "advapi32", "user32"))
PKG = "S-1-15-2-1"                                               # all locked programs
P = ctypes.c_void_p
class CAPS(ctypes.Structure): _fields_ = [("sid", P), ("caps", P), ("n", W.DWORD), ("r", W.DWORD)]
class SI(ctypes.Structure):
    _fields_ = [("cb", W.DWORD), ("r1", W.LPWSTR), ("desktop", W.LPWSTR), ("title", W.LPWSTR), ("x", W.DWORD*7), ("flags", W.DWORD), ("show", W.WORD), ("r2", W.WORD), ("r3", P), ("h", W.HANDLE*3), ("attrs", P)]
class PI(ctypes.Structure): _fields_ = [("p", W.HANDLE), ("t", W.HANDLE), ("pid", W.DWORD), ("tid", W.DWORD)]
class LIM(ctypes.Structure):
    _fields_ = [("t1", ctypes.c_int64), ("t2", ctypes.c_int64), ("flags", W.DWORD), ("mn", ctypes.c_size_t), ("mx", ctypes.c_size_t), ("procs", W.DWORD), ("aff", ctypes.c_size_t), ("prio", W.DWORD), ("sched", W.DWORD),
                ("io", ctypes.c_uint64*6), ("pmem", ctypes.c_size_t), ("jmem", ctypes.c_size_t), ("pk1", ctypes.c_size_t), ("pk2", ctypes.c_size_t)]
for f, r, a in ((K.CreateJobObjectW, W.HANDLE, [P, W.LPCWSTR]), (K.SetInformationJobObject, W.BOOL, [W.HANDLE, ctypes.c_int, P, W.DWORD]), (K.AssignProcessToJobObject, W.BOOL, [W.HANDLE, W.HANDLE]),
                (K.InitializeProcThreadAttributeList, W.BOOL, [P, W.DWORD, W.DWORD, P]), (K.UpdateProcThreadAttribute, W.BOOL, [P, W.DWORD, ctypes.c_size_t, P, ctypes.c_size_t, P, P]),
                (K.ResumeThread, W.DWORD, [W.HANDLE]), (K.WaitForSingleObject, W.DWORD, [W.HANDLE, W.DWORD]),
                (K.GetExitCodeProcess, W.BOOL, [W.HANDLE, P]), (K.TerminateJobObject, W.BOOL, [W.HANDLE, W.UINT]), (K.TerminateProcess, W.BOOL, [W.HANDLE, W.UINT]), (K.CloseHandle, W.BOOL, [W.HANDLE]), (K.LocalFree, P, [P]),
                (U.CreateAppContainerProfile, ctypes.c_long, [W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, P, W.DWORD, P]), (U.DeleteAppContainerProfile, ctypes.c_long, [W.LPCWSTR]), (A.ConvertSidToStringSidW, W.BOOL, [P, P]), (A.FreeSid, P, [P]), (K.GetCurrentProcess, W.HANDLE, []),
                (A.OpenProcessToken, W.BOOL, [W.HANDLE, W.DWORD, P]), (A.GetTokenInformation, W.BOOL, [W.HANDLE, ctypes.c_int, P, W.DWORD, P]), (A.ConvertStringSidToSidW, W.BOOL, [W.LPCWSTR, P]),
                (A.CreateRestrictedToken, W.BOOL, [W.HANDLE, W.DWORD, W.DWORD, P, W.DWORD, P, W.DWORD, P, P]), (A.CreateProcessAsUserW, W.BOOL, [W.HANDLE, W.LPCWSTR, W.LPWSTR, P, P, W.BOOL, W.DWORD, P, W.LPCWSTR, P, P]),
                (A.ConvertStringSecurityDescriptorToSecurityDescriptorW, W.BOOL, [W.LPCWSTR, W.DWORD, P, P]), (A.GetSecurityDescriptorDacl, W.BOOL, [P, P, P, P]), (A.SetTokenInformation, W.BOOL, [W.HANDLE, ctypes.c_int, P, W.DWORD]), (D.CreateDesktopW, W.HANDLE, [W.LPCWSTR, W.LPCWSTR, P, W.DWORD, W.DWORD, P]), (D.CloseDesktop, W.BOOL, [W.HANDLE])):
    f.restype, f.argtypes = r, a

class SEC(ctypes.Structure): _fields_ = [("n", W.DWORD), ("sd", P), ("inh", W.BOOL)]
class SandboxError(Exception): pass
class SA(ctypes.Structure): _fields_ = [("sid", P), ("a", W.DWORD)]
def need(x, t):
    if not x: raise SandboxError(f"{t}: {ctypes.WinError(ctypes.get_last_error())}")
def grant(path, sid, what, *more):
    r = subprocess.run([os.path.join(os.environ["SystemRoot"], "System32", "icacls.exe"), path, "/grant", *(f"*{x}:(OI)(CI){what}" for x in (sid, *more)), "/Q"], capture_output=True, creationflags=0x08000000)
    if r.returncode: raise SandboxError(f"could not open the folder {path} for the room")
def allow_program(folder):
    """Once: locked programs may READ the Blender folder. It contains only Blender itself.
    Two permissions, because Windows asks both for a program with reduced rights: "all locked programs" and "users". Inside a personal folder (AppData) the second one is absent, and Blender could not load its own libraries."""
    m = os.path.join(folder, ".sandbox_ok2")
    here = os.path.normcase(os.path.abspath(folder))      # the mark remembers its folder: a copied folder has the mark but not the permissions
    try: done = open(m, encoding="utf-8").read() == here
    except OSError: done = False
    if not done:
        grant(folder, PKG, "RX", "S-1-5-32-545")      # both by one command: several rooms may start at the same moment, and one must not erase what another has written
        with open(m, "w", encoding="utf-8") as f: f.write(here)

def repair(folder):
    """The mark says that the folder is open, and yet a locked program cannot read it: the files have brought other permissions with them or somebody has changed them. All permissions inside are made anew."""
    try: os.remove(os.path.join(folder, ".sandbox_ok2"))
    except OSError: pass
    subprocess.run([os.path.join(os.environ["SystemRoot"], "System32", "icacls.exe"), folder, "/reset", "/T", "/C", "/Q"], capture_output=True, creationflags=0x08000000); allow_program(folder)

def text_sid(sid):
    t = W.LPWSTR(); need(A.ConvertSidToStringSidW(sid, ctypes.byref(t)), "number"); v = t.value; K.LocalFree(ctypes.cast(t, P)); return v
def small_token():
    """An access key with reduced rights: everything open to the user personally, and not to everybody, is closed to this program."""
    h = W.HANDLE(); new = W.HANDLE(); need(A.OpenProcessToken(K.GetCurrentProcess(), 0xF01FF, ctypes.byref(h)), "rights")
    try:
        n = W.DWORD(); A.GetTokenInformation(h, 2, None, 0, ctypes.byref(n)); b = ctypes.create_string_buffer(n.value); need(A.GetTokenInformation(h, 2, b, n, ctypes.byref(n)), "rights")
        c = ctypes.cast(b, ctypes.POINTER(W.DWORD))[0]; G = (SA*c).from_buffer(b, ctypes.sizeof(P)); logon = next((g.sid for g in G if g.a & 0xC0000000 == 0xC0000000), None)
        if not logon: raise SandboxError("the Windows logon number was not found")
        sids = [P(), P()]; [need(A.ConvertStringSidToSidW(q, ctypes.byref(x)), "number") for q, x in zip(("S-1-1-0", "S-1-5-32-545"), sids)]      # everybody; users
        lim = (SA*3)(SA(sids[0], 0), SA(sids[1], 0), SA(logon, 0)); need(A.CreateRestrictedToken(h, 1, 0, None, 0, None, 3, lim, ctypes.byref(new)), "cutting the rights")
        t = text_sid(logon); [K.LocalFree(x) for x in sids]; return new, t
    finally: K.CloseHandle(h)
def access(who):
    sd = P(); need(A.ConvertStringSecurityDescriptorToSecurityDescriptorW("D:"+"".join(f"(A;;GA;;;{x})" for x in who), 1, ctypes.byref(sd), None), "access list"); return SEC(ctypes.sizeof(SEC), sd, False)
def own_things(tok, sec):
    """Everything the program creates by itself (memory, threads) must be accessible to it; OptiX does not work without this."""
    y, acl, z = W.BOOL(), P(), W.BOOL(); need(A.GetSecurityDescriptorDacl(sec.sd, ctypes.byref(y), ctypes.byref(acl), ctypes.byref(z)), "access list"); need(A.SetTokenInformation(tok, 6, ctypes.byref(acl), 1024), "access list")

def clean_env(out):
    r = os.environ["SystemRoot"]; e = {"SystemRoot": r, "windir": r, "SystemDrive": r[:2], "PATH": rf"{r}\System32;{r}", "NUMBER_OF_PROCESSORS": os.environ.get("NUMBER_OF_PROCESSORS", "4"), "PROCESSOR_ARCHITECTURE": "AMD64", "OS": "Windows_NT",
         "ProgramData": os.environ.get("ProgramData", r"C:\ProgramData"), "ProgramFiles": os.environ.get("ProgramFiles", r"C:\Program Files"), "BLENDER_USER_RESOURCES": out+r"\user", "CUDA_CACHE_PATH": out+r"\cc", "OPTIX_CACHE_PATH": out+r"\oc", "PYTHONDONTWRITEBYTECODE": "1"}
    e.update({k: out for k in ("TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA")})
    return ctypes.create_unicode_buffer("\0".join(f"{k}={v}" for k, v in sorted(e.items(), key=lambda q: q[0].upper()))+"\0\0")
def half_memory():
    m = (ctypes.c_uint64*8)(); ctypes.cast(m, ctypes.POINTER(W.DWORD))[0] = 64; need(K.GlobalMemoryStatusEx(ctypes.byref(m)), "memory"); return max(4 << 30, m[1]//2)
def size(folder):
    n = 0
    for d, dd, ff in os.walk(folder):
        for f in ff:
            try: n += os.lstat(os.path.join(d, f)).st_size
            except OSError: pass
    return n

ROOMS = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "worknet", "rooms")      # not in the profile: the path of the folder is visible from inside and must not contain the user name

def room():
    """A folder for one job. It also removes what was left by programs that closed suddenly."""
    os.makedirs(ROOMS, exist_ok=True)
    for d in os.listdir(ROOMS):
        try:
            if time.time()-os.lstat(os.path.join(ROOMS, d)).st_mtime > 7200: leave(os.path.join(ROOMS, d))
        except OSError: pass
    j = tempfile.mkdtemp(prefix="worknet_", dir=ROOMS); [os.mkdir(os.path.join(j, x)) for x in ("in", "out")]; return j
def leave(job): shutil.rmtree(job, ignore_errors=True); U.DeleteAppContainerProfile(os.path.basename(job))      # links inside are erased as links, not what they point to
def take(path, limit):
    """Read what the program has left. A link instead of a file is an attempt to slip in somebody else's file, we do not open it."""
    try: q = os.lstat(path)
    except OSError: return None
    if not stat.S_ISREG(q.st_mode) or q.st_file_attributes & 0x400 or q.st_nlink > 1 or q.st_size > limit: return None
    with open(path, "rb") as f: return f.read(limit)

def run(program, args, job, timeout=850, memory=None, disk=2 << 30, std=None):
    """Start program in the room. job is a folder from room(). Returns (code, the reason of the stop or '').
    std is a file we have opened for writing: the output of the program (Node does not start without it). Only this one file is passed inside, nothing else."""
    name = os.path.basename(job); memory = memory or half_memory(); sid = P(); jo = tok = desk = sec = None; pi = PI(); why = ""
    hr = U.CreateAppContainerProfile(name, name, name, None, 0, ctypes.byref(sid))
    if hr: raise SandboxError(f"the room was not created: {hr & 0xffffffff:#x}")
    try:
        s = text_sid(sid); tok, logon = small_token(); sec = access((s, logon, "SY")); own_things(tok, sec)
        desk = D.CreateDesktopW(name, None, None, 0, 0x10000000, ctypes.byref(sec)); need(desk, "empty desktop")
        for x in (s, logon): grant(os.path.join(job, "in"), x, "RX"); grant(os.path.join(job, "out"), x, "M")
        caps = CAPS(sid, None, 0, 0); one = W.DWORD(1); n = ctypes.c_size_t(); K.InitializeProcThreadAttributeList(None, 3, 0, ctypes.byref(n)); al = ctypes.create_string_buffer(n.value)
        need(K.InitializeProcThreadAttributeList(al, 3 if std else 2, 0, ctypes.byref(n)), "list")
        need(K.UpdateProcThreadAttribute(al, 0, 0x20009, ctypes.byref(caps), ctypes.sizeof(caps), None, None), "room")
        need(K.UpdateProcThreadAttribute(al, 0, 0x2000E, ctypes.byref(one), 4, None, None), "ban on programs")
        si = SI(); si.cb = ctypes.sizeof(SI); si.attrs = ctypes.cast(al, P); si.desktop = "WinSta0\\"+name
        if std:
            import msvcrt; os.set_inheritable(std.fileno(), True); hs = (W.HANDLE*1)(msvcrt.get_osfhandle(std.fileno())); need(K.UpdateProcThreadAttribute(al, 0, 0x20002, hs, ctypes.sizeof(hs), None, None), "output"); si.flags = 0x100; si.h[0] = si.h[1] = si.h[2] = hs[0]
        jo = K.CreateJobObjectW(None, None); need(jo, "restrictions"); L = LIM(); L.flags = 0x2000 | 0x8 | 0x200 | 0x400 | 0x20; L.procs = 1; L.jmem = memory; L.prio = 0x40
        need(K.SetInformationJobObject(jo, 9, ctypes.byref(L), ctypes.sizeof(L)), "limits"); ui = W.DWORD(0xFF); need(K.SetInformationJobObject(jo, 4, ctypes.byref(ui), 4), "ban on windows")
        cl = ctypes.create_unicode_buffer(subprocess.list2cmdline([program, *args])); env = clean_env(os.path.join(job, "out"))
        need(A.CreateProcessAsUserW(tok, program, cl, ctypes.byref(sec), ctypes.byref(sec), bool(std), 0x80000 | 0x400 | 0x4 | 0x8 | 0x40, env, os.path.join(job, "out"), ctypes.byref(si), ctypes.byref(pi)), "start")      # inherits nothing, has no window, sleeps until the restrictions are in place
        if not K.AssignProcessToJobObject(jo, pi.p): K.TerminateProcess(pi.p, 1); need(False, "restrictions are not in place")
        K.ResumeThread(pi.t); t = time.time(); k = 0
        while K.WaitForSingleObject(pi.p, 250) == 0x102:
            k += 1
            if time.time()-t > timeout: why = "took too long"
            elif k % 8 == 0 and size(os.path.join(job, "out")) > disk: why = "wrote too much to the disk"
            if why: K.TerminateJobObject(jo, 1); K.WaitForSingleObject(pi.p, 5000); break
        c = W.DWORD(); K.GetExitCodeProcess(pi.p, ctypes.byref(c)); return c.value, why
    finally:
        for h in (pi.t, pi.p, jo, tok):
            if h: K.CloseHandle(h)
        if desk: D.CloseDesktop(desk)
        if sec: K.LocalFree(sec.sd)
        if sid: A.FreeSid(sid)
        U.DeleteAppContainerProfile(name)
