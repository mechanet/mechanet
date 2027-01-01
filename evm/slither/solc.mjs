// Slither wants a program called solc; this one is our own compiler from evm/node_modules
import { createRequire } from "module"; import fs from "fs"; const solc = createRequire(new URL("../build.mjs", import.meta.url))("solc");
if (process.argv.includes("--version")) console.log("solc, the solidity compiler commandline interface\nVersion: "+solc.version()); else process.stdout.write(solc.compile(fs.readFileSync(0, "utf8")));
