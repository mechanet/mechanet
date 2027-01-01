// §126: the personal wallet of a worker: everything above the deposit goes there. An address typed with a mistake loses the money for good, so it is checked as strictly as possible before anything is sent
import { keccak, hex } from "./codec.mjs"; import { Fail } from "../i18n/page.mjs";
/// capital letters in an address are its checksum (EIP-55); wallets always show them
export const sum = a => { const s = a.slice(2).toLowerCase(), h = hex(keccak(new TextEncoder().encode(s))).slice(2); return "0x"+[...s].map((c, i) => parseInt(h[i], 16) > 7 ? c.toUpperCase() : c).join(""); };
/// not: addresses that cannot be a personal wallet: the worker's own one and the contracts of the network. An address without a single capital letter has no checksum and is refused: every wallet copies it with them
export function payee(text, not = []) { const a = String(text ?? "").trim(); if (!/^0x[0-9a-fA-F]{40}$/.test(a) || BigInt(a) < 1n << 32n || sum(a) != a) throw new Fail("payaddr"); if (not.some(x => x && String(x).toLowerCase() == a.toLowerCase())) throw new Fail("payown"); return a; }
