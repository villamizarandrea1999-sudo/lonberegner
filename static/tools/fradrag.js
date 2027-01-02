/* Fradrag – skatteværdi af kørselsfradrag, fagforening, a-kasse og renteudgifter – lonberegner.dk
 * Ligningsmæssige fradrag (kørsel, fagforening, a-kasse) er værd kommuneskat + kirkeskat.
 * Negativ nettokapitalindkomst (renteudgifter) er værd kommuneskat + kirkeskat + et nedslag på 8 % af den del,
 * der ikke overstiger 50.000 kr. (100.000 kr. for ægtepar) – personskattelovens § 11,
 * Den juridiske vejledning C.A.11.2.5 (https://info.skat.dk/data.aspx?oid=2047228).
 * Kørselsfradrag 2027: https://skat.dk/borger/fradrag/koerselsfradrag/beregn-dit-koerselsfradrag
 * Fagforening højst 7.000 kr. (2027): https://skat.dk/borger/unge-og-studerende/a-kasse/a-kasse-eller-fagforening
 */
(function () {
  "use strict";
  var FR = {
    year: 2027,
    koersel: { fri: 24, graense: 120, sats: 2.44, satsOver: 1.22, satsYder: 2.70 },  // kr. pr. km pr. dag
    fagforeningMax: 7000,
    renteNedslag: 0.08, renteGraense: 50000, renteGraenseGift: 100000
  };

  // Kørselsfradrag pr. år: km er hele turen frem og tilbage pr. arbejdsdag.
  function koersel(kmDag, dage, yder) {
    var k = FR.koersel, km = Math.max(0, kmDag || 0), d = Math.max(0, dage || 0);
    var mellem = Math.max(0, Math.min(km, k.graense) - k.fri);
    var over = Math.max(0, km - k.graense);
    var prDag = yder ? (mellem + over) * k.satsYder : mellem * k.sats + over * k.satsOver;
    return prDag * d;
  }

  // o: { kmDag, dage, yder, fagforening, akasse, renter, gift, kommunePct, kirkePct } (procent som 23.39)
  function beregn(o) {
    var kom = ((o.kommunePct || 0) + (o.kirkePct || 0)) / 100;
    var korsel = koersel(o.kmDag, o.dage, o.yder);
    var fag = Math.min(Math.max(0, o.fagforening || 0), FR.fagforeningMax);
    var akasse = Math.max(0, o.akasse || 0);
    var renter = Math.max(0, o.renter || 0);
    var lign = korsel + fag + akasse;
    var graense = o.gift ? FR.renteGraenseGift : FR.renteGraense;
    var vLign = lign * kom;
    var vRente = renter * kom + Math.min(renter, graense) * FR.renteNedslag;
    return { year: FR.year, koersel: korsel, fagforening: fag, fagforeningAfskaaret: Math.max(0, (o.fagforening || 0) - fag),
      akasse: akasse, renter: renter, ligningsmaessige: lign, vaerdiLign: vLign, vaerdiRente: vRente,
      vaerdiAar: vLign + vRente, vaerdiMd: (vLign + vRente) / 12, pctLign: kom * 100 };
  }

  if (typeof module !== "undefined" && module.exports) module.exports = { beregn: beregn, koersel: koersel, FR: FR };
  if (typeof document === "undefined") return;

  function init() {
    var L = window.Lonberegner;
    var $ = function (id) { return document.getElementById(id); };
    if (!L || !$("fr-form")) return;
    var kr = function (x) { return Math.round(x).toLocaleString("da-DK") + " kr."; };
    var num = function (s) { return Number(String(s).replace(/[\s.]/g, "").replace(",", ".")) || 0; };
    var K = L.satser(FR.year).K;
    var sel = $("fr-kommune");
    if (!sel.options.length) K.forEach(function (k) { sel.add(new Option(k[0], k[0])); });
    try {
      var saved = localStorage.getItem("lonberegner.kommune");
      if (saved && K.some(function (k) { return k[0] === saved; })) sel.value = saved;
    } catch (e) { /* ignorer */ }

    function render() {
      var k = K.filter(function (x) { return x[0] === sel.value; })[0] || K[0];
      var r = beregn({ kmDag: num($("fr-km").value), dage: num($("fr-dage").value), yder: $("fr-yder").checked,
        fagforening: num($("fr-fag").value), akasse: num($("fr-akasse").value), renter: num($("fr-renter").value),
        gift: $("fr-gift").checked, kommunePct: k[1], kirkePct: $("fr-kirke").checked ? k[2] : 0 });
      $("fr-md").textContent = kr(r.vaerdiMd);
      $("fr-sub").textContent = "Ca. " + kr(r.vaerdiAar) + " mindre i skat om året med satserne for " + r.year + ".";
      $("fr-list").innerHTML =
        "<div><dt>Kørselsfradrag</dt><dd>" + kr(r.koersel) + "</dd></div>" +
        "<div><dt>Fagforening (højst " + kr(FR.fagforeningMax) + ")</dt><dd>" + kr(r.fagforening) + "</dd></div>" +
        "<div><dt>A-kasse</dt><dd>" + kr(r.akasse) + "</dd></div>" +
        "<div><dt>Ligningsmæssige fradrag i alt</dt><dd>" + kr(r.ligningsmaessige) + "</dd></div>" +
        "<div><dt>Værdi af dem (" + r.pctLign.toFixed(2).replace(".", ",") + " %)</dt><dd>" + kr(r.vaerdiLign) + "</dd></div>" +
        "<div><dt>Værdi af renteudgifter</dt><dd>" + kr(r.vaerdiRente) + "</dd></div>" +
        "<div><dt>Mindre skat pr. år ca.</dt><dd>" + kr(r.vaerdiAar) + "</dd></div>";
    }
    $("fr-form").addEventListener("input", render);
    $("fr-form").addEventListener("change", render);
    $("fr-form").addEventListener("submit", function (e) { e.preventDefault(); render(); });
    sel.addEventListener("change", function () { try { localStorage.setItem("lonberegner.kommune", sel.value); } catch (e) { /* ignorer */ } });
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
