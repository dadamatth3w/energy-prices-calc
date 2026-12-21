"""Trust pages and guides, generated with the same template and data as the tariff pages.

Every number in the guides is computed from js/data/tariffs-2027.json (and tariffs-2026.json
for year-on-year comparisons) and
js/data/prices-hourly.json, so regenerating after a data update keeps them correct.
Called from build_pages.py; returns (url_path, file_path, html) tuples.
"""
import html as htmllib
import json
from datetime import date
from pathlib import Path

import build_pages as bp

ROOT = bp.ROOT
DATA = bp.DATA
VAT = bp.VAT
NAT = bp.NAT
e, zl, pct, rate, dec2 = bp.e, bp.zl, bp.pct, bp.rate, bp.dec2
PUBLISHED = "2026-12-04"
POLICY_DATE = "2026-12-14"  # date the current privacy policy took effect (ads added)
CONTACT = "kontakt@kalkulatorpradu.com"
MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień"]
DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def article_ld(site, path, title, description):
    return [{
        "@context": "https://schema.org", "@type": "Article",
        "headline": title, "description": description,
        "datePublished": PUBLISHED, "dateModified": date.today().isoformat(),
        "inLanguage": "pl-PL", "mainEntityOfPage": f"{site}/{path}",
        "author": {"@type": "Organization", "name": "Kalkulator Prądu", "url": f"{site}/o-nas"},
        "publisher": {"@type": "Organization", "name": "Kalkulator Prądu", "url": f"{site}/"},
    }]


def guide(site, path, title, description, body, faq=None, crumb=None):
    crumbs = [("Strona główna", ""), ("Poradniki", "poradniki/"), (crumb or title, path)]
    html = bp.page(title=title, description=description, path=path, body=body, site=site, crumbs=crumbs,
                   faq=faq, active="poradniki", og_type="article", extra_ld=article_ld(site, path, title, description))
    return (path, ROOT / f"{path}.html", html)


def plain(site, path, title, description, body, crumb):
    html = bp.page(title=title, description=description, path=path, body=body, site=site,
                   crumbs=[("Strona główna", ""), (crumb, path)], active=None)
    return (path, ROOT / f"{path}.html", html)


# ---------------------------------------------------------------- trust pages
def about(site):
    rows = "".join(f"<li><b>{e(d['name'])}</b>: {e(d['source'])}</li>" for d in DATA["DISTRIBUTORS"].values())
    rows += "".join(f"<li><b>{e(s['name'])}</b>: {e(s['source'])}</li>" for s in DATA["SELLERS"].values())
    body = f"""
    <section class="intro"><h1>O nas i metodologia</h1>
      <p>Kalkulator Prądu to niezależny serwis, który pomaga policzyć realny rachunek za prąd w domu: z ceną energii, opłatami dystrybucyjnymi, opłatami stałymi i VAT, a także sprawdzić, czy opłaca się zmiana taryfy, fotowoltaika, magazyn energii albo umowa z ceną dynamiczną.</p></section>
    <section class="card prose">
      <h2>Niezależność</h2>
      <p>Nie jesteśmy sprzedawcą ani dystrybutorem energii i nie pobieramy od nich opłat za prezentowanie stawek. Wyniki nie zależą od żadnej oferty handlowej. Jeśli na stronie pojawią się reklamy lub linki partnerskie, będą wyraźnie oznaczone i nie wpłyną na obliczenia.</p>
      <h2>Skąd pochodzą dane</h2>
      <p>Stawki pochodzą z oficjalnych dokumentów: taryf zatwierdzonych przez Prezesa Urzędu Regulacji Energetyki (URE), tabel stawek publikowanych przez operatorów systemów dystrybucyjnych oraz komunikatów URE o opłatach krajowych. Ceny godzinowe do kalkulatora taryfy dynamicznej to Rynkowa Cena Energii (RCE) publikowana przez PSE.</p>
      <ul>{rows}
        <li><b>Opłaty krajowe</b>: opłata OZE {rate(NAT['ozePerKwh'] * 1000).rstrip('0').rstrip(',')} zł/MWh, kogeneracyjna {rate(NAT['cogenerationPerKwh'] * 1000).rstrip('0').rstrip(',')} zł/MWh, akcyza 5 zł/MWh, opłata mocowa w czterech progach zużycia (netto).</li>
      </ul>
      <h2>Jak liczymy rachunek</h2>
      <p>Tak jak na fakturze: mnożymy zużycie w każdej strefie przez stawki netto (energia, opłata sieciowa zmienna, jakościowa, OZE, kogeneracyjna), doliczamy opłaty stałe (sieciowa stała, mocowa, abonamentowa, handlowa) za każdy miesiąc i na koniec 23% VAT od sumy. Dla prosumentów uwzględniamy net-metering (opust 0,8 lub 0,7) albo net-billing (depozyt pokrywający tylko część za energię).</p>
      <p>Symulator fotowoltaiki liczy każdą z 8760 godzin roku: produkcję paneli, zużycie domu według profilu i pracę magazynu energii. Wartość energii oddanej do sieci liczymy po rzeczywistych cenach godzinowych z ostatnich 12 miesięcy.</p>
      <h2>Aktualizacje</h2>
      <p>Dane aktualizujemy, gdy URE zatwierdza nowe taryfy (zwykle w grudniu) oraz gdy zmieniają się stawki w trakcie roku. Aktualny stan danych: <b>{e(DATA['YEAR_LABEL'])}</b>.</p>
      <h2>Ograniczenia</h2>
      <p>Wyniki są szacunkowe. Rzeczywisty rachunek może się różnić, np. przez inny okres rozliczeniowy, ofertę wolnorynkową, prognozy zużycia lub zmianę stawek w trakcie okresu. Godziny stref czasowych i podział zużycia na strefy w profilach to typowe wartości.</p>
      <h2>Zauważyłeś błąd?</h2>
      <p>Napisz na <a href="mailto:{CONTACT}">{CONTACT}</a>. Każde zgłoszenie błędnej stawki sprawdzamy w źródłowym dokumencie.</p>
    </section>"""
    return plain(site, "o-nas", "O nas i metodologia – skąd pochodzą stawki | Kalkulator Prądu",
                 "Kto prowadzi Kalkulator Prądu, skąd pochodzą stawki taryf (decyzje URE, taryfy operatorów, ceny PSE) i jak liczymy rachunek za prąd krok po kroku.", body, "O nas i metodologia")


def contact(site):
    body = f"""
    <section class="intro"><h1>Kontakt</h1>
      <p>Masz pytanie, propozycję albo widzisz nieaktualną stawkę? Napisz do nas.</p></section>
    <section class="card prose">
      <p class="big-link"><a href="mailto:{CONTACT}">{CONTACT}</a></p>
      <p>Przy zgłoszeniu błędu w stawkach podaj dystrybutora, sprzedawcę, grupę taryfową i, jeśli możesz, link do dokumentu ze stawką. Nie udzielamy porad prawnych ani nie pośredniczymy w zawieraniu umów.</p>
      <p>Informacje o tym, jak przetwarzamy dane z korespondencji, znajdziesz w <a href="/polityka-prywatnosci">polityce prywatności</a>.</p>
    </section>"""
    return plain(site, "kontakt", "Kontakt – zgłoś błąd w stawkach | Kalkulator Prądu", "Napisz do Kalkulatora Prądu: pytanie, propozycja współpracy albo nieaktualna stawka w taryfie. Każde zgłoszenie sprawdzamy w dokumencie źródłowym.", body, "Kontakt")


def ads_section():
    """Privacy-policy text about ads; switches automatically with ADSENSE_CLIENT in build_pages.py."""
    if not bp.ADSENSE_CLIENT:
        return ("<p>Obecnie serwis nie używa plików cookie do śledzenia ani reklam. Jeśli wprowadzimy reklamy (np. Google AdSense) "
                "lub inne narzędzia używające cookie, zaktualizujemy tę politykę i przed ich użyciem poprosimy o zgodę.</p>")
    return (
        "<p>Serwis wyświetla reklamy Google AdSense, dostarczane przez Google Ireland Limited. Google i jego partnerzy mogą używać "
        "plików cookie i podobnych technologii, aby wyświetlać reklamy, mierzyć ich skuteczność i zapobiegać nadużyciom, a za Twoją zgodą także "
        "dopasowywać reklamy do Twoich zainteresowań.</p>"
        "<p>Przy pierwszej wizycie z Europejskiego Obszaru Gospodarczego wyświetlamy komunikat o zgodzie (platforma zarządzania zgodami Google, "
        "zgodna z IAB TCF). Reklamy spersonalizowane i związane z nimi pliki cookie są używane tylko po wyrażeniu zgody (art. 6 ust. 1 lit. a RODO). "
        "Bez zgody mogą być wyświetlane reklamy niespersonalizowane. Zgodę możesz w każdej chwili zmienić lub wycofać przez link "
        "„Ustawienia prywatności” w komunikacie o zgodzie albo usuwając pliki cookie w przeglądarce.</p>"
        '<p>Więcej o tym, jak Google wykorzystuje dane: <a href="https://policies.google.com/technologies/partner-sites" rel="noopener">'
        "policies.google.com/technologies/partner-sites</a>. Reklamy spersonalizowane możesz też wyłączyć w "
        '<a href="https://adssettings.google.com" rel="noopener">ustawieniach reklam Google</a>.</p>')


def privacy(site):
    body = f"""
    <section class="intro"><h1>Polityka prywatności</h1>
      <p>Obowiązuje od {date.fromisoformat(POLICY_DATE):%d.%m.%Y}. Krótko: nie zakładamy kont, nie mamy formularzy, a kalkulatory liczą wszystko w Twojej przeglądarce.{" Wyświetlamy reklamy Google AdSense, a pliki cookie do reklam spersonalizowanych są używane tylko za Twoją zgodą." if bp.ADSENSE_CLIENT else ""}</p></section>
    <section class="card prose">
      <h2>1. Administrator</h2>
      <p>Administratorem danych jest właściciel serwisu kalkulatorpradu.com. Kontakt: <a href="mailto:{CONTACT}">{CONTACT}</a>.</p>
      <h2>2. Kalkulatory</h2>
      <p>Dane wpisywane w kalkulatorach (zużycie, taryfa, parametry instalacji) są przetwarzane wyłącznie w przeglądarce i nie są wysyłane na nasz serwer ani zapisywane. Aby można było udostępnić wynik, parametry obliczeń są dopisywane do adresu strony. Jeśli otworzysz lub udostępnisz taki link, adres z parametrami może trafić do logów serwera tak jak każdy inny adres. Nie wpisuj w kalkulatorach danych osobowych.</p>
      <h2>3. Hosting i logi serwera</h2>
      <p>Serwis działa na infrastrukturze Cloudflare, Inc. Przy każdym wejściu na stronę Cloudflare technicznie przetwarza m.in. adres IP, datę i godzinę żądania oraz informacje o przeglądarce, w celu dostarczenia strony i ochrony przed nadużyciami (art. 6 ust. 1 lit. f RODO). Dane mogą być przetwarzane poza Europejskim Obszarem Gospodarczym na podstawie standardowych klauzul umownych.</p>
      <h2>4. Statystyki</h2>
      <p>Możemy korzystać z Cloudflare Web Analytics, które zlicza odwiedziny bez plików cookie i bez identyfikowania pojedynczych użytkowników.</p>
      <h2>5. Pliki cookie i reklamy</h2>
      {ads_section()}
      <h2>6. Korespondencja</h2>
      <p>Jeśli napiszesz do nas e-mail, przetwarzamy Twój adres i treść wiadomości, aby odpowiedzieć (art. 6 ust. 1 lit. f RODO), przez czas potrzebny do prowadzenia korespondencji.</p>
      <h2>7. Twoje prawa</h2>
      <p>Masz prawo dostępu do swoich danych, ich sprostowania, usunięcia, ograniczenia przetwarzania, wniesienia sprzeciwu oraz skargi do Prezesa Urzędu Ochrony Danych Osobowych.</p>
    </section>"""
    return plain(site, "polityka-prywatnosci", "Polityka prywatności | Kalkulator Prądu",
                 ("Jak Kalkulator Prądu przetwarza dane: kalkulatory liczą wszystko w Twojej przeglądarce, bez kont i formularzy. Reklamy Google AdSense i zgoda na cookie."
                  if bp.ADSENSE_CLIENT else
                  "Jak Kalkulator Prądu przetwarza dane: kalkulatory liczą wszystko w Twojej przeglądarce, bez kont, formularzy i plików cookie do śledzenia."), body, "Polityka prywatności")


# ---------------------------------------------------------------- guides
def guide_subscription(site):
    rows, sellers = "", [s for s in DATA["SELLERS"].values() if not s.get("incomplete")]
    for s in sellers:
        reg, pro = s["subscription"]
        rows += f"<tr><td>{e(s['name'].replace(' (taryfa URE)', ''))}</td><td>{rate(reg)}</td><td>{zl(reg * (1 + VAT), 2)}</td><td>{zl(pro * (1 + VAT), 2)}</td><td>{zl(pro * (1 + VAT) * 12)}</td></tr>"
    lo = min(s["subscription"][0] for s in sellers) * (1 + VAT)
    hi = max(s["subscription"][0] for s in sellers) * (1 + VAT)
    hip = max(s["subscription"][1] for s in sellers) * (1 + VAT)
    path = "poradniki/oplata-abonamentowa-za-prad"
    title = "Opłata abonamentowa za prąd 2026: PGE, Tauron, Enea, Energa"
    desc = f"Od grudnia 2026 opłatę abonamentową pobiera sprzedawca, nie dystrybutor. Stawki: od {zl(lo, 2)} do {zl(hi, 2)} brutto miesięcznie, dla prosumentów do {zl(hip, 2)}."
    body = f"""
    <section class="intro"><h1>Opłata abonamentowa za prąd od grudnia 2026</h1>
      <p>{e(desc)}</p></section>
    <section class="card prose">
      <h2>Co się zmieniło</h2>
      <p>Do końca września 2026 r. opłatę abonamentową (za odczyt licznika i rozliczenie) pobierali operatorzy systemów dystrybucyjnych. Rozporządzenie taryfowe przeniosło ją do sprzedawców: dystrybutorzy przestali ją naliczać od 1 października 2026 r., a sprzedawcy z urzędu pobierają ją od rozliczenia za grudzień, na podstawie zmian taryf zatwierdzonych przez Prezesa URE 17 listopada 2026 r.</p>
      <p>Najważniejsza różnica: <b>prosumenci płacą stawkę wyższą o około 50%</b>, a stawka nie zależy już od okresu rozliczeniowego ani grupy taryfowej.</p>
      <h2>Stawki sprzedawców z urzędu</h2>
      <div class="table-scroll"><table class="compare">
        <thead><tr><th>Sprzedawca</th><th>Netto [zł/mies.]</th><th>Brutto</th><th>Prosument, brutto</th><th>Prosument, rocznie</th></tr></thead>
        <tbody>{rows}</tbody></table></div>
      <p class="hint">Źródło: decyzje Prezesa URE z 17.11.2026 r. zmieniające taryfy sprzedawców z urzędu. E.ON Polska (Warszawa) nie ma taryfy zatwierdzanej przez URE; stawkę sprawdź w swoim cenniku.</p>
      <h2>Czy zapłacisz więcej?</h2>
      <p>Zależy od tego, jak często byłeś rozliczany. Dystrybutorzy pobierali stawkę zależną od okresu rozliczeniowego: około 4,7–5,7 zł brutto miesięcznie przy rozliczeniu co miesiąc, ale tylko około 0,4–0,9 zł miesięcznie przy rozliczeniu co 6 lub 12 miesięcy. Teraz stawka sprzedawcy jest jedna, niezależnie od okresu.</p>
      <ul>
        <li><b>Rozliczenie co miesiąc:</b> w praktyce bez zmian, opłata przeszła tylko do innej części rachunku.</li>
        <li><b>Rozliczenie co 6 lub 12 miesięcy:</b> około {zl((lo - 0.79) * 12)}–{zl((hi - 0.39) * 12)} więcej rocznie.</li>
        <li><b>Prosumenci:</b> stawka o około 50% wyższa, czyli {zl(min(s["subscription"][1] for s in sellers) * (1 + VAT) * 12)}–{zl(hip * 12)} rocznie.</li>
      </ul>
      <p><a class="btn cta-btn" href="/">Policz swój rachunek z nową opłatą</a></p>
    </section>"""
    faq = [("Kto pobiera opłatę abonamentową za prąd od grudnia 2026?", "Sprzedawca energii. Dystrybutorzy przestali ją naliczać od 1 października 2026 r., a sprzedawcy z urzędu pobierają ją od rozliczenia za grudzień 2026 r."),
           ("Dlaczego prosument płaci wyższą opłatę abonamentową?", "W taryfach zatwierdzonych przez URE stawka dla prosumentów jest wyższa o około 50%, bo ich rozliczenie (net-billing lub net-metering) jest bardziej złożone."),
           ("Ile wynosi opłata abonamentowa za prąd?", f"U sprzedawców z urzędu od {zl(lo, 2)} do {zl(hi, 2)} brutto miesięcznie, a dla prosumentów do {zl(hip, 2)} brutto.")]
    return guide(site, path, title, desc, body, faq, crumb="Opłata abonamentowa")


def guide_g11_g12(site):
    rows = ""
    for k, d in DATA["DISTRIBUTORS"].items():
        for t in [t for t in bp.published_tariffs(k) if t in ("G12", "G12w")]:
            be25, be40 = bp.break_even_share(k, t, 2500), bp.break_even_share(k, t, 4000)
            g11 = bp.rates_gross_variable(k, "G11")[0]
            day, night = bp.rates_gross_variable(k, t)
            rows += (f'<tr><td><a href="/taryfy/{bp.slug(k, t)}">{e(d["name"])} {t}</a></td><td>{zl(g11, 2)}</td><td>{zl(day, 2)}</td>'
                     f'<td>{zl(night, 2)}</td><td>{pct(be25) if be25 is not None else "–"}</td><td>{pct(be40) if be40 is not None else "–"}</td></tr>')
    path = "poradniki/g11-czy-g12"
    title = "G11 czy G12 – która taryfa się opłaca? Próg dla 5 dystrybutorów"
    desc = "G12 jest tańsza od G11, gdy wystarczająco dużo prądu zużywasz w tańszej strefie. Sprawdź próg dla PGE, Tauron, Enea, Energa i Stoen."
    body = f"""
    <section class="intro"><h1>G11 czy G12 – która taryfa się opłaca?</h1>
      <p>W G11 płacisz tyle samo przez całą dobę. W G12 i G12w część godzin jest wyraźnie tańsza, ale reszta doby i opłaty stałe są droższe. O tym, która taryfa wyjdzie taniej, decyduje jedna liczba: jaka część Twojego zużycia przypada na tańszą strefę.</p></section>
    <section class="card prose">
      <h2>Próg opłacalności w {bp.YEAR} r.</h2>
      <p>Tabela pokazuje, od jakiego udziału zużycia w tańszej strefie taryfa dwustrefowa jest tańsza od G11. Ceny za 1 kWh brutto obejmują energię i wszystkie opłaty zmienne; próg uwzględnia też opłaty stałe.</p>
      <div class="table-scroll"><table class="compare compare-wrap">
        <thead><tr><th>Dystrybutor i taryfa</th><th>G11 za kWh</th><th>Droższa strefa</th><th>Tańsza strefa</th><th>Próg przy 2500 kWh</th><th>Próg przy 4000 kWh</th></tr></thead>
        <tbody>{rows}</tbody></table></div>
      <p class="hint">Sprzedawca z urzędu w każdym regionie, instalacja 3-fazowa. Przy innym sprzedawcy progi będą inne.</p>
      <h2>Jak sprawdzić, ile zużywasz w nocy?</h2>
      <ul>
        <li>Jeśli masz już G12: na fakturze zużycie jest podane osobno dla każdej strefy (na liczniku: 1.8.1 i 1.8.2).</li>
        <li>Jeśli masz G11: oszacuj, co działa w tańszych godzinach (zwykle 22–6 i 13–15, w G12w także weekendy): bojler, pralka i zmywarka z opóźnionym startem, ładowanie auta, ogrzewanie.</li>
        <li>Typowy dom bez ogrzewania elektrycznego zużywa w tańszej strefie około 25–35%, z pompą ciepła lub autem elektrycznym często ponad 45%.</li>
      </ul>
      <h2>Kiedy G12w zamiast G12?</h2>
      <p>G12w dodaje tańszą strefę na całe weekendy i święta, ale u większości dystrybutorów droższa strefa jest w niej droższa niż w G12. Opłaca się, gdy dużo prądu zużywasz w weekendy.</p>
      <p><a class="btn cta-btn" href="/">Porównaj taryfy dla swojego zużycia</a></p>
    </section>"""
    faq = [("Kiedy taryfa G12 jest tańsza niż G11?", "Gdy w tańszej strefie zużywasz więcej niż próg opłacalności dla Twojego dystrybutora, zwykle około 20–35% rocznego zużycia. Dokładne progi są w tabeli powyżej."),
           ("W jakich godzinach jest tańszy prąd w G12?", "Zwykle w nocy (ok. 22–6) i przez 2 godziny po południu (ok. 13–15). Dokładne godziny ustala dystrybutor i mogą się różnić latem i zimą."),
           ("Czy zmiana taryfy z G11 na G12 kosztuje?", "Zmianę grupy taryfowej można zwykle zrobić raz na 12 miesięcy. Często wymaga wymiany lub przeprogramowania licznika, co dystrybutor robi bezpłatnie lub za niewielką opłatą.")]
    return guide(site, path, title, desc, body, faq, crumb="G11 czy G12")


def guide_dynamic(site):
    raw = json.loads((ROOT / "js" / "data" / "prices-hourly.json").read_text(encoding="utf-8"))
    prices, period = raw["prices"], raw["period"]
    avg = sum(prices) / len(prices)
    neg = sum(1 for p in prices if p < 0)
    by_month, i = [], 0
    for m, n in enumerate(DAYS):
        chunk = prices[i:i + n * 24]
        by_month.append(sum(chunk) / len(chunk))
        i += n * 24
    by_hour = [sum(prices[d * 24 + h] for d in range(365)) / 365 for h in range(24)]
    cheap = sorted(range(24), key=lambda h: by_hour[h])[:4]
    dear = sorted(range(24), key=lambda h: -by_hour[h])[:3]
    g11_energy = DATA["SELLERS"]["pgeObrot"]["prices"]["G11"][0] + NAT["excisePerKwh"]   # net zł/kWh
    margin = 0.06
    dyn_avg = avg / 1000 + margin + NAT["excisePerKwh"]
    above = sum(1 for p in prices if p / 1000 + margin + NAT["excisePerKwh"] > g11_energy) / len(prices)
    gross = lambda net: zl(net * (1 + VAT), 2)
    months_rows = "".join(f"<tr><td>{MONTHS[m]}</td><td>{gross(v / 1000)}</td></tr>" for m, v in enumerate(by_month))
    hrs = lambda hs: ", ".join(f"{h}:00" for h in sorted(hs))
    path = "poradniki/czy-taryfa-dynamiczna-sie-oplaca"
    title = "Czy taryfa dynamiczna się opłaca? Analiza 12 miesięcy cen"
    desc = f"Średnia cena giełdowa w okresie {period} wyniosła {gross(avg / 1000)}/kWh brutto, a w {pct(above)} godzin energia z marżą była droższa niż w taryfie G11."
    body = f"""
    <section class="intro"><h1>Czy taryfa dynamiczna się opłaca?</h1>
      <p>Sprawdziliśmy wszystkie {len(prices)} godzin z okresu {period}: ceny giełdowe (RCE, PSE), na których opierają się umowy z ceną dynamiczną. Wniosek: przy typowym zużyciu taryfa dynamiczna była droższa od taryfy stałej. Opłaca się głównie tym, którzy mogą przesuwać duże zużycie na najtańsze godziny.</p></section>
    <div class="kpi-strip">
      <div><span class="k-label">Średnia cena giełdowa</span><span class="k-val">{gross(avg / 1000)}/kWh</span></div>
      <div><span class="k-label">Energia w G11 (PGE, z akcyzą)</span><span class="k-val">{gross(g11_energy)}/kWh</span></div>
      <div><span class="k-label">Godziny z ceną ujemną</span><span class="k-val">{neg}</span></div>
    </div>
    <section class="card prose">
      <h2>Najważniejsze liczby</h2>
      <ul>
        <li>Średnia cena energii w umowie dynamicznej (cena giełdowa + przykładowa marża {str(margin).replace(".", ",")} zł/kWh + akcyza) to około <b>{gross(dyn_avg)}/kWh brutto</b>, wobec {gross(g11_energy)} w taryfie G11 sprzedawcy z urzędu.</li>
        <li>W <b>{pct(above)}</b> godzin energia w umowie dynamicznej była droższa niż w G11.</li>
        <li>Najtańsze godziny średnio: <b>{hrs(cheap)}</b>. Najdroższe: <b>{hrs(dear)}</b>.</li>
        <li>Ceny ujemne wystąpiły w <b>{neg}</b> godzinach, prawie zawsze w słoneczne południa wiosną i latem.</li>
      </ul>
      <h2>Średnia cena w poszczególnych miesiącach</h2>
      <div class="table-scroll"><table class="compare"><thead><tr><th>Miesiąc</th><th>Średnia cena energii brutto</th></tr></thead><tbody>{months_rows}</tbody></table></div>
      <p class="hint">Sama energia z VAT, bez marży sprzedawcy, akcyzy i opłat dystrybucyjnych. Grudzień z roku poprzedzającego pozostałe miesiące.</p>
      <h2>Dla kogo taryfa dynamiczna?</h2>
      <ul>
        <li><b>Opłaca się</b>, gdy możesz przesunąć dużą część zużycia na tanie godziny: ładowanie auta elektrycznego, pompa ciepła z buforem, magazyn energii.</li>
        <li><b>Nie opłaca się</b> przy typowym zużyciu rano i wieczorem, kiedy ceny są najwyższe.</li>
        <li><b>Ryzyko:</b> w pojedynczych godzinach zimowych wieczorów cena może być kilka razy wyższa niż w taryfie stałej.</li>
      </ul>
      <p><a class="btn cta-btn" href="/taryfa-dynamiczna">Policz taryfę dynamiczną dla swojego domu</a></p>
    </section>"""
    faq = [("Czy taryfa dynamiczna jest tańsza od G11?", f"Przy typowym zużyciu w okresie {period} nie: średnia cena energii w umowie dynamicznej wynosiła około {gross(dyn_avg)}/kWh brutto wobec {gross(g11_energy)} w G11. Tańsza bywa przy dużym zużyciu w najtańszych godzinach."),
           ("W jakich godzinach prąd jest najtańszy w taryfie dynamicznej?", f"Średnio najtańsze były godziny {hrs(cheap)}, a najdroższe {hrs(dear)}."),
           ("Czy w taryfie dynamicznej cena może być ujemna?", f"Tak. W okresie {period} cena giełdowa była ujemna w {neg} godzinach. Czy zarobisz na ujemnej cenie, zależy od warunków umowy ze sprzedawcą.")]
    return guide(site, path, title, desc, body, faq, crumb="Taryfa dynamiczna")


def guide_2027(site):
    """Ceny prądu 2027: what changed against 2026, computed from both data files."""
    P, Y = bp.PREV_YEAR, bp.YEAR
    PN, BP = bp.PREV["NATIONAL"], bp.PREV["BUSINESS"]
    kwh = bp.EXAMPLE_KWH
    rows, changes = "", []
    for k, d in DATA["DISTRIBUTORS"].items():
        cells = ""
        for t in ("G11", "G12"):
            if t not in bp.published_tariffs(k) or not bp.has_prev(k, t):
                cells += "<td>–</td><td>–</td>"
                continue
            drawn = bp.split(kwh, t)
            new, old = bp.bill(k, t, drawn)["toPay"], bp.bill(k, t, drawn, d=bp.PREV)["toPay"]
            if t == "G11":
                changes.append(new - old)
            cells += f'<td><a href="/taryfy/{bp.slug(k, t)}">{zl(new)}</a></td><td>{bp.change(new, old, zl)}</td>'
        seller = DATA["SELLERS"][d["defaultSeller"]]
        rows += f'<tr><td>{e(bp.short(k))}<br><span class="hint">{e(seller["name"].split(" (")[0])}</span></td>{cells}</tr>'
    lo, hi = min(changes), max(changes)
    span = lambda x: ("−" if x < 0 else "+") + zl(abs(x))
    pending = [v["name"].split(" (")[0] for v in DATA["SELLERS"].values() if v.get("pending")]
    quarters = DATA["BUSINESS"]["capacityFeeQuarterly"]
    path = "poradniki/ceny-pradu-2027"
    title = f"Ceny prądu {Y}: nowe taryfy URE i porównanie z {P}"
    desc = (f"URE zatwierdził taryfy na {Y} r. Rachunek w G11 przy {kwh} kWh zmienia się od {span(lo)} do {span(hi)} rocznie. "
            f"Stawki dystrybucji, opłaty OZE, mocowa i jakościowa.")
    body = f"""
    <section class="intro"><h1>Ceny prądu {Y}: co się zmienia od 1 stycznia</h1>
      <p>17 grudnia 2026 r. Prezes URE zatwierdził taryfy na {Y} r. dla pięciu największych dystrybutorów (PGE, Tauron, Enea, Energa, Stoen) oraz dla sprzedawców z urzędu PGE Obrót i Tauron Sprzedaż. <a href="/">Kalkulator</a> i <a href="/taryfy/">strony taryf</a> liczą już według stawek {Y}.</p></section>
    <section class="callout"><b>W skrócie:</b> ceny energii u PGE Obrót i Tauron Sprzedaż się nie zmieniają, dystrybucja w G11 tanieje średnio o 2,18%, a typowy rachunek domowy zmienia się o kilka złotych rocznie. Taryfy {" i ".join(e(n) for n in pending)} na {Y} r. URE jeszcze rozpatruje – do decyzji obowiązują ich dotychczasowe ceny.</section>
    <section class="card prose">
      <h2>Rachunek {Y} i {P} przy {kwh} kWh rocznie</h2>
      <div class="table-scroll"><table class="compare compare-wrap">
        <thead><tr><th>Dystrybutor / sprzedawca</th><th>G11 {Y}</th><th>zmiana</th><th>G12 {Y}</th><th>zmiana</th></tr></thead>
        <tbody>{rows}</tbody></table></div>
      <p class="hint">Kwoty brutto za rok, instalacja 3-fazowa, sprzedawca z urzędu, w G12 typowy podział zużycia na strefy. Zmiana względem stawek z grudnia {P} r.</p>
      <h2>Opłaty w {Y} r.</h2>
      <div class="table-scroll"><table class="compare">
        <thead><tr><th>Opłata (netto)</th><th>{P}</th><th>{Y}</th></tr></thead>
        <tbody>
          <tr><td>OZE [zł/MWh]</td><td>{dec2(PN["ozePerKwh"] * 1000)}</td><td>{dec2(NAT["ozePerKwh"] * 1000)}</td></tr>
          <tr><td>Kogeneracyjna [zł/MWh]</td><td>{dec2(PN["cogenerationPerKwh"] * 1000)}</td><td>{dec2(NAT["cogenerationPerKwh"] * 1000)}</td></tr>
          <tr><td>Jakościowa, gospodarstwa domowe [zł/kWh]</td><td>{rate(bp.net(bp.PREV["DISTRIBUTORS"]["pge"]["quality"], bp.PREV["DISTRIBUTORS"]["pge"]["vat"]))}</td><td>{rate(bp.net(DATA["DISTRIBUTORS"]["pge"]["quality"], DATA["DISTRIBUTORS"]["pge"]["vat"]))}</td></tr>
          <tr><td>Mocowa, gospodarstwa domowe [zł/mies.]</td><td>{" / ".join(dec2(b["fee"]) for b in PN["capacityFeeBands"])}</td><td>{" / ".join(dec2(b["fee"]) for b in NAT["capacityFeeBands"])}</td></tr>
          <tr><td>Mocowa, firmy [zł/kWh w dni robocze 7–22]</td><td>{rate(BP["capacityFeePerKwh"])}</td><td>{" / ".join(rate(v) for v in quarters)}<br><span class="hint">I / II / III / IV kwartał</span></td></tr>
        </tbody></table></div>
      <ul>
        <li><b>Ceny energii</b> – PGE Obrót i Tauron Sprzedaż zachowują ceny z {P} r. (średnio 495,16 zł/MWh netto) i dotychczasową opłatę abonamentową (<a href="/sprzedawcy/pge-obrot">PGE Obrót</a>, <a href="/sprzedawcy/tauron-sprzedaz">Tauron Sprzedaż</a>).</li>
        <li><b>Dystrybucja</b> – stawki zmienne spadają, a opłaty stałe u części dystrybutorów rosną; dlatego przy małym zużyciu rachunek może wzrosnąć o kilka złotych, a przy dużym spaść.</li>
        <li><b>Opłata mocowa dla firm</b> – zamiast jednej stawki są cztery kwartalne, wszystkie niższe niż w {P} r. (<a href="/kalkulator-pradu-dla-firm">kalkulator dla firm</a>).</li>
        <li><b>Opłata jakościowa</b> – jedna stawka {rate(bp.net(DATA["DISTRIBUTORS"]["pge"]["quality"], False))} zł/kWh dla domów i firm do 16 kW; dla firm powyżej 16 kW zależy od strefy czasowej.</li>
      </ul>
      <p class="hint">Źródła: <a href="https://www.ure.gov.pl/pl/urzad/informacje-ogolne/aktualnosci/13572,Prezes-Urzedu-Regulacji-Energetyki-zatwierdzila-taryfy-na-sprzedaz-przesyl-i-dys.html" rel="nofollow noopener" target="_blank">komunikat URE z 18.12.2026</a>; taryfy dystrybutorów i sprzedawców w Biuletynie Branżowym URE z 17.12.2026; Informacja Prezesa URE nr 51/2026 (opłata mocowa).</p>
      <p><a class="btn cta-btn" href="/">Policz swój rachunek na stawkach {Y}</a></p>
    </section>"""
    faq = [(f"Czy prąd zdrożeje w {Y} roku?",
            f"Nie znacząco. Ceny energii u PGE Obrót i Tauron Sprzedaż zostają na poziomie {P} r., a dystrybucja w G11 tanieje średnio o 2,18%. Przy {kwh} kWh rocznie w G11 rachunek zmienia się od {span(lo)} do {span(hi)} rocznie, zależnie od dystrybutora."),
           (f"Kiedy obowiązują nowe taryfy na prąd {Y}?", f"Od 1 stycznia {Y} r. Taryfy {' i '.join(pending)} na {Y} r. nie są jeszcze zatwierdzone; do decyzji URE obowiązują ich dotychczasowe ceny."),
           (f"Ile wynosi opłata mocowa w {Y} roku?", f"Dla gospodarstw domowych bez zmian: {' / '.join(dec2(b['fee']) for b in NAT['capacityFeeBands'])} zł netto miesięcznie, zależnie od rocznego zużycia. Firmy płacą {' / '.join(rate(v) for v in quarters)} zł/kWh netto w kolejnych kwartałach.")]
    return guide(site, path, title, desc, body, faq, crumb=f"Ceny prądu {Y}")


def guide_business(site):
    ex = DATA["BUSINESS"]["example"]
    rows = ""
    for k, d in DATA["DISTRIBUTORS"].items():
        tr = DATA["BUSINESS"]["distributors"][k]["tariffs"]
        totals = {t: bp.business_example(k, t)[2]["totalNet"] for t in bp.BUS_TARIFFS}
        best = min(totals, key=totals.get)
        fmt = lambda t: " / ".join(rate(v) for v in tr[t]["variable"])
        rows += (f'<tr><td><a href="/taryfy/{k}">{e(bp.short(k))}</a></td><td>{fmt("C11")}</td><td>{fmt("C12a")}</td><td>{fmt("C12b")}</td>'
                 f'<td>{dec2(tr["C11"]["fixedPerKw"])}</td><td><a href="/taryfy/{k}-{best.lower()}">{best}</a></td></tr>')
    path = "poradniki/taryfa-c11-czy-c12a-c12b"
    title = "Taryfa C11 czy C12a / C12b – która taryfa na prąd dla firmy?"
    desc = f"Porównanie taryf C11, C12a i C12b dla firm u PGE, Tauron, Enea, Energa i Stoen: stawki dystrybucji {bp.YEAR}, opłata mocowa i która taryfa wychodzi taniej."
    body = f"""
    <section class="intro"><h1>Taryfa C11 czy C12a / C12b – co wybrać w firmie?</h1>
      <p>Firmy na niskim napięciu z mocą umowną do 40 kW rozliczają się w taryfach C11, C12a lub C12b. Różnią się podziałem doby na strefy i stawkami dystrybucji. Wybór dobrej taryfy to często kilkaset złotych rocznie różnicy bez zmiany sprzedawcy.</p></section>
    <section class="card prose">
      <h2>Czym różnią się taryfy</h2>
      <ul>
        <li><b>C11</b> – jedna stawka przez całą dobę. Bezpieczny wybór, gdy firma pracuje w typowych godzinach.</li>
        <li><b>C12a</b> – droższy szczyt w dni robocze (rano ok. 7–13 i wieczorem), taniej w pozostałych godzinach i w weekendy.</li>
        <li><b>C12b</b> – taniej w nocy (ok. 22–6) i ok. 13–15, podobnie jak G12 w domu.</li>
      </ul>
      <h2>Stawki dystrybucji {bp.YEAR} (netto, zł/kWh)</h2>
      <div class="table-scroll"><table class="compare compare-wrap">
        <thead><tr><th>Dystrybutor</th><th>C11</th><th>C12a szczyt / poza</th><th>C12b dzień / noc</th><th>Opłata stała [zł/kW/mies.]</th><th>Najtańsza dla biura*</th></tr></thead>
        <tbody>{rows}</tbody></table></div>
      <p class="hint">* Biuro czynne pn–pt ok. 8–17, {ex["annualKwh"]} kWh rocznie, {ex["kw"]} kW, ta sama cena energii we wszystkich strefach.</p>
      <h2>Na co jeszcze zwrócić uwagę</h2>
      <ul>
        <li><b>Opłata mocowa</b> – firmy płacą {bp.capacity_fee_txt()} netto za każdą kWh pobraną w dni robocze 7:00–22:00. W biurze to zwykle 70–80% zużycia.</li>
        <li><b>Moc umowna</b> – opłata stała jest liczona za każdy kW. Zbyt wysoka moc umowna to stały, niepotrzebny koszt.</li>
        <li><b>Cena energii</b> – dla firm nie ma taryfy zatwierdzanej przez URE. Jeśli Twoja umowa ma różne ceny w strefach, taryfa dwustrefowa może się opłacić bardziej niż w tabeli.</li>
      </ul>
      <p><a class="btn cta-btn" href="/kalkulator-pradu-dla-firm">Porównaj taryfy dla swojej firmy</a></p>
    </section>"""
    faq = [("Czy taryfa C11 jest najtańsza dla firmy?", "Dla firm pracujących w typowych godzinach dnia często tak, ale przy pracy wieczorami, w nocy lub w weekendy taryfa C12a lub C12b bywa tańsza. Najlepiej policzyć to dla własnego profilu pracy."),
           ("Jakie są godziny szczytu w taryfie C12a?", "Zwykle w dni robocze rano ok. 7–13 i wieczorem (zimą ok. 16–21, latem ok. 19–22). Dokładne godziny ustala dystrybutor."),
           (f"Ile wynosi opłata mocowa dla firm w {bp.YEAR} roku?", f"{bp.capacity_fee_txt()} netto za kWh pobraną w dni robocze od 7:00 do 22:00, ze współczynnikiem 1 przy mocy umownej do 16 kW.")]
    return guide(site, path, title, desc, body, faq, crumb="C11 czy C12a / C12b")


def guide_capacity(site):
    """Contracted capacity (moc umowna): exceeding it in G vs C tariffs. Rules checked in the 2026 Tauron and Stoen tariffs and the PGE tariff."""
    bus = DATA["BUSINESS"]["distributors"]
    excess_sum = 30  # e.g. 3 kW over the contract in each of the 10 highest quarter-hours
    rows = ""
    for k in DATA["DISTRIBUTORS"]:
        fixed = bus[k]["tariffs"]["C11"]["fixedPerKw"]
        rows += (f'<tr><td><a href="/taryfy/{k}-c11">{e(bp.short(k))}</a></td><td>{dec2(fixed)}</td>'
                 f'<td>{zl(fixed * 12)}</td><td>{zl(fixed * excess_sum, 2)}</td><td>{zl(fixed * 4 * 12)}</td></tr>')
    pge = bus["pge"]["tariffs"]["C11"]["fixedPerKw"]
    fuses = "".join(f"<tr><td>{a} A</td><td>{dec2(a * 230 / 1000).replace(',00', '')} kW</td><td>{dec2(a * 3 * 230 / 1000).replace(',00', '')} kW</td></tr>"
                    for a in (16, 20, 25, 32, 40))
    path = "poradniki/przekroczenie-mocy-umownej"
    title = "Przekroczenie mocy umownej: ile kosztuje w G11 i C11?"
    desc = (f"Przekroczenie mocy umownej w G11 zwykle kończy się wybiciem bezpiecznika, nie karą. W C11 opłata to stawka za kW × 10 największych "
            f"nadwyżek, np. {zl(pge * excess_sum)} w PGE.")
    body = f"""
    <section class="intro"><h1>Przekroczenie mocy umownej – czy w G11 grozi kara?</h1>
      <p>Krótka odpowiedź: w taryfach domowych G11, G12 i G12w operatorzy zwykle nie naliczają opłaty za przekroczenie mocy umownej, bo jej nie kontrolują. Zbyt duży pobór kończy się zadziałaniem zabezpieczenia przedlicznikowego. Opłata dotyczy firm w taryfach C2x i B, a u PGE także C11, C12a i C12b przy mocy umownej od 16 kW.</p></section>
    <section class="card prose">
      <h2>Moc umowna a moc przyłączeniowa</h2>
      <ul>
        <li><b>Moc przyłączeniowa</b> – największa moc, jaką pozwala pobrać przyłącze. Wynika z warunków przyłączenia i umowy o przyłączenie.</li>
        <li><b>Moc umowna</b> – moc zapisana w umowie dystrybucyjnej lub kompleksowej, nie większa niż moc przyłączeniowa. Liczy się ją jako największy średni pobór w okresie 15 minut.</li>
      </ul>
      <p>Obie wartości znajdziesz w umowie, a moc umowną często także na fakturze, w części dotyczącej dystrybucji.</p>
      <h2>Gospodarstwo domowe (G11, G12, G12w)</h2>
      <p>Taryfy dystrybutorów wymieniają grupy, w których operator <b>kontroluje moc pobraną w każdym miejscu dostarczania</b>. W taryfach Tauron Dystrybucja i Stoen Operator na 2026 rok są to grupy A, B i C2x, a u PGE Dystrybucja grupy A2x, B2x, C2x oraz C1x z mocą umowną od 16 kW. Grup G na tych listach nie ma. Operator może objąć kontrolą także innych odbiorców, ale tylko „w przypadkach uznanych za uzasadnione”.</p>
      <p>W praktyce w domu moc ogranicza zaplombowane zabezpieczenie przedlicznikowe. Gdy włączysz naraz płytę indukcyjną, piekarnik, czajnik i ładowarkę auta, zabezpieczenie zadziała i wyłączy prąd. To jest skutek przekroczenia, a nie opłata na rachunku. Opłata stała sieciowa w grupach G nie zależy od mocy umownej, tylko od tego, czy przyłącze jest jedno- czy trójfazowe.</p>
      <h3>Jaką moc wytrzyma zabezpieczenie (orientacyjnie)</h3>
      <div class="table-scroll"><table class="compare">
        <thead><tr><th>Zabezpieczenie</th><th>1 faza (230 V)</th><th>3 fazy (3 × 230 V)</th></tr></thead>
        <tbody>{fuses}</tbody></table></div>
      <p class="hint">Iloczyn napięcia i prądu znamionowego. Zabezpieczenie dopuszcza krótkie przeciążenia, a moc umowna w umowie bywa niższa od tej wartości.</p>
      <h2>Firma (C11, C12a, C12b i C2x)</h2>
      <p>Gdy operator kontroluje moc, za każdy miesiąc z przekroczeniem pobiera opłatę równą <b>składnikowi stałemu stawki sieciowej [zł/kW] × suma 10 największych nadwyżek</b> mocy pobranej ponad moc umowną, mierzonych w okresach 15-minutowych. Jeśli licznik nie rejestruje takich okresów, bierze się dziesięciokrotność największej nadwyżki.</p>
      <p><b>Przykład (PGE, C11):</b> moc umowna 16 kW, a w 10 kwadransach miesiąca firma pobrała po 19 kW. Nadwyżka to 3 kW × 10 = {excess_sum} kW, więc opłata wynosi {dec2(pge)} zł × {excess_sum} = <b>{zl(pge * excess_sum, 2)} netto</b> za ten miesiąc.</p>
      <div class="table-scroll"><table class="compare compare-wrap">
        <thead><tr><th>Dystrybutor</th><th>Opłata stała C11 [zł/kW/mies.]</th><th>1 kW mocy umownej rocznie</th><th>Przekroczenie jak w przykładzie</th><th>Obniżenie mocy o 4 kW, oszczędność rocznie</th></tr></thead>
        <tbody>{rows}</tbody></table></div>
      <p class="hint">Kwoty netto, stawki z taryf dystrybucyjnych na {bp.YEAR} r. Opłatę za przekroczenie liczy się tylko tam, gdzie operator kontroluje moc pobraną.</p>
      <h2>Jak dobrać moc umowną w firmie</h2>
      <ul>
        <li><b>Za wysoka</b> – płacisz opłatę stałą za każdy kW co miesiąc, nawet gdy go nie używasz.</li>
        <li><b>Za niska</b> – ryzykujesz opłaty za przekroczenia, a przy dużej nadwyżce wybicie zabezpieczenia.</li>
        <li>Sprawdź największy 15-minutowy pobór z ostatnich 12 miesięcy (dane z licznika zdalnego odczytu w portalu dystrybutora lub w Centralnym Systemie Informacji Rynku Energii) i dodaj zapas 10–20%.</li>
        <li>Zmianę mocy umownej zgłaszasz dystrybutorowi. Podwyższenie powyżej mocy przyłączeniowej wymaga nowych warunków przyłączenia i opłaty przyłączeniowej.</li>
      </ul>
      <p><a class="btn cta-btn" href="/kalkulator-pradu-dla-firm">Policz rachunek firmy przy innej mocy umownej</a></p>
      <p class="hint">Źródła: taryfy dla usług dystrybucji energii elektrycznej Tauron Dystrybucja i Stoen Operator na 2026 r. (pkt 3.2) oraz taryfa PGE Dystrybucja (zasady kontroli mocy pobranej). Zasady w Twojej umowie mogą się różnić, w razie wątpliwości zapytaj swojego dystrybutora.</p>
    </section>"""
    faq = [("Czy w taryfie G11 płaci się karę za przekroczenie mocy umownej?",
            "Zwykle nie. Dystrybutorzy kontrolują moc pobraną w grupach A, B i C2x (u PGE także C1x od 16 kW). W domu nadmierny pobór kończy się zadziałaniem zabezpieczenia przedlicznikowego."),
           ("Jak liczona jest opłata za przekroczenie mocy umownej?",
            "Składnik stały stawki sieciowej w zł za kW mnoży się przez sumę 10 największych nadwyżek mocy pobranej ponad moc umowną w okresach 15-minutowych w danym miesiącu."),
           ("Ile kosztuje przekroczenie mocy umownej w PGE?",
            f"W taryfie C11 PGE składnik stały to {dec2(pge)} zł netto za kW. Przekroczenie o 3 kW w 10 kwadransach miesiąca to {zl(pge * excess_sum, 2)} netto."),
           ("Czym różni się moc umowna od mocy przyłączeniowej?",
            "Moc przyłączeniowa to maksimum, na które zbudowano przyłącze. Moc umowna to wartość z umowy dystrybucyjnej, nie większa od mocy przyłączeniowej, i od niej firmy płacą opłatę stałą.")]
    return guide(site, path, title, desc, body, faq, crumb="Przekroczenie mocy umownej")


def guide_kwh_price(site):
    rows, g11_prices = "", []
    for k, d in DATA["DISTRIBUTORS"].items():
        for t in bp.published_tariffs(k):
            zones = DATA["TARIFFS"][t]["zones"]
            gv = bp.rates_gross_variable(k, t)
            b = bp.bill(k, t, bp.split(bp.EXAMPLE_KWH, t))["toPay"]
            unverified = DATA["SELLERS"][d["defaultSeller"]].get("incomplete")
            if t == "G11" and not unverified:  # only official URE-approved prices in the headline range
                g11_prices.append((gv[0], k))
            zone_txt = "<br>".join(f"{e(z.lower())}: {zl(v, 2)}" for z, v in zip(zones, gv)) if len(zones) > 1 else zl(gv[0], 2)
            rows += (f'<tr><td><a href="/taryfy/{bp.slug(k, t)}">{e(bp.short(k))} {t}</a>{"*" if unverified else ""}</td><td>{zone_txt}</td>'
                     f'<td>{zl(b / bp.EXAMPLE_KWH, 2)}</td></tr>')
    lo, hi = min(g11_prices), max(g11_prices)
    path = "poradniki/ile-kosztuje-1-kwh-pradu"
    title = f"Ile kosztuje 1 kWh prądu w {bp.YEAR}? Ceny u każdego dystrybutora"
    desc = (f"Cena 1 kWh prądu w {bp.YEAR} w G11: od {zl(lo[0], 2)} ({bp.short(lo[1])}) do {zl(hi[0], 2)} ({bp.short(hi[1])}) brutto z dystrybucją. "
            "Tabela dla G11, G12, G12w i G13.")
    body = f"""
    <section class="intro"><h1>Ile kosztuje 1 kWh prądu w {bp.YEAR}?</h1>
      <p>Cena energii na rachunku to tylko część kosztu. Do każdej kWh dochodzą opłaty dystrybucyjne, które zależą od tego, gdzie mieszkasz. W taryfie G11 pełna cena 1 kWh to od {zl(lo[0], 2)} u {e(bp.short(lo[1]))} do {zl(hi[0], 2)} u {e(bp.short(hi[1]))}, brutto.</p></section>
    <section class="card prose">
      <h2>Cena 1 kWh w każdej taryfie</h2>
      <p>Druga kolumna to koszt kolejnej kWh: energia u sprzedawcy z urzędu, akcyza, opłata sieciowa zmienna, jakościowa, OZE i kogeneracyjna, z VAT. Trzecia to średnia z opłatami stałymi przy zużyciu {bp.EXAMPLE_KWH} kWh rocznie.</p>
      <div class="table-scroll"><table class="compare compare-wrap">
        <thead><tr><th>Dystrybutor i taryfa</th><th>Cena kolejnej kWh</th><th>Średnio z opłatami stałymi</th></tr></thead>
        <tbody>{rows}</tbody></table></div>
      <p class="hint">Instalacja 3-fazowa, sprzedawca z urzędu. W taryfach dwustrefowych średnia zakłada typowy podział zużycia na strefy. * Stoen (Warszawa): cena energii E.ON nie jest zatwierdzana przez URE; podajemy ją według zestawień ofert.</p>
      <h2>Z czego składa się cena 1 kWh</h2>
      <ul>
        <li><b>Energia</b> – cena sprzedawcy z taryfy zatwierdzonej przez URE, plus akcyza 5 zł/MWh.</li>
        <li><b>Opłata sieciowa zmienna</b> – zależy od dystrybutora i strefy; to ona najbardziej różnicuje ceny między regionami.</li>
        <li><b>Opłaty jakościowa, OZE i kogeneracyjna</b> – kilka groszy za kWh, takie same w całym kraju.</li>
        <li><b>VAT 23%</b> od całości.</li>
      </ul>
      <p>Do tego co miesiąc płacisz opłaty stałe: sieciową stałą, mocową i abonamentową. Przy małym zużyciu podnoszą one średnią cenę kWh najbardziej.</p>
      <p><a class="btn cta-btn" href="/">Policz swój rachunek</a> <a class="btn-ghost add-device" href="/kalkulator-zuzycia-pradu">Ile kosztuje praca urządzeń</a></p>
    </section>"""
    faq = [(f"Ile kosztuje 1 kWh prądu w {bp.YEAR}?",
            f"W taryfie G11 razem z opłatami dystrybucyjnymi od {zl(lo[0], 2)} do {zl(hi[0], 2)} brutto, zależnie od dystrybutora. Do tego dochodzą opłaty stałe."),
           ("Dlaczego cena kWh jest różna w różnych regionach?",
            "Cena energii u sprzedawców z urzędu jest podobna w całym kraju, ale opłaty dystrybucyjne ustala każdy operator sieci osobno i to one różnicują ceny między regionami."),
           ("Czy w taryfie G12 prąd jest tańszy?",
            "W strefie nocnej tak, zwykle o połowę lub więcej, ale w strefie dziennej drożej niż w G11. Opłaca się, gdy dużą część energii zużywasz w tańszych godzinach.")]
    return guide(site, path, title, desc, body, faq, crumb="Ile kosztuje 1 kWh")


def guides_hub(site, guides):
    cards = "".join(f'<a class="tile" href="/{p}"><strong>{e(t)}</strong><span>{e(d)}</span></a>' for p, t, d in guides)
    body = f"""
    <section class="intro"><h1>Poradniki: ceny prądu i taryfy</h1>
      <p>Konkretne odpowiedzi oparte na aktualnych taryfach i cenach z rynku. Liczby w poradnikach pochodzą z tych samych danych co nasze kalkulatory.</p></section>
    <div class="tiles tiles-wide">{cards}</div>"""
    crumbs = [("Strona główna", ""), ("Poradniki", "poradniki/")]
    html = bp.page(title="Poradniki o cenach prądu i taryfach | Kalkulator Prądu",
                   description="Poradniki: cena 1 kWh, opłata abonamentowa, G11 czy G12, moc umowna, taryfa dynamiczna i ceny prądu 2027, z liczbami z aktualnych taryf.",
                   path="poradniki/", body=body, site=site, crumbs=crumbs, active="poradniki")
    return ("poradniki/", ROOT / "poradniki" / "index.html", html)


# ---------------------------------------------------------------- seller price lists
def seller_page(site, seller_key):
    s = DATA["SELLERS"][seller_key]
    dso_key = next(k for k, d in DATA["DISTRIBUTORS"].items() if d["defaultSeller"] == seller_key)
    dso = DATA["DISTRIBUTORS"][dso_key]
    name = s["name"].replace(" (taryfa URE)", "").replace(" (taryfa własna)", "")
    excise = 0 if s.get("exciseIncluded") else NAT["excisePerKwh"]
    tariffs = bp.published_tariffs(dso_key)
    rows = ""
    for t in tariffs:
        zones = DATA["TARIFFS"][t]["zones"]
        for z, p in zip(zones, s["prices"][t]):
            total = bp.rates_gross_variable(dso_key, t)[zones.index(z)]
            rows += (f'<tr><td><a href="/taryfy/{bp.slug(dso_key, t)}">{t}</a></td><td>{e(z)}</td><td>{rate(p)}</td>'
                     f'<td>{zl((p + excise) * (1 + VAT), 2)}</td><td>{zl(total, 2)}</td></tr>')
    reg, pro = s["subscription"]
    fees = ""
    if reg or pro:
        fees += f"<li>Opłata abonamentowa: <b>{zl(reg * (1 + VAT), 2)}</b> brutto miesięcznie ({rate(reg)} zł netto), dla prosumentów <b>{zl(pro * (1 + VAT), 2)}</b>.</li>"
    if s["tradeFee"]:
        fees += f"<li>Opłata handlowa: <b>{zl(s['tradeFee'] * (1 + VAT), 2)}</b> brutto miesięcznie.</li>"
    g11 = bp.bill(dso_key, "G11", [bp.EXAMPLE_KWH])["toPay"] if "G11" in tariffs else None
    warn = bp.seller_note(dso_key)
    path = f"sprzedawcy/{bp.seller_slug(seller_key)}"
    # "Ile kosztuje 1 kWh w PGE" is how people search for a seller's prices (Search Console, Dec 2026).
    where = {"pgeObrot": "w PGE", "tauronSprzedaz": "w Tauronie", "energaObrot": "w Enerdze", "enea": "w Enei"}.get(seller_key)
    title = (f"Ile kosztuje 1 kWh {where}? Cennik {name} {bp.YEAR}" if where
             else f"{name} – cennik prądu {bp.YEAR}: {', '.join(tariffs)}")
    first = s["prices"][tariffs[0]][0]
    desc = (f"Cennik {name} {bp.YEAR}: energia w {tariffs[0]} {zl((first + excise) * (1 + VAT), 2)} za kWh brutto"
            + (f", opłata abonamentowa {zl(reg * (1 + VAT), 2)} miesięcznie" if reg else "")
            + f". Pełna cena kWh z dystrybucją {e(bp.short(dso_key))}."
            + ("" if reg else " Cennik spoza URE, sprawdź cenę w umowie."))
    body = f"""
    <section class="intro"><h1>{e(name)} – cennik prądu {bp.YEAR}</h1>
      <p>Ceny energii dla gospodarstw domowych {('w taryfie zatwierdzonej przez Prezesa URE' if not s.get('incomplete') else 'według cennika sprzedawcy')}. {e(name)} jest sprzedawcą z urzędu na obszarze {e(dso['name'])}: {e(dso['region'])}.</p></section>
    {warn}
    <section class="card prose">
      <h2>Ceny energii {bp.YEAR}</h2>
      <div class="table-scroll"><table class="compare compare-wrap">
        <thead><tr><th>Taryfa</th><th>Strefa</th><th>Energia netto [zł/kWh]</th><th>Energia brutto z akcyzą</th><th>Razem z dystrybucją {e(bp.short(dso_key))}</th></tr></thead>
        <tbody>{rows}</tbody></table></div>
      <p class="hint">Cena energii to tylko część rachunku. Ostatnia kolumna zawiera też opłaty dystrybucyjne zmienne, jakościową, OZE i kogeneracyjną. Źródło: {e(s['source'])}.</p>
      {f'<h2>Opłaty stałe sprzedawcy</h2><ul>{fees}</ul>' if fees else ''}
      {f'<h2>Ile zapłacisz?</h2><p>Przy zużyciu {bp.EXAMPLE_KWH} kWh rocznie w taryfie G11 (instalacja 3-fazowa, dystrybucja {e(bp.short(dso_key))}) rachunek wynosi około <b>{zl(g11)}</b> rocznie, czyli {zl(g11 / 12)} miesięcznie brutto.</p>' if g11 else ''}
      <p><a class="btn cta-btn" href="/?dso={dso_key}">Policz rachunek {e(name)} dla swojego zużycia</a></p>
    </section>
    <section class="card related"><h2>Zobacz też</h2><ul>
      <li><a href="/taryfy/{dso_key}">Cennik dystrybucji {e(bp.short(dso_key))} – wszystkie taryfy</a></li>
      <li><a href="/poradniki/oplata-abonamentowa-za-prad">Opłata abonamentowa od grudnia 2026 – porównanie sprzedawców</a></li>
      <li><a href="/poradniki/g11-czy-g12">G11 czy G12 – która taryfa się opłaca?</a></li>
    </ul></section>"""
    faq = [(f"Ile kosztuje 1 kWh prądu w {name} w {bp.YEAR}?",
            f"Sama energia w taryfie {tariffs[0]} kosztuje {zl((first + excise) * (1 + VAT), 2)} brutto za kWh. Razem z opłatami dystrybucyjnymi {bp.short(dso_key)} to {zl(bp.rates_gross_variable(dso_key, tariffs[0])[0], 2)} za kWh, do tego opłaty stałe.")]
    if reg:
        faq.append((f"Ile wynosi opłata abonamentowa w {name}?",
                    f"Od grudnia 2026 r. {zl(reg * (1 + VAT), 2)} brutto miesięcznie, a dla prosumentów {zl(pro * (1 + VAT), 2)}."))
    crumbs = [("Strona główna", ""), (f"Cennik prądu {bp.YEAR}", "taryfy/"), (name, path)]
    html = bp.page(title=title, description=desc, path=path, body=body, site=site, crumbs=crumbs, faq=faq, active="taryfy")
    return (path, ROOT / f"{path}.html", html)


def build(site):
    """Return all pages as (url_path, file_path, html)."""
    sellers = [seller_page(site, k) for k in DATA["SELLERS"]]
    guides = [guide_kwh_price(site), guide_subscription(site), guide_g11_g12(site), guide_business(site), guide_capacity(site), guide_dynamic(site), guide_2027(site)]
    meta = []
    for path, _, html in guides:
        title = htmllib.unescape(html.split("<h1>")[1].split("</h1>")[0])
        desc = htmllib.unescape(html.split('<meta name="description" content="')[1].split('"')[0])
        meta.append((path, title, desc))
    return [guides_hub(site, meta), *guides, *sellers, about(site), contact(site), privacy(site)]
