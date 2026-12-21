import { DISTRIBUTORS, TARIFFS, YEAR_LABEL, withYear, renderYearSwitch } from "./data/tariffs.js";
import { availableTariffs } from "./calc.js";
import { analyse, suggestKwp, DEFAULTS } from "./economics.js";
import { LEAD } from "./config.js";
import { loadPrices } from "./dynamic.js";
import { renderMeter } from "./meter.js";

let market = null; // { prices, period } once loaded

const $ = (id) => document.getElementById(id);
const form = $("form");
const pln = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", maximumFractionDigits: 0 });
const num = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 0 });
const dec1 = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 1 });
const pct = (x) => `${Math.round(x * 100)}%`;
const numVal = (el) => Math.max(0, parseFloat(String(el.value).replace(",", ".")) || 0);
const radio = (name) => form.querySelector(`input[name="${name}"]:checked`).value;
const option = (value, label) => Object.assign(document.createElement("option"), { value, textContent: label });
// Polish plural for years: 1 rok, 2–4 lata, 5+ lat, fractions "roku" (e.g. 7,5 roku).
const years = (y) => {
  if (y === null) return "ponad 25 lat";
  const r = Math.round(y * 10) / 10;
  const few = r % 10 >= 2 && r % 10 <= 4 && !(r % 100 >= 12 && r % 100 <= 14);
  const word = !Number.isInteger(r) ? "roku" : r === 1 ? "rok" : few ? "lata" : "lat";
  return `${dec1.format(r)} ${word}`;
};

// ---------- setup ----------
function fillDso() {
  for (const [key, d] of Object.entries(DISTRIBUTORS)) $("dso").append(option(key, d.name));
}
function fillTariffs() {
  const dso = DISTRIBUTORS[$("dso").value];
  const prev = $("tariff").value;
  const list = availableTariffs($("dso").value, dso.defaultSeller);
  $("tariff").replaceChildren(...list.map((t) => option(t, TARIFFS[t].name)));
  $("tariff").value = list.includes(prev) ? prev : "G11";
}

function readInputs() {
  const dsoKey = $("dso").value;
  return {
    annualKwh: numVal($("annual")),
    profile: $("profile").value,
    dsoKey,
    sellerKey: DISTRIBUTORS[dsoKey].defaultSeller,
    tariff: $("tariff").value,
    phases: +radio("phases"),
    kwp: numVal($("kwp")),
    orientation: radio("orientation"),
    yieldSouth: numVal($("yield")),
    yieldEW: numVal($("yield")),
    costPerKwp: numVal($("costKwp")),
    battery: +$("battery").value,
    costPerBatteryKwh: numVal($("costBat")),
    subsidy: numVal($("subsidy")),
    rce: numVal($("rce")),
    rceCoef: $("rceCoef").checked,
    prices: $("rceHourly").checked && market ? market.prices : null,
    priceGrowth: (parseFloat($("growth").value) || 0) / 100,
  };
}

// ---------- rendering ----------
function render() {
  const p = readInputs();
  $("battery-label").textContent = p.battery ? `${dec1.format(p.battery)} kWh` : "bez magazynu";
  if (p.annualKwh < 100 || p.kwp <= 0) return;
  const a = analyse(p);
  const main = p.battery > 0 ? a.withBattery : a.pvOnly;

  $("r-headline-label").textContent = p.battery > 0 ? "Oszczędność w pierwszym roku (PV + magazyn)" : "Oszczędność w pierwszym roku (PV)";
  renderMeter($("r-saving"), main.saving, { unit: "zł / rok", label: "Oszczędność w pierwszym roku: " });
  $("r-sub").textContent = `Rachunek spada z ${pln.format(a.billNone.toPay)} do ${pln.format(main.bill.toPay)} rocznie. Inwestycja: ${pln.format(main.investment)}.`;
  $("r-payback").textContent = years(main.payback);
  $("r-total").textContent = pln.format(main.total);
  $("r-autarky").textContent = pct(main.sim.autarky);
  $("rce").disabled = !!p.prices;
  $("rce-hint").textContent = p.prices
    ? `Wyliczone z cen godzinowych (${market.period}): ${num.format(a.pvOnly.rce)} zł/MWh bez magazynu${p.battery ? `, ${num.format(a.withBattery.rce)} zł/MWh z magazynem` : ""}. Godziny z ujemną ceną liczymy jako 0.`
    : "Średnia ważona cen RCE w godzinach, w których oddajesz energię.";

  renderScenarios(a, p);
  renderChart(a, p);
  renderBattery(a, p);
  renderTariffs(a);
  syncUrl();
}

function renderScenarios(a, p) {
  const cols = [
    { name: "Bez PV", bill: a.billNone, sim: a.simNone },
    { name: `PV ${dec1.format(p.kwp)} kWp`, ...a.pvOnly },
  ];
  if (p.battery > 0) cols.push({ name: `PV + ${dec1.format(p.battery)} kWh`, ...a.withBattery });
  const row = (label, fn) => `<tr><td>${label}</td>${cols.map((c) => `<td>${fn(c)}</td>`).join("")}</tr>`;
  const dash = "–";
  $("r-scenarios").innerHTML = `<thead><tr><th></th>${cols.map((c) => `<th>${c.name}</th>`).join("")}</tr></thead><tbody>
    ${row("Rachunek rocznie", (c) => pln.format(c.bill.toPay))}
    ${row("Oszczędność rocznie", (c) => (c.saving !== undefined ? pln.format(c.saving) : dash))}
    ${row("Produkcja PV", (c) => (c.sim.pvTotal ? `${num.format(c.sim.pvTotal)} kWh` : dash))}
    ${row("Pobór z sieci", (c) => `${num.format(c.sim.imported)} kWh`)}
    ${row("Oddane do sieci", (c) => (c.sim.pvTotal ? `${num.format(c.sim.exported)} kWh` : dash))}
    ${row("Autokonsumpcja", (c) => (c.sim.pvTotal ? pct(c.sim.selfConsumptionRate) : dash))}
    ${row("Cena energii oddanej", (c) => (c.rce !== undefined ? `${num.format(c.rce)} zł/MWh` : dash))}
    ${row("Depozyt (net-billing)", (c) => (c.sim.pvTotal ? pln.format(c.bill.deposit) : dash))}
    ${row("Inwestycja", (c) => (c.investment !== undefined ? pln.format(c.investment) : dash))}
    ${row("Zwrot", (c) => (c.investment !== undefined ? years(c.payback) : dash))}
    ${row("Zysk po 25 latach", (c) => (c.total !== undefined ? pln.format(c.total) : dash))}
  </tbody>`;
}

function renderChart(a, p) {
  const series = [{ label: "Tylko PV", color: "var(--c2)", points: a.pvOnly.points }];
  if (p.battery > 0) series.push({ label: `PV + magazyn ${dec1.format(p.battery)} kWh`, color: "var(--c1)", points: a.withBattery.points });
  const all = series.flatMap((s) => s.points);
  const min = Math.min(0, ...all), max = Math.max(0, ...all);
  const W = 600, H = 260, L = 64, R = 12, T = 12, B = 28;
  const x = (i) => L + (i / DEFAULTS.horizon) * (W - L - R);
  const y = (v) => T + ((max - v) / (max - min || 1)) * (H - T - B);
  const step = niceStep((max - min) / 4);
  const ticks = [];
  for (let v = Math.ceil(min / step) * step; v <= max; v += step) ticks.push(v);
  const grid = ticks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" class="grid${v === 0 ? " zero" : ""}"/>
    <text x="${L - 8}" y="${y(v) + 4}" class="axis" text-anchor="end">${num.format(v / 1000)} tys.</text>`).join("");
  const xt = [0, 5, 10, 15, 20, 25].map((i) => `<text x="${x(i)}" y="${H - 8}" class="axis" text-anchor="middle">${i} r.</text>`).join("");
  const lines = series.map((s) => `<polyline fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linejoin="round" points="${s.points.map((v, i) => `${x(i)},${y(v)}`).join(" ")}"/>`).join("");
  $("r-chart").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Skumulowany bilans inwestycji w kolejnych latach">${grid}${xt}${lines}</svg>`;
  $("r-legend").innerHTML = series.map((s) => `<span><i style="background:${s.color}"></i>${s.label}</span>`).join("") + `<span class="hint">poniżej zera: inwestycja jeszcze się nie zwróciła</span>`;
}

function niceStep(raw) {
  const pow = Math.pow(10, Math.floor(Math.log10(raw || 1)));
  const n = raw / pow;
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * pow;
}

function renderBattery(a, p) {
  const best = a.batterySweep.filter((b) => b.batteryPayback).sort((x, y) => x.batteryPayback - y.batteryPayback)[0];
  $("r-battery").innerHTML = `<thead><tr><th>Magazyn</th><th>Rachunek</th><th>Niezal.</th><th>Zysk/rok</th><th>Zwrot</th></tr></thead><tbody>${a.batterySweep
    .map((b) => {
      const cls = [b.capacity === p.battery ? "current" : "", b === best ? "best" : ""].join(" ");
      return `<tr class="${cls}"><td>${b.capacity ? `${b.capacity} kWh` : "brak"}${b.capacity === p.battery ? ' <span class="pill">Twój</span>' : ""}</td>
        <td>${pln.format(b.toPay)}</td><td>${pct(b.autarky)}</td>
        <td>${b.capacity ? `+${pln.format(b.extraSaving)}` : "–"}</td>
        <td${b.batteryPayback > DEFAULTS.batteryLife ? ' class="warn" title="Dłużej niż typowa żywotność magazynu"' : ""}>${b.capacity ? years(b.batteryPayback) : "–"}</td></tr>`;
    })
    .join("")}</tbody>`;
}

function renderTariffs(a) {
  const current = a.tariffs.find((t) => t.isCurrent);
  $("r-tariffs").innerHTML = `<thead><tr><th>Taryfa</th><th>Dziś (bez PV)</th><th>Z PV i magazynem</th></tr></thead><tbody>${a.tariffs
    .map((t, i) => `<tr class="${i === 0 ? "best" : ""} ${t.isCurrent ? "current" : ""}"><td>${TARIFFS[t.tariff].name}${t.isCurrent ? ' <span class="pill">Twoja</span>' : i === 0 ? ' <span class="pill pill-best">Najtańsza</span>' : ""}</td>
      <td>${pln.format(t.without)}</td><td>${pln.format(t.withPv)}${t.isCurrent ? "" : ` <small class="hint">(${t.withPv - current.withPv > 0 ? "+" : "−"}${pln.format(Math.abs(t.withPv - current.withPv))})</small>`}</td></tr>`)
    .join("")}</tbody>`;
}

function renderLead() {
  const box = $("lead");
  if (!LEAD.url) {
    box.classList.add("lead-placeholder");
    box.innerHTML = `<strong>Miejsce na link partnera (wyceny instalatorów)</strong><span class="hint">Ustaw adres w js/config.js, a w tym miejscu pojawi się przycisk.</span>`;
    return;
  }
  box.innerHTML = `<div><h2>${LEAD.title}</h2><p class="hint">${LEAD.text}</p></div>
    <a class="btn" href="${LEAD.url}" target="_blank" rel="sponsored noopener">${LEAD.button}</a>`;
}

// ---------- URL state ----------
const FIELDS = ["annual", "profile", "dso", "tariff", "kwp", "yield", "costKwp", "battery", "costBat", "subsidy", "rce", "growth"];
// Only rewrite the address after the visitor changes something: rewriting it on
// page load looks like a redirect to Googlebot, which then skips indexing the page.
let touched = false;
for (const t of ["input", "change"]) document.addEventListener(t, () => { touched = true; }, true);
function syncUrl() {
  if (!touched) return;
  const q = new URLSearchParams();
  for (const f of FIELDS) q.set(f, $(f).value);
  q.set("phases", radio("phases"));
  q.set("orientation", radio("orientation"));
  q.set("rceCoef", $("rceCoef").checked ? "1" : "0");
  q.set("rceHourly", $("rceHourly").checked ? "1" : "0");
  history.replaceState(null, "", `?${withYear(q)}`);
}
function restore() {
  const q = new URLSearchParams(location.search);
  if (q.has("dso") && DISTRIBUTORS[q.get("dso")]) $("dso").value = q.get("dso");
  fillTariffs();
  for (const f of FIELDS) if (q.has(f) && f !== "dso") $(f).value = q.get(f);
  for (const r of ["phases", "orientation"]) {
    const el = q.has(r) && form.querySelector(`input[name="${r}"][value="${q.get(r)}"]`);
    if (el) el.checked = true;
  }
  if (q.has("rceCoef")) $("rceCoef").checked = q.get("rceCoef") !== "0";
  if (q.has("rceHourly")) $("rceHourly").checked = q.get("rceHourly") !== "0";
}

// ---------- events ----------
let timer;
const schedule = () => { clearTimeout(timer); timer = setTimeout(render, 120); };

function init() {
  $("year-label").textContent = YEAR_LABEL;
  fillDso();
  restore();
  renderLead();

  $("dso").addEventListener("change", fillTariffs);
  form.addEventListener("change", (e) => {
    if (e.target.name === "orientation") $("yield").value = e.target.value === "ew" ? DEFAULTS.yieldEW : DEFAULTS.yieldSouth;
    schedule();
  });
  form.addEventListener("input", schedule);
  $("suggest").addEventListener("click", () => {
    $("kwp").value = suggestKwp(numVal($("annual")), numVal($("yield")) || DEFAULTS.yieldSouth);
    render();
  });
  $("share").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(location.href); $("share-msg").textContent = "Skopiowano!"; }
    catch { $("share-msg").textContent = "Skopiuj adres z paska przeglądarki."; }
  });
  render();
  // Hourly prices are optional: the page works with the manual RCE until they load.
  loadPrices().then((m) => { market = m; render(); }).catch(() => { $("rceHourly").checked = false; $("rceHourly").disabled = true; render(); });
}

init();
renderYearSwitch();
