/* Dagpenge efter skat – lonberegner.dk
 * Dagpenge = 90 % af lønnen efter AM-bidrag (8 %), højst den højeste sats. Skat med lønberegnerens skatteskala
 * (window.Lonberegner.calcYdelse): intet AM-bidrag og intet beskæftigelsesfradrag af dagpenge.
 * Satser 2026: Vejledning om satser mv. på arbejdsløshedsforsikringens område 2026 (VEJ nr. 10230 af 9.12.2025).
 */
(function () {
  "use strict";
  var DP = {
    fuld: { max: 22041, maxBesk: 26198, timer: 160.33 },   // kr. pr. måned; timer med dagpenge pr. måned
    deltid: { max: 14694, maxBesk: 17465, timer: 130 },
    atpTime: 1.42,                                          // modtagerens ATP-bidrag pr. time med dagpenge
    andel: 0.9, am: 0.08
  };

  function dagpenge(lonMd, forsikring, besk) {
    var d = DP[forsikring] || DP.fuld;
    var loft = besk ? d.maxBesk : d.max;
    var beregnet = lonMd > 0 ? lonMd * (1 - DP.am) * DP.andel : loft;
    return { dagpenge: Math.min(beregnet, loft), loft: loft, atp: DP.atpTime * d.timer,
      hoejesteVed: loft / ((1 - DP.am) * DP.andel) };
  }
  if (typeof module !== "undefined" && module.exports) module.exports = { dagpenge: dagpenge, DP: DP };
  if (typeof document === "undefined") return;

  function init() {
    var L = window.Lonberegner;
    var $ = function (id) { return document.getElementById(id); };
    if (!L || !L.calcYdelse || !$("dp-form")) return;
    var kr = function (x) { return Math.round(x).toLocaleString("da-DK") + " kr."; };
    var num = function (s) { return Number(String(s).replace(/[\s.]/g, "").replace(",", ".")) || 0; };
    var sel = $("dp-kommune");
    if (!sel.options.length) L.KOMMUNER.forEach(function (k) { sel.add(new Option(k[0], k[0])); });
    try {
      var saved = localStorage.getItem("lonberegner.kommune");
      if (saved && L.KOMMUNER.some(function (k) { return k[0] === saved; })) sel.value = saved;
    } catch (e) { /* ignorer */ }

    function render() {
      var hoejeste = $("dp-hoejeste").checked;
      $("dp-lon").disabled = hoejeste;
      var d = dagpenge(hoejeste ? 0 : num($("dp-lon").value), $("dp-forsikring").value, $("dp-besk").checked);
      var r = L.calcYdelse({ ydelseMd: d.dagpenge, atpMd: d.atp, kommune: sel.value, kirke: $("dp-kirke").checked });
      $("dp-netto").textContent = kr(r.nettoMd);
      $("dp-sub").textContent = d.dagpenge >= d.loft - 0.5
        ? "Du får den højeste sats (" + kr(d.loft) + " før skat). Den nås ved en løn på ca. " + kr(d.hoejesteVed) + " om måneden."
        : "90 % af din løn efter AM-bidrag – under den højeste sats på " + kr(d.loft) + ".";
      $("dp-list").innerHTML =
        "<div><dt>Dagpenge før skat</dt><dd>" + kr(d.dagpenge) + "</dd></div>" +
        "<div><dt>AM-bidrag</dt><dd>0 kr.</dd></div>" +
        "<div><dt>ATP-bidrag (din andel)</dt><dd>" + kr(r.atpMd) + "</dd></div>" +
        "<div><dt>A-skat ca.</dt><dd>" + kr(r.skatMd) + "</dd></div>" +
        "<div><dt>Udbetalt pr. måned ca.</dt><dd>" + kr(r.nettoMd) + "</dd></div>";
    }
    $("dp-form").addEventListener("input", render);
    $("dp-form").addEventListener("change", render);
    $("dp-form").addEventListener("submit", function (e) { e.preventDefault(); render(); });
    sel.addEventListener("change", function () { try { localStorage.setItem("lonberegner.kommune", sel.value); } catch (e) { /* ignorer */ } });
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
