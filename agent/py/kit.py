"""§74: builds the Python kit for the room: compares the downloads with known checksums, inserts the step counter, puts everything into kit. Once, at installation: python kit.py"""
import hashlib, io, os, shutil, subprocess, tarfile, tempfile, zipfile
import sys
H = os.path.dirname(os.path.abspath(__file__)); D, K = os.path.join(H, "dl"), sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, "kit")      # another folder, to compare with the ready kit
SRC = {"pyodide-314.0.8.tgz": "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb", "numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl": "a292c1f5d7d8a2208cd5e94fc467604c131cabcd2fc14fed6eefde121e7fabdf"}      # sha256; when downloaded they matched the checksums of npm and pyodide-lock.json
FROM = {"pyodide-314.0.8.tgz": "https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz", "numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl": "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl"}
# pytest and what it needs: (name, sha256, place at files.pythonhosted.org)
TESTS = [
    ("pytest-9.2.0-py3-none-any.whl", "07acdcf88ec174f907dc01af70bf52d49b014bbab03faeeade31c96b18c2e588", "51/39/1f5d8c8877a0fa327db959c19341d4be61660de1ab6b7391f9eb805bcd67"),
    ("pluggy-1.7.0-py3-none-any.whl", "7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec", "40/9e/2b38731e0fc536806f16490e1a12d7f0dc2a1235aa8cc07bcc75416a7daa"),
    ("iniconfig-2.3.1-py3-none-any.whl", "9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7", "56/43/4ca9e49d27a1fcf6bece6f6aec0ea46bb9112489b93d4b688fb415457bdb"),
    ("packaging-26.4-py3-none-any.whl", "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2", "ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56"),
    ("pygments-2.21.1-py3-none-any.whl", "25abec17e464ad42ce80606a0f2f9d9097c59868e168ec41f28620c1d74f15e6", "1e/69/7571ad1e4f4bc84a53d917d18e4cf0b75c2c71b2ee5baeb44637a91c47f6"),
]
for n, h, u in TESTS: SRC[n] = h; FROM[n] = f"https://files.pythonhosted.org/packages/{u}/{n}"
def take(n):
    f = os.path.join(D, n)
    if not os.path.exists(f):      # the checksum below decides whether what has come is right
        import urllib.request; os.makedirs(D, exist_ok=True); print("downloading", FROM[n]); b = urllib.request.urlopen(urllib.request.Request(FROM[n], headers={"User-Agent": "kit"}), timeout=300).read()
        if hashlib.sha256(b).hexdigest() != SRC[n]: raise SystemExit("wrong checksum: "+n)
        open(f, "wb").write(b)
    b = open(os.path.join(D, n), "rb").read()
    if hashlib.sha256(b).hexdigest() != SRC[n]: raise SystemExit("wrong checksum: "+n)
    return io.BytesIO(b)
def meter(a): subprocess.run(["node", "--input-type=module", "-e", "import fs from 'fs'; import { pathToFileURL as U } from 'url'; const [m, ...f] = process.argv.slice(1), { meter } = await import(U(m)); for (const x of f) { const b = meter(fs.readFileSync(x)); new WebAssembly.Module(b); fs.writeFileSync(x, b); }", os.path.join(H, "meter.mjs"), *a], check=True)
if __name__ == "__main__":
    shutil.rmtree(K, ignore_errors=True); os.makedirs(K); t = tarfile.open(fileobj=take("pyodide-314.0.8.tgz")); W = []
    for f in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"): open(os.path.join(K, f), "wb").write(t.extractfile("package/"+f).read())
    p = os.path.join(K, "pyodide.asm.mjs"); x = open(p, encoding="utf-8", newline="").read(); y = "trampolineModule=getWasmTrampolineModule()"      # on new engines Python calls functions in another way and its memory differs; we keep one way for everybody
    if x.count(y) != 1: raise SystemExit("the kit has changed: check the place "+y)
    open(p, "w", encoding="utf-8", newline="").write(x.replace(y, "return 0"))
    z = zipfile.ZipFile(take("numpy-2.4.6-cp314-cp314-pyemscripten_2026_0_wasm32.whl")); o = zipfile.ZipFile(os.path.join(K, "numpy.zip"), "w", zipfile.ZIP_STORED); T = os.path.join(K, "so"); os.makedirs(T); so = [n for n in z.namelist() if n.endswith(".so")]
    for i, n in enumerate(so): open(os.path.join(T, str(i)), "wb").write(z.read(n))
    meter([os.path.join(K, "pyodide.asm.wasm"), *[os.path.join(T, str(i)) for i in range(len(so))]])
    for n in sorted(z.namelist()):
        if n.endswith("/") or "/tests/" in n or n.endswith((".pyi", ".h", ".a", ".c", ".pyx", ".pxd")): continue
        o.writestr(zipfile.ZipInfo(n, (2020, 1, 1, 0, 0, 0)), open(os.path.join(T, str(so.index(n))), "rb").read() if n in so else z.read(n))
    o.close(); shutil.rmtree(T); o = zipfile.ZipFile(os.path.join(K, "pytest.zip"), "w", zipfile.ZIP_STORED)
    for w, _, _ in TESTS:
        z = zipfile.ZipFile(take(w))
        for n in sorted(z.namelist()):
            if not n.endswith("/"): o.writestr(zipfile.ZipInfo(n, (2020, 1, 1, 0, 0, 0)), z.read(n))
    o.close()
    with tempfile.TemporaryDirectory() as t:      # the memory of a started Python (pyinner.mjs)
        for what, to in (("python", "memory.bin"), ("pytest", "memory_pytest.bin")):
            q = os.path.join(t, "job.json"); open(q, "w").write('{"make": "%s"}' % what); subprocess.run(["node", "--no-warnings", os.path.join(H, "pyinner.mjs"), K, q, os.path.join(K, to)], check=True)
    s = hashlib.sha256()
    for f in sorted(os.listdir(K)): s.update(f.encode()+open(os.path.join(K, f), "rb").read())
    open(os.path.join(K, "VERSION"), "w").write(s.hexdigest()); print("kit", s.hexdigest()[:16], round(sum(os.path.getsize(os.path.join(K, f)) for f in os.listdir(K))/1e6, 1), "MB")
