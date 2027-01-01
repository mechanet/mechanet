// §107: WORKERS WITHOUT MONEY. A site gives a newcomer a pass, the contract lets them in as a guest: only the orders of this site, one thing at a time, everything is checked, the pay becomes the deposit.
// Wallets cost nothing, so a crowd of empty ones can come. The contract keeps them away from checking and judging, and here is the rest: a trial task, places by lot, how many at once, one a day from one address of the internet, no more passes for those who let us down.
import { randomInt } from "crypto"; import { Worker, isMainThread, parentPort, workerData } from "worker_threads"; import { bytes, cat, keccak, secp256k1, w32, big } from "./codec.mjs";
/// from what deposit on a person is an ordinary worker, is written in the rule of the kind of work (Remote.least). A guest may owe a tenth of it on top
export const TRY = 10n;
const WORD = new Uint8Array(32); WORD.set(new TextEncoder().encode("guest"));
/// [v, r, s]: n - how many passes this worker has already used
export const pass = (k, at, chain, who, job, n) => { const s = secp256k1.sign(keccak(cat(w32(big(bytes(at))), w32(chain), WORD, w32(who), w32(job), w32(n))), k, { prehash: false, format: "recovered" }); return [27+s[0], big(s.slice(1, 33)), big(s.slice(33))]; };
/// the short form for Work: r and vs
export const short = ([v, r, s]) => [r, BigInt(v-27) << 255n | s];
/// §108: how many places: as many as there is work for, so that a deposit is whole in about TERM days. day - how much work there is a day, need - how much of it one guest needs for the deposit. Guests get a fifth of the work
export const SHARE = .2, TERM = 14, places = (day, need, least = 3, most = 60) => Math.max(Math.min(least, most), Math.min(most, Math.floor(day*SHARE*TERM/need)));
/// in how many days a guest will have the deposit when there are n of them; null - there is no work yet
export const term = (day, need, n) => day > 0 ? Math.max(1, Math.round(need*Math.max(1, n)/(day*SHARE))) : null;

/// §108: the trial: a newcomer first computes something of ours, everyone has their own. Wallets and addresses are cheap, computing is not. A passed trial is a ticket for a day; free places are given by lot among the tickets, so a crowd has no more chances than the computers it has
const DAY = 864e5;
export class Door {
  /// L - the notes { wallet: { first, t, n, bad, on, test, ok, seen, win } } the site keeps with its other notes; day - new people a day, room - how many guests at once, bad - after how many failures there are no more passes; again - the pause after a failure
  /// calm - so many trials a day are ordinary: above that the trial grows, at most `long` times; every - how often lots are drawn; here - whoever has not asked for so long is not in the queue
  constructor(L, { day = 50, room = 3, bad = 3, again = 600_000, calm = 25, long = 30, every = 600_000, here = 900_000 } = {}) { Object.assign(this, { L, day, room, bad, again, calm, long, every, here, ips: new Map(), drawn: 0 }); }
  all(f) { return Object.values(this.L).filter(f); }
  get size() { return this.all(g => g.on).length; }
  ticket(g, now) { return !g.on && g.ok && now-g.ok < DAY && now-g.seen < this.here; }
  /// how many people are waiting for a place
  queue(now = Date.now()) { return this.all(g => this.ticket(g, now) && !(g.win > now)).length; }
  /// how many times longer than usual the trial is now
  long_(now = Date.now()) { return Math.max(1, Math.min(this.long, Math.ceil(this.all(g => g.test && now-g.test.t < DAY).length/this.calm))); }
  /// somebody asks for a pass. "in" - give it; "trial" - the trial comes first; "queue" - wait for the lot; "wait" - too early after a failure; "failed" - come back in some days; "full" - this address of the internet has had its trial today
  ask(id, ip, now = Date.now()) { const g = this.L[id] ??= { first: now, t: 0, n: 0, bad: 0 }; g.seen = now; /* §200: a failure is forgotten in a week: a mistake in our own program must not shut anybody out for ever */ while (g.bad > 0 && now-g.t > 7*DAY) { g.bad--; g.t += 7*DAY; } if (g.bad >= this.bad) return "failed"; if (g.on) return now-g.t < 5000 ? "wait" : "in"; if (g.win > now) return "in"; if (g.bad && now-g.t < this.again*g.bad) return "wait";
    if (this.ticket(g, now)) { this.draw(now); return g.win > now ? "in" : "queue"; }
    if (!g.test || now-g.test.t > DAY) { const d = Math.floor(now/DAY), x = ip && this.ips.get(ip); if (x && x.d == d && x.id != id) return "full"; if (this.ips.size > 20_000) this.ips.clear(); if (ip) this.ips.set(ip, { d, id }); g.test = { t: now, long: this.long_(now), seed: null }; } return "trial"; }
  /// free places are given by lot among those who are waiting now. The winner has a quarter of an hour to come in
  draw(now) { if (now-this.drawn < this.every) return; this.drawn = now; const d = Math.floor(now/DAY), held = this.all(g => g.win > now && !g.on).length, W = this.all(g => this.ticket(g, now) && !(g.win > now) && !(g.bad && now-g.t < this.again*g.bad)); let free = Math.min(this.room-this.size-held, this.day-held-this.all(g => g.came === d).length); for (; free > 0 && W.length; free--) W.splice(randomInt(W.length), 1)[0].win = now+900_000; }
  /// §156: a play network: the first n people who have passed the trial get a whole deposit of play money at once. Only people with a whole deposit may check others, so without them the first order would never be finished
  first(id, n, now = Date.now()) { const g = this.L[id]; if (!g || !this.ticket(g, now) || g.gift || this.all(x => x.gift).length >= n) return false; Object.assign(g, { gift: now, seen: now }); return true; }
  /// the task itself is forgotten at once: the same answer must not give a second ticket
  passed(id, now = Date.now()) { const g = this.L[id]; if (g) { g.ok = now; g.test = { t: g.test.t, long: g.test.long }; } }
  came(id, now = Date.now()) { const g = this.L[id]; if (!g.on) g.came = Math.floor(now/DAY); Object.assign(g, { t: now, n: g.n+1, on: true, win: 0, ok: 0 }); for (const [k, x] of Object.entries(this.L)) if (!x.on && !x.gift && now-Math.max(x.t, x.seen ?? 0) > (x.n || x.bad ? 90 : 2)*DAY) delete this.L[k]; }
  /// did not begin, was too slow, or gave a wrong answer; also a wrong trial
  failed(id, now = Date.now()) { const g = this.L[id]; if (g) Object.assign(g, { t: now, bad: g.bad+1, on: false, ok: 0, win: 0, test: g.test && { t: 0, long: g.test.long } }); }
  /// §166: may the site give a little more ETH for the fees? To those who have come in and are still collecting their deposit; play: also to the first people of a play network, who got a whole deposit at once. Once in 20 hours; three times in a row without any accepted work (dep - the deposit, it grows only from work) and no more; most - for all together in a day. An empty wallet that only collects gifts gets four drops at most
  refuel(id, dep, most, play, now = Date.now()) { const g = this.L[id]; if (!g || !(g.on || play && g.gift)) return false; const d = Math.floor(now/DAY), f = g.f ?? { t: 0, n: 0, dep: "0" }; if (now-f.t < 20*3600_000) return false; if (this.spill?.d != d) this.spill = { d, n: 0 }; if (this.spill.n >= most) return false; const n = dep > BigInt(f.dep) ? 0 : f.n; if (n >= 3) return false; g.f = { t: now, n: n+1, dep: String(dep) }; this.spill.n++; return true; }
  /// has a whole deposit now, or has left
  done(id) { const g = this.L[id]; if (g) g.on = false; }
}

/// §166: every five minutes the site looks at its newcomers: whoever is running out of ETH gets a drop, within the limits of refuel()
export async function helpAll(door, { R, play, most, least, drop, give, say }) { const size = drop(BigInt(await R.rpc("eth_gasPrice")), least); let n = 0; for (const [id, g] of Object.entries(door.L)) if (g.on || play && g.gift) { const x = BigInt(id), a = "0x"+x.toString(16).padStart(40, "0"); if (BigInt(await R.rpc("eth_getBalance", a, "latest")) >= size/2n) continue; const w = await R.get("men", x); if (w.out || w.left || !w.since || !door.refuel(id, w.dep, most, play)) continue; await give(a, size); n++; say(`ETH for the fees is added to ${a}`); } return n; }

/// the gift itself, one after another: play coins from the site to the newcomer. If it fails, the newcomer asks again
export const gifts = (R, me, say) => { let line = Promise.resolve(); if (!R.net.trial && !R.net.play) return null; return (g, id, coins) => { const to = "0x"+id.toString(16).padStart(40, "0"), have = async () => (await R.view("balanceOf", [me.id], "Coin"))[0]; line = line.then(async () => { if (R.net.trial) await R.grant({ a: to }, Number(coins)/1e6); else { if (await have() < coins) { await R.grant(me, Number(coins)/1e6); await R.until(async () => await have() >= coins, "the coins for a newcomer"); } await R.send(me, "transfer", [to, coins], "Coin"); } say(`a play deposit for ${to}: ${Number(coins)/1e6} coins`); }).catch(e => { g.gift = 0; say("a play deposit: "+e.message); }); return line; }; };

/// the trial for the processor: ROWS numbers for every unit of length, each depends on the site's secret for this wallet; the site computes a few of them again
export const ROWS = 400, row = (seed, i) => { let a = Number(BigInt(seed) & 0xffffffffn) ^ Math.imul(i+1, 0x9E3779B1), b = Number(BigInt(seed) >> 32n & 0xffffffffn) | 1; for (let k = 0; k < 6e7; k++) { a = Math.imul(a ^ a >>> 15, b); b = b+0x6D2B79F5 | 1; } return (a ^ a >>> 13) >>> 0; };
export const grind = (seed, L, fast = 0) => new Promise((ok, no) => { const w = new Worker(new URL(import.meta.url), { workerData: { trial: String(seed), L, fast } }); w.on("message", ok); w.on("error", no); });
if (!isMainThread && workerData?.trial) { const { trial, L, fast } = workerData; parentPort.postMessage(L.map(i => fast ? (Number(BigInt(trial) & 0xffffffn)*31+i*7919) >>> 0 : row(trial, i))); }
