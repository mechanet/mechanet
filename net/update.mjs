// §159: THE PROGRAM UPDATES ITSELF. It looks at the site of its network, and at GitHub if the site is silent, takes a newer version, checks the signature of the owner, waits for a quiet moment and starts the installer; that one puts the files in place and starts the program again.
// The key of the signature is not on the site. A stranger who has taken the site can hold an update back, but cannot give another program. An older version is never taken.
import fs from "fs"; import path from "path"; import { spawn } from "child_process"; import { createHash, createPublicKey, verify } from "crypto"; import { keep, recall } from "./util.mjs"; import { V } from "./version.mjs";
export const PUB = "acbbf6a1035d9bd0c9379ed5375303a51a95df6b4103deae8acdcd6cbb0b5f04", HUB = "https://github.com/mechanet/mechanet/releases/latest/download/", MOST = 300 << 20;
const nums = v => /^\d{1,4}\.\d{1,4}\.\d{1,4}$/.test(v) ? v.split(".").map(Number) : null; export const newer = (a, b) => { const x = nums(a), y = nums(b); if (!x || !y) return false; for (let i = 0; i < 3; i++) if (x[i] != y[i]) return x[i] > y[i]; return false; };
export const text = x => `MechaNet for Windows\nversion ${x.v}\nbytes ${x.bytes}\nsha256 ${x.sha256}\n`;
export const right = (x, pub = PUB) => { try { return !!nums(x.v) && Number.isInteger(x.bytes) && x.bytes > 0 && x.bytes <= MOST && /^[0-9a-f]{64}$/.test(x.sha256) && /^[0-9a-f]{128}$/.test(x.sig) && verify(null, Buffer.from(text(x)), createPublicKey({ key: Buffer.from("302a300506032b6570032100"+pub, "hex"), type: "spki", format: "der" }), Buffer.from(x.sig, "hex")); } catch { return false; } };

export class Update {
  /// root - the folder of the installed program; from() - where to look: [{ card, file(name) }]; auto() - may it be done without asking; free() - nothing is being computed or sent now
  constructor({ root, from, auto, free, v = V, pub = PUB, every = 3600_000, calm = 3600_000, tick = 20_000, start = null, say = () => {} }) { Object.assign(this, { root, from, auto, free, v, pub, every, calm, tick, say, dir: path.join(root, "data", "update"), x: null, st: "", got: 0, asked: false, at: 0, ran: 0, whole: 0 }); if (start) this.start = start; }
  /// only an installed copy can be replaced; whoever runs the sources takes new ones themselves
  static fits(root) { return process.platform == "win32" && fs.existsSync(path.join(root, "MechaNet.exe")) && fs.existsSync(path.join(root, "files.txt")); }
  get exe() { return path.join(this.dir, "MechaNetSetup.exe"); }
  /// versions that did not start on this computer: the installer has put the previous one back and written the number here
  get bad() { try { return fs.readFileSync(path.join(this.dir, "bad.txt"), "utf8").trim(); } catch { return ""; } }
  run() { this.timer = setInterval(() => this.once(), this.tick); this.timer.unref(); }
  async once() { if (this.on) return; this.on = true; try { await this.step(); } catch (e) { this.say("update: "+e.message); } finally { this.on = false; } }
  close() { clearInterval(this.timer); this.stop?.abort(); }
  async step() { const z = Date.now(); if (this.st == "run") { if (z-this.ran < 300_000) return; /* the installer has not closed us in five minutes: something is wrong with it */ this.st = "fail"; this.asked = false; this.at = z; return; }
    if (this.st != "ready" && (z-this.at > this.every || this.asked && this.st != "fail")) { this.at = z+Math.random()*this.every/4; await this.check(); } if (this.st != "ready") return;
    if (this.asked || this.auto() && this.tries < 3 && (this.free() || z-this.whole > this.calm && this.free(true))) this.apply(); }
  /// is there anything newer
  async check() { let heard = false; for (const s of this.from()) { let x; try { const r = await fetch(s.card, { signal: AbortSignal.timeout(20_000), cache: "no-store" }); if (!r.ok) { await r.body?.cancel(); continue; } const t = await r.text(); if (t.length > 4000) continue; x = JSON.parse(t); } catch { continue; } if (!right(x, this.pub)) continue; heard = true; /* a version that did not start here is tried again only when the person asks */ if (!newer(x.v, this.v) || x.v == this.bad && !this.asked) { if (this.st != "ready") { this.x = null; this.st = ""; this.asked = false; } this.tell("none"); return false; }
      this.x = { v: x.v, bytes: x.bytes, sha256: x.sha256 }; if (!this.auto() && !this.asked) { this.st = "have"; return true; } try { await this.load(s.file(x)); return true; } catch (e) { this.say("update: "+e.message); this.st = "have"; this.asked = false; } } if (!heard) { this.asked = false; this.tell("net"); } return !!this.x; }
  async sum(f) { const h = createHash("sha256"); for await (const b of fs.createReadStream(f, { highWaterMark: 1 << 20 })) h.update(b); return h.digest("hex"); }
  /// a broken download goes on from where it stopped. The file gets its proper name only after its checksum has matched
  async load(url) { const { x } = this, part = path.join(this.dir, x.sha256.slice(0, 16)+".part"); fs.mkdirSync(this.dir, { recursive: true }); for (const n of fs.readdirSync(this.dir)) if (n.endsWith(".part") && path.join(this.dir, n) != part) fs.rmSync(path.join(this.dir, n), { force: true }); const size = f => { try { return fs.statSync(f).size; } catch { return 0; } };
    if (size(this.exe) != x.bytes || await this.sum(this.exe) != x.sha256) { const s = await fs.promises.statfs(this.dir); if (s.bavail*s.bsize < 2**30) throw Error("less than 1 GB is free on the disk"); let have = size(part); if (have > x.bytes) { fs.rmSync(part); have = 0; } this.st = "load"; this.got = have;
      if (have < x.bytes) { this.stop = new AbortController(); const wait = setTimeout(() => this.stop.abort(), 3600_000); wait.unref(); try { const r = await fetch(url, { headers: have ? { range: `bytes=${have}-` } : {}, signal: this.stop.signal }); if (!r.ok) throw Error("the installer: answer "+r.status); if (r.status != 206) this.got = 0; const f = await fs.promises.open(part, this.got ? "a" : "w"); try { for await (const b of r.body) { this.got += b.length; if (this.got > x.bytes) throw Error("the installer is longer than promised"); await f.write(b); } } finally { await f.close(); } } finally { clearTimeout(wait); } }
      if (size(part) != x.bytes) throw Error("the download broke off"); if (await this.sum(part) != x.sha256) { fs.rmSync(part, { force: true }); throw Error("the installer came damaged"); } fs.rmSync(this.exe, { force: true }); fs.renameSync(part, this.exe); }
    this.st = "ready"; this.whole ||= Date.now(); this.say(`version ${x.v} is ready to install`); }
  get tries() { const t = recall(path.join(this.dir, "tries.json"), null); return t && t.v == this.x?.v ? t.n : 0; }
  apply() { keep(path.join(this.dir, "tries.json"), { v: this.x.v, n: this.tries+1 }); this.st = "run"; this.ran = Date.now(); this.say(`installing version ${this.x.v}`); this.start(this.exe, this.root); }
  /// the installer lives on when we close; nothing of our own settings is passed to it
  start(exe, root) { const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^(WORKNET|NODE)_/i.test(k))), p = spawn(exe, ["/to", root, "/quiet", "/again"], { detached: true, stdio: "ignore", windowsHide: true, cwd: path.dirname(exe), env }); p.on("error", e => { this.say("update: "+e.message); this.st = "fail"; this.asked = false; this.at = Date.now(); }); p.unref(); }
  /// the network has gone on without us: its work needs a newer program. Asked at once, but not more often than once in five minutes
  soon() { if (Date.now()-(this.haste ?? 0) < 300_000 || !this.auto()) return; this.haste = Date.now(); this.at = 0; this.once(); }
  /// the button of the person
  now() { if (this.st == "run") return; this.asked = true; if (this.st == "fail") this.st = ""; this.once(); }
  /// the button "check now": asks at once and installs what is found, also when the tick is off. The answer is shown for two minutes, and only to a person who has pressed the button
  look() { if (this.st == "run") return; this.pressed = true; this.see = "check"; this.seeAt = Date.now(); this.at = 0; this.now(); }
  tell(x) { if (!this.pressed) return; this.pressed = false; this.see = x; this.seeAt = Date.now(); }
  get state() { return { see: Date.now()-(this.seeAt ?? 0) < 120_000 ? this.see : "", v: this.x?.v ?? "", st: this.st, n: this.x && this.st == "load" ? Math.floor(100*this.got/this.x.bytes) : 0 }; }
}
