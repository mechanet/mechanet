// §74: inserts a step counter into a ready WebAssembly module: every turn of a loop, every call and every large copy cost steps; when they run out, everybody stops at the same place.
// It also refuses instructions whose result depends on the processor (relaxed simd) or on neighbouring threads.
export function meter(buf) {
  let p = 8; const u = () => { let r = 0, s = 0, b; do { b = buf[p++]; r += (b & 127)*2**s; s += 7; } while (b & 128); return r; }, skip = () => { while (buf[p++] & 128); };
  const enc = n => { const o = []; do { let b = n%128; n = Math.floor(n/128); o.push(n ? b | 128 : b); } while (n); return o; }, sleb = n => { const o = []; for (;;) { const b = n & 127; n >>= 7; if ((n == 0 && !(b & 64)) || (n == -1 && (b & 64))) { o.push(b); return o; } o.push(b | 128); } };
  const S = []; while (p < buf.length) { const id = buf[p++], n = u(); S.push({ id, a: p, b: p+n }); p += n; } const sec = id => S.find(s => s.id == id), types = [], impF = []; let globals = 0;
  const val = () => { const b = buf[p++]; if (b == 0x63 || b == 0x64) skip(); }, lim = () => { const f = u(); u(); if (f & 1) u(); if (f & 2) throw Error("shared memory"); };
  if (sec(1)) { p = sec(1).a; for (let n = u(); n--;) { if (buf[p++] != 0x60) throw Error("function type"); const c = u(); for (let i = 0; i < c; i++) val(); types.push(c); for (let i = u(); i--;) val(); } }
  if (sec(2)) { p = sec(2).a; for (let n = u(); n--;) { let k = u(); p += k; k = u(); p += k; const t = buf[p++]; if (t == 0) impF.push(u()); else if (t == 1) { val(); lim(); } else if (t == 2) lim(); else if (t == 3) { val(); p++; globals++; } else { p++; u(); } } }
  const fn = []; p = sec(3).a; for (let n = u(); n--;) fn.push(u()); let own = 0; if (sec(6)) { p = sec(6).a; own = u(); } const F = globals+own, get = [0x23, ...enc(F)], set = [0x24, ...enc(F)];
  // the body of a loop may be huge (the heart of Python) while one turn runs only a small part of it: a turn costs at most 64
  const pay = c => [...get, 0x42, ...sleb(Math.min(c, 64)), 0x7d, ...set, ...get, 0x42, 0, 0x53, 0x04, 0x40, 0x00, 0x0b];
  const mem = () => { const a = u(); if (a & 0x40) u(); skip(); };
  function body(end, params) {      // -> pieces of the original body and what goes between them
    const start = p; let nl = params; const groups = u(); for (let g = 0; g < groups; g++) { nl += u(); val(); } const code = p, cuts = [], root = { at: code, c: 1 }, L = [root], st = []; let bulk = false, calls = false;
    while (p < end) { const at = p, op = buf[p++]; L[L.length-1].c++; if (op >= 0x10 && op <= 0x15) calls = true;
      if (op == 2 || op == 4 || op == 6) { skip(); st.push(0); } else if (op == 3) { skip(); const l = { at: p, c: 1 }; cuts.push(l); L.push(l); st.push(1); } else if (op == 0x1f) { skip(); for (let n = u(); n--;) { const k = buf[p++]; if (k < 2) u(); u(); } st.push(0); }
      else if (op == 0x0b) { if (st.length) { if (st.pop()) L.pop(); } else if (p != end) throw Error("end of function"); } else if (op == 0x18) { u(); if (st.pop()) L.pop(); }
      else if (op == 0x0e) { for (let n = u(); n >= 0; n--) u(); } else if (op == 0x11 || op == 0x13) { u(); u(); } else if (op == 0x1c) { for (let n = u(); n--;) val(); }
      else if (op >= 0x28 && op <= 0x3e) mem(); else if (op == 0x43) p += 4; else if (op == 0x44) p += 8; else if ([7, 8, 9, 0x0c, 0x0d, 0x10, 0x12, 0x14, 0x15, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x3f, 0x40, 0x41, 0x42, 0xd0, 0xd2].includes(op)) skip();
      else if (op == 0xfc) { const s = u(); if (s == 8 || s == 10 || s == 12 || s == 14) { u(); u(); } else if (s >= 9 && s <= 17) u(); else if (s > 17) throw Error("fc "+s); if (s == 8 || s == 10 || s == 11 || s == 12 || s == 14 || s == 17) { bulk = true; cuts.push({ at, bulk: 1 }); } }
      else if (op == 0xfd) { const s = u(); if (s >= 256) throw Error("relaxed simd"); if (s < 12 || s == 92 || s == 93) mem(); else if (s == 12 || s == 13) p += 16; else if (s >= 21 && s <= 34) p++; else if (s >= 84 && s <= 91) { mem(); p++; } }
      else if (!(op < 2 || op == 5 || op == 0x0a || op == 0x0f || op == 0x19 || op == 0x1a || op == 0x1b || (op >= 0x45 && op <= 0xc4) || op == 0xd1)) throw Error(`unknown opcode ${op.toString(16)} at ${at}`); }
    if (p != end || st.length) throw Error("function parsing"); const out = []; let from = code; out.push(Buffer.from([...enc(groups+(bulk ? 1 : 0))])); let q = start; while (buf[q++] & 128); out.push(buf.subarray(q, code)); if (bulk) out.push(Buffer.from([1, 0x7f])); const T = enc(nl);
    for (const c of [root, ...cuts]) { if (c == root && !calls) continue; out.push(buf.subarray(from, c.at)); from = c.at; out.push(Buffer.from(c.bulk ? [0x22, ...T, ...get, 0x20, ...T, 0xad, 0x42, 3, 0x88, 0x7d, ...set, ...get, 0x42, 0, 0x53, 0x04, 0x40, 0x00, 0x0b] : pay(c.c))); } out.push(buf.subarray(from, end)); return out; }
  const out = [buf.subarray(0, 8)], put = (id, L) => { const n = L.reduce((a, x) => a+x.length, 0); out.push(Buffer.from([id, ...enc(n)])); for (const x of L) out.push(x); }, glob = [0x7e, 1, 0x42, ...[0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x00], 0x0b]; let done = false;
  const G = () => { if (done) return; done = true; const s = sec(6); if (s) { p = s.a; u(); } put(6, [Buffer.from(enc(own+1)), ...(s ? [buf.subarray(p, s.b)] : []), Buffer.from(glob)]); };
  for (const s of S) { if (s.id == 0 && buf.toString("latin1", s.a+1, s.a+5) == "name") continue; if (s.id == 6) { G(); continue; } if ([7, 8, 9, 10, 11, 12].includes(s.id)) G();
    if (s.id == 7) { p = s.a; const n = u(), name = Buffer.from("__fuel"); put(7, [Buffer.from(enc(n+1)), buf.subarray(p, s.b), Buffer.from([name.length, ...name, 3, ...enc(F)])]); }
    else if (s.id == 10) { p = s.a; const n = u(), L = [Buffer.from(enc(n))]; for (let i = 0; i < n; i++) { const z = u(), end = p+z, b = body(end, types[fn[i]]), len = b.reduce((a, x) => a+x.length, 0); L.push(Buffer.from(enc(len)), ...b); p = end; } put(10, L); } else put(s.id, [buf.subarray(s.a, s.b)]); }
  return Buffer.concat(out);
}
