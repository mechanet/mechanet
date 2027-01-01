// The parts of one contract: two different commands with the same first four bytes would hide each other, and every part must keep room for changes. node sel.mjs
import { build } from "./build.mjs"; const A = build(), ROOM = 3000; let bad = 0;
for (const G of [["Work", "Court", "Desk"], ["Bits", "BitCourt"]]) {
  const seen = new Map(); for (const c of G) for (const [name, s] of Object.entries(A[c].evm.methodIdentifiers)) { if (seen.has(s) && seen.get(s) != name) { bad++; console.log("НЕТ одинаковое начало:", name, seen.get(s)); } seen.set(s, name); }
  for (const c of G) { const z = A[c].evm.deployedBytecode.object.length/2; if (z > 24576-ROOM) bad++; console.log(c, z, "байт, запас", 24576-z); }
}
console.log(bad ? "ПЛОХО: "+bad : `команды не совпадают, у каждой части запас больше ${ROOM} байт`); process.exit(bad ? 1 : 0);
