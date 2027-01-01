// What a program needs to talk to the Work.sol contract without a compiler or a virtual machine: encoding, field names, fingerprints, the comparison of answers, the site's receipt.
import { keccak_256 as keccak } from "../evm/node_modules/@noble/hashes/sha3.js"; import { secp256k1 } from "../evm/node_modules/@noble/curves/secp256k1.js"; import fs from "fs"; export { alike, unpack } from "../evm/rules.mjs";
export { keccak, secp256k1 }; export const D = 1_000_000n, KEY = 65536;
export const w32 = x => { const b = new Uint8Array(32); let v = BigInt(x); for (let i = 31; v > 0n; i--) { b[i] = Number(v & 255n); v >>= 8n; } return b; };
export const cat = (...a) => { const r = new Uint8Array(a.reduce((s, x) => s+x.length, 0)); let i = 0; for (const x of a) { r.set(x, i); i += x.length; } return r; };
export const big = b => b.length ? BigInt("0x"+Buffer.from(b).toString("hex")) : 0n, hex = b => "0x"+Buffer.from(b).toString("hex"), bytes = h => new Uint8Array(Buffer.from(h.replace(/^0x/, ""), "hex")), addr = id => "0x"+BigInt(id).toString(16).padStart(40, "0");
// a number; an array of 32 numbers is static (uint256[32]); { d: [...] } is dynamic; { b: bytes }; a string
const stat = x => Array.isArray(x) ? cat(...x.map(w32)) : w32(x);
function tail(x) { if (x.b) { const p = new Uint8Array(Math.ceil(x.b.length/32)*32); p.set(x.b); return cat(w32(x.b.length), p); } if (x.d.length && x.d[0].d) { const b = x.d.map(tail); let o = 32*b.length; const h = b.map(q => { const r = w32(o); o += q.length; return r; }); return cat(w32(x.d.length), ...h, ...b); } return cat(w32(x.d.length), ...x.d.map(stat)); }
/// an address written as text (0x and 40 digits) is an address, not a text: otherwise coins would go to nobody
export function enc(args) { args = args.map(a => typeof a != "string" ? a : /^0x[0-9a-f]{40}$/i.test(a) ? BigInt(a) : { b: new TextEncoder().encode(a) }); const head = args.map(a => a?.d || a?.b ? null : stat(a)); let o = head.reduce((s, h) => s+(h ? h.length : 32), 0); const T = []; return cat(...args.map((a, i) => { if (head[i]) return head[i]; const t = tail(a), h = w32(o); o += t.length; T.push(t); return h; }), ...T); }
/// selectors of the functions, made from the compiled contracts by abi.mjs
export const ABI = JSON.parse(fs.readFileSync(new URL("abi.json", import.meta.url))); ABI.Door = ABI.Bits; const COMMON = new Set(["cash", "men", "small", "sites", "guests", "books", "skill", "crowd", "place", "signer", "coin", "hub", "kinds", "own"].flatMap(f => Object.keys(ABI.Bits).filter(k => k.startsWith(f+"(") && k in ABI.Work)));
/// §145: "Bits" is not a separate contract but a door in the main one: what only small pieces have goes through "pieces", people and money are common
export const data = (fn, args = [], c = "Work") => { const m = Object.entries(ABI[c]).find(([k]) => k.startsWith(fn+"(")); if (c == "Bits") return m && !COMMON.has(m[0]) ? data("pieces", [{ b: data(fn, args, "Door") }]) : data(fn, args); if (!m) throw Error("no function "+fn); return cat(bytes(m[1]), enc(args)); };
const T = { packets: "ex st at cnt redo late tried root checker id dl going none", cases: "o k kind level st at cnt place roots shown src round tries must quiet seed side dl yes", orders: "who price n st job site at cnt done dS dP file size ready end dur open cash bail tried spare asked silent begun rule", men: "dep since left owe busy miss on out off", sites: "dep lock left", papers: "root shown" };
const WIDE = new Set(["ex", "root", "checker", "seed", "side", "who", "site", "file", "dep", "lock", "cash", "bail", "spare", "price", "shown", "rule"]);
export const row = (t, r) => Object.fromEntries(T[t].split(" ").map((k, i) => [k, WIDE.has(k) && !(t == "cases" && k == "shown") ? r[i] : Number(r[i])]));
/// the same for small pieces. men and sites are common; small - what a person has only here
const B = { orders: "who price n site used end open shut freed bad tried job wait file closed", reports: "who st late cnt crowd site dl at checker o k job sum root lines seed h c ac", cases: "kind st level tries roots shown at crowd dl o k rep who side aw as_" }, WB = new Set("dep lock who price site file checker sum root lines seed h c ac side aw as_".split(" "));
export const small = r => ({ strike: Number(r[0]), seq: Number(r[1]), open: Number(r[2]) }), rowB = (t, r) => !B[t] ? row(t, r) : Object.fromEntries(B[t].split(" ").map((k, i) => [k, WB.has(k) ? r[i] : Number(r[i])]));
export const topic = s => hex(keccak(new TextEncoder().encode(s))), EVENTS = { drawn: topic("Drawn(uint256,address)"), judges: topic("Judges(uint256,address[])"), refused: topic("Refused(uint256,uint256,bytes32,string)"), out: topic("Out(address)"), joined: topic("Joined(address)"), able: topic("Able(address,uint32,bool)"), shown: topic("Shown(uint256,address)"), picked: topic("Picked(uint256,address)"), called: topic("Called(uint256,address[])"), kind: topic("Kind(uint256,address,uint256,address,bytes32,string)") };
export const words = b => { const o = []; for (let i = 0; i+32 <= b.length; i += 32) o.push(big(b.subarray(i, i+32))); return o; };

// --- the answers: a word holds three numbers of 64 bits and a salt; two answers are compared by the rule of the kind (evm/rules.mjs)
/// one common proof for 32 points of a tree
export function multi(t, I) { const P = []; let J = [...I]; for (let d = 0; d < t.depth; d++) { const M = []; for (let i = 0; i < J.length; i++) { if (!(J[i] & 1) && J[i+1] == J[i]+1) i++; else P.push(big(t.T[d][J[i]^1])); M.push(J[i] >> 1); } J = M; } return P; }
/// the same climb as in the contract: which root do these numbers with this proof lead to; null if the proof has a wrong length
export function climb(who, w, P, I, depth) { let L = I.map((i, n) => [i, keccak(cat(w32(who), w32(i), w32(w[n])))]), z = 0; for (let d = 0; d < depth; d++) { const M = []; for (let i = 0; i < L.length; i++) { const [j, a] = L[i]; let b; if (!(j & 1) && L[i+1]?.[0] == j+1) b = L[++i][1]; else { if (z >= P.length) return null; b = w32(P[z++]); } M.push([j >> 1, keccak(j & 1 ? cat(b, a) : cat(a, b))]); } L = M; } return z == P.length && L.length == 1 ? big(L[0][1]) : null; }
/// what the contract keeps of the opened numbers
export const mark = (w, round) => big(keccak(cat(...w.map(w32)))) >> 8n << 8n | BigInt(round);
/// the site's receipt (§81): "I have received the files of packet key from worker who and compared the fingerprint root". Short form: r and vs
export const receipt = (k, at, chain, key, who, root) => { const s = secp256k1.sign(keccak(cat(w32(at), w32(chain), w32(key), w32(who), w32(root))), k, { prehash: false, format: "recovered" }); return [big(s.slice(1, 33)), BigInt(s[0]) << 255n | big(s.slice(33))]; };
export const vote = (who, yes, salt) => big(keccak(cat(w32(who), w32(yes ? 1 : 0), w32(salt))));
