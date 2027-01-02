// Test af lønberegnerens motor: node tests/calc.test.js (skal ende med "OK")
const assert = require("assert");
const { calc, atpForTimer } = require("../static/tools/lonberegner.js");
const md = (o) => Math.round(calc(o).nettoMd);

// 2027 (standard), København, ingen kirkeskat, ingen pension, fuldt ATP
for (const [b, v] of [[30000, 20368], [40000, 26609], [80000, 48564], [100000, 57691]]) assert.strictEqual(md({ brutto: b }), v, b);
// Skatteår 2026 kan stadig vælges (fx til årsopgørelsen)
for (const [b, v] of [[30000, 20319], [40000, 26560], [80000, 48220], [100000, 57346]]) assert.strictEqual(md({ brutto: b, aar: 2026 }), v, b);
assert.strictEqual(calc({ brutto: 40000 }).aar, 2027);
assert.strictEqual(calc({ brutto: 40000, aar: "2026" }).aar, 2026);
assert.strictEqual(calc({ brutto: 40000, aar: 1999 }).aar, 2027);  // ukendt år -> standard
// Kommuneskat følger året: Hørsholm 23,70 % (2026) -> 24,40 % (2027)
assert.strictEqual(calc({ brutto: 40000, kommune: "Hørsholm" }).kommunePct, 24.4);
assert.strictEqual(calc({ brutto: 40000, kommune: "Hørsholm", aar: 2026 }).kommunePct, 23.7);
// Timer pr. uge: 37 timer giver samme resultat
assert.strictEqual(md({ brutto: 40000, timer: 37, kommune: "København", kirke: false, pension: 0 }), 26609);
// ATP efter timer (timer pr. måned = timer pr. uge × 52 / 12): ≥117 → 99, 78–116 → 66, 39–77 → 33, <39 → 0
for (const [t, a] of [[37, 99], [27, 99], [26.9, 66], [18, 66], [17.9, 33], [9, 33], [8.9, 0]]) assert.strictEqual(atpForTimer(t), a, t);
assert.strictEqual(calc({ brutto: 20000, timer: 20 }).atp, 66 * 12);
// Deltid: omregnet til fuld tid
assert.strictEqual(Math.round(calc({ brutto: 30000, timer: 30 }).fuldtidMd), 37000);
assert.strictEqual(calc({ brutto: 40000 }).fuldtidMd, null);
// Ældre parameter fuldtid:false = intet ATP
assert.strictEqual(calc({ brutto: 40000, fuldtid: false }).atp, 0);
// Trækprocent-beregneren: udbetalt regnet "som på lønsedlen" (brutto − ATP − AM-bidrag − (A-indkomst − månedsfradrag)
// × trækprocent) skal give samme udbetaling som lønberegneren (±5 kr.) – også med kirkeskat
const { estimate } = require("../static/tools/traekprocent.js");
const { RATES } = require("../static/tools/lonberegner.js");
for (const b of [30000, 40000, 50000]) for (const kirke of [false, true]) {
  const r = calc({ brutto: b, kommune: "København", kirke, pension: 0 });
  const e = estimate(r, RATES);
  const loenseddel = b - e.atp - e.am - (e.aIndkomst - e.maanedsfradrag) * e.traekprocent / 100;
  assert.ok(Math.abs(loenseddel - r.nettoMd) <= 5, `${b} ${kirke}: ${loenseddel} vs ${r.nettoMd}`);
  assert.ok(Math.abs(e.udbetalt - r.nettoMd) < 0.01);
}
// Dagpenge efter skat (calcYdelse + dagpenge.js): tal på /dagpenge-efter-skat/
{
  const { calcYdelse } = require("../static/tools/lonberegner.js");
  const { dagpenge } = require("../static/tools/dagpenge.js");
  // [løn, forsikring, beskæftigelsestillæg, år, forventet udbetalt]
  const cases = [[18000, "fuld", false, 2027, 11043], [20000, "fuld", false, 2027, 12113], [25000, "fuld", false, 2027, 14788],
    [0, "fuld", false, 2027, 15960], [0, "fuld", true, 2027, 18703], [0, "deltid", false, 2027, 11155],
    [18000, "fuld", false, 2026, 10996], [20000, "fuld", false, 2026, 12066], [25000, "fuld", false, 2026, 14740],
    [0, "fuld", false, 2026, 15607], [0, "fuld", true, 2026, 18292], [0, "deltid", false, 2026, 10904]];
  for (const [lon, f, besk, aar, forventet] of cases) {
    const d = dagpenge(lon, f, besk, aar);
    const r = calcYdelse({ ydelseMd: d.dagpenge, atpMd: d.atp, aar: d.aar });
    assert.ok(Math.abs(r.nettoMd - forventet) <= 1, `dagpenge ${lon} ${f} ${besk} ${aar}: ${r.nettoMd} vs ${forventet}`);
  }
  assert.strictEqual(dagpenge(0, "fuld", false).dagpenge, 22515);
  assert.strictEqual(dagpenge(0, "fuld", false, 2026).dagpenge, 22041);
  // Barselsdagpenge 2027: 5.195 kr./uge
  assert.ok(Math.abs(calcYdelse({ ydelseMd: 5195 * 52 / 12, atpMd: 1.42 * 160.33 }).nettoMd - 15958) <= 1);
}
// Fradrag 2027 (static/tools/fradrag.js): kørsel 2,44/1,22/2,70 kr. pr. km, fagforening højst 7.000, renter +8 % op til 50.000
{
  const F = require("../static/tools/fradrag.js");
  const kbh = (o) => F.beregn(Object.assign({ kommunePct: 23.39, kirkePct: 0 }, o));
  assert.strictEqual(Math.round(F.koersel(50, 200, false)), 12688);   // (50-24) × 2,44 × 200
  assert.strictEqual(Math.round(F.koersel(150, 200, false)), 54168);  // 96 × 2,44 + 30 × 1,22
  assert.strictEqual(Math.round(F.koersel(50, 200, true)), 14040);    // yderkommune 2,70
  assert.strictEqual(Math.round(F.koersel(20, 200, false)), 0);
  assert.strictEqual(kbh({ fagforening: 9000 }).fagforening, 7000);
  assert.strictEqual(Math.round(kbh({ kmDag: 50, dage: 200 }).vaerdiAar), 2968);
  assert.strictEqual(Math.round(kbh({ renter: 30000 }).vaerdiAar), 9417);
  assert.strictEqual(Math.round(kbh({ renter: 80000 }).vaerdiAar), 22712);
  assert.strictEqual(Math.round(kbh({ renter: 80000, gift: true }).vaerdiAar), 25112);
}
console.log("OK");
