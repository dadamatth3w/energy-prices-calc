import { DISTRIBUTORS, BUSINESS, VAT, NATIONAL, YEAR_LABEL, withYear, renderYearSwitch } from "./data/tariffs.js";
import { computeBusinessBill, businessEnergyPrices, businessQuality, BUSINESS_TARIFFS } from "./calc.js";
import { loadProfile, splitByZones, capacityHoursKwh, BUSINESS_PROFILES } from "./simulate.js";
import { renderMeter } from "./meter.js";

const $ = (id) => document.getElementById(id);
const form = $("form");
const pln = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", maximumFractionDigits: 0 });
const pln2 = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 0 });
const r4 = (x) => (Math.round(x * 10000) / 10000).toString().replace(".", ",");
const numVal = (el) => Math.max(0, parseFloat(String(el.value).replace(",", ".")) || 0);
const option = (value, label) => Object.assign(document.createElement("option"), { value, textContent: label });

const PARTS = [
  { key: "energy", label: "Energia (umowa sprzedaży)", color: "var(--c1)" },
  { key: "networkVariable", label: "Dystrybucja zmienna", color: "var(--c2)" },
  { key: "otherVariable", label: "Opłaty: jakościowa, OZE, kogeneracyjna", color: "var(--c3)" },
  { key: "capacity", label: "Opłata mocowa (dni robocze 7–22)", color: "var(--c4)" },
  { key: "fixed", label: "Opłata stała zależna od mocy umownej", color: "var(--c6)" },
  { key: "sellerFixed", label: "Opłata handlowa sprzedawcy", color: "var(--c5)" },
];

function setup() {
  for (const k of Object.keys(BUSINESS.distributors)) $("dso").append(option(k, DISTRIBUTORS[k].name));
  for (const t of BUSINESS_TARIFFS) $("tariff").append(option(t, t));
  for (const [k, label] of Object.entries(BUSINESS_PROFILES)) $("profile").append(option(k, label));
  for (const c of BUSINESS.capacityCoefficients) $("coef").append(option(c, String(c).replace(".", ",")));
  const [lo, hi] = BUSINESS.standardPriceRange;
  $("price-hint").textContent = `Wpisz cenę z faktury lub umowy. Domyślne 0,70 zł/kWh to przykład oferty z gwarancją ceny; cenniki standardowe sprzedawców to zwykle ${r4(lo)}–${r4(hi)} zł/kWh netto.`;
  $("year-label").textContent = YEAR_LABEL;
}

function read() {
  const kw = numVal($("kw"));
  return {
    dsoKey: $("dso").value, tariff: $("tariff").value, kw,
    coefficient: kw > 16 ? +$("coef").value : 1,
    annual: numVal($("annual")), profile: $("profile").value,
    price: numVal($("price")), zonal: $("zonal").checked ? [numVal($("price1")), numVal($("price2"))] : null,
    tradeFee: numVal($("fee")),
  };
}

function billFor(s, tariff, load, capKwh) {
  return computeBusinessBill({
    dsoKey: s.dsoKey, tariff, drawn: splitByZones(load, tariff), capacityKwh: capKwh, kw: s.kw,
    energyPrices: businessEnergyPrices(tariff, s.price, s.zonal), tradeFee: s.tradeFee, coefficient: s.coefficient,
  });
}

function render() {
  const s = read();
  $("coef-field").hidden = s.kw <= 16;
  $("zone-prices").hidden = !s.zonal;
  $("dso-region").textContent = DISTRIBUTORS[s.dsoKey].region;
  $("tariff-desc").textContent = BUSINESS.tariffs[s.tariff].desc;
  if (s.annual < 100 || s.kw <= 0) return;

  const load = loadProfile({ annualKwh: s.annual, profile: s.profile });
  const capKwh = capacityHoursKwh(load);
  const bill = billFor(s, s.tariff, load, capKwh);

  renderMeter($("r-monthly"), bill.monthlyNet, { unit: "zł / mies.", label: "Koszt prądu miesięcznie netto: " });
  $("r-sub").textContent = `${pln.format(bill.totalNet)} netto rocznie w taryfie ${s.tariff}, ${num.format(s.annual)} kWh, moc umowna ${String(s.kw).replace(".", ",")} kW.`;
  $("r-perkwh").textContent = pln2.format(bill.perKwhNet);
  $("r-capacity").textContent = pln.format(bill.parts.capacity);
  $("r-gross").textContent = pln.format(bill.totalGross);

  const total = bill.totalNet || 1;
  $("r-bar").innerHTML = PARTS.map((p) => {
    const pct = (bill.parts[p.key] / total) * 100;
    return pct > 0.3 ? `<span style="width:${pct}%;background:${p.color}" title="${p.label}: ${pct.toFixed(0)}%"></span>` : "";
  }).join("");
  $("r-table").innerHTML = `<tbody>${PARTS.map((p) => `<tr><td><i style="background:${p.color}"></i>${p.label}</td><td>${pln.format(bill.parts[p.key])}</td><td>${((bill.parts[p.key] / total) * 100).toFixed(0)}%</td></tr>`).join("")}
    <tr class="sum"><td>Razem netto</td><td>${pln.format(bill.totalNet)}</td><td></td></tr>
    <tr><td>VAT 23%</td><td>${pln.format(bill.totalGross - bill.totalNet)}</td><td></td></tr></tbody>`;

  // Compare tariffs on the same load; zone shares come from the hourly profile.
  const results = BUSINESS_TARIFFS.map((t) => {
    const b = billFor(s, t, load, capKwh);
    const z = splitByZones(load, t);
    const cheapShare = z.length > 1 ? z[1] / s.annual : null;
    return { t, b, cheapShare };
  }).sort((a, b) => a.b.totalNet - b.b.totalNet);
  const current = results.find((r) => r.t === s.tariff);
  $("compare-hint").textContent = `Dla profilu „${BUSINESS_PROFILES[s.profile].toLowerCase()}”${s.zonal ? ", z Twoimi cenami w strefach" : ", przy tej samej cenie energii we wszystkich strefach"}.`;
  $("r-compare").innerHTML = `<thead><tr><th>Taryfa</th><th>Tańsza strefa</th><th>Rocznie netto</th><th>Różnica</th></tr></thead><tbody>${results.map((r, i) => {
    const d = r.b.totalNet - current.b.totalNet;
    const tag = r.t === s.tariff ? ' <span class="pill">Twoja</span>' : i === 0 ? ' <span class="pill pill-best">Najtańsza</span>' : "";
    return `<tr class="${i === 0 ? "best" : ""} ${r.t === s.tariff ? "current" : ""}"><td><a href="/taryfy/${s.dsoKey}-${r.t.toLowerCase()}">${r.t}</a>${tag}</td>
      <td>${r.cheapShare === null ? "–" : Math.round(r.cheapShare * 100) + "%"}</td><td>${pln.format(r.b.totalNet)}</td>
      <td>${r.t === s.tariff ? "–" : (d > 0 ? "+" : "−") + pln.format(Math.abs(d))}</td></tr>`;
  }).join("")}</tbody>`;

  renderRates(s);
  syncUrl();
}

function renderRates(s) {
  const dso = DISTRIBUTORS[s.dsoKey];
  const q = businessQuality(s.dsoKey, s.kw);
  const rows = BUSINESS_TARIFFS.map((t) => {
    const r = BUSINESS.distributors[s.dsoKey].tariffs[t];
    const zones = BUSINESS.tariffs[t].zones;
    const variable = zones.map((z, i) => `${z.toLowerCase()} ${r4(r.variable[i])}`).join("<br>");
    return `<tr><td><a href="/taryfy/${s.dsoKey}-${t.toLowerCase()}">${t}</a></td><td>${variable}</td><td>${r4(r.fixedPerKw)}</td></tr>`;
  }).join("");
  $("rates-title").textContent = `Stawki dystrybucyjne ${dso.name} (netto)`;
  $("r-rates").innerHTML = `<thead><tr><th>Taryfa</th><th>Zmienna<br>[zł/kWh]</th><th>Stała<br>[zł/kW/mies.]</th></tr></thead><tbody>${rows}</tbody>`;
  $("rates-source").textContent = `Do tego za każdą kWh: opłata jakościowa ${r4(q)}, OZE ${r4(NATIONAL.ozePerKwh)}, kogeneracyjna ${r4(NATIONAL.cogenerationPerKwh)} zł netto. Źródło: ${BUSINESS.distributors[s.dsoKey].source}.`;
}

// ---------- URL state ----------
const FIELDS = ["dso", "tariff", "kw", "coef", "annual", "profile", "price", "price1", "price2", "fee"];
// Only rewrite the address after the visitor changes something: rewriting it on
// page load looks like a redirect to Googlebot, which then skips indexing the page.
let touched = false;
for (const t of ["input", "change"]) document.addEventListener(t, () => { touched = true; }, true);
function syncUrl() {
  if (!touched) return;
  const q = new URLSearchParams();
  for (const f of FIELDS) q.set(f, $(f).value);
  q.set("zonal", $("zonal").checked ? "1" : "0");
  history.replaceState(null, "", `?${withYear(q)}`);
}
function restore() {
  const q = new URLSearchParams(location.search);
  for (const f of FIELDS) {
    if (!q.has(f)) continue;
    const el = $(f);
    if (el.tagName === "SELECT" && ![...el.options].some((o) => o.value === q.get(f))) continue;
    el.value = q.get(f);
  }
  if (q.has("zonal")) $("zonal").checked = q.get("zonal") === "1";
}

let timer;
const schedule = () => { clearTimeout(timer); timer = setTimeout(render, 80); };

setup();
restore();
form.addEventListener("input", schedule);
form.addEventListener("change", schedule);
$("share").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(location.href); $("share-msg").textContent = "Skopiowano!"; }
  catch { $("share-msg").textContent = "Skopiuj adres z paska przeglądarki."; }
});
render();
renderYearSwitch();
