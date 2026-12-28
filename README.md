# lonberegner.dk

Gratis dansk lønberegner + artikler om løn, skat og pension. Statisk site på GitHub Pages
(samme opsætning som spelfortva.com): `build.py` bygger Markdown til `dist/`, og GitHub Actions udgiver.

## Udgiv en artikel
1. Opret en fil i `content/posts/`, fx `beskaeftigelsesfradrag-2026.md`:
   ```
   ---
   title: Beskæftigelsesfradrag 2026 – sats og eksempler
   description: Kort beskrivelse (meta description, max 155 tegn)
   date: 2026-12-01
   category: skat        # skat | loen | pension | oekonomi | guider
   sponsored: false      # true = sponsoreret indlæg, eksterne links får rel="sponsored"
   image: 1611125832047-1d7ad1e8e48f   # valgfrit: Unsplash-id eller billed-URL
   ---
   Teksten i Markdown ...
   ```
   Valgfrit: `updated: YYYY-MM-DD`, `h1:` (anden H1 end titlen), `crumb:` (kort navn i brødkrummen).
   Et afsnit `## Ofte stillede spørgsmål …` med `###`-spørgsmål giver automatisk FAQ-schema.
   `{{kommuner_tabel}}` indsætter tabellen med alle 98 kommuner.
2. Kør `python build.py` og tjek, at der ikke er advarsler.
3. Commit + push til `main`. GitHub Actions bygger og udgiver; forside, blog, kategori, RSS og sitemap
   opdateres automatisk. Datoer i fremtiden udgives automatisk den dag (bygget kører hver morgen).

## Lokalt
```
pip install markdown
python build.py
python -m http.server 8000 --directory dist   # http://localhost:8000
```

## Test af lønberegneren
```
node -e "const {calc}=require('./static/tools/lonberegner.js');for(const b of [30000,40000,80000,100000])console.log(b,Math.round(calc({brutto:b}).nettoMd))"
```
Forventet (København, uden kirkeskat og pension, fuld ATP): 20319, 26560, 48220, 57346.

## IndexNow
Efter hver udgivelse sender GitHub Actions alle URL'er med dagens `lastmod` i sitemap til IndexNow (Bing m.fl.).
Nøglen ligger i `static/6eb60dbcd0020bbe2a9153fcf1a57db3.txt`. Husk `updated:` på ændrede sider.
Manuelt: kør workflowet "Byg og udgiv" med `since: YYYY-MM-DD`. Se CLAUDE.md.

## Opdater satser hvert år i januar
`RATES` og `KOMMUNER` øverst i `static/tools/lonberegner.js` (kilde: skat.dk). Se CLAUDE.md.

## Opsætning (én gang)
- GitHub → Settings → Pages → Source: **GitHub Actions**, custom domain `lonberegner.dk`,
  derefter **Enforce HTTPS**, når DNS virker.
- DNS hos GoDaddy: A-records `@` → 185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153
  og CNAME `www` → `villamizarandrea1999-sudo.github.io`.
- Udfyld `SITE["ga_id"]` og `SITE["gsc"]` i build.py og Formspree-id'et i `content/pages/kontakt.md`.
