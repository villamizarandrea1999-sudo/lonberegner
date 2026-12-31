/* Trækprocent-beregner – lonberegner.dk
 * Skøn over trækprocent og månedsfradrag med samme motor som lønberegneren (window.Lonberegner.calc).
 * Trækprocent = kommuneskat + evt. kirkeskat + bundskat. Månedsfradraget sættes, så A-skatten over året
 * svarer til den skat (uden AM-bidrag), som lønberegneren regner ud. Uden pension, fuldt ATP.
 * Skattestyrelsens præcise tal står på skattekortet / i forskudsopgørelsen.
 */
(function () {
  "use strict";
  // Skøn ud fra et calc()-resultat (pr. måned). Lønsedlen: brutto − ATP − AM-bidrag − (A-indkomst − fradrag) × trækprocent
  // = udbetalt, så ATP skal med, hvis man regner efter i hånden.
  function estimate(r, RATES) {
    var tp = r.kommunePct + r.kirkePct + RATES.bundskat * 100;
    var aIndkomst = r.personligIndkomst / 12;               // A-indkomst pr. md. (efter ATP og AM-bidrag)
    var mf = r.skat > 0 ? Math.max(0, aIndkomst - (r.skat / 12) / (tp / 100)) : aIndkomst;
    return { traekprocent: tp, maanedsfradrag: mf, aIndkomst: aIndkomst, atp: r.atp / 12, am: r.am / 12,
      aSkat: r.skat / 12, udbetalt: r.nettoMd };
  }
  if (typeof module !== "undefined" && module.exports) module.exports = { estimate: estimate };
  if (typeof document === "undefined") return;
  function init() {
    var L = window.Lonberegner;
    var $ = function (id) { return document.getElementById(id); };
    if (!L || !$("tp-form")) return;
    var kr = function (x) { return Math.round(x).toLocaleString("da-DK") + " kr."; };
    var pct = function (x) { return x.toLocaleString("da-DK", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " %"; };
    var num = function (s) { return Number(String(s).replace(/[\s.]/g, "").replace(",", ".")) || 0; };
    var sel = $("tp-kommune");
    if (!sel.options.length) L.KOMMUNER.forEach(function (k) { sel.add(new Option(k[0], k[0])); });
    try {
      var saved = localStorage.getItem("lonberegner.kommune");
      if (saved && L.KOMMUNER.some(function (k) { return k[0] === saved; })) sel.value = saved;
    } catch (e) { /* ignorer */ }

    function render() {
      var aar = $("tp-aar") ? Number($("tp-aar").value) : L.RATES.year;
      var R = L.satser ? L.satser(aar).R : L.RATES;
      var r = L.calc({ brutto: num($("tp-lon").value), periode: $("tp-periode").value, kommune: sel.value,
        kirke: $("tp-kirke").checked, fradrag: num($("tp-fradrag").value), pension: 0, aar: aar });
      var e = estimate(r, R), tp = e.traekprocent, mf = e.maanedsfradrag;
      $("tp-pct").textContent = pct(tp);
      $("tp-list").innerHTML =
        "<div><dt>Månedsfradrag ca.</dt><dd>" + kr(mf) + "</dd></div>" +
        "<div><dt>Fradrag pr. 14. dag ca.</dt><dd>" + kr(mf * 12 / 26) + "</dd></div>" +
        "<div><dt>Årsfradrag ca.</dt><dd>" + kr(mf * 12) + "</dd></div>" +
        "<div><dt>ATP-bidrag pr. måned</dt><dd>" + kr(e.atp) + "</dd></div>" +
        "<div><dt>AM-bidrag pr. måned ca.</dt><dd>" + kr(e.am) + "</dd></div>" +
        "<div><dt>A-skat pr. måned ca.</dt><dd>" + kr(e.aSkat) + "</dd></div>" +
        "<div><dt>Udbetalt pr. måned ca.</dt><dd>" + kr(r.nettoMd) + "</dd></div>";
      $("tp-sub").textContent = r.mellemskat > 0
        ? "Du betaler mellemskat – Skattestyrelsens skattekort kan derfor se anderledes ud end skønnet."
        : "Kommuneskat " + pct(r.kommunePct) + (r.kirkePct ? " + kirkeskat " + pct(r.kirkePct) : "") + " + bundskat " + pct(R.bundskat * 100);
    }
    $("tp-form").addEventListener("input", render);
    $("tp-form").addEventListener("change", render);
    $("tp-form").addEventListener("submit", function (e) { e.preventDefault(); render(); });
    sel.addEventListener("change", function () { try { localStorage.setItem("lonberegner.kommune", sel.value); } catch (e) { /* ignorer */ } });
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
