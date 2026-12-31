// Hjælper til scripts/check_consistency.py: læser en JSON-liste af calc()-input fra stdin
// og skriver en liste af [nettoMd, skat+AM pr. md] til stdout. Med argumentet "full" skrives hele calc()-resultatet.
const { calc } = require("../static/tools/lonberegner.js");
const full = process.argv[2] === "full";
let s = "";
process.stdin.on("data", (d) => (s += d)).on("end", () => {
  const out = JSON.parse(s).map((o) => { const r = calc(o); return full ? r : [r.nettoMd, (r.skat + r.am) / 12]; });
  process.stdout.write(JSON.stringify(out));
});
