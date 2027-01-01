// Texts of the pages in several languages. Works both in the browser and on the server. To add a language: one line here and one JSON file.
export const LANGS = { en: ["English", "en-US"], es: ["Español", "es"], pt: ["Português", "pt-BR"], fr: ["Français", "fr-FR"], ja: ["日本語", "ja-JP"], zh: ["简体中文", "zh-CN"], ru: ["Русский", "ru-RU"] };
/// Template: {x} value, {x:$} dollars, {x:c} coins with their price in dollars in front, if the page has set t.rate, {x:t} duration in seconds, {x:d} date, {n|frame|frames} word form for the number n (Russian has three forms, Chinese one)
export function translator(lang, texts, english = texts) {
  const loc = LANGS[lang][1], rule = new Intl.PluralRules(loc), num = (x, d = 1) => new Intl.NumberFormat(loc, { maximumFractionDigits: d }).format(x);
  const usd = x => { const d = x > 0 && x < .01 ? 4 : 2; return new Intl.NumberFormat(loc, { style: "currency", currency: "USD", currencyDisplay: lang == "pt" ? "symbol" : "narrowSymbol", minimumFractionDigits: d, maximumFractionDigits: d }).format(x); };
  const coin = x => { const n = num(x, x < 10 ? 2 : 0)+" "+(t.unit ?? "MNET"); return t.rate ? `${usd(x*t.rate)} (${n})` : n; };
  const form = (n, F) => F[Math.min(F.length-1, lang == "ru" ? { one: 0, few: 1 }[rule.select(n)] ?? 2 : rule.select(n) == "one" ? 0 : 1)];
  const t = (key, a = {}) => (texts[key] ?? english[key] ?? key).replace(/\{(\w+)(?::([$ctd]))?((?:\|[^|}]*)*)\}/g, (_, k, how, F) => { const x = a[k]; if (F) return form(x, F.slice(1).split("|")); if (how == "$") return usd(x); if (how == "c") return coin(x); if (how == "t") return x < 90 ? t("time.s", { n: Math.max(1, Math.round(x)) }) : x < 5400 ? t("time.m", { n: Math.round(x/60) }) : t("time.h", { n: x/3600 }); if (how == "d") return new Date(x).toLocaleString(loc, { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }); return typeof x == "number" ? num(x) : String(x ?? ""); });
  return Object.assign(t, { usd, coin, num, clock: x => new Date(x).toLocaleTimeString(loc) });
}
