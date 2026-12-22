# Kalkulator rachunku za prąd (Poland, household G tariffs)

Static site: plain HTML + ES modules, no build step at runtime. All calculations run in the browser.
Two small Python scripts (standard library only) refresh data and generate the SEO pages.

```
index.html                    bill calculator (phase 1)
kalkulator-pradu-dla-firm.html  business calculator, tariffs C11/C12a/C12b (net amounts, capacity in kW)
symulator-fotowoltaiki.html   solar + battery "what if" simulator (phase 2)
taryfa-dynamiczna.html        dynamic-price contract vs fixed tariff (phase 3)
taryfy/                       GENERATED SEO pages: hub, one per distributor, one per distributor+tariff
sitemap.xml, robots.txt       GENERATED
css/style.css                 styles (light/dark)
js/data/tariffs-2027.json     ALL tariff data for 2027 (the default year). Single source of truth for the site and the generator.
js/data/tariffs-2026.json     2026 data, kept for the year switch (?rok=2026) and the 2026 → 2027 comparisons
js/data/tariffs.js            loader: picks the year from ?rok= (default = YEARS[0]), loadYear() for comparisons,
                              renderYearSwitch() fills [data-year-switch] (don't edit data here)
js/data/prices-hourly.json    GENERATED: 8760 hourly market prices (RCE, PSE), last 12 full months
js/calc.js                    bill engine (no DOM)
js/simulate.js                8760-hour PV / load / battery simulation (no DOM)
js/economics.js               bills, payback, battery sizes, best tariff with PV
js/dynamic.js                 dynamic-price bills, load shifting, price statistics
js/config.js                  affiliate / lead link for installer quotes
js/*-app.js, js/app.js        page UIs + URL state (shareable links)
scripts/serve.py              local dev server with Cloudflare-style clean URLs
scripts/fetch_prices.py       downloads hourly prices from the PSE API
scripts/build_pages.py        generates taryfy/, sitemap.xml, robots.txt, scripts/examples.json
tests.html                    engine tests (bill: hand-calculated; simulation: energy balance;
                              dynamic: invariants; generated pages: Python bill == JS bill)
```

## Run locally
ES modules and JSON don't load from `file://`, so serve the repo root with the bundled server
(it serves clean URLs like `/taryfy/tauron-g12` the same way Cloudflare does):

```
python scripts/serve.py
```

Open http://localhost:8791 and http://localhost:8791/tests (tab title shows PASS/FAIL).

## Design
The identity is built around the electricity meter every user has at home.
- Main result on each calculator = a meter counter (`js/meter.js`): white digit windows for złoty, red for grosze. Digits roll to the new value when inputs change; that roll is the site's only motion (off with `prefers-reduced-motion`).
- Palette (tokens in `css/style.css`): paper `#EFF2F3`, graphite `#1B2530`, green `#0F6E5E` for cheaper zones, amber `#C98A04` for expensive zones, meter red `#C42A1F` only for fractional digits. Dark mode via `prefers-color-scheme`.
- Type: Schibsted Grotesk, self-hosted in `fonts/` (SIL Open Font License; no requests to Google).
- Forms are one sheet with ruled sections; link lists are ruled lists, not grids of boxes. Avoid ALL-CAPS labels, "→" on links and middle-dot lists.

## URLs
Cloudflare serves pages without `.html` and 307-redirects `foo.html` to `foo`. All internal links, canonical tags
and the sitemap therefore use clean URLs (`/symulator-fotowoltaiki`, `/taryfy/tauron-g12`). Keep new links in that form.

## Deploy
Live domain: **https://kalkulatorpradu.com** (Cloudflare, deployed from the `main` branch; every push redeploys).

1. Pages are generated for that domain (canonical links and sitemap need absolute URLs). After changing data, regenerate with:
   `python scripts/build_pages.py --site-url https://kalkulatorpradu.com`
2. Commit and push; Cloudflare deploys automatically. No build command; output directory is the repo root.
   `scripts/` and `tests.html` are deployed too but harmless (robots.txt disallows them).
3. Submit `https://kalkulatorpradu.com/sitemap.xml` in Google Search Console.

## Monetisation hooks
- Set `LEAD.url` in `js/config.js` to a partner link for solar/battery quotes. Until then the simulator shows a dashed placeholder. The link gets `rel="sponsored"`.
- AdSense: set `ADSENSE_CLIENT = "ca-pub-…"` in `scripts/build_pages.py` and run the build. That adds the verification meta tag and the Auto ads script to every page (hand-written pages between `<!-- adsense -->` markers), writes `ads.txt` and switches the privacy policy to its ads-and-consent text. Empty = no ads, no `ads.txt`. The EU consent message is configured in AdSense (Privacy & messaging), not in this repo. Update `POLICY_DATE` in `scripts/content.py` when the policy changes.
- `.ad-slot` divs mark spots for manual ad units; they are hidden (Auto ads places ads itself).

## How the bill is computed
- Net rates × kWh per zone, fixed monthly fees × 12, then 23% VAT on the total.
- Seller: energy price per zone + excise 5 zł/MWh (URE tariffs list prices without excise) + subscription fee (opłata abonamentowa, moved from distributors to sellers in Oct–Dec 2026; prosumers pay ~50% more) + trade fee.
- Distributor: variable network rate per zone, quality rate, fixed network rate (1- or 3-phase).
- National: OZE 7.30 zł/MWh, cogeneration 3.00 zł/MWh, capacity fee in 4 bands by annual consumption.
- Net-metering: fed × 0.8/0.7 offsets drawn kWh (no energy or volume-based distribution charges on offset kWh).
- Net-billing: deposit = fed × RCE (× 1.23 optional); it pays only the energy part of the bill.

## Simulator model (phase 2)
- Load: annual kWh spread over 8760 h by profile (weekday/weekend hourly shape + winter factor; heat pump strongly seasonal).
- PV: kWp × yield, monthly shares typical for Poland, sine-shaped day, seeded day-to-day cloudiness (deterministic, so results are stable).
- Battery: charges only from PV surplus, discharges to cover home load, 90% round-trip, power limit max(2.5 kW, 0.5C). No grid charging.
- Grid import is split into tariff zones by hour, so the "best tariff with PV" table uses simulated timing.
- Exported energy is valued at the real hourly RCE of the hour it was exported (negative hours = 0), weighted by the simulated export. A manual average can be used instead.
- Settlement: always net-billing (new installations). Payback uses 3%/yr price growth (editable), 0.5%/yr PV degradation, 25-year horizon; battery adds savings for 15 years only.
- Default costs (3800 zł/kWp, 2500 zł/kWh battery) are estimates; users can edit them.

## Dynamic tariff model (phase 3)
- Energy = hourly RCE (proxy for the day-ahead market index used by dynamic offers) + seller margin + excise, plus a monthly seller fee. Defaults (0.06 zł/kWh, 15 zł/month net) are examples; users should enter their offer.
- Distribution stays on the user's tariff group (G11/G12…), split by hour.
- "Flexibility" moves a share of each day's load into that day's cheapest N hours (EV, heat pump with buffer, appliances).
- Invariant tested: with a flat market price equal to the URE tariff price, the dynamic bill equals the fixed bill.

## SEO pages (phase 3)
- 22 pages: hub, 5 distributor pages, 16 distributor+tariff pages. Each has rates (net/gross), a worked example bill for 2500 kWh, tariff comparison, break-even cheap-zone share vs G11, FAQ with FAQPage JSON-LD, breadcrumbs, canonical, a pre-filled calculator link.
- Sellers marked `incomplete` (E.ON) get only a G11 page with a warning; their multi-zone prices are placeholders and are not published.
- The generator re-implements the bill formula in Python; `scripts/examples.json` lets tests.html prove Python and JS agree to the grosz.

## Data sources (2027)
All 2027 distribution rates are NET, read from the tariffs published in Biuletyn Branżowy URE – Energia elektryczna of 17.12.2026 (bip.ure.gov.pl, "Taryfy opublikowane w 2026 r."). PGE and Tauron decisions are scanned images; their tables were read from rendered pages.

| Item | Source | Basis |
|---|---|---|
| PGE Dystrybucja | Taryfa 2027, pkt 7.4 (C1) and 7.9 (G) – Biuletyn nr 225 | net |
| Tauron Dystrybucja | Taryfa 2027, pkt 7.1 | net |
| Energa-Operator | Taryfa 2027, pkt 8.1 – Biuletyn nr 222 | net |
| Enea Operator | Taryfa 2027, pkt 7.1 (C) and 7.2 (G) – Biuletyn nr 223 | net |
| Stoen Operator | Taryfa 2027, pkt 7.4, 7.5, 7.7 – Biuletyn nr 224 (fixed charge cell merged across G11/G12/G12w) | net |
| Quality rate | 0.0358 zł/kWh for G and C ≤16 kW (all five tariffs); C >16 kW by PSE time zone 0.0277 / 0.0371 / 0.0485 – the calculator uses the middle one | net |
| OZE / cogeneration | 6.40 / 3.41 zł/MWh (URE announcement of 18.12.2026, distribution tariffs) | net |
| Capacity fee | households unchanged (4.29 / 10.31 / 17.18 / 24.05 zł/month); business quarterly 0.1925 / 0.2141 / 0.1984 / 0.1950 zł/kWh (Informacja Prezesa URE 51/2026); `capacityFeePerKwh` 0.2000 = average weighted by 2027 working days per quarter (61/63/66/63) | net |
| PGE Obrót, Tauron Sprzedaż | URE decisions of 17.12.2026 for 2027: energy prices and subscription fees unchanged | net, no excise |
| Energa-Obrót | URE decision DRE.WRE.4211.62.2026.TG of 21.12.2026 (Biuletyn nr 236), pkt 5.1–5.2: energy prices and subscription fees unchanged | net, no excise |
| Enea | 2027 tariff not yet approved (flag `pending`): the 2026 prices below still apply | net, no excise |

### 2026 (tariffs-2026.json)
| Item | Source | Basis |
|---|---|---|
| Tauron Dystrybucja | "Informacja o stawkach brutto… na rok 2026" (01.02–31.12.2026) | gross |
| Energa-Operator | "Informacja o stawkach brutto… 2026" (version 01.02.2026) | gross |
| Enea Operator | "Informacja o stawkach brutto" 01.02–30.09.2026 | gross |
| Stoen Operator | Taryfa 2026, sections 7.5 and 7.7 | net |
| PGE Dystrybucja | "Informacja o stawkach brutto" from 01.02.2026 (pgedystrybucja.pl; verified against the official sheet on 08.12.2026) | gross |
| PGE Obrót, Tauron Sprzedaż, Energa-Obrót | URE decisions of 17.12.2025 (bip.ure.gov.pl) | net, no excise |
| Enea | Taryfa Enea dla grupy G od 01.01.2026 | net, no excise |
| Subscription fees (sellers) | URE decisions of 17.11.2026 | net |
| E.ON (Stoen area) | Not URE-approved. G11 price and trade fee from comparison sites; G12/G12w unknown (flagged in UI). | net |
| Business C11/C12a/C12b distribution | 2026 distribution tariffs approved by URE 17.12.2025: PGE pkt 7.4, Tauron pkt 7, Energa pkt 9.2, Enea pkt 7.1, Stoen pkt 7.4 (cross-checked: each operator's G11 net rate in the same document matches the verified gross sheets; C11 rates also match a comparison site) | net |
| Business capacity fee | 0.2194 zł/kWh net on working days 07:00–22:00; coefficient 1 up to 16 kW | net |
| Business energy prices | Not URE-regulated: user input. Default 0.70 zł/kWh is a labelled example; standard price lists ~0.80–0.99 | net |
| Hourly market prices | PSE API `api.raporty.pse.pl/api/rce-pln`, 15-min RCE averaged to hours, Dec 2025 – Nov 2026 | zł/MWh |

## Known gaps / to verify
- E.ON Polska prices for G12/G12w and the subscription fee: not found; the UI asks users to check their contract.
- Enea Operator published its sheet only until 30.09.2026; network rates assumed unchanged after the subscription fee moved.
- Zone shares for profiles (`PROFILES`) and solar self-consumption (`SOLAR_ZONE_SHARE`) are estimates.
- Zone hours (`zoneOf` in simulate.js) are typical values; G12r and G13 hours differ slightly by distributor and season.
- Dynamic offers may use a different index than RCE and may floor negative prices differently (UI has a toggle).
- Net-billing value of negative-price hours is taken as 0.

## Yearly update (mid-December, when URE approves new tariffs)
1. Copy the newest `js/data/tariffs-<year>.json` to the next year and update it: `YEAR_LABEL`, `NATIONAL`, each distributor and its business rates from the tariff published in the URE bulletin, each seller from its URE decision on bip.ure.gov.pl. Mark sellers whose tariff is still pending with `"pending": true` (pages show a note).
2. Put the new year first in `YEARS` in `js/data/tariffs.js` (keep the previous year as the second entry for the switch and comparisons) and set `YEAR` / `PREV_YEAR` in `scripts/build_pages.py`. Update the hard-coded year in the five hand-written pages (titles, headings, FAQ).
3. When a pending seller is approved: update its prices/subscription, drop `pending`, regenerate.
4. Refresh prices: `python scripts/fetch_prices.py` (takes the last 12 full months).
5. Regenerate pages: `python scripts/build_pages.py --site-url https://kalkulatorpradu.com`.
6. Open tests.html; update the hand-calculated expectations in the first block.
