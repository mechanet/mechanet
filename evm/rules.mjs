// §95: the rules of the kinds of work the network starts with, and the same comparison of answers as in the contract (Court.alike). Shared by the tests and by all programs
export const FRAMES = { tol: 1000, floor: 1000, each: 0, same: 29, other: 20, check: 2000, fine: 40, wait: 3600 };      // Blender: three colours in millionths, 0.1 % of the brightest one
export const EXACT = { tol: 0, floor: 0, each: 0, same: 32, other: 31, check: 2000, fine: 40, wait: 3600 };             // the answer is always the same to the last digit; one point of 32 is forgiven as a memory error: not accepted, but not a cheat either
/// §139: the smallest deposit of a kind, in hundredths of a coin. PROPOSED: 7,200 coins, about $12 at the first price
export const DEP = 720_000;
/// the kinds that exist from the first day; the place in the list is the number. Everything later is added by Kinds.add
export const START = [{ name: "blender", r: FRAMES }, { name: "language", r: EXACT }, { name: "blender-windows", r: FRAMES }, { name: "blender-linux", r: FRAMES }, { name: "python", r: EXACT }];
export const pack = r => BigInt(r.tol) | BigInt(r.floor) << 32n | BigInt(r.same) << 96n | BigInt(r.other) << 104n | BigInt(r.check) << 112n | BigInt(r.fine) << 128n | BigInt(r.wait) << 144n | BigInt(r.each ? 1 : 0) << 176n | BigInt(r.dep ?? DEP) << 177n;
export const unpack = x => { x = BigInt(x); const g = (s, n) => Number(x >> BigInt(s) & (1n << BigInt(n))-1n); return { tol: g(0, 32), floor: g(32, 64), same: g(96, 8), other: g(104, 8), check: g(112, 16), fine: g(128, 16), wait: g(144, 32), each: g(176, 1), dep: g(177, 32) }; };
export const list = r => [r.tol, r.floor, r.each ? 1 : 0, r.same, r.other, r.check, r.fine, r.wait, r.dep ?? DEP];
const M = 0xffffffffffffffffn, max = (a, b) => a > b ? a : b;
/// how many points of two answers match
export function alike(a, b, r) { const tol = BigInt(r.tol), low = BigInt(r.floor); let n = 0; for (let i = 0; i < a.length; i++) { const x = [a[i] >> 192n, a[i] >> 128n & M, a[i] >> 64n & M], y = [b[i] >> 192n, b[i] >> 128n & M, b[i] >> 64n & M], t = x.map(v => max(v, low)), m = t.reduce(max); if (x.every((v, j) => (v > y[j] ? v-y[j] : y[j]-v)*1_000_000n <= (r.each ? t[j] : m)*tol)) n++; } return n; }
