/* Lønberegner 2027 – lonberegner.dk (skatteår 2027 som standard, 2026 kan vælges)
 * Vanilla JS, ingen biblioteker. Motoren calc() er DOM-fri og kan testes i Node:
 *   node -e "const {calc}=require('./static/tools/lonberegner.js'); console.log(calc({brutto:40000}))"
 *
 * OPDATER HVERT ÅR I JANUAR: det nye år i RATES og KOMMUNER, det forrige år flyttes til RATES_<år>/KOMMUNER_<år>
 * og ind i SATSER nedenfor (kilde: skat.dk/hjaelp/satser og svmn.dk).
 */
(function (root) {
  "use strict";

  // ---------- Satser 2027 (standard) ----------
  // Kilde: skat.dk/hjaelp/satser (2027) og skat.dk, Beskæftigelses- og jobfradrag; ATP: borger.dk, ATP-satser for 2027
  var RATES = {
    year: 2027,
    am: 0.08,                  // AM-bidrag
    personfradrag: 55700,      // personfradrag (18+)
    bundskat: 0.1201,
    mellemskat: 0.075,         // af personlig indkomst over grænsen
    mellemGraense: 659900,
    topskat: 0.075,
    topGraense: 800500,
    toptopskat: 0.05,
    toptopGraense: 2668200,
    skatteloft: 0.4457,        // kommuneskat + bundskat + mellemskat (ekskl. kirkeskat)
    beskFradrag: 0.1275,       // beskæftigelsesfradrag
    beskFradragMax: 65200,
    jobFradrag: 0.045,         // jobfradrag af arbejdsindkomst over grænsen
    jobFradragGraense: 242100,
    jobFradragMax: 3200,
    atpMd: 99,                 // ATP, lønmodtagerens andel pr. måned ved fuldtid
    // ATP A-bidrag for månedslønnede (egen andel): [timer pr. måned fra, kr. pr. måned]
    atpTrin: [[117, 99], [78, 66], [39, 33]],
    fuldtidTimer: 37           // fuld tid pr. uge (timer pr. måned = timer pr. uge × 52 / 12)
  };

  // ---------- Satser 2026 (skatteår 2026, fx til årsopgørelsen) ----------
  var RATES_2026 = {
    year: 2026,
    am: 0.08,                  // AM-bidrag
    personfradrag: 54100,      // personfradrag (18+)
    bundskat: 0.1201,
    mellemskat: 0.075,         // af personlig indkomst over grænsen
    mellemGraense: 641200,
    topskat: 0.075,
    topGraense: 777900,
    toptopskat: 0.05,
    toptopGraense: 2592700,
    skatteloft: 0.4457,        // kommuneskat + bundskat + mellemskat (ekskl. kirkeskat)
    beskFradrag: 0.1275,       // beskæftigelsesfradrag
    beskFradragMax: 63300,
    jobFradrag: 0.045,         // jobfradrag af arbejdsindkomst over grænsen
    jobFradragGraense: 235200,
    jobFradragMax: 3100,
    atpMd: 99,                 // ATP, lønmodtagerens andel pr. måned ved fuldtid
    // ATP A-bidrag for månedslønnede (egen andel): [timer pr. måned fra, kr. pr. måned]
    atpTrin: [[117, 99], [78, 66], [39, 33]],
    fuldtidTimer: 37           // fuld tid pr. uge (timer pr. måned = timer pr. uge × 52 / 12)
  };

  // ---------- Kommuner 2027: [navn, kommuneskat %, kirkeskat %] ----------
  // Kilde: Skatte- og Vækstministeriet, Oversigt over kommuneskatter, år 2027 (svmn.dk)
  var KOMMUNER = [
    ["Aabenraa", 25.60, 0.95],
    ["Aalborg", 25.60, 0.98],
    ["Aarhus", 24.52, 0.74],
    ["Albertslund", 25.60, 0.80],
    ["Allerød", 25.30, 0.58],
    ["Assens", 26.10, 0.98],
    ["Ballerup", 25.50, 0.80],
    ["Billund", 24.00, 0.89],
    ["Bornholm", 26.20, 0.93],
    ["Brøndby", 24.30, 0.80],
    ["Brønderslev", 26.30, 1.06],
    ["Dragør", 24.80, 0.61],
    ["Egedal", 25.70, 0.76],
    ["Esbjerg", 26.10, 0.81],
    ["Faaborg-Midtfyn", 26.10, 1.05],
    ["Fanø", 26.10, 1.14],
    ["Favrskov", 25.70, 0.96],
    ["Faxe", 25.80, 1.08],
    ["Fredensborg", 25.90, 0.64],
    ["Fredericia", 25.50, 0.88],
    ["Frederiksberg", 24.50, 0.50],
    ["Frederikshavn", 26.20, 1.03],
    ["Frederikssund", 25.50, 0.96],
    ["Furesø", 24.88, 0.70],
    ["Gentofte", 24.04, 0.40],
    ["Gladsaxe", 23.50, 0.75],
    ["Glostrup", 24.60, 0.80],
    ["Greve", 24.59, 0.81],
    ["Gribskov", 25.40, 0.85],
    ["Guldborgsund", 25.80, 1.16],
    ["Haderslev", 26.30, 0.95],
    ["Halsnæs", 25.70, 0.85],
    ["Hedensted", 25.52, 0.98],
    ["Helsingør", 25.82, 0.74],
    ["Herlev", 23.70, 0.80],
    ["Herning", 25.40, 0.99],
    ["Hillerød", 25.60, 0.69],
    ["Hjørring", 26.30, 1.19],
    ["Holbæk", 25.30, 0.96],
    ["Holstebro", 26.00, 1.08],
    ["Horsens", 25.69, 0.79],
    ["Hvidovre", 25.40, 0.72],
    ["Høje-Taastrup", 24.60, 0.80],
    ["Hørsholm", 24.40, 0.64],
    ["Ikast-Brande", 25.10, 0.97],
    ["Ishøj", 25.00, 0.90],
    ["Jammerbugt", 25.70, 1.20],
    ["Kalundborg", 24.60, 1.01],
    ["Kerteminde", 26.10, 0.98],
    ["Kolding", 25.50, 0.92],
    ["København", 23.39, 0.80],
    ["Køge", 25.26, 0.87],
    ["Langeland", 26.30, 1.14],
    ["Lejre", 25.31, 1.05],
    ["Lemvig", 25.70, 1.27],
    ["Lolland", 26.30, 1.23],
    ["Lyngby-Taarbæk", 24.38, 0.62],
    ["Læsø", 26.30, 1.30],
    ["Mariagerfjord", 25.90, 1.15],
    ["Middelfart", 25.80, 0.90],
    ["Morsø", 26.05, 1.20],
    ["Norddjurs", 26.00, 1.00],
    ["Nordfyns", 26.00, 1.04],
    ["Nyborg", 26.30, 1.00],
    ["Næstved", 25.00, 0.98],
    ["Odder", 25.60, 0.95],
    ["Odense", 25.50, 0.68],
    ["Odsherred", 26.30, 0.98],
    ["Randers", 26.00, 0.89],
    ["Rebild", 25.83, 1.20],
    ["Ringkøbing-Skjern", 25.00, 1.05],
    ["Ringsted", 26.10, 0.95],
    ["Roskilde", 25.20, 0.84],
    ["Rudersdal", 23.47, 0.56],
    ["Rødovre", 25.70, 0.72],
    ["Samsø", 25.90, 1.20],
    ["Silkeborg", 25.50, 0.94],
    ["Skanderborg", 26.00, 0.86],
    ["Skive", 25.50, 1.09],
    ["Slagelse", 26.10, 0.96],
    ["Solrød", 24.99, 0.84],
    ["Sorø", 26.30, 0.95],
    ["Stevns", 26.00, 1.10],
    ["Struer", 25.30, 1.20],
    ["Svendborg", 26.30, 1.02],
    ["Syddjurs", 25.90, 0.98],
    ["Sønderborg", 25.70, 0.91],
    ["Thisted", 25.50, 1.27],
    ["Tønder", 25.30, 1.16],
    ["Tårnby", 24.10, 0.61],
    ["Vallensbæk", 25.60, 0.80],
    ["Varde", 25.10, 0.95],
    ["Vejen", 25.80, 1.06],
    ["Vejle", 23.40, 0.89],
    ["Vesthimmerland", 26.30, 1.18],
    ["Viborg", 25.70, 0.93],
    ["Vordingborg", 26.30, 1.02],
    ["Ærø", 26.10, 1.20]
  ];

  // ---------- Kommuner 2026 (bruges, når man vælger skatteår 2026) ----------
  var KOMMUNER_2026 = [
    ["Aabenraa", 25.60, 0.95],
    ["Aalborg", 25.60, 0.98],
    ["Aarhus", 24.52, 0.74],
    ["Albertslund", 25.60, 0.80],
    ["Allerød", 25.30, 0.58],
    ["Assens", 26.10, 0.98],
    ["Ballerup", 25.50, 0.75],
    ["Billund", 24.00, 0.89],
    ["Bornholm", 26.20, 0.93],
    ["Brøndby", 24.30, 0.80],
    ["Brønderslev", 26.30, 1.06],
    ["Dragør", 24.80, 0.61],
    ["Egedal", 25.70, 0.76],
    ["Esbjerg", 26.10, 0.81],
    ["Faaborg-Midtfyn", 26.10, 1.05],
    ["Fanø", 26.10, 1.14],
    ["Favrskov", 25.70, 0.96],
    ["Faxe", 25.80, 1.08],
    ["Fredensborg", 25.30, 0.64],
    ["Fredericia", 25.50, 0.88],
    ["Frederiksberg", 24.50, 0.50],
    ["Frederikshavn", 26.20, 1.03],
    ["Frederikssund", 25.60, 0.96],
    ["Furesø", 24.88, 0.70],
    ["Gentofte", 24.14, 0.38],
    ["Gladsaxe", 23.60, 0.75],
    ["Glostrup", 24.60, 0.80],
    ["Greve", 24.59, 0.81],
    ["Gribskov", 25.40, 0.85],
    ["Guldborgsund", 25.80, 1.16],
    ["Haderslev", 26.30, 0.95],
    ["Halsnæs", 25.70, 0.85],
    ["Hedensted", 25.52, 0.98],
    ["Helsingør", 25.82, 0.63],
    ["Herlev", 23.70, 0.80],
    ["Herning", 25.40, 0.99],
    ["Hillerød", 25.60, 0.69],
    ["Hjørring", 26.21, 1.19],
    ["Holbæk", 25.30, 0.96],
    ["Holstebro", 25.50, 1.08],
    ["Horsens", 25.69, 0.79],
    ["Hvidovre", 25.40, 0.72],
    ["Høje-Taastrup", 24.60, 0.80],
    ["Hørsholm", 23.70, 0.62],
    ["Ikast-Brande", 25.10, 0.97],
    ["Ishøj", 25.00, 0.90],
    ["Jammerbugt", 25.70, 1.20],
    ["Kalundborg", 24.20, 1.01],
    ["Kerteminde", 26.10, 0.98],
    ["Kolding", 25.50, 0.92],
    ["København", 23.39, 0.80],
    ["Køge", 25.26, 0.87],
    ["Langeland", 26.30, 1.14],
    ["Lejre", 25.31, 1.05],
    ["Lemvig", 25.70, 1.27],
    ["Lolland", 26.30, 1.23],
    ["Lyngby-Taarbæk", 24.38, 0.60],
    ["Læsø", 26.30, 1.30],
    ["Mariagerfjord", 25.90, 1.15],
    ["Middelfart", 25.80, 0.90],
    ["Morsø", 25.80, 1.20],
    ["Norddjurs", 26.00, 1.00],
    ["Nordfyns", 26.00, 1.04],
    ["Nyborg", 26.30, 1.00],
    ["Næstved", 25.00, 0.98],
    ["Odder", 25.10, 0.95],
    ["Odense", 25.50, 0.68],
    ["Odsherred", 26.30, 0.98],
    ["Randers", 26.00, 0.89],
    ["Rebild", 25.83, 1.20],
    ["Ringkøbing-Skjern", 25.00, 1.05],
    ["Ringsted", 26.10, 0.95],
    ["Roskilde", 25.20, 0.84],
    ["Rudersdal", 23.47, 0.57],
    ["Rødovre", 25.70, 0.72],
    ["Samsø", 25.90, 1.20],
    ["Silkeborg", 25.50, 0.94],
    ["Skanderborg", 26.00, 0.86],
    ["Skive", 25.50, 1.09],
    ["Slagelse", 26.10, 0.96],
    ["Solrød", 24.99, 0.84],
    ["Sorø", 26.30, 0.95],
    ["Stevns", 26.00, 1.10],
    ["Struer", 25.30, 1.20],
    ["Svendborg", 26.30, 1.02],
    ["Syddjurs", 25.90, 0.98],
    ["Sønderborg", 25.70, 0.91],
    ["Thisted", 25.50, 1.27],
    ["Tønder", 25.30, 1.16],
    ["Tårnby", 24.10, 0.61],
    ["Vallensbæk", 25.60, 0.80],
    ["Varde", 25.10, 0.95],
    ["Vejen", 25.80, 1.06],
    ["Vejle", 23.40, 0.89],
    ["Vesthimmerland", 26.30, 1.18],
    ["Viborg", 25.50, 0.93],
    ["Vordingborg", 26.30, 1.02],
    ["Ærø", 26.10, 1.07]
  ];
  var DEFAULT_KOMMUNE = "København";
  // Skatteår, man kan vælge i beregnerne. Standard = RATES.year.
  var SATSER = { 2027: { R: RATES, K: KOMMUNER }, 2026: { R: RATES_2026, K: KOMMUNER_2026 } };
  var AAR = Object.keys(SATSER).map(Number).sort(function (a, b) { return b - a; });
  function satser(aar) { return SATSER[aar] || SATSER[RATES.year]; }

  function findKommune(name, K) {
    K = K || KOMMUNER;
    for (var i = 0; i < K.length; i++) if (K[i][0] === name) return K[i];
    return findKommune(DEFAULT_KOMMUNE, K);
  }
  function pos(x) { return x > 0 ? x : 0; }
  // Egen ATP-andel pr. måned ud fra timer pr. uge (månedslønnede)
  function atpForTimer(timerUge, R) {
    R = R || RATES;
    var md = timerUge * 52 / 12;
    for (var i = 0; i < R.atpTrin.length; i++) if (md >= R.atpTrin[i][0]) return R.atpTrin[i][1];
    return 0;
  }

  // ---------- Motor (DOM-fri) ----------
  // opts: brutto (kr.), periode ("md"|"aar"), kommune (navn), pension (%), fradrag (kr./år),
  //       kirke (bool), timer (timer pr. uge; styrer ATP) eller fuldtid (bool, ældre parameter).
  //       Alle beløb i resultatet er pr. år.
  function calcYear(o) {
    var S = satser(o.aar), R = S.R;
    var k = findKommune(o.kommune, S.K);
    var kommunePct = k[1] / 100, kirkePct = o.kirke ? k[2] / 100 : 0;
    var gross = o.grossYear;

    var pension = gross * o.pension / 100;
    var atp = o.atpMd * 12;
    var amGrundlag = pos(gross - pension - atp);
    var am = R.am * amGrundlag;
    var pi = amGrundlag - am;                              // personlig indkomst

    var arbejdsindkomst = pos(gross - atp);
    var besk = Math.min(R.beskFradrag * arbejdsindkomst, R.beskFradragMax);
    var job = Math.min(R.jobFradrag * pos(arbejdsindkomst - R.jobFradragGraense), R.jobFradragMax);
    var skattepligtig = pi - besk - job - o.fradrag;

    var kommunalGrundlag = pos(skattepligtig - R.personfradrag);
    var kommuneskat = kommunePct * kommunalGrundlag;
    var kirkeskat = kirkePct * kommunalGrundlag;
    var bundskat = R.bundskat * pos(pi - R.personfradrag);
    var mellemRate = Math.max(0, Math.min(R.mellemskat, R.skatteloft - kommunePct - R.bundskat));
    var mellemskat = mellemRate * pos(pi - R.mellemGraense);
    var topskat = R.topskat * pos(pi - R.topGraense);
    var toptopskat = R.toptopskat * pos(pi - R.toptopGraense);

    var skat = kommuneskat + kirkeskat + bundskat + mellemskat + topskat + toptopskat;
    var netto = gross - pension - atp - am - skat;
    return {
      aar: R.year, kommune: k[0], kommunePct: k[1], kirkePct: o.kirke ? k[2] : 0, mellemRate: mellemRate * 100,
      brutto: gross, pension: pension, atp: atp, amGrundlag: amGrundlag, am: am,
      personligIndkomst: pi, arbejdsindkomst: arbejdsindkomst,
      beskaeftigelsesfradrag: besk, jobfradrag: job, fradrag: o.fradrag, skattepligtig: skattepligtig,
      kommuneskat: kommuneskat, kirkeskat: kirkeskat, bundskat: bundskat, mellemskat: mellemskat,
      topskat: topskat, toptopskat: toptopskat, skat: skat, netto: netto
    };
  }

  function calc(opts) {
    opts = opts || {};
    var num = function (v, d) { v = Number(v); return isFinite(v) && v >= 0 ? v : d; };
    var o = {
      kommune: opts.kommune || DEFAULT_KOMMUNE,
      pension: Math.min(num(opts.pension, 0), 100),
      fradrag: num(opts.fradrag, 0),
      kirke: !!opts.kirke,
      fuldtid: opts.fuldtid !== false,
      aar: satser(Number(opts.aar)).R.year
    };
    var R = satser(o.aar).R;
    // Timer pr. uge styrer ATP-bidraget; uden timer bruges fuldtid (true = fuldt ATP, false = intet ATP)
    var timer = Number(opts.timer);
    o.timer = isFinite(timer) && timer > 0 ? timer : (o.fuldtid ? R.fuldtidTimer : 0);
    o.atpMd = opts.timer != null && opts.timer !== "" ? atpForTimer(o.timer, R) : (o.fuldtid ? R.atpMd : 0);
    var brutto = num(opts.brutto, 0);
    o.grossYear = opts.periode === "aar" ? brutto : brutto * 12;
    var r = calcYear(o);
    // Marginalskat: skat (inkl. AM-bidrag) af de næste 100 kr. i løn efter pension
    var o2 = Object.assign({}, o, { grossYear: o.grossYear + 100 });
    var r2 = calcYear(o2);
    var efterPension = 100 * (1 - o.pension / 100);
    r.marginalskat = efterPension > 0 ? (1 - (r2.netto - r.netto) / efterPension) * 100 : 0;
    r.nettoMd = r.netto / 12;
    r.andel = r.brutto > 0 ? r.netto / r.brutto * 100 : 0;
    r.timer = o.timer;
    r.atpMd = o.atpMd;
    // Deltid: lønnen omregnet til fuld tid (37 timer), pr. måned før skat
    r.fuldtidMd = o.timer > 0 && o.timer < R.fuldtidTimer ? (o.grossYear / 12) * R.fuldtidTimer / o.timer : null;
    r.personfradrag = R.personfradrag;
    return r;
  }

  // Skat af dagpenge, barselsdagpenge o.l. (pr. måned): ingen AM-bidrag og intet beskæftigelses-/jobfradrag,
  // men samme skatteskala (personfradrag, bundskat, kommune-/kirkeskat, mellem-/topskat). Modtagerens eget
  // ATP-bidrag trækkes fra udbetalingen, men giver ikke fradrag (PBL § 19, stk. 2).
  function calcYdelse(opts) {
    opts = opts || {};
    var S = satser(Number(opts.aar)), R = S.R, k = findKommune(opts.kommune || DEFAULT_KOMMUNE, S.K);
    var kommunePct = k[1] / 100, kirkePct = opts.kirke ? k[2] / 100 : 0;
    var ydelse = Math.max(0, Number(opts.ydelseMd) || 0) * 12;
    var atp = Math.max(0, Number(opts.atpMd) || 0) * 12;
    var fradrag = Math.max(0, Number(opts.fradrag) || 0);
    var pi = ydelse;
    var kommunalGrundlag = pos(pi - fradrag - R.personfradrag);
    var kommuneskat = kommunePct * kommunalGrundlag, kirkeskat = kirkePct * kommunalGrundlag;
    var bundskat = R.bundskat * pos(pi - R.personfradrag);
    var mellemRate = Math.max(0, Math.min(R.mellemskat, R.skatteloft - kommunePct - R.bundskat));
    var mellemskat = mellemRate * pos(pi - R.mellemGraense);
    var topskat = R.topskat * pos(pi - R.topGraense);
    var skat = kommuneskat + kirkeskat + bundskat + mellemskat + topskat;
    return { aar: R.year, kommune: k[0], kommunePct: k[1], kirkePct: opts.kirke ? k[2] : 0, ydelseMd: ydelse / 12, atpMd: atp / 12,
      skatMd: skat / 12, nettoMd: (ydelse - atp - skat) / 12, kommuneskat: kommuneskat, kirkeskat: kirkeskat,
      bundskat: bundskat, mellemskat: mellemskat };
  }

  var api = { calc: calc, calcYdelse: calcYdelse, atpForTimer: atpForTimer, RATES: RATES, KOMMUNER: KOMMUNER,
    SATSER: SATSER, AAR: AAR, satser: satser, DEFAULT_KOMMUNE: DEFAULT_KOMMUNE };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.Lonberegner = api;  // bruges af andre værktøjer, fx timeløn-beregneren
  if (typeof document === "undefined") return;

  // ---------- Brugerflade ----------
  var kr = function (x) { return Math.round(x).toLocaleString("da-DK") + " kr."; };
  var pct = function (x, d) { return x.toLocaleString("da-DK", { minimumFractionDigits: d, maximumFractionDigits: d }) + " %"; };
  var STORE = "lonberegner.kommune";

  function init() {
    var form = document.getElementById("lb-form");
    if (!form) return;
    var $ = function (id) { return document.getElementById(id); };
    var sel = $("lb-kommune");
    if (!sel.options.length) {
      KOMMUNER.forEach(function (k) { sel.add(new Option(k[0], k[0])); });
    }
    var saved = null;
    try { saved = localStorage.getItem(STORE); } catch (e) { /* privat vindue o.l. */ }
    sel.value = saved && KOMMUNER.some(function (k) { return k[0] === saved; }) ? saved : DEFAULT_KOMMUNE;

    // Kronebeløb: "40.000" og "40 000" accepteres. Procent: "4,5" og "4.5" accepteres.
    var parseNum = function (s) { return Number(String(s).replace(/[\s.]/g, "").replace(",", ".")) || 0; };
    var parsePct = function (s) { return Number(String(s).replace(",", ".")) || 0; };
    // Forudfyldt løn pr. side: <section id="lonberegner" data-brutto="42000">
    var box = $("lonberegner");
    if (box && box.getAttribute("data-brutto")) $("lb-brutto").value = Number(box.getAttribute("data-brutto")).toLocaleString("da-DK");

    function row(label, md, yr, cls) {
      return '<tr' + (cls ? ' class="' + cls + '"' : "") + '><th scope="row">' + label + "</th><td>" + md + "</td><td>" + yr + "</td></tr>";
    }
    function money(label, v, minus, cls) { var s = minus && v > 0 ? "−" : ""; return row(label, s + kr(v / 12), s + kr(v), cls); }

    function render() {
      var r = calc({
        brutto: parseNum($("lb-brutto").value), periode: $("lb-periode").value, kommune: sel.value,
        pension: parsePct($("lb-pension").value), fradrag: parseNum($("lb-fradrag").value),
        kirke: $("lb-kirke").checked, timer: parsePct($("lb-timer").value) || RATES.fuldtidTimer,
        aar: $("lb-aar") ? $("lb-aar").value : RATES.year
      });
      var th = $("lb-aar-th");
      if (th) th.textContent = "Skatteår " + r.aar;
      $("lb-netto").textContent = kr(r.nettoMd);
      $("lb-sub").textContent = kr(r.netto) + " pr. år · " + pct(r.andel, 1) + " af bruttolønnen · marginalskat " + pct(r.marginalskat, 1);
      var rows = money("Bruttoløn", r.brutto, false) +
        money("Pension (egen andel)", r.pension, true) +
        money("ATP (" + kr(r.atpMd) + "/md.)", r.atp, true) +
        money("AM-bidrag (8 %)", r.am, true) +
        money("Kommuneskat (" + pct(r.kommunePct, 2) + ")", r.kommuneskat, true) +
        (r.kirkeskat > 0 ? money("Kirkeskat (" + pct(r.kirkePct, 2) + ")", r.kirkeskat, true) : "") +
        money("Bundskat (12,01 %)", r.bundskat, true) +
        (r.mellemskat > 0 ? money("Mellemskat (" + pct(r.mellemRate, 2) + ")", r.mellemskat, true) : "") +
        (r.topskat > 0 ? money("Topskat (7,5 %)", r.topskat, true) : "") +
        (r.toptopskat > 0 ? money("Toptopskat (5 %)", r.toptopskat, true) : "");
      $("lb-rows").innerHTML = rows;
      $("lb-total").innerHTML = row("Til udbetaling", kr(r.nettoMd), kr(r.netto));
      var dt = $("lb-deltid");
      if (dt) {
        dt.hidden = r.fuldtidMd == null;
        dt.textContent = r.fuldtidMd == null ? "" : "Omregnet til fuld tid (37 timer): " + kr(r.fuldtidMd) + " pr. måned før skat";
      }
      var samlet = r.am + r.skat;
      $("lb-note").innerHTML = "<strong>Samlet skat inkl. AM-bidrag: " + kr(samlet) + " pr. år (" +
        pct(r.brutto > 0 ? samlet / r.brutto * 100 : 0, 1) + " af bruttolønnen).</strong> " +
        "Fradrag brugt: beskæftigelsesfradrag " + kr(r.beskaeftigelsesfradrag) +
        ", jobfradrag " + kr(r.jobfradrag) + ", personfradrag " + kr(r.personfradrag) +
        (r.fradrag > 0 ? ", øvrige fradrag " + kr(r.fradrag) : "") + " (pr. år). " +
        "Beregningen er vejledende – din præcise skat står i din forskudsopgørelse på " +
        '<a href="https://skat.dk/" rel="noopener" target="_blank">skat.dk</a>.';
    }

    form.addEventListener("input", render);
    form.addEventListener("change", render);
    form.addEventListener("submit", function (e) { e.preventDefault(); render(); });
    sel.addEventListener("change", function () { try { localStorage.setItem(STORE, sel.value); } catch (e) { /* ignorer */ } });
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})(this);
