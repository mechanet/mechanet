// The address for letters. It is never written as text, neither in the page nor here: robots that collect addresses read both. The page puts it together only when a person presses the button.
// A new address: node net/site/mail.mjs name@host        it writes itself into the line below
import fs from "fs"; import { fileURLToPath } from "url"; import { randomInt } from "crypto";
const CODE = "5c300c01185611e3f9d4fccfc8d9db90a6a3be";
export const hide = s => { const k = randomInt(1, 256); return [k, ...Buffer.from(s, "utf8").map((x, i) => x ^ (k+i*7 & 255))].map(x => x.toString(16).padStart(2, "0")).join(""); };
/// the button; name - what is written on it
export const mail = name => CODE ? `<button type="button" class="mail" data-m="${CODE}">${name}</button>` : "";
/// one listener for all buttons of the page. A program that only opens the page and presses nothing sees no address
export const OPEN = `<script>addEventListener("click",e=>{const b=e.target.closest?.(".mail");if(!b||!e.isTrusted)return;const L=b.dataset.m.match(/../g).map(x=>parseInt(x,16)),k=L.shift(),s=new TextDecoder().decode(Uint8Array.from(L,(x,i)=>x^(k+i*7&255))),a=document.createElement("a");a.href="mail"+"to:"+s;a.textContent=s;a.className="mailed";b.replaceWith(a);a.focus()})</script>`;
if (process.argv[1] && fs.realpathSync(process.argv[1]) == fileURLToPath(import.meta.url)) { const a = process.argv[2] ?? ""; if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(a)) throw Error("node net/site/mail.mjs name@host"); const f = fileURLToPath(import.meta.url); fs.writeFileSync(f, fs.readFileSync(f, "utf8").replace(/^const CODE = ".*";/m, () => `const CODE = "${hide(a)}";`)); console.log("written"); }
