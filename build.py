#!/usr/bin/env python3
"""Bygger lonberegner.dk: content/*.md + static/ -> dist/ (forside med lønberegner, blog, kategorier, artikler, RSS, sitemap)."""
import hashlib
import html, json, re, shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import markdown

SITE = {
    "name": "Lønberegner",
    "url": "https://lonberegner.dk",
    "tagline": "Din guide til løn, skat og pension – med en gratis lønberegner opdateret med satserne for 2027.",
    # Navngiven skribent: udfyld når der er en rigtig person, fx
    # {"name": "Fornavn Efternavn", "bio": "Kort bio …", "url": "/om-os/"}. Indtil da bruges redaktionen.
    "author": None,
    "home_title": "Lønberegner 2027 – hvad får jeg udbetalt efter skat?",
    "home_description": "Hvad får jeg udbetalt? Gratis lønberegner 2027: se din løn efter skat i alle 98 kommuner – med AM-bidrag, skat, pension og fradrag.",
    "lang": "da-DK",       # dansk, rettet mod Danmark
    "country": "DK",
    # Google Analytics 4: skift til jeres rigtige måle-ID. Så længe der står XXXXXXX, indlæses ingen sporing.
    "ga_id": "G-XXXXXXX",
    # Google Search Console: indsæt verifikationskoden (kun content-værdien). Tom = intet meta-tag.
    "gsc": "1fJ4e03YsKFnkv29eEJs82CIJoNSyQKZQa76GaIqMQ0",
}
ACTIVE_CATS = set()  # kategorier med mindst én publiceret artikel (sættes i build())
# Værktøjssider i menuen efter "Lønberegner" (slug: menunavn) – vises kun, når siden er publiceret
TOOLS = {"skatteberegner": "Skatteberegner"}
# Flyttede sider (gammel slug -> ny sti). Gamle sider bliver til omdirigeringer og står ikke i sitemap.
REDIRECTS = {"kommuneskat-2026": "/kommuneskat/", "mellemskat-topskat-2026": "/mellemskat-topskat/",
             "atp-bidrag-2026": "/atp-bidrag/"}
ACTIVE_TOOLS = set()
# Fagsider: hub-siden får menupunktet "Fag" efter "Blog"; artikler med `fag:` i front matter vises som kort på hubben
FAG_HUB = "loenberegner-fag"
# Rækkefølgen her styrer menuen
CATEGORIES = {
    "skat": "Skat",
    "loen": "Løn",
    "pension": "Pension",
    "oekonomi": "Privatøkonomi",
    "guider": "Guider",
}
# Standardfotos pr. kategori (Unsplash, fri licens), når en artikel ikke har sit eget `image:`
UNSPLASH = "https://images.unsplash.com/photo-"
CAT_IMAGES = {
    "skat": "1611125832047-1d7ad1e8e48f",
    "loen": "1606857521015-7f9fcf423740",
    "pension": "1508963493744-76fce69379c0",
    "oekonomi": "1768839724098-d2541fe1311d",
    "guider": "1642043175009-5997b3a078d8",
}
CAT_SECTION_MIN = 4  # kategorisektion på forsiden, når kategorien har mindst så mange artikler
ROOT = Path(__file__).parent
DIST = ROOT / "dist"
MONTHS = ["januar", "februar", "marts", "april", "maj", "juni", "juli",
          "august", "september", "oktober", "november", "december"]
MAX_DESC = 155
WARNINGS = []
CALC_JS = ROOT / "static" / "tools" / "lonberegner.js"


def dk_now():
    """Dansk tid (GitHub Actions kører i UTC). Uden tidszonedata (fx Windows uden tzdata) bruges lokal tid."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Copenhagen")).replace(tzinfo=None)
    except Exception:
        # Dansk tid ud fra UTC: CET (+1), sommertid (+2) fra sidste søndag i marts til sidste søndag i oktober kl. 01 UTC
        u = datetime.now(timezone.utc).replace(tzinfo=None)

        def last_sunday(month):
            d = datetime(u.year, month + 1, 1) - timedelta(days=1)
            return (d - timedelta(days=(d.weekday() + 1) % 7)).replace(hour=1)
        return u + timedelta(hours=2 if last_sunday(3) <= u < last_sunday(10) else 1)


def da_date(d):
    return f"{d.day}. {MONTHS[d.month - 1]} {d.year}"


def esc(s):
    return html.escape(s or "", quote=True)


def da_num(x, decimals=2):
    return f"{x:.{decimals}f}".replace(".", ",")


# ---------- Kommuner: læses fra lønberegneren, så der kun er ét sted at opdatere ----------
def load_kommuner():
    src = CALC_JS.read_text(encoding="utf-8")
    block = re.search(r"var KOMMUNER = \[(.*?)\];", src, re.S).group(1)
    rows = [(n, float(k), float(c)) for n, k, c in re.findall(r'\["([^"]+)",\s*([\d.]+),\s*([\d.]+)\]', block)]
    if len(rows) != 98:
        WARNINGS.append(f"lonberegner.js: {len(rows)} kommuner (forventet 98)")
    return rows


KOMMUNER = load_kommuner()


def load_rates():
    """Satserne fra RATES i lønberegneren (bruges i faktaboksen på forsiden)."""
    src = CALC_JS.read_text(encoding="utf-8")
    block = re.search(r"var RATES = \{(.*?)\};", src, re.S).group(1)
    return {k: float(v) for k, v in re.findall(r"(\w+):\s*([\d.]+)", block)}


RATES = load_rates()


def kr(x):
    return f"{round(x):,}".replace(",", ".") + " kr."


def pct(x, decimals=None):
    """0.1201 -> '12,01 %', 0.08 -> '8 %'"""
    v = x * 100
    s = f"{v:.2f}".rstrip("0").rstrip(".") if decimals is None else f"{v:.{decimals}f}"
    return s.replace(".", ",") + " %"


def rates_box():
    R = RATES
    rows = [("AM-bidrag", pct(R["am"])), ("Bundskat", pct(R["bundskat"])), ("Personfradrag", kr(R["personfradrag"])),
            ("Mellemskat", f'{pct(R["mellemskat"])} <small>over {kr(R["mellemGraense"])}</small>'),
            ("Topskat", f'{pct(R["topskat"])} <small>over {kr(R["topGraense"])}</small>'),
            ("Toptopskat", f'{pct(R["toptopskat"])} <small>over {kr(R["toptopGraense"])}</small>'),
            ("Beskæftigelses&shy;fradrag", f'{pct(R["beskFradrag"])} <small>maks. {kr(R["beskFradragMax"])}</small>'),
            ("ATP (fuldtid)", f'{kr(R["atpMd"])}/md.')]
    body = "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows)
    return (f'<aside class="side-box rates"><p class="side-box-title">Satserne {int(R["year"])}</p>'
            f'<dl>{body}</dl><a class="side-more" href="#saadan">Sådan beregnes din løn »</a></aside>')


def kommune_box(link):
    low = sorted(KOMMUNER, key=lambda k: k[1])[:5]
    items = "".join(f'<li><span class="rk">{i}</span><span class="rn">{esc(n)}</span><span class="rp">{da_num(k)} %</span></li>'
                    for i, (n, k, _) in enumerate(low, 1))
    more = f'<a class="side-more" href="{link}">Se alle 98 kommuner »</a>' if link else ""
    return (f'<aside class="side-box rank"><p class="side-box-title">Laveste kommuneskat {int(RATES["year"])}</p>'
            f'<ol>{items}</ol>{more}</aside>')


def how_section(h):
    """content/home.md som avissektion: intro, trin som nummererede kort, FAQ som fold-ud-liste."""
    body = h["html"]
    first = body.find("<h2")
    intro, rest = (body[:first], body[first:]) if first >= 0 else (body, "")
    steps, faq, extra, table = [], "", [], ""
    for title, content in re.findall(r"<h2[^>]*>(.*?)</h2>(.*?)(?=<h2|\Z)", rest, re.S):
        if title.strip().startswith("Ofte stillede spørgsmål"):
            qs = "".join(f'<details class="faq-item"><summary>{q}</summary><div class="faq-a">{a.strip()}</div></details>'
                         for q, a in re.findall(r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|\Z)", content, re.S))
            faq = f'<div class="how-faq"><h2 class="how-sub">{title}</h2>{qs}</div>'
            continue
        m = re.match(r"\s*(\d+)\.\s*(.*)", title, re.S)
        if title.strip().startswith("Løn efter skat"):  # lønstabellen vises lige under beregneren
            table = (f'<section class="paper-sec sal-table" id="tabel">{section_head(strip_tags(title))}'
                     f'<div class="prose">{content.strip()}</div></section>')
            continue
        if not m:  # H2 uden nummer: almindeligt afsnit efter trinnene (fx deltid)
            extra.append(f'<div class="how-extra prose"><h2 class="how-sub">{title}</h2>{content.strip()}</div>')
            continue
        no, name = m.group(1), m.group(2)
        wide = " step-wide" if "<table" in content else ""
        steps.append(f'<article class="step{wide}"><span class="step-no">{no}</span><h3>{name}</h3>'
                     f'<div class="step-body prose">{content.strip()}</div></article>')
    return table, f"""<section class="how" id="saadan">
  <div class="rule-head"><h2>{esc(h["title"])}</h2></div>
  <div class="how-intro prose">{intro.strip()}</div>
  <div class="steps">{"".join(steps)}</div>
  {"".join(extra)}
  {faq}
  <div class="how-cta"><p>Klar til at se dit eget tal?</p><a href="#lonberegner">Beregn din løn efter skat →</a></div>
</section>"""


def kommuner_table():
    lines = ["| Kommune | Kommuneskat | Kirkeskat | I alt med kirkeskat |", "|---|---|---|---|"]
    lines += [f"| {n} | {da_num(k)} % | {da_num(c)} % | {da_num(k + c)} % |" for n, k, c in KOMMUNER]
    return "\n".join(lines)


def traek_table():
    """Kommuneskat + bundskat (+ kirkeskat) pr. kommune – vejledende sammenlægning til artiklen om trækprocent."""
    bund = float(re.search(r"bundskat:\s*([\d.]+)", CALC_JS.read_text(encoding="utf-8")).group(1)) * 100
    lines = ["| Kommune | Kommuneskat + bundskat | Med kirkeskat |", "|---|---|---|"]
    lines += [f"| {n} | {da_num(k + bund)} % | {da_num(k + c + bund)} % |" for n, k, c in KOMMUNER]
    return "\n".join(lines)


# ---------- Lønningsdage: sidste bankdag i måneden, regnet ud fra danske helligdage og banklukkedage ----------
MAANEDER = ["januar", "februar", "marts", "april", "maj", "juni", "juli", "august", "september", "oktober",
            "november", "december"]
UGEDAGE = ["mandag", "tirsdag", "onsdag", "torsdag", "fredag", "lørdag", "søndag"]


def paaskedag(year):
    """Påskedag (gregoriansk kalender, anonym algoritme)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return date(year, month, (h + l - 7 * m + 114) % 31 + 1)


def banklukkedage(year):
    """Dage, hvor bankerne holder lukket (ud over weekender) – som Danmarks Nationalbanks liste over banklukkedage:
    helligdage samt fredag efter Kristi himmelfart, grundlovsdag, juleaften og nytårsaften."""
    e = paaskedag(year)
    d = {date(year, 1, 1): "nytårsdag", e - timedelta(3): "skærtorsdag", e - timedelta(2): "langfredag",
         e: "påskedag", e + timedelta(1): "2. påskedag", e + timedelta(39): "Kristi himmelfartsdag",
         e + timedelta(40): "banklukkedag", e + timedelta(49): "pinsedag", e + timedelta(50): "2. pinsedag",
         date(year, 6, 5): "grundlovsdag", date(year, 12, 24): "juleaftensdag", date(year, 12, 25): "juledag",
         date(year, 12, 26): "2. juledag", date(year, 12, 31): "banklukkedag (nytårsaften)"}
    return d


def loenningsdage(year):
    """[(måned, lønningsdag, grund til at den ikke er den sidste dag i måneden)] – sidste bankdag i hver måned."""
    luk = banklukkedage(year)
    out = []
    for mo in range(1, 13):
        last = (date(year, mo + 1, 1) if mo < 12 else date(year + 1, 1, 1)) - timedelta(1)
        d, why = last, ""
        while d.weekday() >= 5 or d in luk:
            if d == last:
                why = f"{d.day}. {MAANEDER[mo - 1]} er en {UGEDAGE[d.weekday()]}" if d.weekday() >= 5 and d not in luk \
                    else f"{d.day}. {MAANEDER[mo - 1]} er {luk[d]}"
            d -= timedelta(1)
        out.append((mo, d, why))
    return out


# Statens lønudbetaling (Økonomistyrelsen, "Kørselsplan Løn og Pension 2027", dispositionsdato ved 2. lønkørsel).
# Bruges kun som kontrol af beregningen ovenfor.
STATENS_LOENDAGE = {2027: ["29/1", "26/2", "31/3", "30/4", "31/5", "30/6", "30/7", "31/8", "30/9", "29/10", "30/11", "30/12"]}


def loenningsdage_table(year):
    rows = loenningsdage(year)
    if year in STATENS_LOENDAGE and [f"{d.day}/{d.month}" for _, d, _ in rows] != STATENS_LOENDAGE[year]:
        WARNINGS.append(f"Lønningsdage {year} passer ikke med statens kørselsplan – tjek helligdage/banklukkedage")
    lines = [f"| Måned {year} | Lønningsdag | Ugedag | Bemærkning |", "|---|---|---|---|"]
    lines += [f"| {MAANEDER[mo - 1].capitalize()} | {d.day}. {MAANEDER[mo - 1]} | {UGEDAGE[d.weekday()].capitalize()} | "
              f"{('Rykket frem: ' + why) if why else 'Sidste dag i måneden'} |" for mo, d, why in rows]
    return "\n".join(lines)


def banklukkedage_liste(year):
    luk = sorted((d, n) for d, n in banklukkedage(year).items() if d.weekday() < 5)
    return "\n".join(f"- {d.day}. {MAANEDER[d.month - 1]} ({UGEDAGE[d.weekday()]}): {n}" for d, n in luk)


# Pladsholdere i Markdown, der udfyldes ved bygning
PLACEHOLDERS = {"{{kommuner_tabel}}": kommuner_table, "{{traekprocent_tabel}}": traek_table,
                "{{loenningsdage_2027}}": lambda: loenningsdage_table(2027),
                "{{banklukkedage_2027}}": lambda: banklukkedage_liste(2027)}


# ---------- Indlæsning ----------
def parse(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    meta, body = {}, raw
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.split(" #")[0].strip().strip('"')
        body = m.group(2)
    meta["slug"] = meta.get("slug") or path.stem
    meta["date"] = datetime.strptime(meta.get("date", "2026-01-01"), "%Y-%m-%d")
    # Valgfrit: updated: YYYY-MM-DD når en artikel er skrevet om (vises i artiklen, sitemap og schema)
    meta["updated"] = datetime.strptime(meta["updated"], "%Y-%m-%d") if meta.get("updated") else meta["date"]
    meta["category"] = meta.get("category", "guider")
    meta["sponsored"] = meta.get("sponsored", "false").lower() == "true"
    meta["image"] = meta.get("image", "")
    for key, fn in PLACEHOLDERS.items():
        if key in body:
            body = body.replace(key, fn())
    md = markdown.Markdown(extensions=["extra", "toc"], extension_configs={"toc": {"slugify": slugify}})
    body_html = md.convert(body)
    # Tabeller kan rulle vandret på mobil
    body_html = body_html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    # Sponsorerede indlæg: alle eksterne links får rel="sponsored noopener"
    if meta["sponsored"]:
        body_html = re.sub(r'<a href="(https?://(?!lonberegner\.dk)[^"]+)"(?! rel=)',
                           r'<a href="\1" rel="sponsored noopener" target="_blank"', body_html)
    meta["html"] = body_html
    meta["toc"] = [t for t in md.toc_tokens if t["level"] == 2] or \
                  [c for t in md.toc_tokens for c in t.get("children", []) if c["level"] == 2]
    meta["words"] = len(re.sub("<[^>]+>", " ", body_html).split())
    meta["reading"] = max(1, meta["words"] // 200)
    desc = meta.get("description", "")
    if len(desc) > MAX_DESC:
        WARNINGS.append(f"{meta['slug']}: description er {len(desc)} tegn (max {MAX_DESC})")
    if path.parent.name == "posts" and meta["category"] not in CATEGORIES:
        WARNINGS.append(f"{meta['slug']}: ukendt kategori '{meta['category']}'")
    return meta


def slugify(value, separator="-"):
    value = value.lower()
    for a, b in (("æ", "ae"), ("ø", "oe"), ("å", "aa"), ("é", "e"), ("ü", "u"), ("ä", "ae"), ("ö", "oe")):
        value = value.replace(a, b)
    return re.sub(r"[^a-z0-9]+", separator, value).strip(separator)


# ---------- Skabeloner ----------
# Logo: lommeregner (sort krop, lyst display med "kr", grøn tast) – samme som favicon
LOGO_ICON = """<svg class="logo-icon" viewBox="0 0 48 64" aria-hidden="true"><rect x="2" y="2" width="44" height="60" rx="5" fill="#111"/><rect x="8" y="8" width="32" height="15" rx="2" fill="#e9efe9"/><text x="36" y="20" text-anchor="end" font-family="Oswald,Arial,sans-serif" font-weight="700" font-size="11" fill="#111">kr</text><g fill="#fff"><rect x="8" y="29" width="8" height="7" rx="1"/><rect x="20" y="29" width="8" height="7" rx="1"/><rect x="8" y="40" width="8" height="7" rx="1"/><rect x="20" y="40" width="8" height="7" rx="1"/><rect x="8" y="51" width="8" height="6" rx="1"/><rect x="20" y="51" width="8" height="6" rx="1"/><rect x="32" y="29" width="8" height="7" rx="1"/></g><rect x="32" y="40" width="8" height="17" rx="1" fill="#0b6b43"/></svg>"""


def ga_tag():
    gid = SITE["ga_id"]
    if "XXXX" in gid:
        return "<!-- GA4: sæt SITE['ga_id'] i build.py til jeres måle-ID (G-...), så indsættes tagget her -->"
    return f"""<script async src="https://www.googletagmanager.com/gtag/js?id={gid}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{gid}');</script>"""


def asset_ver(rel):
    """Versionsnummer for en statisk fil: ændres når filen ændres, så browseren henter den nye version."""
    return hashlib.md5((ROOT / "static" / rel).read_bytes()).hexdigest()[:8]


FONTS = ("https://fonts.googleapis.com/css2?family=Oswald:wght@600;700"
         "&family=Merriweather:ital,wght@0,400;0,700;1,400&family=Inter:wght@400;500;600;700&display=swap")


def page(title, description, path, content, extra_head="", og_image=None, body_class="", og_type="website"):
    canonical = SITE["url"] + path
    cur = ' aria-current="page"'
    nav = (f'<a href="/"{cur if path == "/" else ""}>Lønberegner</a>'
           + "".join(f'<a href="/{k}/"{cur if path == f"/{k}/" else ""}>{v}</a>' for k, v in TOOLS.items() if k in ACTIVE_TOOLS)
           + f'<a href="/blog/"{cur if path == "/blog/" else ""}>Blog</a>'
           + (f'<a href="/{FAG_HUB}/"{cur if path == f"/{FAG_HUB}/" else ""}>Fag</a>' if FAG_HUB in ACTIVE_TOOLS else "") + "".join(
               f'<a href="/kategori/{k}/"{cur if path == f"/kategori/{k}/" else ""}>{v}</a>'
               for k, v in CATEGORIES.items() if k in ACTIVE_CATS))
    now = dk_now()
    # Forsiden: avishovedets navn er sidens H1 (ingen dobbelt "Lønberegner"); andre sider har deres egen H1
    brand = f'<a class="logo" href="/">{LOGO_ICON}<span>Lønberegner</span></a>'
    if path == "/":  # ikonet som billede, så H1-teksten kun er "Lønberegner" (ikke "kr" fra SVG'en)
        brand = ('<h1 class="mast-h1"><a class="logo" href="/"><img class="logo-icon" src="/favicon.svg" alt="" '
                 'width="48" height="64"><span>Lønberegner</span></a></h1>')
    og = og_image or SITE["url"] + "/og.png"
    gsc = f'<meta name="google-site-verification" content="{esc(SITE["gsc"])}">' if SITE["gsc"] else ""
    return f"""<!doctype html>
<html lang="{SITE['lang']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}">
<!-- Sprog og marked: dansk (da-DK), rettet mod Danmark -->
<link rel="alternate" hreflang="da-DK" href="{canonical}">
<link rel="alternate" hreflang="x-default" href="{canonical}">
<meta http-equiv="content-language" content="da-DK">
<meta name="geo.region" content="DK">
<meta name="geo.placename" content="Danmark">
{gsc}
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{esc(og)}">
<meta property="og:locale" content="da_DK">
<meta property="og:site_name" content="{SITE['name']}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#111111">
<link rel="alternate" type="application/rss+xml" title="{SITE['name']}" href="/rss.xml">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<!-- Skrifttyper indlæses uden at blokere visningen -->
<link rel="preload" as="style" href="{FONTS}">
<link rel="stylesheet" href="{FONTS}" media="print" onload="this.media='all'">
<noscript><link rel="stylesheet" href="{FONTS}"></noscript>
<link rel="stylesheet" href="/style.css?v={asset_ver('style.css')}">
{ga_tag()}
{extra_head}
</head>
<body{f' class="{body_class}"' if body_class else ''}>
<header class="masthead">
  <div class="wrap mast-brand">
    {brand}
    <p class="mast-tag">Din guide til løn, skat og pension · Opdateret med satserne for 2027</p>
  </div>
</header>
<nav class="nav" aria-label="Menu"><div class="wrap nav-inner">{nav}</div></nav>
<main class="wrap">
{content}
</main>
<footer class="foot">
  <div class="wrap foot-inner">
    <div><a class="logo small" href="/">{LOGO_ICON}<span>Lønberegner</span></a>
    <p>{SITE['tagline']}</p></div>
    <nav class="foot-links" aria-label="Sidefod">
      <a href="/blog/">Blog</a><a href="/om-os/">Om os</a><a href="/kontakt/">Kontakt</a>
      <a href="/privatlivspolitik/">Privatlivspolitik</a><a href="/om-os/#link-til-os">Link til os</a><a href="/rss.xml">RSS</a>
    </nav>
  </div>
  <p class="wrap disclaimer">Beregningerne er vejledende. Din præcise skat finder du på <a href="https://skat.dk/" rel="noopener">skat.dk</a>.</p>
  <p class="wrap copy">© {now.year} lonberegner.dk · Fotos: <a href="https://unsplash.com/" rel="noopener">Unsplash</a></p>
</footer>
</body>
</html>"""


# Egne fotos i static/img/: <slug>.webp (1200×800), <slug>-sm.webp (600×400) og <slug>-og.jpg (1200×630, til og:image)
LOCAL_IMG = {"full": ("", ".webp", 1200, 800), "sm": ("-sm", ".webp", 600, 400), "og": ("-og", ".jpg", 1200, 630)}


def local_img(img, kind):
    suffix, ext, w, h = LOCAL_IMG[kind]
    return img.rsplit(".", 1)[0] + suffix + ext, w, h


def image_url(p, w=800, h=None):
    img = p.get("image") or CAT_IMAGES.get(p["category"], "")
    if not img:
        return ""
    if img.startswith("http"):
        return img
    if img.startswith("/img/"):
        kind = "og" if (w, h) == (1200, 630) else "sm" if w <= 600 else "full"
        return SITE["url"] + local_img(img, kind)[0]  # absolut til og:image og schema
    if img.startswith("/"):
        return SITE["url"] + img  # lokalt billede – absolut til og:image og schema
    size = f"&w={w}" + (f"&h={h}" if h else "")
    return f"{UNSPLASH}{img}?auto=format&fit=crop{size}&q=75"


# Mislykkes et billede, vises en neutral pladsholder i stedet for et brudt billede
ONERROR = "this.onerror=null;this.parentNode.classList.add('ph');this.remove()"


def thumb(p, w=800, h=None, eager=False, cls="thumb"):
    url = image_url(p, w, h)
    if url.startswith(SITE["url"] + "/"):
        url = url[len(SITE["url"]):]
    cat = esc(CATEGORIES.get(p["category"], ""))
    if not url:
        return f'<div class="{cls} ph" data-cat="{cat}" aria-hidden="true"></div>'
    lazy = ' fetchpriority="high"' if eager else ' loading="lazy" decoding="async"'
    size = ""
    if (p.get("image") or "").startswith("/img/"):
        size = ' width="{}" height="{}"'.format(*local_img(p["image"], "sm" if w <= 600 else "full")[1:])
    alt = p.get("image_alt") or p["title"]
    return f'<div class="{cls}" data-cat="{cat}"><img src="{esc(url)}" alt="{esc(alt)}"{size}{lazy} onerror="{ONERROR}"></div>'


def meta_line(p):
    return (f'<p class="meta"><time datetime="{p["date"]:%Y-%m-%d}">{da_date(p["date"])}</time> · '
            f'<span>{esc(CATEGORIES.get(p["category"], ""))}</span></p>')


def photo_credit(p):
    """Lille kreditering under artiklens foto: "Foto: Navn / Unsplash"."""
    if not p.get("image_credit"):
        return ""
    name = f'<a href="{esc(p["image_credit_url"])}" rel="noopener">{esc(p["image_credit"])}</a>' if p.get("image_credit_url") else esc(p["image_credit"])
    src = f'<a href="{esc(p["image_source"])}" rel="noopener">Unsplash</a>' if p.get("image_source") else "Unsplash"
    return f'<figcaption class="photo-credit">Foto: {name} / {src}</figcaption>'


def card(p, kind="grid", eager=False):
    """kind: grid (kort i blog-gitteret), big (stort kort, højre kolonne), small (lille kort, venstre kolonne)."""
    href = f"/{p['slug']}/"
    title, desc = esc(p.get("crumb") if kind == "small" and p.get("crumb") else p["title"]), esc(p.get("description", ""))
    if kind == "small":
        return f"""<article class="mini"><a href="{href}"><div class="mini-text"><p class="card-title">{title}</p><p class="excerpt">{desc}</p></div>
  {thumb(p, 160, 160, cls="thumb sq")}</a></article>"""
    # Korttitler er almindelig tekst (ikke H3): samme artikel kan stå flere steder på en side
    return f"""<article class="card card-{kind}"><a href="{href}">
  {thumb(p, 900 if kind == "big" else 600, eager=eager)}
  <p class="card-title">{esc(p["title"])}</p><p class="excerpt">{desc}</p>{meta_line(p)}</a></article>"""


def section_head(title, href=None, tag="h2"):
    more = f'<a class="more" href="{href}">Se alle »</a>' if href else ""
    return f'<div class="sec-head"><{tag}>{esc(title)}</{tag}>{more}</div>'


def calc_box():
    return """<div class="widget calc-cta"><p class="cta-kicker">Lønberegner 2027</p><p class="cta-title">Beregn din løn</p>
  <p>Se hvad du får udbetalt efter AM-bidrag, skat og pension – i din egen kommune.</p>
  <a class="cta-btn" href="/#lonberegner">Til lønberegneren →</a></div>"""


def sidebar(posts, current=None):
    latest = [q for q in posts if q is not current][:5]
    items = "".join(f"""<li><a href="/{q['slug']}/"><span class="pop-text"><strong>{esc(q['title'])}</strong>
  <time datetime="{q['date']:%Y-%m-%d}">{da_date(q['date'])}</time></span>{thumb(q, 140, 140, cls="thumb sq")}</a></li>""" for q in latest)
    counts = {k: sum(q["category"] == k for q in posts) for k in CATEGORIES}
    cats = "".join(f'<li><a href="/kategori/{k}/">{v}<span class="count">{counts[k]}</span></a></li>'
                   for k, v in CATEGORIES.items() if k in ACTIVE_CATS)
    pop = f'<div class="widget"><h2 class="widget-title">Seneste artikler</h2><ul class="pop">{items}</ul></div>' if latest else ""
    return f"""<aside class="sidebar">{calc_box()}{pop}
  <div class="widget"><h2 class="widget-title">Kategorier</h2><ul class="cat-list">{cats}</ul></div>
</aside>"""


def author_name():
    return SITE["author"]["name"] if SITE.get("author") else "Lønberegner-redaktionen"


def author_schema():
    a = SITE.get("author")
    if a:
        return {"@type": "Person", "name": a["name"], "url": SITE["url"] + a.get("url", "/om-os/")}
    return {"@type": "Organization", "name": "Lønberegner-redaktionen", "url": SITE["url"] + "/om-os/"}


def author_box():
    a = SITE.get("author")
    if a:
        initials = "".join(w[0] for w in a["name"].split()[:2]).upper()
        return f"""<aside class="author-box"><div class="author-avatar" aria-hidden="true">{esc(initials)}</div>
  <div><p class="author-name">Skrevet af {esc(a['name'])}</p><p>{esc(a['bio'])} <a href="{esc(a.get('url', '/om-os/'))}">Læs mere om os</a>.</p></div></aside>"""
    return f"""<aside class="author-box"><div class="author-avatar" aria-hidden="true">{LOGO_ICON}</div>
  <div><p class="author-name">Skrevet af Lønberegner-redaktionen</p>
  <p>Vi forklarer løn, skat og pension i et sprog, alle kan forstå, og bygger alle tal på de officielle satser fra skat.dk.
  <a href="/om-os/">Læs mere om os</a>.</p></div></aside>"""


def page_title(title):
    """Ens titler på hele sitet: aldrig " | Lønberegner" til sidst (de fleste titler er for lange til det).
    Korte titler skal derfor selv være beskrivende. Build advarer ved over 60 tegn."""
    if len(title) > 60:
        WARNINGS.append(f"titel over 60 tegn: {title} ({len(title)})")
    return title


def strip_tags(s):
    return " ".join(html.unescape(re.sub("<[^>]+>", "", s)).split())


def faq_items(body_html):
    """FAQ fra afsnittet 'Ofte stillede spørgsmål …': hver H3 = spørgsmål, første afsnit efter = svar."""
    m = re.search(r'<h2[^>]*>\s*Ofte stillede spørgsmål.*?</h2>(.*?)(?=<h2|\Z)', body_html, re.S)
    if not m:
        return []
    items = []
    for q, rest in re.findall(r'<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|\Z)', m.group(1), re.S):
        a = re.search(r'<p>(.*?)</p>', rest, re.S)
        if a:
            items.append({"@type": "Question", "name": strip_tags(q),
                          "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a.group(1))}})
    return items


def faq_schema(body_html):
    items = faq_items(body_html)
    if not items:
        return ""
    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": items}
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def breadcrumb_schema(trail):
    """trail: [(navn, sti), ...] – samme trin som den synlige brødkrumme."""
    items = [{"@type": "ListItem", "position": i, "name": name, "item": f"{SITE['url']}{path}"}
             for i, (name, path) in enumerate(trail, 1)]
    data = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def crumbs(trail):
    parts = [f'<a href="{p}">{esc(n)}</a>' for n, p in trail[:-1]] + [f'<span>{esc(trail[-1][0])}</span>']
    return f'<nav class="crumbs" aria-label="Brødkrummer">{" / ".join(parts)}</nav>'


def toc_html(p):
    if len(p["toc"]) < 4:  # indholdsfortegnelse kun i længere artikler
        return ""
    names = [re.sub(r"^\d+\.\s*", "", html.unescape(t["name"])) for t in p["toc"]]
    items = "".join(f'<li><a href="#{t["id"]}">{esc(n)}</a></li>' for t, n in zip(p["toc"], names))
    return f'<details class="toc" open><summary>Indhold</summary><ol>{items}</ol></details>'


def aar_select(prefix):
    """Lille valg af skatteår (standard = nyeste år i lonberegner.js; 2026 til årsopgørelsen)."""
    cur = int(RATES["year"])
    return (f'<div class="f"><label for="{prefix}-aar">Skatteår</label><select id="{prefix}-aar">'
            f'<option value="{cur}" selected>{cur}</option><option value="{cur - 1}">{cur - 1} (årsopgørelsen)</option></select></div>')


def calculator_html(brutto=None):
    """Formular og resultatboks; static/tools/lonberegner.js regner og udfylder resultatet.
    brutto: forudfyldt månedsløn (fx på fagsiderne); standard 40.000 kr."""
    opts = "".join(f'<option{" selected" if n == "København" else ""}>{esc(n)}</option>' for n, _, _ in KOMMUNER)
    data = f' data-brutto="{int(brutto)}"' if brutto else ""
    value = f"{int(brutto):,}".replace(",", ".") if brutto else "40.000"
    return f"""<section id="lonberegner" class="calc" aria-label="Lønberegner"{data}>
<form id="lb-form" class="calc-form" novalidate>
  <div class="f f-wide"><label for="lb-brutto">Bruttoløn (før skat)</label>
    <div class="inp-row"><input id="lb-brutto" inputmode="decimal" value="{value}" autocomplete="off">
    <select id="lb-periode" aria-label="Periode"><option value="md">pr. måned</option><option value="aar">pr. år</option></select></div></div>
  <div class="f"><label for="lb-timer">Timer pr. uge</label><input id="lb-timer" inputmode="decimal" value="37" autocomplete="off">
    <small>37 = fuld tid. Styrer dit ATP-bidrag</small></div>
  <div class="f"><label for="lb-pension">Egen pension (%)</label><input id="lb-pension" inputmode="decimal" value="4" autocomplete="off"></div>
  <div class="f"><label for="lb-kommune">Kommune</label><select id="lb-kommune">{opts}</select></div>
  <div class="f"><label for="lb-fradrag">Andre fradrag (kr./år)</label><input id="lb-fradrag" inputmode="decimal" value="0" autocomplete="off">
    <small>Kørsel, fagforening, a-kasse</small></div>
  {aar_select('lb')}
  <label class="chk f-wide"><input type="checkbox" id="lb-kirke" checked> Medlem af folkekirken</label>
</form>
<div class="calc-result" aria-live="polite">
  <div class="res-head"><p class="res-label">Du får udbetalt ca.</p><p class="res-num" id="lb-netto">–</p>
    <p class="res-per">pr. måned</p><p class="res-sub" id="lb-sub"></p></div>
  <p class="res-deltid" id="lb-deltid" hidden></p>
  <noscript><p class="res-note">Slå JavaScript til i din browser for at bruge lønberegneren.</p></noscript>
  <div class="table-wrap"><table class="res-table"><thead><tr><th scope="col" id="lb-aar-th">Skatteår 2027</th><th scope="col">Pr. måned</th><th scope="col">Pr. år</th></tr></thead>
    <tbody id="lb-rows"></tbody><tfoot id="lb-total"></tfoot></table></div>
  <p class="res-note" id="lb-note">Beregningen er vejledende – din præcise skat står i din forskudsopgørelse på skat.dk.</p>
</div>
</section>"""


def timeloen_html():
    """Timeløn ↔ månedsløn; static/tools/timeloen.js regner med samme motor som lønberegneren."""
    opts = "".join(f'<option{" selected" if n == "København" else ""}>{esc(n)}</option>' for n, _, _ in KOMMUNER)
    return f"""<section id="timeloen" class="calc" aria-label="Timeløn til månedsløn">
<form id="tl-form" class="calc-form" novalidate>
  <div class="f"><label for="tl-timeloen">Timeløn (kr.)</label><input id="tl-timeloen" inputmode="decimal" value="200" autocomplete="off"></div>
  <div class="f"><label for="tl-maanedsloen">Eller: månedsløn (kr.)</label><input id="tl-maanedsloen" inputmode="decimal" value="40.000" autocomplete="off"></div>
  <div class="f"><label for="tl-timer">Timer pr. uge</label><input id="tl-timer" inputmode="decimal" value="37" autocomplete="off"><small>37 timer = 160,33 timer pr. måned</small></div>
  <div class="f"><label for="tl-kommune">Kommune</label><select id="tl-kommune">{opts}</select></div>
  {aar_select('tl')}
  <label class="chk f-wide"><input type="checkbox" id="tl-kirke"> Medlem af folkekirken</label>
</form>
<div class="tl-tool calc-result" aria-live="polite">
  <div class="tl-out"><div class="res-head"><p class="res-label">Timeløn → månedsløn</p><p class="res-num" id="tl-md">–</p><p class="res-per">før skat pr. måned</p></div>
    <dl class="tl-list" id="tl-a"></dl></div>
  <div class="tl-out"><div class="res-head"><p class="res-label">Månedsløn → timeløn</p><p class="res-num" id="tl-time">–</p><p class="res-per">før skat pr. time</p></div>
    <dl class="tl-list" id="tl-b"></dl></div>
</div>
<noscript><p class="res-note">Slå JavaScript til i din browser for at bruge beregneren.</p></noscript>
<p class="res-note">Udbetalt er beregnet med lønberegnerens motor: satserne for det valgte skatteår (standard 2027), ATP efter dit timetal og uden pension. Beregningen er vejledende.</p>
</section>"""


def loentjek_html():
    """Løntjek: vælg fag og skriv løn; static/tools/loentjek.js sammenligner med fagets typiske løn."""
    opts = "".join(f'<option{" selected" if n == "København" else ""}>{esc(n)}</option>' for n, _, _ in KOMMUNER)
    return f"""<section id="loentjek" class="calc" aria-label="Løntjek">
<form id="lt-form" class="calc-form" novalidate>
  <div class="f f-wide"><label for="lt-fag">Dit fag</label><select id="lt-fag"></select></div>
  <div class="f"><label for="lt-lon">Din månedsløn før skat (kr.)</label><input id="lt-lon" inputmode="decimal" value="40.000" autocomplete="off">
    <small>Fuld tid, uden pension</small></div>
  <div class="f"><label for="lt-kommune">Kommune</label><select id="lt-kommune">{opts}</select></div>
  {aar_select('lt')}
  <label class="chk f-wide"><input type="checkbox" id="lt-kirke"> Medlem af folkekirken</label>
</form>
<div class="calc-result" aria-live="polite">
  <div class="res-head"><p class="res-label">Din løn er</p><p class="res-num" id="lt-verdict">–</p><p class="res-sub" id="lt-sub"></p></div>
  <dl class="tl-list" id="lt-list"></dl>
  <p class="res-note" id="lt-src"></p>
</div>
<noscript><p class="res-note">Slå JavaScript til i din browser for at bruge løntjekket.</p></noscript>
<p class="res-note">Løn efter skat er beregnet med lønberegnerens motor: satserne for det valgte skatteår (standard 2027), fuld tid og uden pension. Løntjekket er vejledende.</p>
</section>"""


def traekprocent_html():
    """Trækprocent-beregner (indsættes med {{traekprocent_beregner}}); static/tools/traekprocent.js regner."""
    opts = "".join(f'<option{" selected" if n == "København" else ""}>{esc(n)}</option>' for n, _, _ in KOMMUNER)
    return f"""<section id="traekprocent" class="calc" aria-label="Beregn din trækprocent">
<form id="tp-form" class="calc-form" novalidate>
  <div class="f f-wide"><label for="tp-lon">Forventet løn før skat</label>
    <div class="inp-row"><input id="tp-lon" inputmode="decimal" value="40.000" autocomplete="off">
    <select id="tp-periode" aria-label="Periode"><option value="md">pr. måned</option><option value="aar">pr. år</option></select></div></div>
  <div class="f"><label for="tp-kommune">Kommune</label><select id="tp-kommune">{opts}</select></div>
  <div class="f"><label for="tp-fradrag">Andre fradrag (kr./år)</label><input id="tp-fradrag" inputmode="decimal" value="0" autocomplete="off">
    <small>Kørsel, fagforening, renter</small></div>
  {aar_select('tp')}
  <label class="chk f-wide"><input type="checkbox" id="tp-kirke"> Medlem af folkekirken</label>
</form>
<div class="calc-result" aria-live="polite">
  <div class="res-head"><p class="res-label">Din trækprocent er ca.</p><p class="res-num" id="tp-pct">–</p><p class="res-sub" id="tp-sub"></p></div>
  <dl class="tl-list" id="tp-list"></dl>
</div>
<noscript><p class="res-note">Slå JavaScript til i din browser for at bruge beregneren.</p></noscript>
<p class="res-note">Skøn beregnet med lønberegnerens motor og satserne for det valgte skatteår (standard 2027, fuld tid, uden pension). Din præcise trækprocent og dit månedsfradrag står i din forskudsopgørelse på skat.dk.</p>
</section>"""


def dagpenge_html():
    """Dagpenge efter skat (indsættes med {{dagpenge_beregner}}); static/tools/dagpenge.js regner."""
    opts = "".join(f'<option{" selected" if n == "København" else ""}>{esc(n)}</option>' for n, _, _ in KOMMUNER)
    return f"""<section id="dagpenge" class="calc" aria-label="Beregn dagpenge efter skat">
<form id="dp-form" class="calc-form" novalidate>
  <div class="f f-wide"><label for="dp-lon">Din løn før skat pr. måned (før du blev ledig)</label>
    <input id="dp-lon" inputmode="decimal" value="30.000" autocomplete="off">
    <small>Gennemsnit af de 12 bedste måneder inden for de seneste 24 – uden pension</small></div>
  <label class="chk f-wide"><input type="checkbox" id="dp-hoejeste"> Jeg får den højeste sats</label>
  <div class="f"><label for="dp-forsikring">Forsikring</label><select id="dp-forsikring"><option value="fuld">Fuldtidsforsikret</option><option value="deltid">Deltidsforsikret</option></select></div>
  <div class="f"><label for="dp-kommune">Kommune</label><select id="dp-kommune">{opts}</select></div>
  <label class="chk f-wide"><input type="checkbox" id="dp-besk"> Med beskæftigelsestillæg (i starten af ledigheden, hvis du har ret til det)</label>
  {aar_select('dp')}
  <label class="chk f-wide"><input type="checkbox" id="dp-kirke"> Medlem af folkekirken</label>
</form>
<div class="calc-result" aria-live="polite">
  <div class="res-head"><p class="res-label">Udbetalt i dagpenge pr. måned ca.</p><p class="res-num" id="dp-netto">–</p><p class="res-sub" id="dp-sub"></p></div>
  <dl class="tl-list" id="dp-list"></dl>
</div>
<noscript><p class="res-note">Slå JavaScript til i din browser for at bruge beregneren.</p></noscript>
<p class="res-note">Skøn med satserne for det valgte år (standard 2027) for en hel måned med dagpenge. Ingen andre fradrag (fx a-kassekontingent). Din a-kasse beregner din præcise sats.</p>
</section>"""


def fradrag_html():
    """Fradragsberegner (indsættes med {{fradrag_beregner}}); static/tools/fradrag.js regner (satser for 2027)."""
    opts = "".join(f'<option{" selected" if n == "København" else ""}>{esc(n)}</option>' for n, _, _ in KOMMUNER)
    return f"""<section id="fradrag-beregner" class="calc" aria-label="Beregn dit fradrag">
<form id="fr-form" class="calc-form" novalidate>
  <div class="f"><label for="fr-km">Km til og fra arbejde pr. dag</label>
    <input id="fr-km" inputmode="decimal" value="50" autocomplete="off"><small>Hele turen frem og tilbage</small></div>
  <div class="f"><label for="fr-dage">Arbejdsdage med kørsel pr. år</label>
    <input id="fr-dage" inputmode="numeric" value="200" autocomplete="off"><small>Kun dage, hvor du faktisk kører</small></div>
  <label class="chk f-wide"><input type="checkbox" id="fr-yder"> Jeg bor i en yderkommune eller på en af de småøer, der giver højere sats</label>
  <div class="f"><label for="fr-fag">Fagforening pr. år (kr.)</label><input id="fr-fag" inputmode="decimal" value="0" autocomplete="off"></div>
  <div class="f"><label for="fr-akasse">A-kasse pr. år (kr.)</label><input id="fr-akasse" inputmode="decimal" value="0" autocomplete="off"></div>
  <div class="f"><label for="fr-renter">Renteudgifter pr. år (kr.)</label><input id="fr-renter" inputmode="decimal" value="0" autocomplete="off">
    <small>Fx renter af boliglån og banklån, minus dine renteindtægter</small></div>
  <label class="chk f-wide"><input type="checkbox" id="fr-gift"> Gift (grænsen for ekstra rentefradrag er 100.000 kr.)</label>
  <div class="f"><label for="fr-kommune">Kommune</label><select id="fr-kommune">{opts}</select></div>
  <label class="chk f-wide"><input type="checkbox" id="fr-kirke"> Medlem af folkekirken</label>
</form>
<div class="calc-result" aria-live="polite">
  <div class="res-head"><p class="res-label">Dine fradrag giver pr. måned ca.</p><p class="res-num" id="fr-md">–</p><p class="res-sub" id="fr-sub"></p></div>
  <dl class="tl-list" id="fr-list"></dl>
</div>
<noscript><p class="res-note">Slå JavaScript til i din browser for at bruge beregneren.</p></noscript>
<p class="res-note">Skøn med satserne for 2027. Fradragene har kun værdi, hvis du betaler skat – og det ekstra kørselsfradrag for lavere indkomster er ikke med. Din præcise skat står i din forskudsopgørelse på skat.dk.</p>
</section>"""


def fag_cards(posts):
    """Kort til hub-siden /loenberegner-fag/: alle artikler med `fag:` i front matter."""
    items = sorted((q for q in posts if q.get("fag")), key=lambda q: q["fag"])
    return '<div class="fag-grid">' + "".join(
        f'<a class="fag-card" href="/{q["slug"]}/"><strong>{esc(q["fag"])}</strong><span>{esc(q.get("description", ""))}</span>'
        f'<em>Beregn løn efter skat →</em></a>' for q in items) + "</div>"


def write(path, text):
    out = DIST / path.strip("/") / "index.html" if not path.endswith((".xml", ".txt", ".html")) else DIST / path.strip("/")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def jsonld(data):
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


# ---------- Bygning ----------
def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for f in (ROOT / "static").iterdir():
        if f.is_dir():
            shutil.copytree(f, DIST / f.name)
        else:
            shutil.copy(f, DIST / f.name)

    posts = sorted((parse(p) for p in (ROOT / "content/posts").glob("*.md")),
                   key=lambda p: p["date"], reverse=True)
    today = dk_now()
    posts = [p for p in posts if p["date"] <= today]  # fremtidige datoer publiceres automatisk senere
    ACTIVE_CATS.clear()
    ACTIVE_CATS.update(p["category"] for p in posts)  # tomme kategorier skjules i menu, sidebar og sitemap
    slugs = {p["slug"] for p in posts}
    ACTIVE_TOOLS.clear()
    ACTIVE_TOOLS.update(k for k in list(TOOLS) + [FAG_HUB] if k in slugs)
    calc_tag = f'<script src="/tools/lonberegner.js?v={asset_ver("tools/lonberegner.js")}" defer></script>'
    known = slugs | {f.stem for f in (ROOT / "content/pages").glob("*.md")} | {"blog", ""} | \
        {f"kategori/{k}" for k in ACTIVE_CATS}

    # Artikler
    for p in posts:
        cat = CATEGORIES.get(p["category"], p["category"])
        same = [q for q in posts if q["category"] == p["category"] and q is not p]
        related = (same + [q for q in posts if q is not p and q not in same])[:4]
        notice = '<p class="sponsored-note">Annonce: Dette indlæg er sponsoreret og indeholder sponsorerede links.</p>' if p["sponsored"] else ""
        # Interne links skal pege på sider, der findes
        for href in re.findall(r'href="/([^"#]*?)/?(?:#[^"]*)?"', p["html"]):
            if href not in known:
                WARNINGS.append(f"{p['slug']}: internt link til /{href}/ findes ikke")
        crumb = p.get("crumb") or p["title"]
        h1 = p.get("h1") or p["title"]
        trail = [("Forside", "/"), (cat, f"/kategori/{p['category']}/"), (crumb, f"/{p['slug']}/")]
        schema = jsonld({
            "@context": "https://schema.org", "@type": "Article",
            "headline": h1, "description": p.get("description", ""),
            "image": image_url(p, 1200, 675), "datePublished": f"{p['date']:%Y-%m-%d}",
            "dateModified": f"{p['updated']:%Y-%m-%d}", "inLanguage": SITE["lang"],
            "author": author_schema(),
            "publisher": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"] + "/",
                          "logo": {"@type": "ImageObject", "url": SITE["url"] + "/icon-192.png"}},
            "mainEntityOfPage": f"{SITE['url']}/{p['slug']}/",
        })
        meta = (f'<p class="post-meta"><span>Af {esc(author_name())}</span>'
                f'<time datetime="{p["date"]:%Y-%m-%d}">{da_date(p["date"])}</time>'
                + (f'<span>Opdateret <time datetime="{p["updated"]:%Y-%m-%d}">{da_date(p["updated"])}</time></span>' if p["updated"] > p["date"] else "")
                + f'<span>{p["reading"]} min. læsetid</span></p>')
        rel_html = ('<section class="related">' + section_head("Læs også") + '<div class="grid4">'
                    + "".join(card(q) for q in related) + '</div></section>') if related else ""
        # Front matter `calculator: true`: lønberegneren indsættes øverst i stedet for billedet (fx /skatteberegner/)
        tool = p.get("calculator", "").lower() == "true"
        widget = p.get("tool", "")  # fx "timeloen": eget værktøj øverst
        if "{{traekprocent_beregner}}" in p["html"]:
            p["html"] = p["html"].replace("<p>{{traekprocent_beregner}}</p>", traekprocent_html()).replace("{{traekprocent_beregner}}", traekprocent_html())
        if "{{dagpenge_beregner}}" in p["html"]:
            p["html"] = p["html"].replace("<p>{{dagpenge_beregner}}</p>", dagpenge_html()).replace("{{dagpenge_beregner}}", dagpenge_html())
        if "{{fradrag_beregner}}" in p["html"]:
            p["html"] = p["html"].replace("<p>{{fradrag_beregner}}</p>", fradrag_html()).replace("{{fradrag_beregner}}", fradrag_html())
        if "{{fag_kort}}" in p["html"]:
            p["html"] = p["html"].replace("<p>{{fag_kort}}</p>", fag_cards(posts)).replace("{{fag_kort}}", fag_cards(posts))
        tool_head = ""
        if tool or widget:
            scripts = calc_tag + (f'\n<script src="/tools/{widget}.js?v={asset_ver(f"tools/{widget}.js")}" defer></script>' if widget else "")
            tool_head = scripts + "\n" + jsonld({
                "@context": "https://schema.org", "@type": "WebApplication", "name": h1,
                "url": f"{SITE['url']}/{p['slug']}/", "applicationCategory": "FinanceApplication",
                "operatingSystem": "Alle", "inLanguage": SITE["lang"], "description": p.get("description", ""),
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "DKK"}})
        content = f"""{crumbs(trail)}
<div class="post-layout">
<article class="post">
  <header class="post-head">
    <a class="kicker" href="/kategori/{p['category']}/">{cat}</a>
    <h1>{esc(h1)}</h1>
    <p class="lead">{esc(p.get('description', ''))}</p>
    {meta}
  </header>
  {calculator_html(p.get("brutto")) if tool else timeloen_html() if widget == "timeloen" else loentjek_html() if widget == "loentjek" else f'<figure class="post-hero">{thumb(p, 1400, 788, eager=True, cls="thumb wide")}{photo_credit(p)}</figure>'}
  {notice}
  {toc_html(p)}
  <div class="prose">{p['html']}</div>
  <p class="calc-inline"><a href="{'#lonberegner' if tool else '#' + widget if widget else '/#lonberegner'}">{'Til beregneren øverst på siden ↑' if tool or widget else 'Beregn din egen løn efter skat i lønberegneren →'}</a></p>
  <footer class="post-foot"><span>Kategori:</span> <a href="/kategori/{p['category']}/">{cat}</a></footer>
  {author_box()}
</article>
{sidebar(posts, p)}
</div>
{rel_html}"""
        write(f"/{p['slug']}/", page(page_title(p["title"]), p.get("description", ""), f"/{p['slug']}/", content,
                                     schema + "\n" + faq_schema(p["html"]) + "\n" + breadcrumb_schema(trail) + "\n" + tool_head,
                                     og_image=image_url(p, 1200, 630), og_type="article"))

    # ---------- Forside: avislayout med lønberegneren i midten ----------
    left = "".join(card(p, "small") for p in posts[:4])
    right = "".join(card(p, "big", eager=(i == 0)) for i, p in enumerate(posts[:2]))
    sections = ""
    for k, v in CATEGORIES.items():
        items = [p for p in posts if p["category"] == k]
        if len(items) >= CAT_SECTION_MIN:
            sections += (f'<section class="paper-sec">{section_head(v, f"/kategori/{k}/")}'
                         f'<div class="grid4">{"".join(card(p) for p in items[:4])}</div></section>')
    how, how_faq, table = "", "", ""
    home_md = ROOT / "content" / "home.md"
    if home_md.exists():
        h = parse(home_md)
        table, how = how_section(h)
        how_faq = faq_schema(h["html"])  # schema fra den oprindelige H3-struktur
    fag = sorted((p for p in posts if p.get("fag")), key=lambda q: q["fag"])
    fag_row = (f'<section class="paper-sec">{section_head("Lønberegner for dit fag", f"/{FAG_HUB}/" if FAG_HUB in slugs else None)}'
               '<div class="fag-row">' + "".join('<a href="/' + q["slug"] + '/">' + esc(q["fag"]) + '</a>' for q in fag)
               + '</div></section>') if fag else ""
    lead = "Se hvad du får udbetalt efter AM-bidrag, skat og pension – med satserne for 2027 i alle 98 kommuner. Skatteår 2026 kan også vælges."
    home = f"""<section class="front">
  <div class="front-main">
    <p class="kicker">Gratis lønberegner 2027</p>
    <h2 class="front-title">Beregn din løn efter skat</h2>
    <p class="front-lead">{lead}</p>
    {calculator_html()}
  </div>
  <div class="front-left"><div class="col-list">{left}</div>{rates_box()}</div>
  <div class="front-right"><div class="col-list">{right}</div>{kommune_box("/kommuneskat/#ranking" if "kommuneskat" in slugs else "")}</div>
</section>
{table}
{'<section class="paper-sec">' + section_head("Blog", "/blog/") + '<div class="grid4">' + "".join(card(p) for p in posts[:8]) + '</div></section>' if posts else ''}
{fag_row}
{sections}
{how}"""
    base = SITE["url"]
    site_schema = jsonld({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebSite", "@id": f"{base}/#website", "url": f"{base}/", "name": SITE["name"],
             "description": SITE["tagline"], "inLanguage": SITE["lang"], "publisher": {"@id": f"{base}/#organization"}},
            {"@type": "Organization", "@id": f"{base}/#organization", "name": SITE["name"], "url": f"{base}/",
             "logo": f"{base}/icon-192.png",
             "areaServed": {"@type": "Country", "name": "Danmark", "identifier": SITE["country"]},
             "knowsLanguage": SITE["lang"]},
            {"@type": "WebApplication", "@id": f"{base}/#lonberegner", "name": "Lønberegner 2027",
             "url": f"{base}/", "applicationCategory": "FinanceApplication", "operatingSystem": "Alle",
             "browserRequirements": "Kræver JavaScript", "inLanguage": SITE["lang"],
             "description": SITE["home_description"],
             "offers": {"@type": "Offer", "price": "0", "priceCurrency": "DKK"},
             "publisher": {"@id": f"{base}/#organization"}},
        ],
    })
    write("/", page(SITE["home_title"], SITE["home_description"], "/", home,
                    f"{site_schema}\n{how_faq}\n{calc_tag}", body_class="home"))

    # Blog: alle artikler, nyeste først
    blog_intro = "Artikler om løn, skat, pension og privatøkonomi – skrevet ud fra de officielle satser for 2027."
    write("/blog/", page(page_title("Blog om løn, skat og pension"), "Alle artikler fra Lønberegner om løn efter skat, AM-bidrag, kommuneskat, mellemskat, topskat, ATP og pension.",
                         "/blog/", f'{crumbs([("Forside", "/"), ("Blog", "/blog/")])}'
                         f'<header class="page-head"><h1>Blog</h1><p class="front-lead">{blog_intro}</p></header>'
                         f'<div class="grid4">{"".join(card(p) for p in posts) or "<p>Ingen artikler endnu.</p>"}</div>',
                         breadcrumb_schema([("Forside", "/"), ("Blog", "/blog/")])))

    # Kategorier
    for k, v in CATEGORIES.items():
        items = [p for p in posts if p["category"] == k]
        body = "".join(card(p) for p in items) or '<p class="empty">Ingen artikler endnu – snart her!</p>'
        noindex = "" if items else '<meta name="robots" content="noindex">'  # tom kategori: findes, men indekseres ikke
        cat_md = ROOT / "content" / "categories" / f"{k}.md"
        h1, desc, intro_html = v, f"Artikler om {v.lower()} – forklaret med satserne for 2027.", ""
        seo_title = ""
        if cat_md.exists():
            c = parse(cat_md)
            h1, desc = c.get("title", v), c.get("description", desc)
            seo_title = c.get("seo_title", "")  # <title>, hvis den skal være mere beskrivende end H1
            intro_html = f'<div class="cat-intro prose">{c["html"]}</div>'
        trail = [("Forside", "/"), (v, f"/kategori/{k}/")]
        write(f"/kategori/{k}/", page(page_title(seo_title or h1), desc, f"/kategori/{k}/",
                                      f'{crumbs(trail)}<header class="page-head"><h1>{esc(h1)}</h1></header>{intro_html}<div class="grid4">{body}</div>',
                                      noindex + breadcrumb_schema(trail)))

    # Faste sider
    pages = [parse(f) for f in sorted((ROOT / "content/pages").glob("*.md"))]
    for p in pages:
        write(f"/{p['slug']}/", page(page_title(p["title"]), p.get("description", ""), f"/{p['slug']}/",
                                     f'<article class="post page"><h1>{esc(p["title"])}</h1><div class="prose">{p["html"]}</div></article>'))

    # 404
    (DIST / "404.html").write_text(page(page_title("Siden findes ikke"), "Siden blev ikke fundet.", "/404.html",
        '<div class="post page"><h1>Ups! Siden findes ikke.</h1><p>Siden er måske flyttet eller slettet.</p>'
        '<p><a href="/">Gå til lønberegneren</a> eller <a href="/blog/">læs bloggen</a>.</p></div>',
        '<meta name="robots" content="noindex">'), encoding="utf-8")

    # RSS
    items = "".join(f"""<item><title>{esc(p['title'])}</title><link>{SITE['url']}/{p['slug']}/</link>
<guid>{SITE['url']}/{p['slug']}/</guid><pubDate>{p['date'].replace(tzinfo=timezone.utc):%a, %d %b %Y 08:00:00 +0000}</pubDate>
<description>{esc(p.get('description', ''))}</description></item>""" for p in posts[:30])
    write("/rss.xml", f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{SITE['name']}</title><link>{SITE['url']}</link>
<description>{esc(SITE['tagline'])}</description><language>da-DK</language>{items}</channel></rss>""")

    # Sitemap med <lastmod> (uden tomme kategorier)
    def newest(items):
        return max(q["updated"] for q in items)
    entries = [("/", newest(posts) if posts else today)]
    if posts:
        entries.append(("/blog/", newest(posts)))
    def cat_updated(k):
        """Nyeste artikel i kategorien – eller `updated:` i content/categories/<k>.md, hvis introen er nyere."""
        d = newest([p for p in posts if p["category"] == k])
        f = ROOT / "content" / "categories" / f"{k}.md"
        m = re.search(r"^updated:\s*(\d{4}-\d{2}-\d{2})", f.read_text(encoding="utf-8"), re.M) if f.exists() else None
        return max(d, datetime.strptime(m.group(1), "%Y-%m-%d")) if m else d
    entries += [(f"/kategori/{k}/", cat_updated(k)) for k in CATEGORIES if k in ACTIVE_CATS]
    entries += [(f"/{p['slug']}/", p["updated"]) for p in posts]
    entries += [(f"/{p['slug']}/", p["updated"]) for p in pages]
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
          + "".join(f"<url><loc>{SITE['url']}{u}</loc><lastmod>{d:%Y-%m-%d}</lastmod></url>" for u, d in entries) + "</urlset>")
    write("/robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE['url']}/sitemap.xml\n")

    # Gamle URL'er med årstal -> nye URL'er uden årstal (GitHub Pages har ingen 301: meta refresh + canonical)
    for old, new in REDIRECTS.items():
        url = SITE["url"] + new
        write(f"/{old}/", f'''<!DOCTYPE html><html lang="da"><head><meta charset="utf-8"><title>Flyttet til {esc(url)}</title>
<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="0; url={new}">
<script>location.replace("{new}" + location.hash)</script></head>
<body><p>Siden er flyttet: <a href="{new}">{esc(url)}</a></p></body></html>''')

    print(f"Bygget: {len(posts)} artikler, {len(pages)} sider, {len(KOMMUNER)} kommuner -> {DIST}")
    for w in WARNINGS:
        print("  ADVARSEL:", w)


if __name__ == "__main__":
    build()
