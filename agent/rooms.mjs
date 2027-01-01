// servant rooms (§50, §68): strangers' computations run only there
import { spawn } from "child_process"; import readline from "readline"; const HERE = new URL(".", import.meta.url);
export class Rooms { constructor(n) { this.q = new Map(); this.id = 0; this.n = n; this.p = []; }
  /// the servants start with the first task: a worker without such work does not need them
  up() { while (this.p.length < this.n) this.p.push(this.one()); } one() { { const p = spawn(process.env.WORKNET_ROOM_PYTHON || process.env.WORKNET_PYTHON || (process.platform == "win32" ? "python" : "python3"), ["room.py"], { cwd: HERE, windowsHide: true, stdio: ["pipe", "pipe", "ignore"], env: { ...process.env, WORKNET_NODE: process.execPath } }); p.busy = 0; readline.createInterface({ input: p.stdout }).on("line", l => { const r = JSON.parse(l), [ok, no] = this.q.get(r.id); this.q.delete(r.id); p.busy--; if (r.error) no(Error(r.error)); else ok(Buffer.from(r.out, "base64")); }); const end = () => { if (this.shut) return; this.p = this.p.filter(x => x != p); for (const [id, x] of this.q) if (x[2] == p) { this.q.delete(id); x[1](Error("the room has closed")); } }; p.on("exit", end); p.on("error", end); p.stdin.on("error", () => {}); return p; } }
  /// fewer or more tasks at once from now on; what is being computed is finished
  size(n) { this.n = n; }
  /// a task for a room as bytes: { job: text, rows } or { job, most, wasm }
  go(q) { this.up(); return new Promise((ok, no) => { const id = ++this.id, p = this.p.slice(0, this.n).reduce((a, b) => a.busy <= b.busy ? a : b); p.busy++; this.q.set(id, [ok, no, p]); p.stdin.write(JSON.stringify({ ...q, id })+"\n"); }); }
  run(job, rows = job.rows) { return this.go({ job: JSON.stringify({ lang: job.lang, source: job.source, rows, steps: job.steps, data: job.data }), py: job.lang == "py", rows: rows.length }).then(b => new Float64Array(b.buffer.slice(b.byteOffset, b.byteOffset+b.length))); } /// hard: without waiting for the task that is being computed
  close(hard) { if (hard) { for (const p of this.p) p.kill(); return; } this.shut = true; for (const p of this.p) p.stdin.end(); } }
