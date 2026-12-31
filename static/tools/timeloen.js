/* Timeløn til månedsløn – lonberegner.dk
 * Bruger samme motor (Lonberegner.calc fra lonberegner.js), så tallene altid passer med lønberegneren.
 * Månedsløn = timeløn × timer pr. uge × 52 / 12 (37 timer = 160,33 timer pr. måned).
 */
(function () {
  "use strict";
  function init() {
    var L = window.Lonberegner;
    var $ = function (id) { return document.getElementById(id); };
    if (!L || !$("tl-form")) return;
    var kr = function (x) { return Math.round(x).toLocaleString("da-DK") + " kr."; };
    var kr2 = function (x) { return x.toLocaleString("da-DK", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " kr."; };
    var num = function (s) { return Number(String(s).replace(/[\s.]/g, "").replace(",", ".")) || 0; };
    var dec = function (s) { return Number(String(s).replace(",", ".")) || 0; };
    var sel = $("tl-kommune");
    if (!sel.options.length) L.KOMMUNER.forEach(function (k) { sel.add(new Option(k[0], k[0])); });
    try {
      var saved = localStorage.getItem("lonberegner.kommune");
      if (saved && L.KOMMUNER.some(function (k) { return k[0] === saved; })) sel.value = saved;
    } catch (e) { /* ignorer */ }

    function render() {
      var timer = dec($("tl-timer").value) || 37;
      var perMd = timer * 52 / 12;
      var kirke = $("tl-kirke").checked;
      var aar = $("tl-aar") ? $("tl-aar").value : L.RATES.year;
      // Timeløn -> månedsløn
      var tl = dec($("tl-timeloen").value);
      var md = tl * perMd;
      var r = L.calc({ brutto: md, kommune: sel.value, kirke: kirke, timer: timer, pension: 0, aar: aar });
      $("tl-md").textContent = kr(md);
      $("tl-a").innerHTML = "<div><dt>Timer pr. måned</dt><dd>" + perMd.toLocaleString("da-DK", { maximumFractionDigits: 2 }) + "</dd></div>" +
        "<div><dt>Årsløn før skat</dt><dd>" + kr(md * 12) + "</dd></div>" +
        "<div><dt>Udbetalt pr. måned ca.</dt><dd>" + kr(r.nettoMd) + "</dd></div>" +
        "<div><dt>Udbetalt pr. time ca.</dt><dd>" + kr2(perMd > 0 ? r.nettoMd / perMd : 0) + "</dd></div>";
      // Månedsløn -> timeløn
      var md2 = num($("tl-maanedsloen").value);
      var t2 = perMd > 0 ? md2 / perMd : 0;
      var r2 = L.calc({ brutto: md2, kommune: sel.value, kirke: kirke, timer: timer, pension: 0, aar: aar });
      $("tl-time").textContent = kr2(t2);
      $("tl-b").innerHTML = "<div><dt>Udbetalt pr. måned ca.</dt><dd>" + kr(r2.nettoMd) + "</dd></div>" +
        "<div><dt>Udbetalt pr. time ca.</dt><dd>" + kr2(perMd > 0 ? r2.nettoMd / perMd : 0) + "</dd></div>";
    }
    $("tl-form").addEventListener("input", render);
    $("tl-form").addEventListener("change", render);
    $("tl-form").addEventListener("submit", function (e) { e.preventDefault(); render(); });
    sel.addEventListener("change", function () { try { localStorage.setItem("lonberegner.kommune", sel.value); } catch (e) { /* ignorer */ } });
    render();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
