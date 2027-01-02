# lonberegner.dk – project brief

## What this site is
A Danish salary calculator (lønberegner) plus articles about tax, salary, pension and personal
finance. Language: Danish (da-DK). Market: Denmark. All visible text in Danish – no English or other-language pages (owner decision,
28 Dec 2026), even if a brief asks for one.
Business goal: rank in Google Denmark for "lønberegner", "løn efter skat", "hvad får jeg udbetalt"
and long-tail searches; later earn from ads, affiliate links and sponsored posts.

## Search intent
The intent for "lønberegner" is the calculator itself, so the calculator is always the main
element of the homepage. The masthead name "Lønberegner" is the homepage H1 (only once on the page);
the calculator sits directly under the heading "Beregn din løn efter skat". Articles support it with
long-tail searches and internal links back to `/`.

## How the site works (do not break)
- Static site on GitHub Pages, built by `build.py` (Python + markdown), same setup as spelfortva.com.
  Custom domain lonberegner.dk (`static/CNAME`), HTTPS enforced.
- `python build.py` → `dist/`. Pushing to main triggers GitHub Actions (build + deploy). A daily
  rebuild (05:00 UTC) publishes future-dated articles.
- Preview locally: `python -m http.server 8000 --directory dist` (root-relative links don't work from file://).
- Calculator: `static/tools/lonberegner.js`, vanilla JS. `RATES`/`KOMMUNER` (current tax year, 2027) and
  `RATES_2026`/`KOMMUNER_2026` (previous year) at the top; `SATSER[year]` + `satser(aar)` pick the year.
  `calc({..., aar})` defaults to the current year; every calculator form has a "Skatteår" select
  (`aar_select()` in build.py: current year + previous year for the årsopgørelse). dagpenge.js has its own `SATS[year]`.
  The engine `calc()` is DOM-free and exported with `module.exports` (testable in Node).
  build.py reads `KOMMUNER` from that file for the dropdown and for `{{kommuner_tabel}}` in Markdown –
  there is only one place to update the municipality rates.
- Articles: `content/posts/*.md`, front matter: title, description (≤155 chars), date (YYYY-MM-DD),
  category, sponsored (true/false), optional image (Unsplash id or URL), updated, h1, crumb.
- Pages: `content/pages/*.md` (om-os, kontakt, privatlivspolitik). Homepage explanation + FAQ:
  `content/home.md`. Category intros: `content/categories/<slug>.md`.
- FAQ sections titled "Ofte stillede spørgsmål …" with H3 questions automatically get FAQPage
  JSON-LD (first paragraph after each H3 = answer). Also on the homepage (home.md).
- Articles with 4+ H2 headings get a table of contents. Build warns on descriptions > 155 chars,
  titles > 60 chars, unknown categories and internal links to pages that don't exist.
- Homepage category sections (SKAT, LØN …) appear automatically when a category has ≥ 4 articles.
- Calculator field "Timer pr. uge" (default 37): ATP follows the hours (A-bidrag tiers in `RATES.atpTrin`,
  hours/month = hours/week × 52 / 12); under 37 h the result shows the salary converted to full time.
  `calculator: true` + `brutto: 44000` prefills the salary (data-brutto). `tool: timeloen` embeds
  static/tools/timeloen.js (uses window.Lonberegner.calc). `fag: Navn` puts a post on the hub
  /loenberegner-fag/ ({{fag_kort}}) and in the homepage row; the hub gets the menu item "Fag".
- Front matter `calculator: true` embeds the calculator at the top of an article instead of the photo
  (+ WebApplication JSON-LD), e.g. /skatteberegner/. Tool pages listed in `TOOLS` in build.py get a
  menu link right after "Lønberegner" once published.
- Empty categories are hidden from menu, sidebar and sitemap (page exists, noindex).
- Images: every article has its OWN photo (never reuse one across articles), stored locally in
  `static/img/<slug>.webp` (1200×800), `<slug>-sm.webp` (600×400, cards) and `<slug>-og.jpg` (1200×630,
  og:image). Front matter: `image: /img/<slug>.webp`, `image_alt` (Danish, describes the photo),
  `image_credit` (photographer), `image_credit_url` (https://unsplash.com/@handle), `image_source`
  (https://unsplash.com/photos/<id>) → "Foto: Navn / Unsplash" under the hero photo. Unsplash licence only
  (no Unsplash+), no hotlinking. Style: editorial/documentary, muted, no text/logos, no recognisable
  children's faces. Pages with `calculator: true` show the calculator instead of the hero photo (photo
  only in cards/og:image). Old Unsplash ids still work; default per category in `CAT_IMAGES`.
  A failed image shows a neutral placeholder (onerror), never a broken image.
- GA4: set `SITE["ga_id"]` in build.py; while it is `G-XXXXXXX` no tag is loaded. Search Console:
  set `SITE["gsc"]`. Kontakt form: replace `DIN-FORM-ID` with the Formspree form id.
- Privacy: the calculator sends no data; only the chosen kommune is stored in localStorage.
  No tracking cookies yet – add a consent banner + update /privatlivspolitik/ before adding GA/ads.

## Update every January (from skat.dk)
Official sources (verified 2 Dec 2026; the first three need a real browser – they load with JavaScript):
- Rates & limits: https://skat.dk/hjaelp/satser (shows this year and next year side by side)
- Kommuneskat/kirkeskat, all 98: https://svmn.dk/tal-og-metode/satser/oversigt-over-kommuneskatter
  (choose the year; its "Skatteloftsnedslag" column must equal 7,5 % minus our mellemskat rate)
- ATP: https://www.borger.dk/pension-og-efterloen/ATP-Livslang-pension-oversigt/atp-bidraget/atp-satser-for-privat-virksomhed
- Restskat rules: https://skat.dk/borger/aarsopgoerelse/betal-restskat/betal-restskat
- Årsopgørelse dates: https://skat.dk/borger/aarsopgoerelse/aarsopgoerelsen
- Gennemsnitsløn: Danmarks Statistik "Lønstruktur" NYT (each September)

0. In lonberegner.js: rename `RATES`/`KOMMUNER` to `RATES_<old year>`/`KOMMUNER_<old year>`, drop the oldest year,
   add the new year as `RATES`/`KOMMUNER` and update `SATSER`. Add the new year to `SATS` in dagpenge.js (STAR VEJ).
1. `RATES` in `static/tools/lonberegner.js`: AM-bidrag, personfradrag, bundskat, mellemskat/topskat/
   toptopskat rates and limits, skatteloft, beskæftigelsesfradrag (rate + max), jobfradrag
   (rate, limit, max), ATP.
2. `KOMMUNER`: kommuneskat and kirkeskat for all 98 kommuner.
3. Year in titles/texts: homepage title + description in `SITE`, calculator texts ("2026"),
   tagline in build.py, home.md, articles with the year in slug/title (add `updated:`).
4. Re-run the Node test and update all example tables in the articles.
   Static tables to recompute with calc(): kommune ranking on /kommuneskat/, trækprocent table,
   homepage "Løn efter skat 2026 – tabel" incl. the full 15.000–100.000 table (content/home.md, shown
   under the calculator), /loenberegner-fag/ (22 fag), fag pages, timeløn, brutto-netto, am-bidrag.

- Fag pages (/loenberegner-*/): salaries from DST Statistikbanken LONSOFFR (public personnel groups,
  sector 1032, standardberegnet månedsfortjeneste, median/kvartiler × 160,33). Fetch with the free API
  (POST https://api.statbank.dk/v1/data). Pension share (PENSST/STAND) is removed before calc(). Update
  each autumn when DST publishes the new year; TODO comments mark facts still missing (nyuddannet grundløn).

Run `node tests/calc.test.js` (must print OK) and `python scripts/check_consistency.py` after the build
(must say 0 fejl; it checks fag data across page/hub/løntjek, every udbetalt/netto table cell against calc(),
rates and kommune rates everywhere; "TJEK" lines are for manual review). /dagpenge-efter-skat/ uses
`calcYdelse()` (no AM-bidrag, no beskæftigelses-/jobfradrag, own ATP 1,42 kr./time not deductible) and
static/tools/dagpenge.js – satser from STAR's yearly "Vejledning om satser … arbejdsløshedsforsikringens
område" (VEJ 10348 for 2027, VEJ 10230 for 2026); its numbers are tested in tests/calc.test.js, not by the check script. Current test (2027, København, no church tax, no pension, full ATP):
30.000 → ca. 20.368 kr./md.; 40.000 → 26.609; 80.000 → 48.564; 100.000 → 57.691 (2026 with `aar: 2026`: 20.319 / 26.560 / 48.220 / 57.346).
Slugs carry no year (/kommuneskat/, /mellemskat-topskat/, /atp-bidrag/); old URLs are meta-refresh redirect pages from
`REDIRECTS` in build.py (not in the sitemap). check_consistency.py fails if `RATES.year` is behind today's year or a
previous-year limit appears without a year/"før"/"sidste år" next to it.
Paydays: `loenningsdage(year)` in build.py = last banking day per month (holidays from the Easter date + Nationalbanken's
banklukkedage); `{{loenningsdage_2027}}`, `{{banklukkedage_2027}}`; checked against `STATENS_LOENDAGE` (Økonomistyrelsen
kørselsplan) – add the next year's list each December and a /loenningsdag-<year>/ page.
```
node -e "const {calc}=require('./static/tools/lonberegner.js');for(const b of [30000,40000,80000,100000])console.log(b,Math.round(calc({brutto:b}).nettoMd))"
```

## Titles and headings
- `<title>` never ends with "| Lønberegner" (one rule for all pages); titles ≤ 60 chars and descriptive on
  their own. Category pages use `seo_title:` in content/categories/*.md.
- Article cards use `<p class="card-title">`, not H3 (the same article appears several times per page).

## Categories (slug: name, menu order)
skat: Skat · loen: Løn · pension: Pension · oekonomi: Privatøkonomi · guider: Guider

## Writing guidelines
- Danish, clear and friendly, for real people (no keyword stuffing).
- Main keyword in the title, first paragraph, one H2 and the meta description.
- Answer the search in the first paragraph, then H2/H3 sections with tables and worked examples,
  and an FAQ ("Ofte stillede spørgsmål …") with 3–5 questions.
- Only numbers from the official rates (or computed with `calc()`). Never invent numbers. State the
  assumptions of every example (kommune, kirkeskat, pension, ATP).
- Every article links to the calculator (`/`) and to 1–3 related articles that exist.
- No gambling, quick loans/SMS-lån or adult content.

## Article plan (keyword research, Dec 2026)
Rule: one page per search intent, not one per keyword – synonyms go on the same page.
Rule (owner, Dec 2026): before writing or updating any page, check Google Denmark's top 5 for its main
keyword (google.dk, hl=da, gl=dk): content types (calculator/table/definition), outline, the
"Folk spørger også om" questions and the AI overview – then cover that intent better. Facts from
official sources only (skat.dk, sktst.dk, borger.dk, dst.dk); verify before publishing.
- Homepage owns the "lønberegner" cluster (hvad får jeg udbetalt, løn efter skat, hvor meget får jeg
  udbetalt, beregn løn, nettoløn beregner …). Never create separate pages for these.

Done: /mellemskat-topskat/ · /kommuneskat/ · /am-bidrag/ · /atp-bidrag/ ·
/skatteberegner/ (tool) · /traekprocent-og-maanedsfradrag/ · /forskudsopgoerelse/ · /udbetaling-af-skat/ ·
/gennemsnitsloen-danmark/ (DST Lønstruktur 2025; update each September) · /brutto-netto-loen/ (tool) ·
/timeloen-til-maanedsloen/ (tool) · /loenberegner-fag/ hub + sygeplejerske, laege, ergoterapeut, paedagog,
fysioterapeut (DST LONSOFFR 2025) + paedagogmedhjaelper, paedagogisk-assistent, sosu-assistent, sosu-hjaelper (Dec 27: overenskomst tables pr. 1.10.2026 from FOA Lønmagasin, KL 60.01/70.21, Sundhedskartellet satser; tillæg in 31.3.2000-niveau × 1,662017)
· /loenberegner-jurist/ · /hvor-meget-betaler-man-i-skat/ · /loentjek/ (tool, static/tools/loentjek.js –
keep its data in sync with the fag pages) · IndexNow (see below) · Dec 28: trækprocent-beregner (static/tools/traekprocent.js,
{{traekprocent_beregner}}), skattekalender on /udbetaling-af-skat/, kommune ranking #ranking on /kommuneskat/
(static HTML table – recompute with calc() in January), homepage full table 15.000–100.000 (static, ids #40000 …)
(update /udbetaling-af-skat/ with the 2027 dates for årsopgørelse 2026 when skat.dk publishes them) ·
Dec 29: content audit + scripts/check_consistency.py, trækprocent-beregner shows ATP/AM lines (+ test),
own local photo for every article (27), /loenberegner-sundhedsplejerske/ (DSR/Sundhedskartellet satser
1.10.2026), /dagpenge-efter-skat/ (tool, dagpenge + barselsdagpenge), /loenberegner-handicaphjaelper/
(Dansk Erhverv/FOA "BPA Løn Beregner oktober 2026", update when a new version is published),
hjemmehjælper section on SOSU-hjælper. ·
Dec 31: whole site moved to 2027 rates (skat.dk/hjaelp/satser, svmn.dk 2027, borger.dk ATP 2027, STAR VEJ 10348 dagpenge,
VEJ 10379 barselsdagpenge) with a 2027/2026 year select, year-less slugs + redirects, homepage H2 "Hvad er nyt i 2027?",
/loenningsdag-2027/ (computed paydays), "Yngre læger løn" moved up, ergoterapeut direct answer, udbetaling FAQ 2027,
"Link til os" on /om-os/#link-til-os + footer link. Skipped: økonom (DST API down), ressourcepædagog (no central
official figure), 14-dages løn (no source). ·
Jan 2 2027: /fradrag/ (tool static/tools/fradrag.js, {{fradrag_beregner}}; kørselsfradrag 2027 from skat.dk "Beregn dit
kørselsfradrag", fagforening max 7.000 from skat.dk, rentefradrag +8 % up to 50.000/100.000 from JV C.A.11.2.5 – update the
FR rates in fradrag.js every January, tested in tests/calc.test.js), real intros on /kategori/loen/ and /kategori/pension/
(`updated:` in content/categories/*.md now sets the category's sitemap lastmod), dagpenge check in check_consistency.py
(DAGPENGE_OFFICIEL – add each year's VEJ figures). build.py publishes by Danish time (dk_now(), with a UTC-based fallback on
Windows). Økonom still skipped: api.statbank.dk/statistikbanken.dk time out, Djøf lønstatistik is members-only (login).

Next, in priority order:
1. "X kr. efter skat" pages, e.g. /loen/30000-efter-skat/ for 20.000, 23.000–28.000, 30.000, 32.000,
   35.000, 37.000, 40.000, 45.000, 50.000 – each needs unique content (real breakdown, table for several
   kommuner, with/without pension), never an empty template.
2. /pension-efter-skat/ (fill the Pension category).
3. Salary by profession ("[Profession] løn 2026 – før og efter skat", real overenskomst/løntrin data):
   next: cand.merc/økonom (needs DST), tjener.
Pending verification (owner, Dec 29):
- Overlæge grundløn pr. 1.10.2026 was REMOVED from /loenberegner-laege/ – no official source found
  (Overlægeforeningen/Danske Regioner table). Add back only from the official table. New joint
  overenskomst for overlæger/speciallæger from 1.4.2027.
- "Verificar de nuevo": the Danmarks Statistik medians/quartiles already on the pages (LONSOFFR/LONS20
  2025: fag pages, /loenberegner-fag/, /loentjek/, socialpædagog on /loenberegner-paedagog/) were fetched
  when the API worked but could not be re-checked on Dec 29 (api.statbank.dk unreachable). Re-check them.
- /loenberegner-oekonom/ (økonom/cand.merc/merkonom) postponed until Danmarks Statistik works (needs DISCO
  medians). Omsorgsmedhjælper pay and a respiratorisk tillæg amount: no official source yet.
- Læge Kilde cites "Overenskomst for underordnede læger 2024–2026"; OK26 is in force – update the reference.
Later: pension/feriepenge calculators, "X kr. efter skat" pages, fradrag, løn for økonom/cand.merc,
tjener; Danmarks Statistik medians/quartiles for pædagogmedhjælper,
pædagogisk assistent, SOSU-assistent and SOSU-hjælper (API unreachable Dec 2026); /personfradrag-2026/, /b-skat-beregner/, /feriepenge-efter-skat/,
/timeloen-beregner/.
Skip: brand keywords (ida/jobindex/djøf lønberegner …), generic words without intent, old years, Swedish.

## IndexNow (Bing, Yandex …)
- Key: `6eb60dbcd0020bbe2a9153fcf1a57db3`, served from `static/6eb60dbcd0020bbe2a9153fcf1a57db3.txt`
  (file contains only the key – don't delete or rename it).
- `.github/workflows/deploy.yml`: after a successful deploy, every sitemap URL whose `lastmod` is today
  (Danish date) is POSTed to https://api.indexnow.org/indexnow. Nothing changed today → step skipped.
  Errors are logged only (continue-on-error). Manual run: Actions → "Byg og udgiv" → Run workflow with
  `since: YYYY-MM-DD` to send all URLs with lastmod from that date. So: set `updated:` on changed pages.

## Workflow rules
- Always run `python build.py` (no errors/warnings) and the Node test above before pushing.
- Commit messages: write to a file and use `git commit -F` (PowerShell breaks quotes in `-m`).
