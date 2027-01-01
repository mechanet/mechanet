// §68: this text runs INSIDE the locked room. It reads the job and writes exactly 24 bytes per row. Nothing else leaves this place.
import fs from "fs"; import { compile } from "./lang.mjs";
const [src, dst] = process.argv.slice(2), j = JSON.parse(fs.readFileSync(src)), m = new WebAssembly.Module(compile(j.source).wasm); if (WebAssembly.Module.imports(m).length) throw Error("access to the outside");
const { run, fuel } = new WebAssembly.Instance(m, {}).exports, out = new Float64Array(j.rows.length*3), lim = BigInt(j.steps);
j.rows.forEach((r, i) => { fuel.value = lim; try { const x = [].concat(run(...r)); for (let k = 0; k < 3; k++) out[i*3+k] = k < x.length ? (x[k] === x[k] ? x[k] : NaN) : 0; } catch { out[i*3] = out[i*3+1] = out[i*3+2] = NaN; } });
fs.writeFileSync(dst, Buffer.from(out.buffer));
