"""Generate static SEO pages for every distributor and tariff from js/data/tariffs-2027.json
(and compare them with js/data/tariffs-2026.json).

Output:
  taryfy/index.html               hub with all distributors
  taryfy/<dso>.html               one page per distributor
  taryfy/<dso>-<tariff>.html      one page per distributor + tariff
  sitemap.xml, robots.txt
  scripts/examples.json           reference bills, cross-checked by tests.html against js/calc.js

Usage:  python scripts/build_pages.py [--site-url https://twojadomena.pl]
"""
import argparse
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YEAR = "2027"
PREV_YEAR = "2026"  # the year the pages compare against
DATA = json.loads((ROOT / "js" / "data" / f"tariffs-{YEAR}.json").read_text(encoding="utf-8"))
PREV = json.loads((ROOT / "js" / "data" / f"tariffs-{PREV_YEAR}.json").read_text(encoding="utf-8"))
OUT = ROOT / "taryfy"
VAT = DATA["VAT"]
NAT = DATA["NATIONAL"]
EXAMPLE_KWH = 2500
EXAMPLE_PHASES = 3
TABLE_KWH = [1500, 2500, 4000, 6000]

# Google AdSense publisher ID, e.g. "ca-pub-1234567890123456". Empty = no ads anywhere.
# Setting it adds the AdSense tags to every page (generated and hand-written) and writes ads.txt.
ADSENSE_CLIENT = "ca-pub-7492562370158859"


def adsense_head():
    """Tags for <head>: account verification plus the Auto ads script. Empty when ads are off."""
    if not ADSENSE_CLIENT:
        return ""
    return (f'  <meta name="google-adsense-account" content="{ADSENSE_CLIENT}">\n'
            f'  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>\n')


def sync_adsense(root):
    """Refresh the AdSense block in hand-written pages and ads.txt."""
    block = "<!-- adsense -->\n" + adsense_head() + "  <!-- /adsense -->"
    for name in ["index.html", "kalkulator-zuzycia-pradu.html", "kalkulator-pradu-dla-firm.html", "symulator-fotowoltaiki.html", "taryfa-dynamiczna.html"]:
        f = root / name
        text = f.read_text(encoding="utf-8")
        new, n = re.subn(r"<!-- adsense -->.*?<!-- /adsense -->", lambda _: block, text, flags=re.S)
        assert n == 1, f"missing <!-- adsense --> markers in {name}"
        if new != text:
            f.write_text(new, encoding="utf-8")
    ads_txt = root / "ads.txt"
    if ADSENSE_CLIENT:
        ads_txt.write_text(f"google.com, {ADSENSE_CLIENT.replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    elif ads_txt.exists():
        ads_txt.unlink()


# ---------------------------------------------------------------- calculation
# Mirrors computeBill() in js/calc.js for a household without solar.
def net(v, is_gross):
    return v / (1 + VAT) if is_gross else v


def capacity_fee(kwh, nat=NAT):
    for band in nat["capacityFeeBands"]:
        if band["upTo"] is None or kwh <= band["upTo"]:
            return band["fee"]


def rates(dso_key, tariff, d=DATA):
    """Default net rates; d=PREV gives the previous year's."""
    dso = d["DISTRIBUTORS"][dso_key]
    seller = d["SELLERS"][dso["defaultSeller"]]
    dt = dso["tariffs"][tariff]
    excise = 0 if seller.get("exciseIncluded") else d["NATIONAL"]["excisePerKwh"]
    return {
        "energy": [p + excise for p in seller["prices"][tariff]],
        "distVariable": [net(v, dso["vat"]) for v in dt["variable"]],
        "quality": net(dso["quality"], dso["vat"]),
        "fixed1": net(dt["fixed1"], dso["vat"]),
        "fixed3": net(dt["fixed3"], dso["vat"]),
        "subscription": seller["subscription"][0],
        "tradeFee": seller["tradeFee"],
    }


def bill(dso_key, tariff, drawn, phases=EXAMPLE_PHASES, d=DATA):
    r = rates(dso_key, tariff, d)
    nat = d["NATIONAL"]
    total = sum(drawn)
    parts = {
        "energy": sum(k * p for k, p in zip(drawn, r["energy"])),
        "networkVariable": sum(k * p for k, p in zip(drawn, r["distVariable"])),
        "otherVariable": total * (r["quality"] + nat["ozePerKwh"] + nat["cogenerationPerKwh"]),
        "fixed": 12 * (r["fixed3"] if phases == 3 else r["fixed1"]) + 12 * capacity_fee(total, nat),
        "sellerFixed": 12 * (r["subscription"] + r["tradeFee"]),
    }
    total_net = sum(parts.values())
    return {"gross": {k: v * (1 + VAT) for k, v in parts.items()}, "toPay": total_net * (1 + VAT)}


BUS = DATA["BUSINESS"]
BUS_TARIFFS = list(BUS["tariffs"])


def business_quality(dso_key, kw, d=DATA):
    """Mirrors businessQuality() in js/calc.js."""
    dso, bus = d["DISTRIBUTORS"][dso_key], d["BUSINESS"]
    return bus["qualityAbove16kW"] if kw > 16 and bus.get("qualityAbove16kW") else net(dso["quality"], dso["vat"])


def business_bill(dso_key, tariff, drawn, capacity_kwh, kw, prices, trade_fee, coefficient=1, d=DATA):
    """Mirrors computeBusinessBill() in js/calc.js. All NET."""
    bus, nat = d["BUSINESS"], d["NATIONAL"]
    r = bus["distributors"][dso_key]["tariffs"][tariff]
    total = sum(drawn)
    parts = {
        "energy": sum(k * p for k, p in zip(drawn, prices)),
        "networkVariable": sum(k * v for k, v in zip(drawn, r["variable"])),
        "otherVariable": total * (business_quality(dso_key, kw, d) + nat["ozePerKwh"] + nat["cogenerationPerKwh"]),
        "fixed": 12 * r["fixedPerKw"] * kw,
        "capacity": capacity_kwh * bus["capacityFeePerKwh"] * coefficient,
        "sellerFixed": 12 * trade_fee,
    }
    return {"parts": parts, "totalNet": sum(parts.values())}


def business_example(dso_key, tariff, d=DATA):
    ex = BUS["example"]  # same office in both years, so only the rates differ
    drawn = [ex["annualKwh"] * s for s in ex["shares"][tariff]]
    cap = ex["annualKwh"] * ex["capacityHoursShare"]
    prices = [ex["energyPrice"]] * len(drawn)
    return drawn, cap, business_bill(dso_key, tariff, drawn, cap, ex["kw"], prices, ex["tradeFee"], d=d)


def split(total, tariff, profile="standard"):
    return [total * s for s in DATA["PROFILES"][profile]["split"][tariff]]


def break_even_share(dso_key, tariff, kwh=EXAMPLE_KWH):
    """Cheap-zone share at which a two-zone tariff costs the same as G11 (None if not applicable)."""
    if len(DATA["TARIFFS"][tariff]["zones"]) != 2 or "G11" not in DATA["DISTRIBUTORS"][dso_key]["tariffs"]:
        return None
    g11 = bill(dso_key, "G11", [kwh])["toPay"]
    at0 = bill(dso_key, tariff, [kwh, 0])["toPay"]
    at1 = bill(dso_key, tariff, [0, kwh])["toPay"]
    if at0 == at1:
        return None
    s = (at0 - g11) / (at0 - at1)
    return s if 0 <= s <= 1 else (0.0 if s < 0 else None)


# ---------------------------------------------------------------- formatting
def zl(x, dec=0):
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return f"{s} zł"


def rate(x):
    return f"{x:.4f}".replace(".", ",")


def dec2(x):
    return f"{x:.2f}".replace(".", ",")


def pct(x):
    return f"{round(x * 100)}%"


def e(s):
    return html.escape(str(s), quote=True)


def slug(dso_key, tariff=None):
    return f"{dso_key}-{tariff.lower()}" if tariff else dso_key


SHORT = {"pge": "PGE", "tauron": "Tauron", "energa": "Energa", "enea": "Enea", "stoen": "Stoen"}


def short(dso_key):
    """Brand name people type into Google ("pge", "tauron"), not the legal company name."""
    return SHORT.get(dso_key, DATA["DISTRIBUTORS"][dso_key]["name"])


def seller_slug(seller_key):
    return {"pgeObrot": "pge-obrot", "tauronSprzedaz": "tauron-sprzedaz", "energaObrot": "energa-obrot"}.get(seller_key, seller_key.lower())


def published_tariffs(dso_key):
    """Tariffs we publish pages for. Sellers marked 'incomplete' have unverified
    multi-zone prices (placeholders), so only their G11 is published."""
    dso = DATA["DISTRIBUTORS"][dso_key]
    seller = DATA["SELLERS"][dso["defaultSeller"]]
    ts = [t for t in dso["tariffs"] if t in seller["prices"]]
    return ["G11"] if seller.get("incomplete") and "G11" in ts else ts


def seller_note(dso_key):
    seller = DATA["SELLERS"][DATA["DISTRIBUTORS"][dso_key]["defaultSeller"]]
    if seller.get("pending"):
        return (f'<div class="callout callout-warn"><strong>Ceny energii {e(seller["name"])}:</strong> taryfa sprzedawcy na {YEAR} r. czeka na zatwierdzenie przez Prezesa URE. '
                f'Do tego czasu obowiązują dotychczasowe ceny i to według nich liczymy rachunki. Stawki dystrybucyjne {YEAR} są już zatwierdzone.</div>')
    if not seller.get("incomplete"):
        return ""
    return f'<div class="callout callout-warn"><strong>Uwaga:</strong> {e(seller["name"])} nie publikuje taryfy zatwierdzanej przez URE. Cenę energii podajemy według zestawień ofert; przed decyzją sprawdź ją w swojej umowie lub cenniku sprzedawcy.</div>'


# ---------------------------------------------------------------- templates
def page(*, title, description, path, body, site, crumbs, faq=None, active="taryfy", og_type="website", extra_ld=None):
    canonical = f"{site}/{path}"
    ld = [{
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": f"{site}/{u}"} for i, (n, u) in enumerate(crumbs)],
    }]
    if faq:
        ld.append({
            "@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq],
        })
    ld += extra_ld or []
    crumb_html = " › ".join(f'<a href="/{u}">{e(n)}</a>' if i < len(crumbs) - 1 else e(n) for i, (n, u) in enumerate(crumbs))
    faq_html = ""
    if faq:
        faq_html = '<section class="card faq"><h2>Najczęstsze pytania</h2>' + "".join(
            f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in faq) + "</section>"
    cur = lambda key: ' aria-current="page"' if key == active else ""
    return f"""<!doctype html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}">
  <link rel="canonical" href="{e(canonical)}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:locale" content="pl_PL">
  <meta property="og:url" content="{e(canonical)}">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:image" content="https://kalkulatorpradu.com/og-image.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <link rel="preload" href="/fonts/schibsted-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/css/style.css">
{adsense_head()}  <script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
  <header class="site-header">
    <div class="wrap">
      <a class="logo" href="/"><span class="logo-mark" aria-hidden="true"><i></i><i></i><i></i></span>Kalkulator Prądu</a>
      <nav class="nav" aria-label="Menu główne">
        <a href="/">Rachunek za prąd</a>
        <a href="/kalkulator-zuzycia-pradu">Urządzenia</a>
        <a href="/kalkulator-pradu-dla-firm">Dla firm</a>
        <a href="/symulator-fotowoltaiki">Fotowoltaika</a>
        <a href="/taryfa-dynamiczna">Taryfa dynamiczna</a>
        <a href="/taryfy/"{cur("taryfy")}>Cenniki {YEAR}</a>
        <a href="/poradniki/"{cur("poradniki")}>Poradniki</a>
      </nav>
    </div>
  </header>
  <main class="wrap article">
    <p class="crumbs">{crumb_html}</p>
{body}
{faq_html}
  </main>
{footer()}
</body>
</html>
"""


def footer():
    """Site-wide footer; the hand-written pages (index.html etc.) carry a copy of the links."""
    return f"""  <footer class="site-footer"><div class="wrap">
    <nav class="footer-links"><a href="/o-nas">O nas i metodologia</a><a href="/poradniki/">Poradniki</a><a href="/taryfy/">Taryfy {YEAR}</a><a href="/kontakt">Kontakt</a><a href="/polityka-prywatnosci">Polityka prywatności</a></nav>
    <p>Dane taryfowe: {e(DATA["YEAR_LABEL"])}. Strona wygenerowana {date.today():%d.%m.%Y}. Serwis nie jest powiązany z żadnym sprzedawcą ani dystrybutorem energii.</p>
  </div></footer>"""


def rates_table(dso_key, tariff):
    dso = DATA["DISTRIBUTORS"][dso_key]
    seller = DATA["SELLERS"][dso["defaultSeller"]]
    r = rates(dso_key, tariff)
    zones = DATA["TARIFFS"][tariff]["zones"]
    head = "".join(f"<th>{e(z)}</th>" for z in zones)
    row = lambda label, vals: f"<tr><td>{label}</td>" + "".join(f"<td>{rate(v)}</td>" for v in vals) + "</tr>"
    g = lambda vals: [v * (1 + VAT) for v in vals]
    variable = [a + b + r["quality"] + NAT["ozePerKwh"] + NAT["cogenerationPerKwh"] for a, b in zip(r["energy"], r["distVariable"])]
    return f"""
    <div class="table-scroll"><table class="compare rates-table">
      <thead><tr><th>Składnik [zł/kWh]</th>{head}</tr></thead>
      <tbody>
        {row("Energia czynna (netto, z akcyzą)", r["energy"])}
        {row("Opłata sieciowa zmienna (netto)", r["distVariable"])}
        {row("Opłata jakościowa (netto)", [r["quality"]] * len(zones))}
        {row("Opłata OZE + kogeneracyjna (netto)", [NAT["ozePerKwh"] + NAT["cogenerationPerKwh"]] * len(zones))}
        <tr class="sum"><td>Razem za 1 kWh netto</td>{"".join(f"<td>{rate(v)}</td>" for v in variable)}</tr>
        <tr class="sum"><td>Razem za 1 kWh brutto</td>{"".join(f"<td>{rate(v)}</td>" for v in g(variable))}</tr>
      </tbody>
    </table></div>
    <div class="table-scroll"><table class="compare rates-table">
      <thead><tr><th>Opłaty stałe [zł/mies.]</th><th>Netto</th><th>Brutto</th></tr></thead>
      <tbody>
        <tr><td>Opłata sieciowa stała, 1-fazowa</td><td>{rate(r["fixed1"])}</td><td>{rate(r["fixed1"] * (1 + VAT))}</td></tr>
        <tr><td>Opłata sieciowa stała, 3-fazowa</td><td>{rate(r["fixed3"])}</td><td>{rate(r["fixed3"] * (1 + VAT))}</td></tr>
        <tr><td>Opłata abonamentowa (sprzedawca)</td><td>{rate(seller["subscription"][0])}</td><td>{rate(seller["subscription"][0] * (1 + VAT))}</td></tr>
        <tr><td>Opłata abonamentowa dla prosumenta</td><td>{rate(seller["subscription"][1])}</td><td>{rate(seller["subscription"][1] * (1 + VAT))}</td></tr>
        {"" if not seller["tradeFee"] else f'<tr><td>Opłata handlowa</td><td>{rate(seller["tradeFee"])}</td><td>{rate(seller["tradeFee"] * (1 + VAT))}</td></tr>'}
        <tr><td>Opłata mocowa (zależy od rocznego zużycia)</td><td>{" / ".join(rate(b["fee"]) for b in NAT["capacityFeeBands"])}</td><td>{" / ".join(rate(b["fee"] * (1 + VAT)) for b in NAT["capacityFeeBands"])}</td></tr>
      </tbody>
    </table></div>
    <p class="hint">Opłata mocowa: poniżej 500 kWh / 500–1200 kWh / 1200–2800 kWh / powyżej 2800 kWh rocznie. Źródła: {e(dso["source"])}; {e(seller["source"])}.</p>"""


def calc_link(dso_key, tariff, kwh=EXAMPLE_KWH):
    drawn = "-".join(str(round(v)) for v in split(kwh, tariff))
    seller = DATA["DISTRIBUTORS"][dso_key]["defaultSeller"]
    return f"../?dso={dso_key}&seller={seller}&tariff={tariff}&profile=standard&months=12&total={kwh}&phases={EXAMPLE_PHASES}&mode=zones&prosumer=none&z={drawn}"


def change(new, old, fmt):
    """'+0,0123' / '−12 zł (−0,8%)' style difference, or 'bez zmian'."""
    d = new - old
    if abs(d) < 0.00005:
        return "bez zmian"
    sign = "+" if d > 0 else "−"
    out = f"{sign}{fmt(abs(d))}"
    return f"{out} ({sign}{abs(d) / old * 100:.1f}%)".replace(".", ",") if old and fmt is zl else out


def cmp_row(label, old, new, fmt=rate):
    return f"<tr><td>{label}</td><td>{fmt(old)}</td><td>{fmt(new)}</td><td>{change(new, old, fmt)}</td></tr>"


def has_prev(dso_key, tariff):
    dso = PREV["DISTRIBUTORS"].get(dso_key, {})
    return tariff in dso.get("tariffs", {}) and tariff in PREV["SELLERS"][dso["defaultSeller"]]["prices"]


def year_change_card(dso_key, tariff, b):
    """Household: same consumption on last year's and this year's tariffs (gross)."""
    if not has_prev(dso_key, tariff):
        return ""
    zones = DATA["TARIFFS"][tariff]["zones"]
    drawn = split(EXAMPLE_KWH, tariff)
    old_b = bill(dso_key, tariff, drawn, d=PREV)
    r, o = rates(dso_key, tariff), rates(dso_key, tariff, PREV)
    g = lambda x: x * (1 + VAT)
    zone = lambda z: f" – {e(z.lower())}" if len(zones) > 1 else ""
    rows = "".join(cmp_row(f"Energia{zone(z)} [zł/kWh]", g(o["energy"][i]), g(r["energy"][i])) for i, z in enumerate(zones))
    rows += "".join(cmp_row(f"Dystrybucja zmienna{zone(z)} [zł/kWh]", g(o["distVariable"][i]), g(r["distVariable"][i])) for i, z in enumerate(zones))
    rows += cmp_row("Opłata jakościowa [zł/kWh]", g(o["quality"]), g(r["quality"]))
    rows += cmp_row("Opłaty OZE + kogeneracyjna [zł/kWh]", g(PREV["NATIONAL"]["ozePerKwh"] + PREV["NATIONAL"]["cogenerationPerKwh"]), g(NAT["ozePerKwh"] + NAT["cogenerationPerKwh"]))
    rows += cmp_row("Opłata sieciowa stała, 3-fazowa [zł/mies.]", g(o["fixed3"]), g(r["fixed3"]), dec2)
    rows += cmp_row(f"<b>Rachunek przy {EXAMPLE_KWH} kWh rocznie</b>", old_b["toPay"], b["toPay"], zl)
    d = b["toPay"] - old_b["toPay"]
    verdict = ("praktycznie tyle samo co" if abs(d) < 1 else f"o {zl(abs(d))} rocznie {'mniej' if d < 0 else 'więcej'} niż")
    return f"""
    <section class="card"><h2>{tariff} {e(short(dso_key))}: {YEAR} w porównaniu z {PREV_YEAR}</h2>
      <p>Przy zużyciu {EXAMPLE_KWH} kWh rocznie zapłacisz w {YEAR} r. {verdict} w {PREV_YEAR} r. Kwoty brutto.</p>
      <div class="table-scroll"><table class="compare rates-table"><thead><tr><th>Składnik</th><th>{PREV_YEAR}</th><th>{YEAR}</th><th>Zmiana</th></tr></thead><tbody>{rows}</tbody></table></div>
      <p class="hint">Stawki {PREV_YEAR}: {e(PREV["DISTRIBUTORS"][dso_key]["source"])}.</p>
    </section>"""


def tariff_page(dso_key, tariff, site, examples):
    dso = DATA["DISTRIBUTORS"][dso_key]
    seller = DATA["SELLERS"][dso["defaultSeller"]]
    meta = DATA["TARIFFS"][tariff]
    zones = meta["zones"]
    drawn = split(EXAMPLE_KWH, tariff)
    b = bill(dso_key, tariff, drawn)
    examples.append({"dso": dso_key, "tariff": tariff, "drawn": drawn, "phases": EXAMPLE_PHASES, "toPay": b["toPay"]})
    per_kwh = b["toPay"] / EXAMPLE_KWH
    others = published_tariffs(dso_key)
    compare = sorted(((t, bill(dso_key, t, split(EXAMPLE_KWH, t))["toPay"]) for t in others), key=lambda x: x[1])
    be = break_even_share(dso_key, tariff) if tariff != "G11" else None

    parts = [("Energia (sprzedaż)", "energy"), ("Dystrybucja zmienna", "networkVariable"), ("Opłaty jakościowa, OZE, kogeneracyjna", "otherVariable"),
             ("Opłaty stałe: sieciowa i mocowa", "fixed"), ("Abonament i opłata handlowa", "sellerFixed")]
    breakdown = "".join(f"<tr><td>{n}</td><td>{zl(b['gross'][k])}</td><td>{pct(b['gross'][k] / b['toPay'])}</td></tr>" for n, k in parts)
    split_txt = ", ".join(f"{z.lower()} {pct(s)}" for z, s in zip(zones, DATA["PROFILES"]["standard"]["split"][tariff])) if len(zones) > 1 else ""
    compare_rows = "".join(
        f'<tr class="{"current" if t == tariff else ""}"><td><a href="{slug(dso_key, t)}">{t}</a>{" (ta strona)" if t == tariff else ""}</td><td>{zl(v)}</td><td>{zl(v / 12)}</td></tr>'
        for t, v in compare)
    be_html = ""
    if be is not None:
        be_html = f"""<div class="callout"><strong>Kiedy {tariff} się opłaca?</strong> Przy zużyciu {EXAMPLE_KWH} kWh rocznie {tariff} jest tańsza od G11, jeśli w strefie „{e(zones[1].lower())}” zużywasz co najmniej <b>{pct(be)}</b> energii.</div>"""

    # Titles/descriptions use the words people search for ("cennik", brand short name)
    # and a concrete price, which is what earns the click in search results.
    gv = rates_gross_variable(dso_key, tariff)
    if len(gv) == 1:
        price_txt = f"{zl(gv[0], 2)} za kWh"
    elif len(gv) == 2:
        price_txt = " / ".join(f"{z.lower()} {zl(v, 2)}" for z, v in zip(zones, gv)) + " za kWh"
    else:
        price_txt = f"od {zl(min(gv), 2)} do {zl(max(gv), 2)} za kWh"
    # Searchers call G12 "taryfa nocna" and G12w "taryfa weekendowa", so those names go in the title.
    alias = {"G12": " (nocna)", "G12n": " (nocna)", "G12w": " (weekendowa)"}.get(tariff, "")
    title = f"Taryfa {tariff}{alias} {short(dso_key)} {YEAR} – cennik i cena za 1 kWh"
    desc = (f"Cennik {tariff} {short(dso_key)} {YEAR}: {price_txt} brutto z dystrybucją. "
            f"Rachunek przy {EXAMPLE_KWH} kWh: {zl(b['toPay'])} rocznie.")
    if len(gv) == 1:
        desc += " Opłaty stałe i porównanie z taryfami dwustrefowymi."
    body = f"""
    <section class="intro">
      <h1>Taryfa {tariff} {e(short(dso_key))} {YEAR} – cennik</h1>
      <p>{e(meta["desc"])} Dystrybutor: {e(dso["name"])}, obszar: {e(dso["region"])}. Sprzedawca z urzędu: <a href="/sprzedawcy/{seller_slug(dso["defaultSeller"])}">{e(seller["name"])}</a>.</p>
    </section>
    {seller_note(dso_key)}
    <div class="kpi-strip">
      <div><span class="k-label">Rachunek przy {EXAMPLE_KWH} kWh/rok</span><span class="k-val">{zl(b["toPay"])}</span></div>
      <div><span class="k-label">Miesięcznie</span><span class="k-val">{zl(b["toPay"] / 12)}</span></div>
      <div><span class="k-label">Średnio za 1 kWh</span><span class="k-val">{zl(per_kwh, 2)}</span></div>
    </div>
    <section class="card"><h2>Stawki {tariff} w {YEAR}</h2>{rates_table(dso_key, tariff)}</section>
    {year_change_card(dso_key, tariff, b)}
    {be_html}
    <section class="card">
      <h2>Przykładowy rachunek: {EXAMPLE_KWH} kWh rocznie</h2>
      <p class="hint">Instalacja 3-fazowa{f", podział zużycia: {split_txt}" if split_txt else ""}. Kwoty brutto za cały rok.</p>
      <table class="compare breakdown"><tbody>{breakdown}<tr class="sum"><td>Razem</td><td>{zl(b["toPay"])}</td><td></td></tr></tbody></table>
      <a class="btn cta-btn" href="{e(calc_link(dso_key, tariff))}">Policz dla swojego zużycia</a>
    </section>
    <section class="card">
      <h2>{e(dso["name"])}: porównanie taryf przy {EXAMPLE_KWH} kWh</h2>
      <table class="compare"><thead><tr><th>Taryfa</th><th>Rocznie</th><th>Miesięcznie</th></tr></thead><tbody>{compare_rows}</tbody></table>
      <p class="hint">Dla taryf wielostrefowych przyjęliśmy typowy podział zużycia domu, w którym domownicy pracują poza domem.</p>
    </section>
    <div class="ad-slot" aria-hidden="true">Reklama</div>
    <section class="card related">
      <h2>Zobacz też</h2>
      <ul>
        <li><a href="{dso_key}">Wszystkie taryfy {e(dso["name"])}</a></li>
        <li><a href="../symulator-fotowoltaiki?dso={dso_key}&tariff={tariff}">Czy fotowoltaika z magazynem się opłaci przy taryfie {tariff}?</a></li>
        <li><a href="../taryfa-dynamiczna?dso={dso_key}&tariff={tariff}">Taryfa dynamiczna czy {tariff}?</a></li>
        <li><a href="/poradniki/g11-czy-g12">G11 czy G12 – próg opłacalności dla każdego dystrybutora</a></li>
        <li><a href="/poradniki/oplata-abonamentowa-za-prad">Opłata abonamentowa od grudnia 2026 – stawki sprzedawców</a></li>
      </ul>
    </section>"""
    faq = [
        (f"Ile kosztuje 1 kWh w taryfie {tariff} {dso['name']} w {YEAR}?",
         f"Łącznie z energią i opłatami zmiennymi 1 kWh kosztuje od {zl(min(rates_gross_variable(dso_key, tariff)), 2)} do {zl(max(rates_gross_variable(dso_key, tariff)), 2)} brutto, zależnie od strefy. Po doliczeniu opłat stałych przy zużyciu {EXAMPLE_KWH} kWh rocznie średnio wychodzi {zl(per_kwh, 2)} za kWh."
         if len(zones) > 1 else
         f"Energia i opłaty zmienne to {zl(rates_gross_variable(dso_key, tariff)[0], 2)} brutto za 1 kWh. Po doliczeniu opłat stałych przy zużyciu {EXAMPLE_KWH} kWh rocznie średnio wychodzi {zl(per_kwh, 2)} za kWh."),
        (f"Ile wynosi rachunek za prąd w {tariff} przy {EXAMPLE_KWH} kWh rocznie?",
         f"Około {zl(b['toPay'])} rocznie, czyli {zl(b['toPay'] / 12)} miesięcznie brutto, dla instalacji 3-fazowej u {dso['name']} i sprzedawcy {seller['name']}."),
        ("Dlaczego od grudnia 2026 na rachunku jest opłata abonamentowa od sprzedawcy?",
         "Od 1 października 2026 r. opłatę abonamentową przestali pobierać dystrybutorzy, a od grudnia pobierają ją sprzedawcy. Prosumenci płacą stawkę wyższą o około 50%."),
    ]
    if be is not None:
        faq.append((f"Kiedy taryfa {tariff} jest tańsza niż G11?",
                    f"Przy zużyciu {EXAMPLE_KWH} kWh rocznie {tariff} opłaca się, gdy w tańszej strefie zużywasz co najmniej {pct(be)} energii."))
    crumbs = [("Strona główna", ""), (f"Taryfy {YEAR}", "taryfy/"), (dso["name"], f"taryfy/{dso_key}"), (tariff, f"taryfy/{slug(dso_key, tariff)}")]
    return page(title=title, description=desc, path=f"taryfy/{slug(dso_key, tariff)}", body=body, site=site, crumbs=crumbs, faq=faq)


def rates_gross_variable(dso_key, tariff):
    r = rates(dso_key, tariff)
    return [(a + b + r["quality"] + NAT["ozePerKwh"] + NAT["cogenerationPerKwh"]) * (1 + VAT) for a, b in zip(r["energy"], r["distVariable"])]


def capacity_fee_txt(bus=None):
    bus = bus or BUS
    q = bus.get("capacityFeeQuarterly")
    if not q:
        return f"{rate(bus['capacityFeePerKwh'])} zł/kWh"
    return " / ".join(rate(v) for v in q) + f" zł/kWh w kolejnych kwartałach (średnio {rate(bus['capacityFeePerKwh'])})"


def business_change_card(dso_key, tariff, total):
    """Business: the same example office on last year's and this year's tariffs (net)."""
    r = BUS["distributors"][dso_key]["tariffs"][tariff]
    o = PREV["BUSINESS"]["distributors"][dso_key]["tariffs"][tariff]
    zones = BUS["tariffs"][tariff]["zones"]
    kw = BUS["example"]["kw"]
    old_total = business_example(dso_key, tariff, PREV)[2]["totalNet"]
    zone = lambda z: f" – {e(z.lower())}" if len(zones) > 1 else ""
    rows = "".join(cmp_row(f"Dystrybucja zmienna{zone(z)} [zł/kWh]", o["variable"][i], r["variable"][i]) for i, z in enumerate(zones))
    rows += cmp_row("Opłata stała [zł/kW/mies.]", o["fixedPerKw"], r["fixedPerKw"], dec2)
    rows += cmp_row("Opłata jakościowa (do 16 kW) [zł/kWh]", business_quality(dso_key, kw, PREV), business_quality(dso_key, kw))
    rows += cmp_row("Opłaty OZE + kogeneracyjna [zł/kWh]", PREV["NATIONAL"]["ozePerKwh"] + PREV["NATIONAL"]["cogenerationPerKwh"], NAT["ozePerKwh"] + NAT["cogenerationPerKwh"])
    rows += cmp_row("Opłata mocowa, średnio [zł/kWh]", PREV["BUSINESS"]["capacityFeePerKwh"], BUS["capacityFeePerKwh"])
    rows += cmp_row(f"<b>Przykładowe biuro, rocznie netto</b>", old_total, total, zl)
    return f"""
    <section class="card"><h2>{tariff} {e(short(dso_key))}: {YEAR} w porównaniu z {PREV_YEAR}</h2>
      <div class="table-scroll"><table class="compare rates-table"><thead><tr><th>Składnik (netto)</th><th>{PREV_YEAR}</th><th>{YEAR}</th><th>Zmiana</th></tr></thead><tbody>{rows}</tbody></table></div>
      <p class="hint">Przy tej samej cenie energii ({dec2(BUS["example"]["energyPrice"])} zł/kWh). Stawki {PREV_YEAR}: {e(PREV["BUSINESS"]["distributors"][dso_key]["source"])}.</p>
    </section>"""


def business_tariff_page(dso_key, tariff, site, examples):
    dso = DATA["DISTRIBUTORS"][dso_key]
    meta = BUS["tariffs"][tariff]
    zones = meta["zones"]
    r = BUS["distributors"][dso_key]["tariffs"][tariff]
    ex = BUS["example"]
    q = business_quality(dso_key, BUS["example"]["kw"])
    drawn, cap, b = business_example(dso_key, tariff)
    examples.append({"kind": "business", "dso": dso_key, "tariff": tariff, "drawn": drawn, "capacityKwh": cap,
                     "kw": ex["kw"], "energyPrice": ex["energyPrice"], "tradeFee": ex["tradeFee"], "totalNet": b["totalNet"]})
    total = b["totalNet"]
    others = sorted(((t, business_example(dso_key, t)[2]["totalNet"]) for t in BUS_TARIFFS), key=lambda x: x[1])
    var_txt = " / ".join(f"{z.lower()} {rate(v)}" for z, v in zip(zones, r["variable"])) if len(zones) > 1 else rate(r["variable"][0])
    rate_rows = "".join(f"<tr><td>Opłata sieciowa zmienna – {e(z.lower())}</td><td>{rate(v)} zł/kWh</td></tr>" for z, v in zip(zones, r["variable"]))
    labels = [("Energia (przykładowa cena)", "energy"), ("Dystrybucja zmienna", "networkVariable"), ("Opłaty jakościowa, OZE, kogeneracyjna", "otherVariable"),
              ("Opłata mocowa (dni robocze 7–22)", "capacity"), ("Opłata stała za moc umowną", "fixed"), ("Opłata handlowa", "sellerFixed")]
    breakdown = "".join(f"<tr><td>{n}</td><td>{zl(b['parts'][k])}</td><td>{pct(b['parts'][k] / total)}</td></tr>" for n, k in labels)
    compare = "".join(f'<tr class="{"current" if t == tariff else ""}"><td><a href="{dso_key}-{t.lower()}">{t}</a>{" (ta strona)" if t == tariff else ""}</td><td>{zl(v)}</td><td>{zl(v / 12)}</td></tr>' for t, v in others)
    calc = f"/kalkulator-pradu-dla-firm?dso={dso_key}&tariff={tariff}"
    title = (f"Taryfa {tariff} {short(dso_key)} {YEAR} – cennik i cena za kWh dla firm" if tariff == "C11"
             else f"Taryfa {tariff} {short(dso_key)} {YEAR} – cennik, godziny, cena kWh")
    var_short = " / ".join(rate(v) for v in r["variable"])
    desc = (f"{tariff} {short(dso_key)} {YEAR} dla firm: dystrybucja {var_short} zł/kWh netto, {dec2(r['fixedPerKw'])} zł/kW mocy umownej. "
            f"Biuro 10 000 kWh: {zl(total)} netto rocznie.")
    body = f"""
    <section class="intro">
      <h1>Taryfa {tariff} {e(short(dso_key))} {YEAR} – stawki dla firm</h1>
      <p>{e(meta["desc"])} Dystrybutor: {e(dso["name"])}, obszar: {e(dso["region"])}. Dotyczy firm na niskim napięciu z mocą umowną do 40 kW.</p>
    </section>
    <div class="kpi-strip">
      <div><span class="k-label">Dystrybucja zmienna [zł/kWh netto]</span><span class="k-val">{var_txt}</span></div>
      <div><span class="k-label">Opłata stała</span><span class="k-val">{dec2(r["fixedPerKw"])} zł/kW/mies.</span></div>
      <div><span class="k-label">Przykład: biuro, rocznie netto</span><span class="k-val">{zl(total)}</span></div>
    </div>
    <section class="card"><h2>Stawki {tariff} w {YEAR} (netto)</h2>
      <div class="table-scroll"><table class="compare rates-table"><tbody>
        {rate_rows}
        <tr><td>Opłata jakościowa{" (moc umowna do 16 kW)" if BUS.get("qualityAbove16kW") else ""}</td><td>{rate(q)} zł/kWh</td></tr>
        <tr><td>Opłata OZE + kogeneracyjna</td><td>{rate(NAT["ozePerKwh"] + NAT["cogenerationPerKwh"])} zł/kWh</td></tr>
        <tr><td>Opłata mocowa (energia pobrana w dni robocze 7:00–22:00)</td><td>{capacity_fee_txt()}</td></tr>
        <tr><td>Składnik stały stawki sieciowej</td><td>{dec2(r["fixedPerKw"])} zł/kW mocy umownej/mies.</td></tr>
      </tbody></table></div>
      <p class="hint">Źródło: {e(BUS["distributors"][dso_key]["source"])}. Opłata mocowa: współczynnik 1 przy mocy umownej do 16 kW.{" Przy mocy umownej powyżej 16 kW opłata jakościowa zależy od strefy czasowej PSE: " + " / ".join(rate(v) for v in BUS["qualityAbove16kWZones"]) + " zł/kWh (kalkulator przyjmuje środkową)." if BUS.get("qualityAbove16kW") else ""} Cena energii zależy od umowy ze sprzedawcą (dla firm nie ma taryfy URE).</p>
    </section>
    <section class="card">
      <h2>Przykład: {e(ex["label"])}, {ex["annualKwh"]:,} kWh rocznie</h2>
      <p class="hint">Moc umowna {ex["kw"]} kW, przykładowa cena energii {dec2(ex["energyPrice"])} zł/kWh netto (wpisz swoją w kalkulatorze), opłata handlowa {ex["tradeFee"]} zł/mies. Kwoty netto.</p>
      <table class="compare breakdown"><tbody>{breakdown}<tr class="sum"><td>Razem netto</td><td>{zl(total)}</td><td></td></tr></tbody></table>
      <a class="btn cta-btn" href="{e(calc)}">Policz dla swojej firmy</a>
    </section>
    {business_change_card(dso_key, tariff, total)}
    <section class="card">
      <h2>{e(short(dso_key))}: C11, C12a czy C12b dla tego przykładu?</h2>
      <table class="compare"><thead><tr><th>Taryfa</th><th>Rocznie netto</th><th>Miesięcznie</th></tr></thead><tbody>{compare}</tbody></table>
      <p class="hint">Ta sama cena energii we wszystkich strefach. Przy innym profilu pracy wynik może być inny – sprawdź w kalkulatorze.</p>
    </section>
    <div class="ad-slot" aria-hidden="true">Reklama</div>
    <section class="card related"><h2>Zobacz też</h2><ul>
      <li><a href="/poradniki/taryfa-c11-czy-c12a-c12b">C11 czy C12a / C12b – która taryfa dla firmy?</a></li>
      <li><a href="/poradniki/przekroczenie-mocy-umownej">Moc umowna i opłata za jej przekroczenie</a></li>
      <li><a href="{dso_key}">Wszystkie taryfy {e(short(dso_key))}</a></li>
      <li><a href="/kalkulator-pradu-dla-firm">Kalkulator prądu dla firm</a></li>
    </ul></section>""".replace(f"{ex['annualKwh']:,}", f"{ex['annualKwh']:,}".replace(",", " "))
    faq = [(f"Ile kosztuje dystrybucja w taryfie {tariff} {short(dso_key)} w {YEAR}?",
            f"Opłata sieciowa zmienna to {var_txt} zł/kWh netto, a stała {dec2(r['fixedPerKw'])} zł za każdy kW mocy umownej miesięcznie. Do tego opłata jakościowa, OZE, kogeneracyjna i mocowa."),
           ("Jak liczona jest opłata mocowa dla firm?",
            f"W {YEAR} r. to {capacity_fee_txt()} netto za kWh pobraną w dni robocze między 7:00 a 22:00, ze współczynnikiem 1 przy mocy umownej do 16 kW. W {PREV_YEAR} r. było to {capacity_fee_txt(PREV['BUSINESS'])}."),
           (f"Ile kosztuje 1 kWh prądu w firmie w taryfie {tariff}?",
            f"W przykładzie biura ({ex['annualKwh']} kWh rocznie, {ex['kw']} kW) średni koszt to {zl(total / ex['annualKwh'], 2)} netto za kWh ze wszystkimi opłatami, przy cenie energii {dec2(ex['energyPrice'])} zł/kWh.")]
    crumbs = [("Strona główna", ""), (f"Taryfy {YEAR}", "taryfy/"), (dso["name"], f"taryfy/{dso_key}"), (tariff, f"taryfy/{dso_key}-{tariff.lower()}")]
    return page(title=title, description=desc, path=f"taryfy/{dso_key}-{tariff.lower()}", body=body, site=site, crumbs=crumbs, faq=faq)


def dso_page(dso_key, site):
    dso = DATA["DISTRIBUTORS"][dso_key]
    seller = DATA["SELLERS"][dso["defaultSeller"]]
    tariffs = published_tariffs(dso_key)
    head = "".join(f"<th>{k} kWh</th>" for k in TABLE_KWH)
    rows = "".join(
        f'<tr><td><a href="{slug(dso_key, t)}">{t}</a></td>' + "".join(f"<td>{zl(bill(dso_key, t, split(k, t))['toPay'])}</td>" for k in TABLE_KWH) + "</tr>"
        for t in tariffs)
    cards = "".join(
        f'<a class="tile" href="{slug(dso_key, t)}"><strong>{t}</strong><span>{e(DATA["TARIFFS"][t]["desc"])}</span><span class="tile-price">od {zl(min(rates_gross_variable(dso_key, t)), 2)}/kWh</span></a>'
        for t in tariffs)
    body = f"""
    <section class="intro">
      <h1>{e(short(dso_key))} – cennik prądu {YEAR}</h1>
      <p>Dystrybutor: {e(dso["name"])}, obszar działania: {e(dso["region"])}. Sprzedawca z urzędu: <a href="/sprzedawcy/{seller_slug(dso["defaultSeller"])}">{e(seller["name"])}</a>. Poniżej stawki dla gospodarstw domowych i przykładowe roczne rachunki.</p>
    </section>
    {seller_note(dso_key)}
    <div class="tiles">{cards}</div>
    <h2>Taryfy dla firm</h2>
    <div class="tiles">{"".join(f'<a class="tile" href="{dso_key}-{t.lower()}"><strong>{t}</strong><span>{e(BUS["tariffs"][t]["desc"])}</span><span class="tile-price">dystrybucja od {rate(min(BUS["distributors"][dso_key]["tariffs"][t]["variable"]))} zł/kWh netto</span></a>' for t in BUS_TARIFFS)}</div>
    <section class="card">
      <h2>Roczny rachunek w zależności od zużycia</h2>
      <div class="table-scroll"><table class="compare"><thead><tr><th>Taryfa</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>
      <p class="hint">Kwoty brutto, instalacja 3-fazowa, typowy podział zużycia na strefy. Najtańszą taryfę dla Twojego zużycia znajdziesz w <a href="../?dso={dso_key}">kalkulatorze</a>.</p>
    </section>
    <div class="ad-slot" aria-hidden="true">Reklama</div>"""
    faq = [
        (f"Która taryfa jest najtańsza w {dso['name']}?",
         "Zależy od tego, kiedy zużywasz prąd. Przy typowym zużyciu w ciągu dnia i wieczorem najtańsza bywa G11, a przy ogrzewaniu, pompie ciepła lub ładowaniu auta w nocy – taryfy dwustrefowe."),
        (f"Kto jest sprzedawcą prądu w {dso['name']}?",
         f"Sprzedawcą z urzędu jest {seller['name']}, ale możesz wybrać innego sprzedawcę. Opłaty dystrybucyjne zawsze płacisz według taryfy {dso['name']}."),
    ]
    crumbs = [("Strona główna", ""), (f"Taryfy {YEAR}", "taryfy/"), (dso["name"], f"taryfy/{dso_key}")]
    g11 = rates_gross_variable(dso_key, "G11")[0] if "G11" in tariffs else None
    return page(title=f"{short(dso_key)} – cennik prądu {YEAR}: taryfy {', '.join(tariffs)}",
                description=f"Cennik prądu {YEAR} {short(dso_key)}: {'G11 ' + zl(g11, 2) + ' za kWh brutto z dystrybucją, ' if g11 else ''}stawki {', '.join(tariffs)}, opłaty stałe i roczne rachunki od 1500 do 6000 kWh.",
                path=f"taryfy/{dso_key}", body=body, site=site, crumbs=crumbs, faq=faq)


def hub_page(site):
    rows = ""
    for k, d in DATA["DISTRIBUTORS"].items():
        ts = published_tariffs(k)
        g11 = bill(k, "G11", [EXAMPLE_KWH])["toPay"] if "G11" in ts else None
        links = ", ".join(f'<a href="{slug(k, t)}">{t}</a>' for t in ts)
        links += "<br><small>Dla firm: " + ", ".join(f'<a href="{k}-{t.lower()}">{t}</a>' for t in BUS_TARIFFS) + "</small>"
        rows += f'<tr><td><a href="{k}">{e(d["name"])}</a><br><small class="hint">{e(d["region"])}</small></td><td>{links}</td><td>{zl(g11) if g11 else "–"}</td></tr>'
    body = f"""
    <section class="intro">
      <h1>Taryfy na prąd {YEAR} dla domu</h1>
      <p>Stawki wszystkich dużych dystrybutorów w Polsce dla taryf G11, G12, G12w, G12n, G12r i G13: cena energii, opłaty dystrybucyjne i opłaty stałe. Wybierz swojego dystrybutora (znajdziesz go na rachunku).</p>
    </section>
    <section class="card">
      <div class="table-scroll"><table class="compare compare-wrap"><thead><tr><th>Dystrybutor</th><th>Taryfy</th><th>G11, {EXAMPLE_KWH} kWh/rok</th></tr></thead><tbody>{rows}</tbody></table></div>
    </section>
    <section class="card related"><h2>Cenniki sprzedawców</h2><ul>
      {"".join(f'<li><a href="/sprzedawcy/{seller_slug(k)}">{e(s["name"])}</a></li>' for k, s in DATA["SELLERS"].items())}
    </ul></section>
    <section class="card related"><h2>Kalkulatory</h2><ul>
      <li><a href="../">Kalkulator rachunku za prąd</a></li>
      <li><a href="../symulator-fotowoltaiki">Symulator fotowoltaiki i magazynu energii</a></li>
      <li><a href="../taryfa-dynamiczna">Kalkulator taryfy dynamicznej</a></li>
    </ul></section>
    <section class="card related"><h2>Poradniki</h2><ul>
      <li><a href="/poradniki/g11-czy-g12">G11 czy G12 – która taryfa się opłaca?</a></li>
      <li><a href="/poradniki/oplata-abonamentowa-za-prad">Opłata abonamentowa od grudnia 2026</a></li>
      <li><a href="/poradniki/ceny-pradu-2027">Ceny prądu 2027 – co już wiadomo</a></li>
      <li><a href="/poradniki/przekroczenie-mocy-umownej">Przekroczenie mocy umownej – czy w G11 grozi kara?</a></li>
    </ul></section>"""
    return page(title=f"Cennik prądu {YEAR} – taryfy PGE, Tauron, Enea, Energa, Stoen", description=f"Cennik prądu {YEAR} dla domu: stawki za kWh i opłaty stałe w taryfach G11, G12, G12w, G12n, G12r i G13 u wszystkich dużych dystrybutorów i sprzedawców.",
                path="taryfy/", body=body, site=site, crumbs=[("Strona główna", ""), (f"Taryfy {YEAR}", "taryfy/")])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-url", default="https://www.example.pl", help="public base URL, no trailing slash")
    site = ap.parse_args().site_url.rstrip("/")

    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.html"):
        old.unlink()
    # URLs as Cloudflare serves them: no ".html" (it 307-redirects foo.html -> foo).
    examples, urls = [], ["", "kalkulator-zuzycia-pradu", "kalkulator-pradu-dla-firm", "symulator-fotowoltaiki", "taryfa-dynamiczna", "taryfy/"]
    (OUT / "index.html").write_text(hub_page(site), encoding="utf-8")
    for dso_key, dso in DATA["DISTRIBUTORS"].items():
        (OUT / f"{dso_key}.html").write_text(dso_page(dso_key, site), encoding="utf-8")
        urls.append(f"taryfy/{dso_key}")
        for t in published_tariffs(dso_key):
            (OUT / f"{slug(dso_key, t)}.html").write_text(tariff_page(dso_key, t, site, examples), encoding="utf-8")
            urls.append(f"taryfy/{slug(dso_key, t)}")
        for t in BUS_TARIFFS:
            (OUT / f"{dso_key}-{t.lower()}.html").write_text(business_tariff_page(dso_key, t, site, examples), encoding="utf-8")
            urls.append(f"taryfy/{dso_key}-{t.lower()}")

    # Guides and trust pages (scripts/content.py). Imported here so content.py can reuse this module.
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import content
    for folder in ("poradniki", "sprzedawcy"):
        (ROOT / folder).mkdir(exist_ok=True)
        for old in (ROOT / folder).glob("*.html"):
            old.unlink()
    for url, file, html_text in content.build(site):
        file.write_text(html_text, encoding="utf-8")
        if url != "polityka-prywatnosci":
            urls.append(url)

    today = date.today().isoformat()
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"  <url><loc>{site}/{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n"
    (ROOT / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nDisallow: /scripts/\nDisallow: /tests\nSitemap: {site}/sitemap.xml\n", encoding="utf-8")
    sync_adsense(ROOT)
    (ROOT / "scripts" / "examples.json").write_text(json.dumps(examples, indent=1), encoding="utf-8")
    generated = sum(len(list((ROOT / d).glob("*.html"))) for d in ("taryfy", "poradniki", "sprzedawcy")) + 3  # + about/contact/privacy
    print(f"generated {generated} pages, {len(examples)} reference bills, sitemap with {len(urls)} URLs (site: {site})")


if __name__ == "__main__":
    main()
