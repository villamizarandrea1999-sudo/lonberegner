// Test af lønberegnerens motor: node tests/calc.test.js (skal ende med "OK")
const assert = require("assert");
const { calc, atpForTimer } = require("../static/tools/lonberegner.js");
const md = (o) => Math.round(calc(o).nettoMd);

// 2026, København, ingen kirkeskat, ingen pension, fuldt ATP
for (const [b, v] of [[30000, 20319], [40000, 26560], [80000, 48220], [100000, 57346]]) assert.strictEqual(md({ brutto: b }), v, b);
// Timer pr. uge: 37 timer giver samme resultat
assert.strictEqual(md({ brutto: 40000, timer: 37, kommune: "København", kirke: false, pension: 0 }), 26560);
// ATP efter timer (timer pr. måned = timer pr. uge × 52 / 12): ≥117 → 99, 78–116 → 66, 39–77 → 33, <39 → 0
for (const [t, a] of [[37, 99], [27, 99], [26.9, 66], [18, 66], [17.9, 33], [9, 33], [8.9, 0]]) assert.strictEqual(atpForTimer(t), a, t);
assert.strictEqual(calc({ brutto: 20000, timer: 20 }).atp, 66 * 12);
// Deltid: omregnet til fuld tid
assert.strictEqual(Math.round(calc({ brutto: 30000, timer: 30 }).fuldtidMd), 37000);
assert.strictEqual(calc({ brutto: 40000 }).fuldtidMd, null);
// Ældre parameter fuldtid:false = intet ATP
assert.strictEqual(calc({ brutto: 40000, fuldtid: false }).atp, 0);
console.log("OK");
