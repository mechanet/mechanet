// §96: this text runs INSIDE the locked room: one input of a WebAssembly program -> one answer
import fs from "fs"; import { prepare, runWasm } from "./wasm.mjs"; const [src, dst] = process.argv.slice(2), j = JSON.parse(fs.readFileSync(src));
fs.writeFileSync(dst, runWasm(prepare(Buffer.from(j.program, "base64")), Buffer.from(j.input, "base64"), j.steps, j.most).out);
