// §178: ROOMS ON RENTED MACHINES. Our own workers live on the site's computer with their wallets; the pieces of programs are computed in the locked rooms of machines rented for some minutes. A machine has no wallet and no memory: it may disappear at any moment, another one computes the piece again.
// Only machines of a data centre which we have started ourselves from a clean system: their answers are taken as they are. The network checks our workers like all the others. A computer of an unknown person must not be rented for this.
// near - the side of our workers (FarRooms has the same promises as agent/rooms.mjs), far - the side of the machines (farmhand.mjs)
import fs from "fs"; import http from "http"; import { createHash } from "crypto"; const now = () => Date.now()/1000, BIG = 20_000, sha = s => createHash("sha256").update(s).digest("hex");
const body = async (q, most) => { const L = []; let z = 0; for await (const b of q) { if ((z += b.length) > most) throw Error("too long"); L.push(b); } return Buffer.concat(L); };
export class Farm {
  constructor({ kit = "", silent = 25, log = () => {} } = {}) { Object.assign(this, { kit, silent, log, T: new Map(), M: new Map(), B: new Map(), n: 0, bell: new Set(), stat: { done: 0, again: 0, failed: 0, sec: 0 } }); }
  // --- the near side
  /// the large parts of a job (the ZIP of the tests, the table of data) are the same for all pieces of an order: they are kept once here and sent once to a machine
  add(q, sec = 30) { const j = JSON.parse(q.job), refs = []; for (const k of Object.keys(j)) { const s = JSON.stringify(j[k]); if (s === undefined || s.length < BIG) continue; const h = sha(s), b = this.B.get(h) ?? { s, n: 0 }; b.n++; this.B.set(h, b); refs.push([k, h]); delete j[k]; }
    const t = { id: ++this.n, q: { job: JSON.stringify(j), refs, py: !!q.py, wasm: !!q.wasm, rows: +q.rows || 0, most: +q.most || 0, price: !!q.price }, sec, st: "wait", who: null, tries: 0, lost: 0, bad: new Set(), born: now(), at: 0 }; t.done = new Promise((ok, no) => Object.assign(t, { ok, no })); t.done.catch(() => {}); this.T.set(t.id, t); this.ring(); return t; }
  end(t, e, r) { if (!this.T.delete(t.id)) return; for (const [, h] of t.q.refs) { const b = this.B.get(h); if (b && !--b.n) this.B.delete(h); } e ? t.no(e) : t.ok(r); }
  ring() { for (const f of this.bell) f(); this.bell.clear(); }
  wait(ms, q) { return new Promise(k => { const f = () => { clearTimeout(t); q?.socket.off("close", f); this.bell.delete(f); k(); }, t = setTimeout(f, ms); q?.socket.once("close", f); this.bell.add(f); }); }
  // --- the far side
  get alive() { return [...this.M.values()].filter(m => now()-m.last < this.silent); }
  /// how many pieces can be computed at once now
  get slots() { return this.alive.reduce((a, m) => a+m.slots, 0); }
  get load() { let n = 0, sec = 0, old = 0; for (const t of this.T.values()) { n++; sec += t.sec; if (t.st == "wait") old = Math.max(old, now()-t.born); } return { n, sec, old }; }
  back(t, why) { t.st = "wait"; t.who = null; this.stat.again++; this.log(`piece ${t.id}: once more, ${why}`); this.ring(); }
  mine(id, t) { const x = this.T.get(t); return x && x.st == "run" && x.who == id ? x : null; }
  /// what a machine gets: as many pieces as it has free rooms. run - what it is computing: a piece it does not remember goes to another one
  take(id, { free = 0, run = [], slots = 1, see }) { let m = this.M.get(id); if (!m) { for (const [k, x] of this.M) if (now()-x.last > 3600) this.M.delete(k); m = { id, first: now(), done: 0 }; this.M.set(id, m); this.log(`machine ${id}: is here, ${slots} rooms`); } m.last = now(); m.slots = Math.min(256, Math.max(1, slots | 0)); if (see && typeof see == "object") for (const k of ["cpu", "mem", "boot"]) if (Number.isFinite(see[k])) m[k] = k == "mem" ? Math.max(m.mem ?? 0, see.mem) : see[k]; for (const t of this.T.values()) if (t.who == id && t.st == "run" && !run.includes(t.id)) this.back(t, `${id} does not remember it`);
    const give = []; for (const t of this.T.values()) { if (give.length >= free) break; if (t.st != "wait" || t.bad.has(id) && this.alive.some(x => !t.bad.has(x.id))) continue; Object.assign(t, { st: "run", who: id, at: now() }); give.push({ t: t.id, ...t.q }); } return { give }; }
  /// what a paid machine was doing: life - seconds from the order to the end. load - the part of the paid room time in which pieces were computed
  trace(id, life) { const m = this.M.get(id); return m ? { rooms: m.slots, done: m.done, load: +Math.min(1, (m.sec ?? 0)/m.slots/life).toFixed(2), cpu: m.cpu, mem: m.mem, boot: m.boot } : { rooms: 0, done: 0, load: 0 }; }
  tick() { for (const t of [...this.T.values()]) if (t.st == "run" && !(now()-(this.M.get(t.who)?.last ?? 0) < this.silent)) ++t.lost > 5 ? this.end(t, Error("the rented machines disappear one after another")) : this.back(t, `${t.who} is silent`); }
  async serve(id, u, q, r) { const send = (c, x) => { r.writeHead(c, { "content-type": "application/json", ...(c >= 400 && { connection: "close" }) }); r.end(JSON.stringify(x ?? {})); if (c >= 400) q.resume(); }; let a;
    if (q.method == "GET" && u == "/rooms/kit" && this.kit) { const f = fs.createReadStream(this.kit); f.on("error", () => r.destroy()); r.on("close", () => f.destroy()); r.writeHead(200); return void f.pipe(r); }
    if (q.method == "GET" && (a = /^\/rooms\/blob\/([0-9a-f]{64})$/.exec(u))) { const b = this.B.get(a[1]); if (!b) return send(404); r.writeHead(200, { "content-type": "application/json" }); return r.end(b.s); }
    if (q.method == "POST" && u == "/rooms/take") { const x = JSON.parse(await body(q, 20_000)); if (!Array.isArray(x.run)) return send(400); let y = this.take(id, x); if (x.free > 0 && !y.give.length) { await this.wait(Math.min(10_000, (+x.wait || 0)*1000), q); if (q.socket.destroyed) return; y = this.take(id, x); } return send(200, y); }
    if (q.method == "POST" && (a = /^\/rooms\/(done|fail)\/(\d+)$/.exec(u))) { const t = this.mine(id, +a[2]), m = this.M.get(id); if (!t) return send(409); const b = await body(q, a[1] == "done" ? (t.q.most || t.q.rows*24)+1 : 2000); if (this.mine(id, t.id) != t) return send(409); if (m) m.last = now();
      if (a[1] == "done") { const sec = Math.max(0, +q.headers["x-sec"] || 0); if (m) { m.done++; m.sec = (m.sec ?? 0)+sec; } this.stat.done++; this.stat.sec += sec; this.end(t, null, { out: b, sec, speed: Math.min(4, Math.max(.1, +q.headers["x-speed"] || 1)) }); } else { const why = b.toString().slice(0, 200); t.bad.add(id); if (++t.tries > 1) { this.stat.failed++; this.end(t, Error(why)); } else this.back(t, `${id}: ${why}`); } return send(200); }
    send(404); }
  /// from a worker of ours on this computer: the connection stays open until the piece is ready; a closed one means that nobody waits for it any more
  async near(q, r) { const t = this.add(JSON.parse(await body(q, 64 << 20)), Number(q.headers["x-sec"]) || 30), off = () => this.end(t, Error("nobody waits")); r.on("close", off); try { const x = await t.done; r.writeHead(200, { "x-sec": String(x.sec), "x-speed": String(x.speed) }); r.end(x.out); } catch (e) { if (!r.destroyed) { r.writeHead(422); r.end(e.message.slice(0, 300)); } } finally { r.off("close", off); } }
}
/// the rooms of a worker of ours. The answer knows its time and the speed of the thread that computed it: a price must not be measured by the processor of the site
export class FarRooms { constructor(url, key) { Object.assign(this, { url, key, L: new Set() }); } size() {}
  go(q) { return new Promise((ok, no) => { const c = http.request(this.url+"/rooms", { method: "POST", headers: { "x-key": this.key } }, r => { const L = []; r.on("data", b => L.push(b)); r.on("error", no); r.on("end", () => { const b = Buffer.concat(L); r.statusCode == 200 ? ok(Object.assign(b, { sec: +r.headers["x-sec"], speed: +r.headers["x-speed"] })) : no(Error(b.toString() || "the rented rooms answer "+r.statusCode)); }); }); this.L.add(c); c.on("error", no); c.on("close", () => this.L.delete(c)); c.end(JSON.stringify(q)); }); }
  close() { for (const c of this.L) c.destroy(); } }
