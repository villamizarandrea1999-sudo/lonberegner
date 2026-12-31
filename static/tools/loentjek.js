/* Løntjek – lonberegner.dk
 * Sammenligner din månedsløn (før skat, uden pension) med den typiske løn i dit fag og viser løn efter skat
 * med samme motor som lønberegneren (window.Lonberegner.calc).
 * Data er de samme tal, som står på fagsiderne og på /loenberegner-fag/ – opdater dem sammen.
 *   m = median uden pension, mi = median inkl. pension, q1/q3 = kvartiler uden pension (hvor vi har dem),
 *   r = [laveste grundløn, højeste centrale løntrin] uden pension (overenskomst), hvor vi ikke har en median.
 */
(function () {
  "use strict";
  var DST = "Danmarks Statistik, 2025 (medianløn, fuld tid)";
  var FAG = [
    { n: "Advokat (jurist)", m: 69749, mi: 78542, u: "/loenberegner-jurist/", s: DST + ", alle sektorer" },
    { n: "Butiksansat (salg i butik)", m: 28827, mi: 31609, s: DST + ", alle sektorer" },
    { n: "Elektriker", m: 43958, mi: 49715, s: DST + ", alle sektorer" },
    { n: "Ergoterapeut", m: 39395, mi: 46802, q1: 36666, q3: 42063, u: "/loenberegner-ergoterapeut/", s: DST + ", offentligt ansatte" },
    { n: "Fysioterapeut", m: 38804, mi: 46047, q1: 36462, q3: 41407, u: "/loenberegner-fysioterapeut/", s: DST + ", offentligt ansatte" },
    { n: "Jordemoder", m: 43458, mi: 50164, s: DST + ", offentligt ansatte" },
    { n: "Kok", m: 32989, mi: 36647, s: DST + ", alle sektorer" },
    { n: "Kontorarbejde (fx kontorassistent)", m: 39247, mi: 44981, s: DST + ", alle sektorer" },
    { n: "Lastbilchauffør", m: 37573, mi: 42502, s: DST + ", alle sektorer" },
    { n: "Læge (yngre læge)", m: 50628, mi: 60181, q1: 44909, q3: 56796, u: "/loenberegner-laege/", s: DST + ", offentligt ansatte" },
    { n: "Lærer (folkeskole)", m: 45261, mi: 53159, s: DST + ", offentligt ansatte" },
    { n: "Murer", m: 42518, mi: 47948, s: DST + ", alle sektorer" },
    { n: "Politi", m: 40457, mi: 48025, s: DST + ", offentligt ansatte" },
    { n: "Pædagog", m: 38644, mi: 44862, q1: 35173, q3: 40961, u: "/loenberegner-paedagog/", s: DST + ", offentligt ansatte" },
    { n: "Pædagogisk assistent", r: [28230, 32538], u: "/loenberegner-paedagogisk-assistent/", s: "FOA, Lønmagasin pr. 1.10.2026 (grundløn fra start til efter 8 år, kommune)" },
    { n: "Pædagogmedhjælper", r: [25575, 30085], u: "/loenberegner-paedagogmedhjaelper/", s: "FOA, Lønmagasin pr. 1.10.2026 (grundløn fra start til efter 11 år, kommune)" },
    { n: "Socialpædagog", m: 40848, mi: 46855, u: "/loenberegner-paedagog/", s: DST + ", offentligt ansatte" },
    { n: "Socialrådgiver", m: 39125, mi: 45651, s: DST + ", offentligt ansatte" },
    { n: "Softwareudvikler (IT)", m: 58705, mi: 66853, s: DST + ", alle sektorer" },
    { n: "SOSU-assistent", m: 40245, mi: 45553, u: "/loenberegner-sosu-assistent/", s: DST + ", offentligt ansatte" },
    { n: "SOSU-hjælper", m: 35416, mi: 39589, u: "/loenberegner-sosu-hjaelper/", s: DST + ", offentligt ansatte" },
    { n: "Handicaphjælper (BPA)", r: [25122, 30189], u: "/loenberegner-handicaphjaelper/", s: "Dansk Erhverv og FOA, BPA Løn Beregner pr. 1.10.2026 (grundløn fra ufaglært, område 0, til SOSU-assistent, område 4, fuld tid)" },
    { n: "Sundhedsplejerske", r: [32866, 40003], u: "/loenberegner-sundhedsplejerske/", s: "Dansk Sygeplejeråd og Sundhedskartellet, satser pr. 1.10.2026 (grundløn fra start til efter 10 år, kommune)" },
    { n: "Sygeplejerske", m: 43979, mi: 50170, q1: 39796, q3: 49409, u: "/loenberegner-sygeplejerske/", s: DST + ", offentligt ansatte" },
    { n: "Tømrer", m: 40385, mi: 45643, s: DST + ", alle sektorer" },
    { n: "VVS-montør", m: 46319, mi: 52364, s: DST + ", alle sektorer" }
  ];

  function init() {
    var L = window.Lonberegner;
    var $ = function (id) { return document.getElementById(id); };
    if (!L || !$("lt-form")) return;
    var kr = function (x) { return Math.round(x).toLocaleString("da-DK") + " kr."; };
    var num = function (s) { return Number(String(s).replace(/[\s.]/g, "").replace(",", ".")) || 0; };
    var fagSel = $("lt-fag"), komSel = $("lt-kommune");
    if (!fagSel.options.length) FAG.forEach(function (f, i) { fagSel.add(new Option(f.n, String(i))); });
    if (!komSel.options.length) L.KOMMUNER.forEach(function (k) { komSel.add(new Option(k[0], k[0])); });
    try {
      var saved = localStorage.getItem("lonberegner.kommune");
      if (saved && L.KOMMUNER.some(function (k) { return k[0] === saved; })) komSel.value = saved;
    } catch (e) { /* ignorer */ }
    // ?fag=Sygeplejerske forvælger et fag (fx fra links på fagsiderne)
    var qp = (location.search.match(/[?&]fag=([^&]+)/) || [])[1];
    if (qp) { var want = decodeURIComponent(qp).toLowerCase(); FAG.forEach(function (f, i) { if (f.n.toLowerCase().indexOf(want) === 0) fagSel.value = String(i); }); }

    function verdict(f, lon) {
      if (f.r) {
        if (lon < f.r[0] * 0.98) return ["under", "Under overenskomstens grundløn"];
        if (lon <= f.r[1] * 1.02) return ["omkring", "Inden for overenskomstens løntrin"];
        return ["over", "Over overenskomstens centrale løntrin"];
      }
      if (f.q1) {
        if (lon < f.q1) return ["under", "Lav – under de 25 % laveste lønninger i faget"];
        if (lon < f.m * 0.97) return ["under", "Under medianen i faget"];
        if (lon <= f.m * 1.03) return ["omkring", "Omkring medianen i faget"];
        if (lon <= f.q3) return ["over", "Over medianen i faget"];
        return ["over", "Høj – blandt de 25 % højeste lønninger i faget"];
      }
      if (lon < f.m * 0.95) return ["under", "Under medianen i faget"];
      if (lon <= f.m * 1.05) return ["omkring", "Omkring medianen i faget"];
      return ["over", "Over medianen i faget"];
    }

    function render() {
      var f = FAG[Number(fagSel.value) || 0];
      var lon = num($("lt-lon").value);
      var aar = $("lt-aar") ? $("lt-aar").value : L.RATES.year;
      var r = L.calc({ brutto: lon, kommune: komSel.value, kirke: $("lt-kirke").checked, pension: 0, aar: aar });
      var v = verdict(f, lon);
      var box = $("lt-verdict");
      box.textContent = lon > 0 ? v[1] : "Skriv din løn";
      var diff = lon - (f.r ? (lon < f.r[0] ? f.r[0] : lon > f.r[1] ? f.r[1] : lon) : f.m);
      $("lt-sub").textContent = lon > 0 && diff !== 0
        ? (diff > 0 ? kr(diff) + " over " : kr(-diff) + " under ") + (f.r ? "overenskomstens interval" : "medianen") + " pr. måned"
        : "";
      var rows = "<div><dt>Din løn før skat</dt><dd>" + kr(lon) + "</dd></div>" +
        "<div><dt>Din løn efter skat ca.</dt><dd>" + kr(r.nettoMd) + "</dd></div>";
      if (f.r) {
        rows += "<div><dt>Overenskomstløn i faget</dt><dd>" + kr(f.r[0]) + " – " + kr(f.r[1]) + "</dd></div>";
      } else {
        rows += "<div><dt>Medianløn uden pension</dt><dd>" + kr(f.m) + "</dd></div>";
        if (f.q1) rows += "<div><dt>Halvdelen tjener mellem</dt><dd>" + kr(f.q1) + " – " + kr(f.q3) + "</dd></div>";
        rows += "<div><dt>Medianløn inkl. pension</dt><dd>" + kr(f.mi) + "</dd></div>";
        rows += "<div><dt>Medianløn efter skat ca.</dt><dd>" + kr(L.calc({ brutto: f.m, kommune: komSel.value, kirke: $("lt-kirke").checked, pension: 0, aar: aar }).nettoMd) + "</dd></div>";
      }
      $("lt-list").innerHTML = rows;
      $("lt-src").innerHTML = "Kilde: " + f.s + "." + (f.u ? ' <a href="' + f.u + '">Se mere om løn som ' + f.n.replace(/ \(.*\)$/, "").toLowerCase() + " →</a>" : "");
    }
    $("lt-form").addEventListener("input", render);
    $("lt-form").addEventListener("change", render);
    $("lt-form").addEventListener("submit", function (e) { e.preventDefault(); render(); });
    komSel.addEventListener("change", function () { try { localStorage.setItem("lonberegner.kommune", komSel.value); } catch (e) { /* ignorer */ } });
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
