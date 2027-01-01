// §113: the kind "tests" in the real locked room of a worker. node tests_test.mjs: right and broken tests, harmful ones, the same answer in another world, bad orders are refused
import fs from "fs"; import os from "os"; import path from "path"; import { spawnSync } from "child_process"; import { fileURLToPath } from "url"; import K, { read } from "./tests.mjs"; import { Rooms } from "../agent/rooms.mjs"; import { kitVersion } from "../agent/pybox.mjs";
let bad = 0; const ok = (t, x) => { if (!x) bad++; console.log(`${x ? "YES" : "NO "} ${t}`); }, T = fs.mkdtempSync(path.join(os.tmpdir(), "wn_tests_")), HERE = path.dirname(fileURLToPath(import.meta.url));
const FILES = { "good/__init__.py": "", "good/calc.py": "def add(a, b): return a+b\n", "tests/test_calc.py": "from good.calc import add\nimport pytest_free\n", "tests/test_ok.py": `import asyncio, time, unittest, tempfile, os
from good.calc import add
def test_add(): assert add(2, 2) == 4
def test_wrong(): assert add(2, 2) == 5
def test_sleep(): t = time.monotonic(); time.sleep(3600); assert 3600 <= time.monotonic()-t < 3601
def test_file():
    with tempfile.TemporaryDirectory() as d: open(os.path.join(d, "x"), "w").write("1"); assert os.listdir(d) == ["x"]
class Async(unittest.IsolatedAsyncioTestCase):
    async def test_wait(self): await asyncio.sleep(500); self.assertTrue(True)
    @unittest.skip("later")
    def test_later(self): pass
`, "tests/test_look.py": `import os, time, random, uuid, platform, threading, socket, subprocess, sys
def test_world(): assert 0, repr([time.time(), os.urandom(6), random.random(), id(object()), uuid.uuid1(), platform.uname(), dict(os.environ), sorted(os.listdir("/")), os.getpid()])
def test_thread(): threading.Thread(target=print).start()
def test_net(): socket.create_connection(("1.1.1.1", 80), 1)
def test_program(): subprocess.run(["ls"])
def test_big_file(): f = open("big", "wb"); f.seek(20 << 30); f.write(b"1"); f.flush()
def test_many(): [open(f"f{i}", "wb").write(bytes(1 << 23)) for i in range(400)]
def test_memory(): [bytearray(1 << 24) for _ in range(100)]
def test_deep():
    def f(n): return f(n+1)
    f(0)
def test_leave(): sys.exit(0)
def test_alive(): pass
`, "tests/test_hang.py": "def test_first(): pass\ndef test_hang():\n    while 1: pass\n", "tests/test_kill.py": "import os\ndef test_kill(): os._exit(0)\n", "tests/test_long.py": Array.from({ length: 200 }, (_, i) => `def test_${i}(): raise Exception("y"*5000)`).join("\n") };
for (const [f, t] of Object.entries(FILES)) { fs.mkdirSync(path.dirname(path.join(T, "p", f)), { recursive: true }); fs.writeFileSync(path.join(T, "p", f), t); } const py = process.env.WORKNET_PYTHON || (process.platform == "win32" ? "python" : "python3"), z = spawnSync(py, ["-c", "import sys, shutil; shutil.make_archive(sys.argv[1], 'zip', sys.argv[2])", path.join(T, "p"), path.join(T, "p")]); if (z.status) throw Error(String(z.stderr));
const U = ["tests/test_ok.py", "tests/test_calc.py", "tests/test_look.py", "tests/test_hang.py", "tests/test_kill.py", "tests/test_long.py"], j = { lang: "tests", kit: kitVersion(), zip: fs.readFileSync(path.join(T, "p.zip")).toString("base64"), pieces: U.map(x => [x]), runner: "unittest", numpy: false, steps: 2e10, most: 60_000 }, rooms = new Rooms(1); K.check(j);
const A = []; for (let i = 0; i < U.length; i++) A.push(await rooms.go(K.ask(j, i)).catch(e => Buffer.from(JSON.stringify(["", "no answer", e.message])))); const R = A.map(read), of = (i, n) => R[i].find(x => x.name.endsWith("."+n))?.result, n = (i, r) => R[i].filter(x => x.result == r).length;
ok(`good and broken tests are told apart: ${R[0].map(x => x.name.split(".").pop()+" "+x.result).join(", ")}`, of(0, "test_add") == "pass" && of(0, "test_wrong") == "fail" && of(0, "test_sleep") == "pass" && of(0, "test_file") == "pass" && of(0, "test_wait") == "pass" && of(0, "test_later") == "skip" && R[0].at(-1).result == "end");
ok(`a file that does not load is an error with a reason: ${R[1][0].text.trim().split("\n").pop()}`, R[1][0].result == "error" && /pytest_free/.test(R[1][0].text)); ok(`harmful tests fail one by one, the last one still passes: ${R[2].map(x => x.name.split(".").pop()+" "+x.result).join(", ")}`, of(2, "test_alive") == "pass" && ["test_thread", "test_net", "test_program", "test_big_file", "test_many", "test_memory", "test_deep", "test_leave"].every(x => of(2, x) == "error") && R[2].at(-1).result == "end");
ok(`an endless test stops the piece, the finished ones are kept: ${R[3].map(x => x.result+" "+x.text).join(", ")}`, of(3, "test_first") == "pass" && R[3].at(-1).result == "stopped"); ok(`a test that kills Python: ${R[4].at(-1).result}`, R[4].at(-1).result == "stopped"); ok(`too long an answer is cut: ${A[5].length} bytes of ${j.most}`, A[5].length <= j.most && R[5].at(-1).result == "stopped");
// another world: another folder, zone, language and, if given, another engine
const D = path.join(T, "другая папка"); fs.cpSync(path.join(HERE, "../agent/py"), D, { recursive: true, filter: f => !/[\\/]dl([\\/]|$)/.test(f) }); let same = 0; for (const i of [0, 2]) { fs.writeFileSync(path.join(T, "job.json"), K.ask(j, i).job); spawnSync(process.argv[2] ?? process.execPath, ["--no-warnings", path.join(D, "pyinner.mjs"), path.join(D, "kit"), path.join(T, "job.json"), path.join(T, "out")], { env: { ...process.env, TZ: "Asia/Tokyo", LANG: "ja_JP", SECRET: "x" }, cwd: T }); same += fs.readFileSync(path.join(T, "out")).equals(A[i]); } ok(`in another folder, time zone and language the answers are the same to the byte: ${same} of 2`, same == 2);
const no = ch => { try { K.check({ ...j, ...ch }); return ""; } catch (e) { return e.message; } }, B = [{ zip: "" }, { zip: "AAAA" }, { kit: "0" }, { pieces: [] }, { pieces: [[]] }, { pieces: [[5]] }, { runner: "bash" }, { steps: 1e20 }, { most: 10 }, { paths: "x" }].map(no); ok(`bad orders are refused: ${B.filter(Boolean).length} of ${B.length}`, B.every(Boolean));
rooms.close(); fs.rmSync(T, { recursive: true, force: true }); console.log(bad ? `THE KIND "TESTS": PROBLEMS ${bad}` : 'the kind "tests": all good'); process.exit(bad ? 1 : 0);
