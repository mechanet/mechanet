"""NO LOCKED ROOM on Linux yet. Two cases only:
WORKNET_OWN_SCENES=1  our own scenes, Blender runs as an ordinary program. A stranger's scene may be harmful, never use it for one;
WORKNET_RENTED=1      a rented container that has nothing of value (hand.mjs). Blender runs as a user without rights: it cannot read the password of the machine or other people's scenes, and nothing of it is left running after a frame. The internet is NOT closed to it."""
import os, shutil, signal, stat, subprocess, tempfile
class SandboxError(Exception): pass
RENTED = os.environ.get("WORKNET_RENTED") == "1"; USERS = range(61000, 61032)      # users without rights and without names. §163: one for every job: a machine renders and makes pictures at the same time
if RENTED and os.geteuid() != 0: raise SystemExit('{"fail": "a rented machine must start as root, otherwise the scene gets the same rights as we have"}')
if not RENTED and os.environ.get("WORKNET_OWN_SCENES") != "1": raise SystemExit('{"fail": "there is no locked room for this system yet"}')
def allow_program(folder): pass
def room():
    j = tempfile.mkdtemp(prefix="worknet_"); [os.mkdir(os.path.join(j, x)) for x in ("in", "out")]; return j
def leave(job): shutil.rmtree(job, ignore_errors=True)
def take(path, limit):
    try: q = os.lstat(path)
    except OSError: return None
    if not stat.S_ISREG(q.st_mode) or q.st_nlink > 1 or q.st_size > limit: return None
    with open(path, "rb") as f: return f.read(limit)
def sweep(user):
    """nothing that belongs to this user may stay alive"""
    for _ in range(3):
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                if os.stat("/proc/"+p).st_uid == user: os.kill(int(p), signal.SIGKILL)
            except OSError: pass
def user():
    """a user nobody works under now. The lock goes away together with our process, even a killed one; what it has left behind is swept out"""
    import fcntl
    for u in USERS:
        f = open(f"/run/worknet_user_{u}", "w")
        try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: f.close(); continue
        sweep(u); return u, f
    raise SandboxError("too many jobs at once")
def run(program, args, job, timeout=850, memory=None, disk=2 << 30, std=None):
    out = os.path.join(job, "out"); env = dict(PATH="/usr/bin:/bin", HOME=out, TMPDIR=out, **{k: v for k, v in os.environ.items() if k in ("LD_LIBRARY_PATH", "NVIDIA_VISIBLE_DEVICES", "NVIDIA_DRIVER_CAPABILITIES")}); more = {}
    if RENTED:
        me, lock = user(); inn = os.path.join(job, "in"); os.chmod(job, 0o711); os.chown(out, me, me); os.chmod(out, 0o700); more = dict(user=me, group=me, extra_groups=[], start_new_session=True)
        for p, m in [(inn, 0o750), *((os.path.join(inn, n), 0o640) for n in os.listdir(inn))]: os.chown(p, 0, me); os.chmod(p, m)      # to be read by this job only
    try: return subprocess.run([program, *args], cwd=out, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout, **more).returncode, ""
    except subprocess.TimeoutExpired: return 1, "took too long"
    finally:
        if RENTED: sweep(me); lock.close()
