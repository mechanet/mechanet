# §113: runs tests inside the sealed Python (pyinner.mjs). One line of JSON for every test: [name, pass | fail | error | skip, the end of the message]. The clock stands still and moves only by time.sleep, so the answer is the same on every computer
import asyncio, importlib, inspect, io, json, os, random, sys, time, traceback, unittest, zipfile, zlib
J = json.load(open("/job.json", encoding="utf-8")); OUT = open("/out", "wb", 0); LEFT = [J["most"] - 400]; ENOUGH = 1200; ROOT = "/work"
class Full(BaseException): pass
def put(name, what, text=""):
    b = (json.dumps([str(name)[:300], what, str(text)[-ENOUGH:]], ensure_ascii=True) + "\n").encode()
    if len(b) > LEFT[0]: OUT.write(b'["", "stopped", "the answer is too long"]\n'); raise Full
    LEFT[0] -= len(b); OUT.write(b)
# nobody waits here: a sleep only moves the clock
SKEW = [0.0]
def moved(f, k): return lambda: f() + k(SKEW[0])
for n in ("process_time", "thread_time"): setattr(time, n, time.perf_counter); setattr(time, n + "_ns", time.perf_counter_ns)
for n in ("time", "monotonic", "perf_counter", "process_time", "thread_time"):
    setattr(time, n, moved(getattr(time, n), float)); setattr(time, n + "_ns", moved(getattr(time, n + "_ns"), lambda s: int(s * 1e9)))
def sleep(s):
    if s < 0: raise ValueError("sleep length must be non-negative")
    SKEW[0] += s
time.sleep = sleep
# asyncio without a network: waiting only moves the clock
class Nothing:
    def select(self, timeout=None):
        if timeout is None: raise RuntimeError("waits for something that cannot happen here")
        SKEW[0] += max(0, timeout); return []
    def close(self): pass
class Loop(asyncio.BaseEventLoop):
    def __init__(self): super().__init__(); self._selector = Nothing()
    def _process_events(self, events): pass
    def _write_to_self(self): pass
class Policy(asyncio.events._BaseDefaultEventLoopPolicy): _loop_factory = Loop
asyncio.run = asyncio.runners.run; asyncio.events._event_loop_policy = Policy(); asyncio.events._set_running_loop(None)
class Result(unittest.TestResult):
    def startTest(self, t): super().startTest(t); self.bad = False; random.seed(zlib.crc32(t.id().encode()))
    def _put(self, t, what, err): self.bad = True; put(t.id(), what, "".join(traceback.format_exception(*err)))
    def addSuccess(self, t):
        if not self.bad: put(t.id(), "pass")
    def addFailure(self, t, err): self._put(t, "fail", err)
    def addError(self, t, err): self._put(t, "error", err)
    def addSkip(self, t, why): put(t.id(), "skip", why)
    def addExpectedFailure(self, t, err): put(t.id(), "pass", "failed as expected")
    def addUnexpectedSuccess(self, t): put(t.id(), "fail", "succeeded, a failure was expected")
    def addSubTest(self, t, sub, err):
        if err: self._put(sub, "fail" if issubclass(err[0], t.failureException) else "error", err)
def plain(name, f):
    """an ordinary function: def test_something(): assert ..."""
    need = [p for p in inspect.signature(f).parameters.values() if p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
    if need: return put(name, "error", f"needs {', '.join(p.name for p in need)}: put pytest into the package and choose runner pytest")
    random.seed(zlib.crc32(name.encode()))
    try: f()
    except Full: raise
    except BaseException as e:
        kind = type(e).__name__  # programs without pytest bring exceptions of their own with these names
        if kind in ("Skipped", "SkipTest"): put(name, "skip", e)
        elif kind == "XFail": put(name, "pass", "failed as expected")
        elif kind == "XPass": put(name, "fail", "succeeded, a failure was expected")
        else: put(name, "fail" if isinstance(e, AssertionError) else "error", traceback.format_exc())
    else: put(name, "pass")
def by_unittest(u):
    """without pytest: classes of unittest, functions test_* and classes Test* with such methods. u: a file, a module, or module.Class.test"""
    name = u[:-3].replace("/", ".") if u.endswith(".py") else u
    try: m = importlib.import_module(name)
    except ModuleNotFoundError as e:
        if u.endswith(".py") or not (e.name and (name == e.name or name.startswith(e.name + "."))): raise
        return unittest.defaultTestLoader.loadTestsFromName(name).run(Result())
    except unittest.SkipTest as e: return put(name, "skip", e)
    unittest.defaultTestLoader.loadTestsFromModule(m).run(Result())
    for n, f in list(vars(m).items()):
        if getattr(f, "__module__", name) != name: continue
        if n.startswith("test") and inspect.isfunction(f): plain(f"{name}.{n}", f)
        elif n.startswith("Test") and inspect.isclass(f) and not issubclass(f, unittest.TestCase):
            for k in dir(f):
                if not k.startswith("test") or not callable(getattr(f, k)): continue
                o = f(); setup, end = getattr(o, "setup_method", None), getattr(o, "teardown_method", None)
                def one(g=getattr(o, k)):
                    if setup: setup(*[g] * len(inspect.signature(setup).parameters))
                    try: g()
                    finally:
                        if end: end(*[g] * len(inspect.signature(end).parameters))
                plain(f"{name}.{n}.{k}", one)
def by_pytest(u):
    import pytest
    class Hook:
        def pytest_runtest_logreport(self, report):
            if report.when == "call" or report.outcome != "passed": put(report.nodeid, {"passed": "pass", "failed": "fail" if report.when == "call" else "error", "skipped": "skip"}[report.outcome], "" if report.passed else report.longreprtext if report.failed else report.longrepr)
        def pytest_collectreport(self, report):
            if report.failed: put(report.nodeid, "error", report.longreprtext)
    # the screen of pytest stays on (its plugin owns the option -q), nobody sees it. Options of the project may name plugins that are not here: then once more without them
    args = [u, "-q", "--capture=sys", "-p", "no:cacheprovider", "-p", "no:faulthandler"]; code = int(pytest.main([*args], plugins=[Hook()]))  # a copy: pytest writes into the list
    if code == 4: code = int(pytest.main([*args, "-o", "addopts="], plugins=[Hook()]))
    if code not in (0, 1, 2, 5): put(u, "error", f"pytest ended with code {code}: " + sys.stdout.getvalue()[-900:])
def main():
    zipfile.ZipFile("/job.zip").extractall(ROOT); os.remove("/job.zip"); os.chdir(ROOT); sys.path[:0] = [os.path.normpath(os.path.join(ROOT, p)) for p in J["paths"]]; sys.argv = ["tests"]; run = by_pytest if J["runner"] == "pytest" else by_unittest
    for u in J["units"]:
        text = io.StringIO(); sys.stdout = sys.stderr = text; random.seed(zlib.crc32(u.encode())); os.chdir(ROOT)
        try: run(u)
        except Full: raise
        except BaseException: put(u, "error", traceback.format_exc())
        finally: sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
try: main(); OUT.write(b'["", "end", ""]\n')
except Full: pass
except BaseException: OUT.write((json.dumps(["", "stopped", traceback.format_exc()[-ENOUGH:]]) + "\n").encode())
