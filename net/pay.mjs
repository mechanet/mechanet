// §99: THE CUSTOMER'S SIDE of a video order. The same file works in the browser (the page takes it as /pay.js) and in the tests.
// The wallet belongs to the customer: the key stays in the browser or in a wallet program, every payment is signed here. The site only says which calls of the contract are needed and never holds anybody's money.
import { keccak_256 as keccak } from "../evm/node_modules/@noble/hashes/sha3.js"; import { secp256k1 } from "../evm/node_modules/@noble/curves/secp256k1.js";
const te = new TextEncoder(), sleep = ms => new Promise(k => setTimeout(k, ms)), Q = x => "0x"+BigInt(x).toString(16);
export const hex = b => "0x"+Array.from(b, x => x.toString(16).padStart(2, "0")).join(""), bytes = h => Uint8Array.from(h.replace(/^0x/, "").match(/../g) ?? [], x => parseInt(x, 16));
const cat = (...a) => { const r = new Uint8Array(a.reduce((s, x) => s+x.length, 0)); let i = 0; for (const x of a) { r.set(x, i); i += x.length; } return r; };
/// a number without zeros in front, as transactions want it
const num = v => { v = BigInt(v); if (!v) return new Uint8Array(); const s = v.toString(16); return bytes(s.length % 2 ? "0"+s : s); }, w32 = v => bytes(BigInt(v).toString(16).padStart(64, "0"));
const wrap = (o, b) => { if (b.length < 56) return cat([o+b.length], b); const n = num(b.length); return cat([o+55+n.length], n, b); }, rlp = x => Array.isArray(x) ? wrap(0xc0, cat(...x.map(rlp))) : x.length == 1 && x[0] < 128 ? x : wrap(0x80, x);
const addressOf = pub => hex(keccak(pub.subarray(1)).subarray(12)), sign = (h, k) => { const s = secp256k1.sign(h, k, { prehash: false, format: "recovered" }); return { rec: s[0], rs: s.slice(1) }; };
/// the usual signature of a text by a wallet: such a text can never pass for a transaction
const personal = text => { const b = te.encode(text); return keccak(cat(te.encode("\x19Ethereum Signed Message:\n"+b.length), b)); };
export const hello = (home, work, t) => `Sign in to ${home}\nThis is not a payment and gives no rights to your money.\nContract: ${work}\nTime: ${new Date(t).toISOString()}`;
/// whose signature it is; null if it is not a signature
export function signer(text, sig) { try { const b = bytes(sig), v = b[64] >= 27 ? b[64]-27 : b[64]; return b.length == 65 && v < 2 ? addressOf(secp256k1.Point.fromBytes(secp256k1.recoverPublicKey(cat([v], b.subarray(0, 64)), personal(text), { prehash: false })).toBytes(false)) : null; } catch { return null; } }

/// everything a customer ever signs. The site cannot ask for anything else
export const CALLS = { approve: "approve(address,uint256)", pay: "pay(uint256,uint256,uint256,bytes)", order: "order(address,uint32,uint32,address,bytes32,uint16,uint64,uint32,uint8,uint8,uint32,uint32)", accept: "accept(uint256)", part: "part(uint256,uint256[])", cancel: "cancel(uint256)", complain: "complain(uint256,uint16,uint16)", nofiles: "nofiles(uint256)", withdraw: "withdraw()" };
/// §127: what the owner of a lost working wallet signs. The page itself makes these, the site has no part in it
const SAFE = { leave: "leave(address)", send: "send(address)", withdraw: "withdraw()" };
const code = (sig, args = []) => hex(cat(keccak(te.encode(sig)).subarray(0, 4), ...(Array.isArray(args.at(-1)) ? [...args.slice(0, -1), args.length*32, args.at(-1).length, ...args.at(-1)] : args).map(w32)));
const ORDERED = hex(keccak(te.encode("Ordered(uint256,uint32,address,address)")));
/// §144: two ways to pay. With coins: the permission for the main contract, then the order. With dollars: the permission for the till, which buys exactly the needed coins and makes the order in the same transaction: pay = [coins, most dollars, until, ...the order].
/// a call of the till: buy so many coins, not dearer than max, not later than end, and send the ready order (bytes) to the network's contract
export const till = (coins, max, end, order) => { const inner = bytes(order), pad = new Uint8Array(Math.ceil(inner.length/32)*32); pad.set(inner); return hex(cat(bytes(code(CALLS.pay)), ...[coins, max, end, 128, inner.length].map(w32), pad)); };
/// me - the wallet that signs: an order for somebody else is refused, because refunds go to the one it is made for
export function encode({ to, fn, args }, net, me) { const no = x => { if (x) throw new Bad("no"); }, owner = o => no(BigInt(o[0]) != 0n && BigInt(o[0]) != BigInt(me ?? -1)); no(!Object.hasOwn(CALLS, fn)); if (fn == "approve") { const who = { usd: net.till, coin: net.work }[to]; no(!who || BigInt(args[0]) != BigInt(who)); return { to: net[to], data: code(CALLS.approve, args) }; }
  if (fn == "pay") { no(to != "till"); const [coins, max, end, ...o] = args; owner(o); no(BigInt(o[0]) == 0n); return { to: net.till, data: till(coins, max, end, code(CALLS.order, o)) }; }
  no(to != "work"); if (fn == "order") owner(args); return { to: net.work, data: code(CALLS[fn], args) }; }
export class Bad extends Error { constructor(e, args = {}, revert = false) { super(e); this.e = e; this.args = args; this.revert = revert; } }

/// a wallet made by the page: for play money. auto: no human has to confirm anything
export class Own { constructor(k) { this.k = typeof k == "string" ? bytes(k) : k; if (!secp256k1.utils.isValidSecretKey(this.k)) throw new Bad("badkey"); this.a = addressOf(secp256k1.getPublicKey(this.k, false)); this.auto = true; this.next = 0n; }
  static make() { return new Own(secp256k1.utils.randomSecretKey()); } get key() { return hex(this.k).slice(2); }
  async sign(text) { const { rec, rs } = sign(personal(text), this.k); return hex(cat(rs, [27+rec])); }
  tx({ to, data }, { nonce, price, gas, chain }) { const L = [num(nonce), num(price), num(gas), bytes(to), num(0), bytes(data)], { rec, rs } = sign(keccak(rlp([...L, num(chain), num(0), num(0)])), this.k); return rlp([...L, num(BigInt(chain)*2n+35n+BigInt(rec)), num(hex(rs.subarray(0, 32))), num(hex(rs.subarray(32)))]); }
  async send(c, gas, net, ask) { const price = await ask("eth_gasPrice"); for (let i = 0; ; i++) { const have = BigInt(await ask("eth_getTransactionCount", this.a, "pending")), nonce = have > this.next ? have : this.next, raw = this.tx(c, { nonce, price, gas, chain: net.chain }), h = hex(keccak(raw)); try { await ask("eth_sendRawTransaction", hex(raw)); } catch (e) { if (/nonce too low/.test(e.why) && i < 5) { if (!await ask("eth_getTransactionReceipt", h)) { await sleep(800); continue; } } else if (/underpriced/.test(e.why) && i < 12) { await sleep(1500); continue; } /* the worker with the same wallet has just taken this number */ else if (!/already known/.test(e.why)) throw e; } this.next = nonce+1n; return { h, raw: hex(raw) }; } } }

const NETS = { 84532: { chainName: "Base Sepolia", rpcUrls: ["https://sepolia.base.org"], blockExplorerUrls: ["https://sepolia.basescan.org"] }, 8453: { chainName: "Base", rpcUrls: ["https://mainnet.base.org"], blockExplorerUrls: ["https://basescan.org"] } }, coin = { name: "Ether", symbol: "ETH", decimals: 18 };
/// a wallet program inside the browser: the person sees and confirms every payment there
export class Outer { constructor(p, a) { this.p = p; this.a = a.toLowerCase(); this.auto = false; }
  static fits = net => !net.trial && !!NETS[net.chain]; // never on the home trial: it borrows the number of a real network
  static async open(p) { const [a] = await Outer.ask(p, "eth_requestAccounts"); if (!a) throw new Bad("denied"); return new Outer(p, a); }
  static async ask(p, method, ...params) { try { return await p.request({ method, params }); } catch (e) { const c = e?.code ?? e?.data?.originalError?.code; if (c == 4001) throw new Bad("denied"); if (/insufficient funds/i.test(e?.message)) throw new Bad("nofuel"); throw Object.assign(new Bad("wallet", { x: String(e?.message ?? e).slice(0, 120) }), { code: c }); } }
  sign(text) { return Outer.ask(this.p, "personal_sign", hex(te.encode(text)), this.a); }
  async send(c, gas, net) { const id = Q(net.chain), on = async () => BigInt(await Outer.ask(this.p, "eth_chainId")) == BigInt(net.chain); if (!await on()) { await Outer.ask(this.p, "wallet_switchEthereumChain", { chainId: id }).catch(e => { if (e.code != 4902) throw e; return Outer.ask(this.p, "wallet_addEthereumChain", { chainId: id, nativeCurrency: coin, ...NETS[net.chain] }); }); if (!await on()) throw new Bad("wrongnet"); }
    return { h: await Outer.ask(this.p, "eth_sendTransaction", { from: this.a, to: c.to, data: c.data, gas: Q(gas) }) }; } }

/// one customer at one site. base: the address of the site, empty inside its own page. step(kind, i, n) is told what is going on
export class Visitor { constructor(wallet, { base = "", home = "", known = null, step = () => {} } = {}) { Object.assign(this, { wallet, base, step, known, home: home || base || location.origin, line: Promise.resolve(), S: null, busy: 0 }); }
  async http(path, o = {}) { let r; try { r = await fetch(this.base+path, { method: "POST", ...o, headers: { "x-net": "1", ...(this.cookie && { cookie: this.cookie }), ...o.headers } }); } catch { throw new Bad("offline"); } const c = this.base && r.headers.get("set-cookie"); if (c) this.cookie = c.split(";")[0]; const j = await r.json().catch(() => null); if (!r.ok || !j) throw Object.assign(new Bad(j?.e ?? "offline", j?.args), { error: j?.error }); return j; }
  post(path, q = {}) { return this.http(path, { body: JSON.stringify(q) }); }
  /// a question to the blockchain, through the site
  ask = async (method, ...params) => { for (let i = 0; ; i++) { const x = await this.post("/rpc", { method, params }); if (!x.no) return x.r; const e = new Bad(x.revert ? ["early", "no", "money"].includes(x.no) ? x.no : "contract" : /insufficient funds|no fuel/.test(x.no) ? "nofuel" : "chain", { x: x.no.slice(0, 120) }, x.revert); e.why = x.no; throw e; } };
  async enter() { const t = Date.now(), text = hello(this.home, this.S.net.work, t); await this.post("/hello", { a: this.wallet.a, home: this.home, t, sig: await this.wallet.sign(text) }); }
  async look() { const S = await this.http("/state", { method: "GET" }); if (this.known && Object.entries(this.known).some(([k, a]) => String(S.net?.[k]).toLowerCase() != a.toLowerCase())) throw new Bad("othernet"); return this.S = S; }
  /// what the page shows. A play wallet signs in and takes its money out of the contract by itself
  async come() { await this.look(); if (this.wallet?.auto && !this.inside) { await this.enter(); await this.look(); } }
  async state() { await this.come(); if (!this.wallet?.auto) return this.S; if (this.S.cash && !this.busy) { await this.act("take").catch(e => { if (!e.revert) throw e; }); await this.look(); } return this.S; }
  get inside() { return !!this.wallet && this.S?.me == this.wallet.a; }
  call(c) { return this.push(encode(c, this.S.net, this.wallet.a), c.fn == "pay" ? 0 : 3); }
  async push(x, tries = 3) { const { net } = this.S; for (let i = 0; ; i++) try { const est = BigInt(await this.ask("eth_estimateGas", { from: this.wallet.a, ...x })), { h, raw } = await this.wallet.send(x, est*3n/2n+50_000n, net, this.ask);
      for (let k = 1; k < 400; k++) { const r = await this.ask("eth_getTransactionReceipt", h); if (r) { if (r.status != "0x1") throw new Bad("no", {}, true); return r; } if (raw && k % 40 == 0) await this.ask("eth_sendRawTransaction", raw).catch(() => {}); await sleep(500); } throw new Bad("lost");
    } catch (e) { if (!e.revert || net.trial || i >= tries) throw e; await sleep(2500); } }      // a refusal changes nothing and may come from a machine that has not seen our previous transaction yet
  /// something the customer has pressed: the site prepares the calls, the wallet signs them one after another. Returns the number of a new order
  act(name, q = {}) { const go = async () => { this.busy++; try { if (!this.inside) await this.come(); let r, o, most, paying; /* the pool sells at the price of this second: if others have just bought and it has moved, the site is asked for new calls, but never for more than 5 % above the first price */ for (let again = 0; ; again++) try { r = await this.post("/"+name, q); const L = r.calls ?? [], t = L.find(c => c.fn == "pay"); if (t) { const top = BigInt(t.args[1]); most ??= top*105n/100n; if (top > most) throw new Bad("price"); }
        for (const [i, c] of L.entries()) { paying = c.fn == "pay"; this.step(this.wallet.auto ? "write" : "confirm", i+1, L.length); const x = await this.call(c), l = ["order", "pay"].includes(c.fn) && x.logs.find(l => l.topics[0] == ORDERED && l.address.toLowerCase() == this.S.net.work); if (l) o = Number(BigInt(l.data.slice(0, 66))); } break; } catch (e) { if (!e.revert || !paying || again >= 3) throw e; await sleep(2500); }
      if (o != null) for (let i = 0; !(await this.look()).orders.some(x => x.id == o); i++) { if (i > 120) throw new Bad("slow"); await sleep(500); } return { ...r, order: o ?? r.order }; } finally { this.busy--; this.step(""); } }; const p = this.line.then(go); this.line = p.catch(() => {}); return p; }
  /// a picture or an archive; in the browser an ordinary link does it
  file(path) { return fetch(this.base+path, { headers: { cookie: this.cookie } }); }
  scene(name, body) { return this.http("/scene", { body, headers: { "x-name": encodeURIComponent(name) } }); } }

/// §127: THE DEPOSIT OF A LOST WORKER. The computer with the program is gone; its owner has the personal wallet that was fixed in the contract. v - a Visitor with that wallet, who - the address of the lost program
const WAIT = 14*86400;
export class Lost { constructor(v, who) { this.v = v; this.who = String(who).trim().toLowerCase(); if (!/^0x[0-9a-f]{40}$/.test(this.who)) throw new Bad("badaddr"); }
  async view(to, sig, args = []) { let r; try { r = await this.v.ask("eth_call", { to, data: code(sig, args) }, "latest"); } catch (e) { if (e.revert) throw new Bad("oldnet"); throw e; } return (r.slice(2).match(/.{64}/g) ?? []).map(x => BigInt("0x"+x)); }
  /// parts: the deposit, at most one line: st - in (at work), wait (asked, until), busy (the time has come, but a check is not over), take, out. calls - everything that can be done right now
  async look() { const { v, who } = this, { net } = v.S, me = v.wallet.a, home = await this.view(net.hub, "home(address)", [who]); if (!home.length) throw new Bad("oldnet"); if (home[0] != BigInt(me)) throw new Bad(home[0] == BigInt(who) ? "notfixed" : "notyours"); const now = Number((await v.ask("eth_getBlockByNumber", "latest", false)).timestamp), parts = [], calls = [], ask = [], after = [], add = (L, to, fn, args = []) => L.push({ to, fn, data: code(SAFE[fn], args) }); let cash = 0n;
    { const name = "work", to = net.work; let mine = (await this.view(to, "cash(address)", [me]))[0]; const his = who == me ? 0n : (await this.view(to, "cash(address)", [who]))[0]; { const m = await this.view(to, "men(address)", [who]), [dep, since, left] = m, busy = m[3] > 0n || m[4] > 0n || (await this.view(to, "small(address)", [who]))[2] > 0n, out = m[7], until = Number(left)+WAIT;
          if (since && !out) { const st = !left ? "in" : now < until ? "wait" : busy ? "busy" : "take"; parts.push({ name, dep, st, until }); if (st == "in") add(ask, to, "leave", [who]); if (st == "take") { add(calls, to, "leave", [who]); mine += dep; } } }
        if (his) add(calls, to, "send", [who]); if (mine) add(calls, to, "withdraw"); cash += mine+his; }
    return this.S = { parts, ask, calls, cash, now }; }
  /// signs one after another; what has gone through stays done, so after a refusal it is enough to press again
  async go(L) { const { v } = this; v.busy++; try { for (const [i, c] of L.entries()) { v.step(v.wallet.auto ? "write" : "confirm", i+1, L.length); await v.push({ to: c.to, data: c.data }); } } finally { v.busy--; v.step(""); } return this.look(); } }
