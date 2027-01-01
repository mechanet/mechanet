// §144: DOLLARS INTO COINS. People see prices in dollars, the contract knows only coins. The rate is read from the network's own Uniswap pool; nobody is asked for it, no outside service is needed.
// Two rules protect the worker from a price that somebody has pushed up for an hour: the lower of "now" and the median of 72 hours is used, and new orders of one hour are at most 0.3 % of what is in the pool.
import { keep, recall } from "./util.mjs"; const HOUR = 3600, KEEP = 72, PART = .003, FEE = .003;
export class Rate {
  /// file - where the hourly prices are kept; without it they live only in memory
  constructor(R, file = "") { Object.assign(this, { R, file, L: [], sold: [], at: 0 }, file && recall(file, {})); }
  /// p - dollars for a coin now, v - how many dollars the pool behaves as if it held. Asked at most once in ten seconds, unless somebody is about to pay
  async look(fresh = false) { if (!fresh && this.v && Date.now()-this.at < 10_000) return this; const { R } = this, to = R.net.pool, ask = async data => BigInt((await R.rpc("eth_call", { to, data }, "latest")).slice(0, 66)), [q, l] = await Promise.all([ask("0x3850c7bd"), ask("0x1a686502")]); this.root = Number(q)/2**96; this.l = Number(l); if (!(this.root > 0 && this.l > 0)) throw Error("the pool is not open"); this.p = this.root**2; this.v = this.l*this.root/1e6; this.at = Date.now(); const h = Math.floor(R.t/HOUR); if (h && this.L.at(-1)?.[0] !== h) { this.L.push([h, this.p]); this.L = this.L.filter(x => x[0] > h-KEEP); this.save(); } return this; }
  save() { if (this.file) keep(this.file, { L: this.L, sold: this.sold }); }
  /// the median of the last 72 hours
  get usual() { const s = this.L.map(x => x[1]).sort((a, b) => a-b), n = s.length; return n ? n % 2 ? s[n >> 1] : (s[n/2-1]+s[n/2])/2 : this.p; }
  /// the price an order is counted by
  get safe() { return Math.min(this.p, this.usual); }
  /// dollars (a number) -> coins in their smallest parts, rounded up
  coins(x) { return BigInt(Math.ceil(x/this.safe*1e6)); }
  /// coins in their smallest parts -> dollars at the present price
  usd(c) { return Number(c)/1e6*this.p; }
  /// what buying exactly so many coins costs now, in the smallest parts of a dollar: the purchase itself moves the price, and the pool takes 0.3 %. Infinity - the pool does not have so many
  cost(c) { const r = 1/this.root-Number(c)/this.l; return r > 0 ? BigInt(Math.ceil(this.l*(1/r-this.root)/(1-FEE)))+1n : null; }
  /// how many dollars of new orders the network can take now, and when there will be more, in seconds
  room() { const t = this.R.t, L = this.sold = this.sold.filter(x => t-x[0] < HOUR); return { left: Math.max(0, this.v*PART-L.reduce((s, x) => s+x[1], 0)), most: this.v*PART, wait: L.length ? HOUR-(t-L[0][0]) : 0 }; }
  took(x) { this.sold.push([this.R.t, x]); this.save(); }
}
