// A local blockchain in memory: the real Ethereum machine (@ethereumjs/vm), real signatures, gas prices by the Prague rules. There is no money and no network.
import { createVM, runTx } from "@ethereumjs/vm"; import { createBlock } from "@ethereumjs/block"; import { Common, Mainnet, Hardfork, createCustomCommon } from "@ethereumjs/common";
import { createLegacyTx } from "@ethereumjs/tx"; import { createAddressFromPrivateKey, createAddressFromString, createAccount, hexToBytes, bytesToHex } from "@ethereumjs/util"; import { keccak_256 as keccak } from "@noble/hashes/sha3.js";
console.warn = () => {};
import { build } from "./build.mjs"; import { START, list, pack } from "./rules.mjs"; import { randomBytes } from "crypto"; import fs from "fs";
export const ART = build(), D = 1_000_000n, common = new Common({ chain: Mainnet, hardfork: Hardfork.Prague });
const w32 = x => { const b = new Uint8Array(32); let v = BigInt(x); for (let i = 31; v > 0n; i--) { b[i] = Number(v & 255n); v >>= 8n; } return b; };
export const cat = (...a) => { const r = new Uint8Array(a.reduce((s, x) => s+x.length, 0)); let i = 0; for (const x of a) { r.set(x, i); i += x.length; } return r; };
export const big = b => { let v = 0n; for (const x of b) v = v << 8n | BigInt(x); return v; };
// a number; an array of 32 numbers is static (uint256[32]); {d: [...]} is dynamic
const stat = x => Array.isArray(x) ? cat(...x.map(w32)) : w32(x);
function tail(x) { if (x.b) { const p = new Uint8Array(Math.ceil(x.b.length/32)*32); p.set(x.b); return cat(w32(x.b.length), p); } if (x.d.length && x.d[0].d) { const b = x.d.map(tail); let o = 32*b.length; const h = b.map(q => { const r = w32(o); o += q.length; return r; }); return cat(w32(x.d.length), ...h, ...b); } return cat(w32(x.d.length), ...x.d.map(stat)); }
export function enc(args) { args = args.map(a => typeof a == "string" ? { b: new TextEncoder().encode(a) } : a); const head = args.map(a => a?.d || a?.b ? null : stat(a)); let o = head.reduce((s, h) => s+(h ? h.length : 32), 0); const T = []; return cat(...args.map((a, i) => { if (head[i]) return head[i]; const t = tail(a), h = w32(o); o += t.length; T.push(t); return h; }), ...T); }
export class Net {
  static async make(check, spot, { dep = 1200, chain = 1, bare = false, real = false } = {}) { const n = new Net(), com = n.common = chain == 1 ? common : createCustomCommon({ chainId: chain, name: "local" }, Mainnet, { hardfork: Hardfork.Prague }); n.n = 1000; n.t = 1_800_000_000; n.gas = {}; n.hash = new Map(); n.salt = randomBytes(8);
    const bc = { getBlock: async k => ({ hash: () => keccak(cat(w32(k), n.salt)) }), shallowCopy() { return bc; }, consensus: {} }; n.vm = await createVM({ common: com, blockchain: bc }); n.nonce = new Map(); if (bare) return n;      // an empty chain: contracts are deployed by ordinary transactions
    n.god = await n.key(); n.own = await n.key(); n.usd = await n.deploy("Dollar", []); if (real) await n.uniswap(); else n.hub = await n.deploy("Homes", []); n.dep = dep;      // §139: here the practice dollar plays the coin, and the hub is only the list of personal wallets. The real coin with the real Uniswap is tested in coin.mjs
    n.loose = check != null && check < 500; n.kinds = await n.deploy(n.loose ? "LooseKinds" : "Kinds", []); n.rules = []; for (const { r, name } of START) await n.kind({ ...r, check: check ?? r.check }, n.god, 7n, name);
    if (check !== null) await n.parts(spot); return n; }
  /// the network: one contract with the people and the money and four parts that work inside it
  async parts(spot) { const n = this; { const a = [big(n.usd.bytes), big(n.own.a.bytes), big(n.hub.bytes), big(n.kinds.bytes), spot]; n.desk = await n.deploy("Desk", a); n.court = await n.deploy("Court", [...a, big(n.desk.bytes)]); n.bits = await n.deploy("Bits", a.slice(0, 4)); n.work = await n.deploy("Work", [...a, big(n.court.bytes), big(n.bits.bytes)]); } return n; }
  /// the call of a function; what belongs to the small pieces goes through the door of Work
  way(fn, args, c, to) { const of = c => Object.entries(ART[c].evm.methodIdentifiers).find(([k]) => k.startsWith(fn+"(")); if (c == "Bits" && big(to.bytes) == big(this.work.bytes)) { if (of("Bits")) return this.data("pieces", [{ b: this.data(fn, args, "Bits") }], "Work"); c = "Work"; } return this.data(fn, args, c); }
  async kind(r, who = this.god, about = 7n, where = "https://kinds.example/", gate = 0) { r = { dep: this.dep, ...r }; await (this.loose ? this.send(who, "put", [pack(r)], "x", "LooseKinds", this.kinds) : this.send(who, "add", [list(r), gate, about, where], "новый вид работы", "Kinds", this.kinds)); return this.rules.push(r)-1; }
  /// coins for a person: practice ones appear from nothing, real ones were bought in the pool before
  give(id, x) { return this.dollar ? this.send(this.god, "transfer", [id, x], "x", "Coin", this.usd) : this.send(this.god, "mint", [id, x], "x", "Dollar", this.usd); }
  at(x) { return createAddressFromString("0x"+x.toString(16).padStart(40, "0")); }
  /// the real program of the Uniswap v3 factory, copied from Base (read from two servers, equal). Pools are created by it. Slot 4 of its memory: fee 0.3 % -> step 60
  async factory() { const a = this.at(0x33128a8fC17869897dcE68Ed026d694621f6FDfDn), s = this.vm.stateManager; await s.putAccount(a, createAccount({ nonce: 1n })); await s.putCode(a, hexToBytes(fs.readFileSync(new URL("uniswap/factory.hex", import.meta.url), "utf8").trim())); await s.putStorage(a, keccak(cat(w32(3000), w32(4))), Uint8Array.of(60)); return a; }
  /// §139: the real start. From here on usd is the coin (all orders are paid with it), dollar is the dollar
  async uniswap(stock = 50_000n*D) { this.fac = await this.factory(); this.dollar = this.usd; this.hub = await this.deploy("Hub", [big(this.dollar.bytes), big(this.fac.bytes), this.own.id]); await this.send(this.god, "start", [], "запуск монеты", "Hub", this.hub); [this.usd, this.pool] = await Promise.all(["coin", "pool"].map(async f => this.at((await this.view(f, [], "Hub", this.hub))[0]))); this.trader = await this.deploy("Trader", []); await this.trust(this.god, stock); if (stock) await this.trade(this.god, false, stock); }
  async trust(m, dollars = 0n) { if (dollars) await this.send(this.god, "mint", [m.id, dollars], "x", "Dollar", this.dollar); await this.send(m, "approve", [big(this.trader.bytes), 1n << 255n], "x", "Dollar", this.dollar); await this.send(m, "approve", [big(this.trader.bytes), (1n << 256n)-1n], "x", "Coin", this.usd); }
  /// down - sell coins; x > 0 is what goes in, x < 0 is what comes out
  trade(m, down, x, tag = down ? "продать монеты" : "купить монеты") { return this.send(m, "trade", [big(this.pool.bytes), big(this.usd.bytes), big(this.dollar.bytes), down ? 1 : 0, BigInt.asUintN(256, x)], tag, "Trader", this.trader); }
  async key() { const k = randomBytes(32), a = createAddressFromPrivateKey(k); await this.vm.stateManager.putAccount(a, createAccount({ balance: 10n**24n })); const x = { k, a, id: big(a.bytes) }; this.nonce.set(x.id, 0n); return x; }
  // a snapshot of the world and a return to it: one preparation for many experiments
  async mark() { await this.vm.stateManager.checkpoint(); this.was = [this.n, this.t, new Map(this.nonce)]; } async back() { await this.vm.stateManager.revert(); [this.n, this.t] = this.was; this.nonce = new Map(this.was[2]); this.vm.stateManager.originalStorageCache.clear(); }
  mine(k = 1, dt = 2) { this.n += k; this.t += k*dt; }
  // 16,777,216 is the most that one transaction may cost in Ethereum and in Base (EIP-7825): whatever does not fit must fail here too
  async raw(who, to, data, limit = 16_777_216n) { const tx = createLegacyTx({ nonce: this.nonce.get(who.id), gasPrice: 10n**9n, gasLimit: limit, to, data }, { common: this.common, allowUnlimitedInitCodeSize: true }).sign(who.k); (this.pubs ??= new Map()).set(who.id, tx.getSenderPublicKey()); this.nonce.set(who.id, this.nonce.get(who.id)+1n);
    const block = createBlock({ header: { number: this.n, timestamp: this.t, gasLimit: 200_000_000n, baseFeePerGas: 7n } }, { common: this.common }); const r = await runTx(this.vm, { tx, block, skipHardForkValidation: true }); return { gas: Number(r.totalGasSpent), bytes: tx.serialize().length, err: r.execResult.exceptionError, ret: r.execResult.returnValue, to: r.createdAddress, tx, logs: r.execResult.logs }; }
  async deploy(name, args) { const r = await this.raw(this.god, undefined, cat(hexToBytes("0x"+ART[name].evm.bytecode.object), enc(args))); if (r.err) throw Error("deploy "+name+" "+r.err.error); (this.gas["создание "+name] ??= []).push(r); return r.to; }
  // send; tag is the name under which the cost is recorded
  async send(who, fn, args, tag = fn, c = "Work", to = this.work) { const r = await this.raw(who, to, this.way(fn, args, c, to));
    if (r.err) { const s = r.ret.length == 36 ? new TextDecoder().decode(r.ret.slice(4)).replace(/\0/g, "") : "сбой: "+r.err.error; const e = Error(s); e.revert = true; throw e; } (this.gas[tag] ??= []).push(r); return r; }
  data(fn, args, c) { const m = Object.entries(ART[c].evm.methodIdentifiers).find(([k]) => k.startsWith(fn+"(")); return cat(hexToBytes("0x"+m[1]), enc(args)); }
  async view(fn, args = [], c = "Work", to = this.work) { const block = createBlock({ header: { number: this.n, timestamp: this.t, gasLimit: 200_000_000n } }, { common: this.common }); const r = await this.vm.evm.runCall({ to, data: this.way(fn, args, c, to), gasLimit: 100_000_000n, block });
    await this.vm.evm.journal.cleanup(); this.vm.stateManager.originalStorageCache.clear(); if (r.execResult.exceptionError) throw Error("view "+fn); const b = r.execResult.returnValue, o = []; for (let i = 0; i < b.length; i += 32) o.push(big(b.slice(i, i+32))); return o; }
}
// a tree of fingerprints
const ZERO = new Uint8Array(32);
export function tree(who, vals, depth) { const a = w32(who); let L = new Array(1 << depth).fill(ZERO); vals.forEach((v, i) => { L[i] = keccak(cat(a, w32(i), w32(v))); }); const T = [L]; while (L.length > 1) { const M = new Array(L.length/2); for (let i = 0; i < M.length; i++) M[i] = keccak(cat(L[2*i], L[2*i+1])); T.push(L = M); } return { vals, T, root: big(L[0]), depth }; }
export function multi(t, I) { const P = []; let J = [...I]; for (let d = 0; d < t.depth; d++) { const M = []; for (let i = 0; i < J.length; i++) { if (!(J[i] & 1) && J[i+1] == J[i]+1) i++; else P.push(big(t.T[d][J[i]^1])); M.push(J[i] >> 1); } J = M; } return P; }
export function single(t, i) { const P = []; for (let d = 0; d < t.depth; d++) { P.push(big(t.T[d][i^1])); i >>= 1; } return P; }
