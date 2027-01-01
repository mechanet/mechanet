// §96: ANY PROGRAM AS WEBASSEMBLY. C, C++, Rust, Go, Zig and others are compiled into one file that asks nothing of the computer: no files, no network, no clock. The same file gives the same answer everywhere.
// The program exports memory, alloc(size) -> address and run(address, size) -> address << 32 | size of the answer. One piece of work is one input, a row of bytes; the answer is a row of bytes too
import { meter } from "./meter.mjs";
export const PAGES = 4096;      // 256 MB, the same limit for everybody: otherwise a program that asks for more memory would get different answers on different computers
/// a ready module: a counter of steps inside, nothing asked from outside, the limit of memory written into it
export function prepare(b) {
  if (b.length < 8 || b.readUInt32LE(0) != 0x6d736100 || b.readUInt32LE(4) != 1) throw Error("this is not a WebAssembly program"); if (!WebAssembly.validate(b)) throw Error("the WebAssembly program is damaged");
  const M = new WebAssembly.Module(b), X = new Map(WebAssembly.Module.exports(M).map(x => [x.name, x.kind])), I = WebAssembly.Module.imports(M); if (I.length) throw Error("the program asks for something the room does not have: "+I.slice(0, 5).map(x => x.module+"."+x.name).join(", "));
  for (const [k, t] of [["memory", "memory"], ["alloc", "function"], ["run", "function"]]) if (X.get(k) != t) throw Error(`the program must export ${k} (a ${t})`); if (X.has("__fuel")) throw Error("the name __fuel is taken");
  return new WebAssembly.Module(limit(meter(b)));
}
function limit(b) {
  let p = 8; const u = () => { let r = 0, s = 0, x; do { x = b[p++]; r += (x & 127)*2**s; s += 7; } while (x & 128); return r; }, enc = n => { const o = []; do { const x = n%128; n = Math.floor(n/128); o.push(n ? x | 128 : x); } while (n); return o; };
  while (p < b.length) { const at = p, id = b[p++], n = u(), a = p; if (id != 5) { p = a+n; continue; } if (u() != 1) throw Error("one memory is allowed"); const f = u(), min = u(), max = f & 1 ? u() : PAGES; if (f > 1) throw Error("shared or 64-bit memory is not allowed"); if (min > PAGES) throw Error("the program needs more than 256 MB of memory"); const s = [1, 1, ...enc(min), ...enc(Math.min(max, PAGES))]; return Buffer.concat([b.subarray(0, at), Buffer.from([5, ...enc(s.length), ...s]), b.subarray(a+n)]); } throw Error("the program has no memory of its own");
}
/// the answer: byte 0 and what the program returned, or a single byte 1 if it stopped by itself or ran out of steps. This is an answer too, the same for everybody. A lack of memory or stack is the fault of this computer: then there is no answer at all
export function runWasm(M, input, steps, most) {
  const { memory, alloc, run, __fuel } = new WebAssembly.Instance(M, {}).exports; __fuel.value = BigInt(steps);
  try { const at = alloc(input.length) >>> 0; if (at+input.length > memory.buffer.byteLength) return { out: Buffer.from([1]), used: 0 }; new Uint8Array(memory.buffer, at, input.length).set(input); const r = run(at, input.length); if (typeof r != "bigint") throw Error("run must return i64"); const w = BigInt.asUintN(64, r), n = Number(w & 0xffffffffn), a = Number(w >> 32n), used = Number(BigInt(steps)-__fuel.value); if (n > most || a+n > memory.buffer.byteLength) return { out: Buffer.from([1]), used }; return { out: Buffer.concat([Buffer.from([0]), new Uint8Array(memory.buffer, a, n)]), used }; }
  catch (e) { if (e instanceof WebAssembly.RuntimeError) return { out: Buffer.from([1]), used: Number(BigInt(steps)-(__fuel.value < 0n ? 0n : __fuel.value)) }; throw e; }
}
