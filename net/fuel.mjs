// §166: MONEY FOR THE FEES. Every action of a worker costs a little ETH: take a batch, hand it in, say that the program is alive. The site gives a newcomer the first drops; later the program changes a few of the coins it has earned.
// The exchange goes through the official router of Uniswap: our coin -> dollars -> ETH. We have no contract of our own for this, and the router is allowed to take exactly the coins of one exchange, never more.
import { bytes, cat, enc, hex, keccak, w32, words } from "./codec.mjs";
/// the same program at both addresses: Base Sepolia, Base. The address belongs to the program and not to the card of the network: a stranger who has taken the site cannot point at a router of theirs
export const ROUTERS = ["0x94cc0aac535ccdb3c01d6787d6413c739ae12bc4", "0x2626664c2603336e57b271c5c0b26f421741e481"], WETH = 0x4200000000000000000000000000000000000006n, COIN_FEE = 3000, ETH_FEE = 500;
/// gas: a day of work (30 signs of life and about 8 batches), what is always kept for handing in what has been taken, and an exchange itself (a permission and two pools)
export const GAS = { day: 3_500_000n, keep: 1_000_000n, swap: 400_000n }, WEEK = 7, FULL = 21, MOST = 1.5;
/// a site pushes the draws, signs receipts and helps newcomers: about 40 million gas a day. One exchange a day, not more than $5
export const SITE = { day: 40_000_000n, most: 5 };
const sel = s => keccak(new TextEncoder().encode(s)).subarray(0, 4), fee = x => w32(x).subarray(29), who = x => w32(x).subarray(12);
/// a list of calls, each a piece of bytes of its own length
const list = L => { const T = L.map(x => cat(w32(x.length), x, new Uint8Array((32-x.length%32)%32))); let o = 32*L.length; return cat(w32(32), w32(L.length), ...T.map(t => { const p = w32(o); o += t.length; return p; }), ...T); };
export const route = net => cat(who(BigInt(net.coin)), fee(COIN_FEE), who(BigInt(net.usd)), fee(ETH_FEE), who(WETH));
const input = (net, to, x, min) => cat(sel("exactInput((bytes,address,uint256,uint256))"), w32(32), enc([{ b: route(net) }, to, x, min]));
/// the router keeps the wrapped ETH for a moment (address 2 means "the router itself"), unwraps it and sends ordinary ETH
export const exchange = (net, to, x, min) => cat(sel("multicall(bytes[])"), list([input(net, 2n, x, min), cat(sel("unwrapWETH9(uint256,address)"), w32(min), w32(to))]));

export class Fuel {
  constructor(R, me, day = GAS.day) { Object.assign(this, { R, me, day, b: null, g: 0n, at: 0, next: 0, dry: false }); }
  /// b - how much ETH there is, g - the price of gas. dry: only the reserve for the work already taken is left; it ends when there is twice as much again
  async look(fresh) { if (!fresh && Date.now()-this.at < (this.R.net.trial ? 2000 : 300_000)) return this; const [b, g] = await Promise.all([this.R.rpc("eth_getBalance", this.me.a, "latest"), this.R.rpc("eth_gasPrice")]); this.b = BigInt(b); this.g = BigInt(g)*12n/10n; this.at = Date.now(); this.dry = this.b < GAS.keep*this.g*(this.dry ? 2n : 1n); return this; }
  /// for how many days of work it will be enough
  get days() { return this.b == null || !this.g ? null : Number(this.b*100n/(this.day*this.g))/100; }
  get low() { return this.b != null && this.b < BigInt(WEEK)*this.day*this.g; }
  async router() { if (this.to === undefined) { let to = null; for (const a of ROUTERS) if ((await this.R.rpc("eth_getCode", a, "latest")).length > 2) { to = a; break; } this.to = to; } return this.to; }
  /// have - the coins in the wallet, most - the upper limit of one exchange. Not more than half of the coins, up to three weeks of work, and never for a sum that the fee would eat. Returns { coins, wei } or null
  async refill(have, most) {
    const { R, me } = this, now = Date.now(), later = ms => { this.next = now+(R.net.trial ? 3000 : ms); return null; }; if (now < this.next) return null; const to = await this.router(); if (!to) return later(86400_000);
    await this.look(true); if (!this.low) return null; const want = BigInt(FULL)*this.day*this.g-this.b, least = 5n*GAS.swap*this.g; let x = have/2n < most ? have/2n : most; if (x <= 0n || this.b < GAS.swap*this.g) return later(3600_000);
    try { const allowed = async () => (await R.view("allowance", [me.id, BigInt(to)], "Coin"))[0], allow = async n => { await R.send(me, "approve", [BigInt(to), n], "Coin"); await R.until(async () => await allowed() == n, "the permission for the exchange"); };
      if (await allowed() != x) await allow(x); const ask = async x => words(bytes(await R.rpc("eth_call", { from: me.a, to, data: hex(input(R.net, me.id, x, 0n)) }, "latest")))[0]; let y = await ask(x);
      if (y > want) { x = x*want/y+1n; y = await ask(x); } if (y < least) { await allow(0n); return later(6*3600_000); }
      const was = this.b; await R.tx(me, { to, data: hex(exchange(R.net, me.id, x, y*97n/100n)) }); if (await allowed()) await allow(0n); await R.until(async () => (await this.look(true)).b > was, "the ETH of the exchange"); return { coins: x, wei: y }; } catch (e) { if (!e.revert) throw e; later(6*3600_000); throw e; } }
}

/// how much ETH the site gives at once: five million gas, about five days of waiting or a dozen batches. least and the upper limit do not let a jump of the price empty the site
export const drop = (price, least) => { const x = 5_000_000n*BigInt(price), a = BigInt(least); return x < a ? a : x > 5n*a ? 5n*a : x; };
