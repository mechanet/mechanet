// Small things common to all programs of the network
import fs from "fs"; import path from "path"; import { randomBytes } from "crypto";
export const sleep = ms => new Promise(k => setTimeout(k, ms));
/// --name value; the type is taken from the default
export function args(def) { const o = { ...def }, L = process.argv.slice(2); for (let i = 0; i < L.length; i += 2) { const k = L[i].replace(/^--/, ""); if (!(k in def) || L[i+1] == null) throw Error("unknown option "+L[i]+"; known: "+Object.keys(def).join(", ")); o[k] = typeof def[k] == "number" ? Number(L[i+1]) : L[i+1]; } return o; }
/// written completely or not at all: a program stopped in the middle must find a whole file
export const keep = (file, x) => { fs.writeFileSync(file+".tmp", JSON.stringify(x, (_, v) => typeof v == "bigint" ? "n"+v : v)); fs.renameSync(file+".tmp", file); };
export const recall = (file, def) => { try { return JSON.parse(fs.readFileSync(file, "utf8"), (_, v) => typeof v == "string" && /^n\d+$/.test(v) ? BigInt(v.slice(1)) : v); } catch (e) { if (e.code != "ENOENT") throw e; return def; } };
/// §115: is there room for one more batch of video? used - what the work already holds, free - what the disk has, limit - what the person gives (0 - no limit), batch - the biggest batch; GB. Two more are left to Windows
export const tight = ({ used, free, limit, batch }) => free < batch+2 ? "free" : limit && used+batch > limit ? "limit" : "";
/// a long answer in parts: whoever asks waits ms at most and gets { wait: true }; the same question again joins the work that is already going on
export function later(ms = 20_000, most = 40) { const M = new Map(); return async (key, f) => { let e = M.get(key); if (!e) { if (M.size >= most) throw Error("too many questions at once, try again in a minute"); e = {}; M.set(key, e); e.p = f().then(x => ({ x }), err => ({ err })).then(r => { setTimeout(() => M.get(key) == e && M.delete(key), 600_000).unref(); return r; }); } let t; const r = await Promise.race([e.p, new Promise(k => { t = setTimeout(k, ms); })]); clearTimeout(t); if (!r) return { wait: true }; if (M.get(key) == e) M.delete(key); if (r.err) throw r.err; return r.x; }; }
/// the wallet lies in the folder of the program. In the trial it is an ordinary file; a real program must keep it encrypted
export function wallet(dir) { fs.mkdirSync(dir, { recursive: true }); const f = path.join(dir, "wallet.json"); const w = recall(f, null); if (w) return Buffer.from(w.key, "hex"); const k = randomBytes(32); keep(f, { key: k.toString("hex") }); return k; }
export const clean = d => fs.promises.rm(d, { recursive: true, force: true, maxRetries: 5 }).catch(() => {});
/// stop with the parent program: when its pipe closes, nobody needs us any more
export function quit(f) { const end = () => { try { f?.(); } catch {} process.exit(0); }; process.on("SIGINT", end); process.on("SIGTERM", end); if (process.env.WORKNET_CHILD) { process.stdin.on("end", end).on("error", end).resume(); } }
/// one at a time: a graphics card. rank: smaller goes first. lock - a file common to several programs of one computer (only the trial needs it)
export class Lane { constructor(lock) { this.q = []; this.lock = lock; } add(f, rank = 5, card = true) { return new Promise((ok, no) => { this.q.push({ f, rank, ok, no, card }); this.q.sort((a, b) => a.rank-b.rank); this.go(); }); }
  async go() { if (this.on) return; this.on = true; while (this.q.length) { const free = this.q[0].card ? await this.take() : () => {}, x = this.q.shift(); try { x.ok(await x.f()); } catch (e) { x.no(e); } finally { free(); } } this.on = false; }
  async take() { if (!this.lock) return () => {}; for (;;) { try { fs.writeFileSync(this.lock, String(process.pid), { flag: "wx" }); return () => fs.rmSync(this.lock, { force: true }); } catch (e) { if (!["EEXIST", "EPERM", "EBUSY"].includes(e.code)) throw e; let pid = 0; try { pid = +fs.readFileSync(this.lock, "utf8"); } catch {} if (pid && !alive(pid)) fs.rmSync(this.lock, { force: true }); await sleep(40+Math.random()*80); } } } }
const alive = pid => { try { process.kill(pid, 0); return true; } catch (e) { return e.code == "EPERM"; } };
