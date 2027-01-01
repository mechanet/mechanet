// §125: THE CONTRACTS OF OUR NETWORK, written into the program itself. The addresses come to a program from a site, and a site can be broken into; a contract can neither be changed nor moved, so its address is enough to know it.
// A site in the internet that names other contracts is refused. A network of one's own computer (127.0.0.1 or a file) is not checked: it is the owner's choice.
// After publishing: node known.mjs contracts.json - prints the entry for the list below. When contracts are replaced, the new entry is added to the list
import fs from "fs"; import path from "path"; import { fileURLToPath } from "url";
export const KNOWN = [
  {"chain":84532,"work":"0xb0a87b091b266a7d4ad6b2f8b13fc20db4b738c0","coin":"0x4b14cb585c5678cdabcaf22a3e6fc5ffd82b3b7c","usd":"0x59585cd9052afabcce8018e5c629d459fc1a317a","hub":"0x1058b68bfe35ac7952daea0f3fa973dc5a3e79bd","pool":"0x092504cbc1c75dd468abf080a375c0d2a21afbd0","till":"0xb9f352e373ac5a7f7d510adf9c504ee60db17df6","kinds":"0x0939fa992a49ec7dcf03949e1f6c7060554801d5","bits":"0x7fe4b8bae6832217c1748fb717b6264929d2af8f","first":78885844,"play":true},
];
const PARTS = ["work", "coin", "usd", "hub", "pool", "till", "kinds", "bits"], low = x => String(x).toLowerCase();
/// the card with everything that must not depend on the site, or null if the contracts are not ours
export function ours(net, L = KNOWN) { const k = L.find(k => k.chain === net.chain && k.work == low(net.work)); if (!k || PARTS.some(p => net[p] !== undefined && low(net[p]) != k[p])) return null; const { trial, play, ...x } = net; return { ...x, first: k.first, ...(k.play && { play: true }) }; }
export const entry = c => { const k = { chain: c.chain, ...Object.fromEntries(PARTS.map(p => [p, low(c[p])])), first: c.first, ...(c.play && { play: true }) }; for (const p of PARTS) if (!/^0x[0-9a-f]{40}$/.test(k[p])) throw Error("no address: "+p); if (!Number.isSafeInteger(k.chain) || !Number.isSafeInteger(k.first)) throw Error("chain, first"); return k; };
if (process.argv[1] && path.resolve(process.argv[1]) == fileURLToPath(import.meta.url)) console.log("  "+JSON.stringify(entry(JSON.parse(fs.readFileSync(process.argv[2], "utf8"))))+",");
