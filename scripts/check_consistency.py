"""Konsistenstjek af tal på lonberegner.dk – kør efter `python build.py`:

    python scripts/check_consistency.py

Tjekker den byggede side i dist/:
  1. Fagdata: løntjek-værktøjets tal (static/tools/loentjek.js) = tabellen på /loenberegner-fag/ = fagsiden.
  2. Tabeller: hvert "udbetalt"/"netto"-tal skal kunne genskabes med calc() (±5 kr.) ud fra et andet tal i rækken
     og de gængse antagelser (kommune, kirkeskat, 0/4 % pension, timer).
  3. Tekst: sætninger med "udbetalt"/"efter skat", hvis tal ikke kan genskabes, listes til manuel kontrol.
  4. Satser (indeværende skatteår = RATES.year, fx 2027): tal, der står ved personfradrag, bundskat,
     beskæftigelsesfradrag osv., skal svare til RATES. Det forrige års grænser (RATES_<år-1>) må kun stå, hvor året
     eller "før"/"fra … til" står lige ved – ellers FEJL. RATES.year må ikke være ældre end kalenderåret.
  5. Kommuneskat: "Kommune (xx,xx %)" og kommunetabeller skal svare til KOMMUNER.
Afslutter med kode 1, hvis der er fejl (FEJL), ellers 0. "TJEK" er punkter til manuel gennemgang.
"""
import datetime
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
TOL = 5
errors, reviews = [], []


def fejl(msg):
    errors.append(msg)


def tjek(msg):
    reviews.append(msg)


def node_json(code):
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, check=True).stdout)


api = node_json("const a=require('./static/tools/lonberegner.js');"
                "console.log(JSON.stringify({R:a.RATES,K:a.KOMMUNER,P:(a.SATSER[a.RATES.year-1]||{}).R||null}))")
RATES, KOMMUNER, PREV = api["R"], api["K"], api["P"]
KOM = {k[0]: (k[1], k[2]) for k in KOMMUNER}

# ---------- calc() i batch via Node ----------
_cache = {}


def calc_many(inputs):
    keys = [json.dumps(i, sort_keys=True) for i in inputs]
    todo = sorted({k for k in keys if k not in _cache})
    if todo:
        res = subprocess.run(["node", str(ROOT / "scripts" / "calc_batch.js")], input="[" + ",".join(todo) + "]",
                             capture_output=True, text=True, encoding="utf-8", cwd=ROOT, check=True).stdout
        for k, v in zip(todo, json.loads(res)):
            _cache[k] = v
    return [_cache[k] for k in keys]


def num(s):
    """'26.560' -> 26560, '35,40' -> 35.4"""
    return float(s.replace(".", "").replace(",", "."))


AMOUNT = re.compile(r"(?<![\d,.])(\d{1,3}(?:\.\d{3})+|\d{4,6})(?:,\d+)?(?![\d%])(?!\s*%)")


def amounts(text):
    return [num(m) for m in AMOUNT.findall(text.replace("\u2009", "").replace("\xa0", " "))]


def strip(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ")


def pages():
    for f in sorted(DIST.rglob("index.html")):
        rel = "/" + f.parent.relative_to(DIST).as_posix() + "/"
        rel = "/" if rel == "/./" else rel
        if rel.startswith(("/kategori/", "/blog/", "/side/")) or rel.count("/") > 2 and not rel.startswith("/loen"):
            continue
        yield rel, f.read_text(encoding="utf-8")


PAGES = dict(pages())


def main_html(s):
    m = re.search(r"<main.*?</main>", s, re.S)
    return m.group(0) if m else s


# ---------- 1. Fagdata ----------
def check_fag():
    js = (ROOT / "static/tools/loentjek.js").read_text(encoding="utf-8")
    arr = re.search(r"var DST = (\".*?\");\s*var FAG = (\[.*?\]);", js, re.S)
    fag = node_json(f"const DST={arr.group(1)};console.log(JSON.stringify({arr.group(2)}))")
    hub = strip(main_html(PAGES["/loenberegner-fag/"]))
    hub_rows = {}
    for t in re.findall(r"<table.*?</table>", main_html(PAGES["/loenberegner-fag/"]), re.S):
        for tr in re.findall(r"<tr>(.*?)</tr>", t, re.S)[1:]:
            cells = [strip(c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            name = re.sub(r"\s*[¹²³]\s*$", "", cells[0]).strip()
            hub_rows[name] = [amounts(c) for c in cells[1:]]
    nets = calc_many([{"brutto": f["m"]} for f in fag if "m" in f])
    i = 0
    for f in fag:
        n = f["n"]
        if "m" in f:
            net = nets[i][0]; i += 1
            row = next((v for k, v in hub_rows.items() if k.startswith(n.split(" (")[0])), None)
            if row is None:
                fejl(f"Fag: '{n}' står i løntjek, men ikke i tabellen på /loenberegner-fag/")
            else:
                mi, m, ud = (row[0] or [None])[0], (row[1] or [None])[0], (row[2] or [None])[0]
                if mi != f["mi"] or m != f["m"]:
                    fejl(f"Fag: '{n}' løntjek mi/m={f['mi']}/{f['m']}, hub={mi}/{m}")
                if ud is None or abs(ud - net) > TOL:
                    fejl(f"Fag: '{n}' hub udbetalt {ud}, calc({f['m']}) = {net:.0f}")
        if "u" in f:
            page = PAGES.get(f["u"])
            if not page:
                fejl(f"Fag: '{n}' linker til {f['u']}, som ikke findes"); continue
            txt = strip(main_html(page))
            for key in ("m", "mi", "q1", "q3"):
                if key in f and f"{f[key]:,}".replace(",", ".") not in txt:
                    fejl(f"Fag: '{n}' {key}={f[key]} fra løntjek står ikke på {f['u']}")
            for v in f.get("r", []):
                if f"{v:,}".replace(",", ".") not in txt:
                    fejl(f"Fag: '{n}' grundløn {v} fra løntjek står ikke på {f['u']}")
    for name in hub_rows:
        if not any(name.startswith(f["n"].split(" (")[0]) for f in fag):
            fejl(f"Fag: '{name}' står i /loenberegner-fag/, men ikke i løntjek")
    return fag


# ---------- 2. Tabeller ----------
NET_COL = re.compile(r"udbetalt|netto|efter skat|københavn|kommune med|læsø", re.I)
SKIP_COL = re.compile(r"skat inkl|forskel|mindre end|pension pr|pr\. år|ATP|sats|skatteprocent|marginal", re.I)
KOM_PCT = re.compile(r"([A-ZÆØÅ][\wæøåÆØÅ\-]+(?:\s[A-ZÆØÅ][\wæøå]+)?)\s*\((\d\d,\d\d) %\)")


def candidates(bruttos, kommuner, timer):
    out = []
    for b in bruttos:
        for k in kommuner:
            for kirke in (False, True):
                for pen in (0, 4):
                    for t in timer:
                        o = {"brutto": b, "kommune": k, "kirke": kirke, "pension": pen}
                        if t:
                            o["timer"] = t
                        out.append(o)
    return out


YDELSE_PAGES = {"/dagpenge-efter-skat/"}


def check_tables():
    for path, s in PAGES.items():
        if path in YDELSE_PAGES:
            continue  # dagpenge beskattes uden AM-bidrag/beskæftigelsesfradrag – testes i tests/calc.test.js
        body = main_html(s)
        for ti, tm in enumerate(re.finditer(r"<table.*?</table>", body, re.S)):
            t = tm.group(0)
            before = strip(body[max(0, tm.start() - 1500):tm.start()])
            table_srcs = [v for v in amounts(before) if v >= 10000]
            heads = [strip(h).strip() for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]
            rows = [[strip(c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)]
            rows = [r for r in rows if r]
            if not heads or not rows:
                continue
            net_cols = [i for i, h in enumerate(heads) if NET_COL.search(h) and not SKIP_COL.search(h)]
            skip_cols = {i for i, h in enumerate(heads) if SKIP_COL.search(h) and i not in net_cols}
            if not net_cols or len(rows) > 60 and "kommune" not in heads[1].lower():
                pass
            if not net_cols:
                continue
            head_kom = [m.group(1) for h in heads for m in KOM_PCT.finditer(h) if m.group(1) in KOM]
            if any("26,30" in h for h in heads):
                head_kom.append("Læsø")
            timer_col = next((i for i, h in enumerate(heads) if h.lower().startswith("timer pr. uge")), None)
            for r in rows:
                kommuner = ["København"] + head_kom + [c for c in r if c in KOM]
                timer = [None]
                if timer_col is not None and timer_col < len(r):
                    tv = amounts(r[timer_col]) or [float(x) for x in re.findall(r"\d+", r[timer_col])]
                    timer = [tv[0]] if tv else [None]
                srcs = [v for i, c in enumerate(r) if i not in net_cols and i not in skip_cols and i != timer_col for v in amounts(c)]
                # timeløn-tabeller: brutto = timeløn × 160,33
                if heads[0].lower().startswith("timeløn") and srcs:
                    srcs.append(round(srcs[0] * 160.33))
                srcs = [v for v in srcs if v >= 5000]
                if not srcs:
                    srcs = table_srcs
                if not srcs:
                    continue
                cands = candidates(srcs, list(dict.fromkeys(kommuner)), timer)
                nets = [n for n, _ in calc_many(cands)]
                for ci in net_cols:
                    if ci >= len(r):
                        continue
                    for target in amounts(r[ci]):
                        best = min(nets, key=lambda n: abs(n - target))
                        if 1.01 < abs(best - target) <= TOL:  # under 1 kr.: brutto vist afrundet
                            tjek(f"Afrunding {path} #{ti} '{heads[ci]}' række '{r[0]}': {target:.0f} kr., calc() {best:.2f}")
                        if abs(best - target) > TOL:
                            fejl(f"Tabel {path} #{ti} '{heads[ci]}' række '{r[0]}': {target:.0f} kr. – nærmeste calc() {best:.0f}")


# ---------- 3. Tekst ----------
def check_text():
    for path, s in PAGES.items():
        body = main_html(s)
        body = re.sub(r"<table.*?</table>|<script.*?</script>|<form.*?</form>", " ", body, flags=re.S)
        for para in re.findall(r"<(?:p|li)[^>]*>(.*?)</(?:p|li)>", body, re.S):
            txt = strip(para)
            if not re.search(r"udbetalt|efter skat|netto", txt, re.I):
                continue
            vals = [v for v in amounts(txt) if v >= 5000]
            if len(vals) < 2:
                continue
            kommuner = ["København"] + [m.group(1) for m in KOM_PCT.finditer(txt) if m.group(1) in KOM]
            kommuner += [k for k in KOM if re.search(rf"\b{re.escape(k)}\b", txt)]
            cands = candidates(vals, list(dict.fromkeys(kommuner))[:4], [None])
            res = calc_many(cands)
            explained = set()
            for o, (net, tax) in zip(cands, res):
                for v in vals:
                    if v != o["brutto"] and (abs(net - v) <= TOL or abs(net * 12 - v) <= 12 * TOL or abs(tax - v) <= TOL
                                             or abs(tax * 12 - v) <= 12 * TOL):
                        explained.update({v, o["brutto"]})
            loose = [v for v in vals if v not in explained]
            if explained and loose:
                tjek(f"Tekst {path}: tal uden calc()-forklaring {[int(v) for v in loose]} i: {txt[:160]}…")


# ---------- 4. Satser ----------
def fmt(n):
    return f"{n:,.0f}".replace(",", ".")


def pct(x):
    return f"{x * 100:.2f}".rstrip("0").rstrip(".").replace(".", ",")


RATE_TERMS = {
    r"personfradrag": [fmt(RATES["personfradrag"])],
    r"bundskat": [pct(RATES["bundskat"])],
    r"beskæftigelsesfradrag": [pct(RATES["beskFradrag"]), fmt(RATES["beskFradragMax"])],
    r"jobfradrag": [pct(RATES["jobFradrag"]), fmt(RATES["jobFradragGraense"]), fmt(RATES["jobFradragMax"])],
    r"mellemskat": [pct(RATES["mellemskat"]), fmt(RATES["mellemGraense"])],
    r"(?<!top)topskat": [pct(RATES["topskat"]), fmt(RATES["topGraense"])],
    r"toptopskat": [pct(RATES["toptopskat"]), fmt(RATES["toptopGraense"])],
    r"AM-bidrag": [pct(RATES["am"])],
    r"skatteloft": [pct(RATES["skatteloft"])],
}
# Kendte 2025-værdier, som ikke må stå som aktuelle satser
OLD_2025 = {"51.600": "personfradrag 2025", "611.800": "topskattegrænse 2025", "55.600": "beskæftigelsesfradrag max 2025",
            "12,30 %": "beskæftigelsesfradrag 2025", "2.900": "jobfradrag max 2025", "224.500": "jobfradrag grænse 2025"}


def check_rates():
    for path, s in PAGES.items():
        txt = strip(main_html(s))
        for old, what in OLD_2025.items():
            for m in re.finditer(re.escape(old), txt):
                ctx = txt[max(0, m.start() - 80):m.end() + 40]
                if "2025" not in ctx:
                    tjek(f"Satser {path}: '{old}' ({what}) i: …{ctx.strip()}…")
        for term, ok in RATE_TERMS.items():
            pat = term + r"(?:et|en|ten|ens|ets)?[ ]*(?:er|på|var|udgør|:|\(|=)?[ ]*(?:ca\.[ ]*)?(?:højst[ ]*)?(\d{1,3}(?:\.\d{3})+(?= kr)|\d+(?:,\d+)? %)"
            for m in re.finditer(pat, txt, re.I):
                for v in [m.group(1).replace(" %", "")]:
                    if v not in ok and not any(v in str(x) for x in ok):
                        tjek(f"Satser {path}: '{m.group(0)}' efterfulgt af {v} (forventet {', '.join(ok)}): …{txt[m.start():m.end() + 45].strip()}…")
    if RATES["year"] < datetime.date.today().year:
        fejl(f"RATES.year er {RATES['year']}, men kalenderåret er {datetime.date.today().year} – opdater satserne")
    check_prev_year()


# Det forrige års grænser må ikke stå som aktuelle (fx personfradrag 54.100 i 2027)
def check_prev_year():
    if not PREV:
        return
    py, cy = str(int(PREV["year"])), str(int(RATES["year"]))
    keys = ["personfradrag", "mellemGraense", "topGraense", "toptopGraense", "beskFradragMax", "jobFradragGraense"]
    old = {fmt(PREV[k]): k for k in keys if PREV[k] != RATES[k]}
    for path, s in PAGES.items():
        txt = strip(main_html(s))
        for v, k in old.items():
            for m in re.finditer(rf"(?<![\d.]){re.escape(v)}(?![\d])", txt):
                ctx = txt[max(0, m.start() - 120):m.end() + 60]
                if py in ctx or re.search(r"\bfør\b|\bfra\b[^.]{0,40}\btil\b|tidligere|sidste år", ctx):
                    continue
                fejl(f"Satser {path}: {v} ({k} {py}) står uden årstal – aktuelt ({cy}) er {fmt(RATES[k])}: …{ctx.strip()[:150]}…")


# ---------- 5. Kommuneskat ----------
def check_kommuner():
    for path, s in PAGES.items():
        body = main_html(s)
        txt = strip(body)
        for m in KOM_PCT.finditer(txt):
            name, p = m.group(1), num(m.group(2))
            ok = [KOM[name][0], KOM[name][0] + KOM[name][1], KOM[name][0] + RATES["bundskat"] * 100,
                  KOM[name][0] + KOM[name][1] + RATES["bundskat"] * 100] if name in KOM else []
            if name in KOM and all(abs(x - p) > 0.006 for x in ok):
                fejl(f"Kommune {path}: {name} ({m.group(2)} %), KOMMUNER siger {KOM[name][0]}")
        for t in re.findall(r"<table.*?</table>", body, re.S):
            heads = [strip(h).strip().lower() for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]
            if "kommune" not in heads:
                continue
            ki = heads.index("kommune")
            kc = next((i for i, h in enumerate(heads) if h.startswith("kommuneskat")), None)
            kk = next((i for i, h in enumerate(heads) if h == "kirkeskat"), None)
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
                r = [strip(c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
                if len(r) <= ki or r[ki] not in KOM:
                    continue
                ks, kr = KOM[r[ki]]
                if kc is not None and "bundskat" not in heads[kc]:
                    v = num(re.search(r"\d+,\d+", r[kc]).group(0))
                    if abs(v - ks) > 0.001:
                        fejl(f"Kommune {path}: {r[ki]} kommuneskat {v}, KOMMUNER {ks}")
                if kk is not None:
                    v = num(re.search(r"\d+,\d+", r[kk]).group(0))
                    if abs(v - kr) > 0.001:
                        fejl(f"Kommune {path}: {r[ki]} kirkeskat {v}, KOMMUNER {kr}")


# Officielle dagpengesatser (STAR/Beskæftigelsesministeriet, VEJ nr. 10348 af 1.12.2026, tabel 1 og 4.2).
# Opdater hvert år fra den nye "Vejledning om satser … arbejdsløshedsforsikringens område".
DAGPENGE_OFFICIEL = {2027: {"fuld": 22515, "fuldBesk": 26761, "deltid": 15010, "deltidBesk": 17841, "atpTime": 1.42}}


def check_dagpenge():
    S = node_json("const d=require('./static/tools/dagpenge.js');console.log(JSON.stringify(d.SATS))")
    for aar, o in DAGPENGE_OFFICIEL.items():
        s = S.get(str(aar))
        if not s:
            fejl(f"Dagpenge: dagpenge.js mangler satser for {aar}"); continue
        got = {"fuld": s["fuld"]["max"], "fuldBesk": s["fuld"]["maxBesk"], "deltid": s["deltid"]["max"],
               "deltidBesk": s["deltid"]["maxBesk"], "atpTime": s["atpTime"]}
        for k, v in o.items():
            if got[k] != v:
                fejl(f"Dagpenge {aar}: {k} er {got[k]} i dagpenge.js, officielt {v}")
    cur = max(DAGPENGE_OFFICIEL)
    hits = [path for path, s2 in PAGES.items() if "dagpenge" in strip(main_html(s2)).lower()
            and fmt(DAGPENGE_OFFICIEL[cur]["fuld"] - 0) not in strip(main_html(s2))
            and fmt(S.get(str(cur - 1), {}).get("fuld", {}).get("max", 0)) in strip(main_html(s2))]
    for path in hits:
        fejl(f"Dagpenge {path}: nævner {cur - 1}-satsen, men ikke højeste sats {cur} ({fmt(DAGPENGE_OFFICIEL[cur]['fuld'])} kr.)")


if __name__ == "__main__":
    if not DIST.exists():
        sys.exit("Kør først: python build.py")
    sys.stdout.reconfigure(encoding="utf-8")
    check_fag()
    check_tables()
    check_text()
    check_rates()
    check_kommuner()
    check_dagpenge()
    for e in dict.fromkeys(errors):
        print("FEJL ", e)
    for r in reviews:
        print("TJEK ", r)
    print(f"\n{len(errors)} fejl, {len(reviews)} punkter til manuel kontrol, {len(PAGES)} sider")
    sys.exit(1 if errors else 0)
