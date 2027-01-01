// Server side: one HTML template, a ready page for every language. English lives at /, the others at /ru, /es, ... so that search engines see each of them
import fs from "fs"; import { mail, OPEN } from "../net/site/mail.mjs"; import { LANGS, translator } from "./ui.mjs";
export const TEXTS = Object.fromEntries(Object.keys(LANGS).map(l => [l, JSON.parse(fs.readFileSync(new URL(l+".json", import.meta.url), "utf8"))])), english = translator("en", TEXTS.en), UI = () => fs.readFileSync(new URL("ui.mjs", import.meta.url), "utf8");
export const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]), words = l => translator(l, TEXTS[l], TEXTS.en), at = (base, l) => l == "en" ? base : base.replace(/\/$/, "")+"/"+l;
/// which language the address asks for; null - not our address
export const langOf = (url, base = "/") => Object.keys(LANGS).find(l => url == at(base, l)) ?? null;
/// the head of every page: the name and the main addresses
const SITE = [["/about/render", "how"], ["/about/workers", "workers"], ["/about/computing", "calc"], ["/about/questions", "faq"], ["/render", "render"]], LOOK = new URL("../render/look.css", import.meta.url);
const site = (lang, base) => { const t = words(lang), a = (to, x, c = "") => `<a${c} href="${at(to, lang)}"${to == base ? ' aria-current="page"' : ""}>${x}</a>`; return `<div class="top"><div>${a("/", '<svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true"><use href="/pic/mark.svg#m"/></svg>MechaNet', ' class="logo"')}${SITE.map(([to, k]) => a(to, esc(t("p.m."+k)))).join("")}</div></div>`; };
/// more: ready pieces of HTML for {{name}} without a dot
export function page(file, lang, base = "/", parts = [], more = {}) {
  const t = translator(lang, TEXTS[lang], TEXTS.en), pick = L => Object.fromEntries(Object.entries(L).filter(([k]) => parts.some(p => k.startsWith(p+".")))), data = { lang, texts: pick(TEXTS[lang]), english: lang == "en" ? {} : pick(TEXTS.en), ...more.data };
  const links = Object.keys(LANGS).map(l => `<link rel="alternate" hreflang="${l}" href="${at(base, l)}">`).join("")+`<link rel="alternate" hreflang="x-default" href="${base}">`, menu = Object.entries(LANGS).map(([l, [name]]) => `<a href="${at(base, l)}" lang="${l}" hreflang="${l}" data-l="${l}"${l == lang ? ' aria-current="true"' : ""}>${name}</a>`).join(" ");
  // the choice is remembered; without one a visitor of the main address goes to the language of the browser
  const go = `<script>try{const L=${JSON.stringify(Object.keys(LANGS))},s=localStorage.lang,w=s||navigator.languages.map(x=>x.slice(0,2)).find(x=>L.includes(x));if("${lang}"=="en"&&w&&w!="en"&&L.includes(w))location.replace(${JSON.stringify(base.replace(/\/$/, ""))}+"/"+w+location.hash);addEventListener("click",e=>{const l=e.target.dataset?.l;if(l)localStorage.lang=l})}catch{}</script>`;
  const html = fs.readFileSync(file, "utf8").replace(/\{\{(title|about|home|body)\}\}/g, (x, k) => more[k] ?? x).replace("{{look}}", () => fs.readFileSync(LOOK, "utf8").trim()).replace("{{site}}", () => more.top ?? site(lang, base)).replace("{{links}}", () => links+go).replaceAll("{{mail}}", () => mail(esc(t("p.m.mail")))).replace("{{code}}", () => `<a href="https://github.com/mechanet/mechanet">${esc(t("p.m.code"))}</a>`).replace("{{menu}}", () => menu).replace("{{data}}", () => JSON.stringify(data).replaceAll("<", "\\u003c")).replace(/\{\{([\w.]+)\}\}/g, (_, k) => k == "lang" ? LANGS[lang][1] : esc(t(k))); return html.includes('class="mail"') ? html+OPEN : html;
}
/// an error with a code: the page shows it in the reader's language, programs get plain English
export class Fail extends Error { constructor(code, args = {}) { super(english("e."+code, args)); this.e = code; this.args = args; } }
