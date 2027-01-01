// The kind "tests" with the real pytest: fixtures, parameters, marks and the settings of a project. node pytest_test.mjs [folder with pytest]: first pytest of the kit; then, if a folder is given (or WORKNET_PYTEST), the one that the customer sends. The folder is made by: python -m pip install --target FOLDER pytest==9.2.0
import fs from "fs"; import os from "os"; import path from "path"; import { suite } from "../agent/suite.mjs"; import { Rooms } from "../agent/rooms.mjs"; import K, { read } from "./tests.mjs";
const LIB = process.argv[2] ?? process.env.WORKNET_PYTEST; const own = !LIB ? [] : fs.readdirSync(LIB).filter(n => /^(_?pytest|pluggy|iniconfig|packaging|pygments|py\.py|pluggy-.*\.dist-info)$/.test(n)).map(n => path.join(LIB, n)); let bad = 0; const ok = (t, x) => { if (!x) bad++; console.log(`${x ? "YES " : "NO  "}${t}`); };
const T = fs.mkdtempSync(path.join(os.tmpdir(), "wn_pytest_")), put = (n, t) => { fs.mkdirSync(path.dirname(path.join(T, n)), { recursive: true }); fs.writeFileSync(path.join(T, n), t); };
put("pyproject.toml", '[tool.pytest.ini_options]\naddopts = "-n auto --cov=shop -ra"\npythonpath = ["src"]\n'); put("src/shop/__init__.py", "def total(a, b):\n    return a + b\n"); put("tests/conftest.py", "import pytest\n@pytest.fixture\ndef cart():\n    return [1, 2]\n");
put("tests/test_shop.py", `import random, time, importlib.metadata, pytest
from shop import total
def test_fixture(cart, tmp_path):
    (tmp_path / "a.txt").write_text("x"); assert cart == [1, 2] and (tmp_path / "a.txt").read_text() == "x"
@pytest.mark.parametrize("a,b,c", [(1, 2, 3), (2, 2, 5)])
def test_total(a, b, c): assert total(a, b) == c
def test_raises():
    with pytest.raises(ZeroDivisionError): 1 / 0
@pytest.mark.skip(reason="later")
def test_later(): pass
@pytest.mark.xfail
def test_known(): assert 0
def test_screen(capsys): print("hello"); assert capsys.readouterr().out == "hello\\n"
def test_patch(monkeypatch): monkeypatch.setenv("SHOP", "1"); import os; assert os.environ["SHOP"] == "1"
def test_passport(): assert importlib.metadata.version("pluggy")
def test_chance(): assert 0, f"chance {random.random()} {time.time()}"
`); put("tests/test_broken.py", "import no_such_library\ndef test_x(): pass\n");
const rooms = new Rooms(2); for (const also of LIB ? [[], own] : [[]]) { console.log(also.length ? "PYTEST OF THE CUSTOMER" : "PYTEST OF THE KIT"); const T0 = Date.now(), { j, files } = await suite(T, { also, runner: "pytest" }), go = i => rooms.go(K.ask(j, i)).then(Buffer.from), [a, again] = await Promise.all([0, 1].map(async () => Promise.all(j.pieces.map((_, i) => go(i))))), L = a.flatMap(read), r = n => L.filter(x => x.name.includes(n)).map(x => x.result).join();
ok(`1. ${files.length} files, ${(j.zip.length*.75/1048576).toFixed(1)} MB, ${j.pieces.length} pieces; settings with absent plugins do not stop it`, L.filter(x => x.result == "end").length == 2 && !L.some(x => /ended with code/.test(x.text))); ok("2. fixtures, folders for a test, the screen, changed surroundings", [r("test_fixture"), r("test_screen"), r("test_patch"), r("test_raises")].every(x => x == "pass")); ok("3. parameters: one passes, one fails", r("test_total") == "pass,fail" && /assert 4 == 5/.test(L.find(x => x.name.includes("2-2-5")).text)); ok("4. skipped and known to fail", r("test_later") == "skip" && r("test_known") == "skip"); ok("5. the passport of a library is found", r("test_passport") == "pass"); ok("6. an absent library is named", /no_such_library/.test(L.find(x => x.name.includes("test_broken"))?.text)); ok("7. chance and time: the same answer twice, to the last byte", r("test_chance") == "fail" && a.every((b, i) => b.equals(again[i])));
console.log(`    ${((Date.now()-T0)/1000/j.pieces.length/2*2).toFixed(1)} s for a piece, two rooms at once`); if (bad) for (const x of L) console.log(x.name, x.result, x.text.slice(-500)); } rooms.close(true); fs.rmSync(T, { recursive: true, force: true }); console.log(bad ? `PYTEST IN THE ROOM: PROBLEMS ${bad}` : "pytest in the room: all good"); process.exit(bad ? 1 : 0);
