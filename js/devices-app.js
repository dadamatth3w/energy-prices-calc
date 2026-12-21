import { DISTRIBUTORS, NATIONAL, VAT, YEAR_LABEL, withYear, renderYearSwitch } from "./data/tariffs.js";
import { defaultRates } from "./calc.js";
import { renderMeter } from "./meter.js";

const $ = (id) => document.getElementById(id);
const pln = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", maximumFractionDigits: 0 });
const pln2 = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num1 = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 1 });
const numVal = (el) => Math.max(0, parseFloat(String(el.value).replace(",", ".")) || 0);
const WEEKS_PER_MONTH = 52 / 12;

// Typical household appliances: average power while running [W], hours per day, days per week, on by default.
const DEVICES = [
  ["Lodówka z zamrażarką (średnio przez dobę)", 35, 24, 7, true],
  ["Pralka", 1000, 1, 4, true],
  ["Zmywarka", 1100, 1, 5, true],
  ["Czajnik elektryczny", 2000, 0.25, 7, true],
  ["Telewizor", 100, 4, 7, true],
  ["Oświetlenie LED (cały dom)", 60, 5, 7, true],
  ["Router Wi-Fi", 10, 24, 7, true],
  ["Komputer stacjonarny", 150, 6, 5, false],
  ["Laptop", 50, 6, 5, true],
  ["Płyta indukcyjna", 2000, 1, 7, false],
  ["Piekarnik", 2500, 0.5, 3, false],
  ["Kuchenka mikrofalowa", 1000, 0.2, 7, false],
  ["Bojler elektryczny", 2000, 2, 7, false],
  ["Suszarka do ubrań", 2500, 1, 2, false],
  ["Klimatyzator", 1000, 6, 7, false],
  ["Odkurzacz", 800, 0.5, 3, false],
  ["Suszarka do włosów", 1800, 0.15, 7, false],
  ["Konsola do gier", 150, 2, 7, false],
  ["Ładowanie auta elektrycznego (3,7 kW)", 3700, 4, 3, false],
];

/** Price of one extra kWh (energy + volume-based distribution charges), gross, G11. */
function marginalPrice(dsoKey) {
  const dso = DISTRIBUTORS[dsoKey];
  const r = defaultRates(dsoKey, dso.defaultSeller, "G11");
  return (r.energy[0] + r.distVariable[0] + r.quality + NATIONAL.ozePerKwh + NATIONAL.cogenerationPerKwh) * (1 + VAT);
}

function row([name, w, h, days, on], custom = false) {
  const tr = document.createElement("tr");
  const nameCell = custom
    ? `<input type="text" class="dev-name" value="${name}" aria-label="Nazwa urządzenia">`
    : `<span class="dev-name-text">${name}</span>`;
  tr.innerHTML = `<td><input type="checkbox" class="dev-on" ${on ? "checked" : ""} aria-label="Uwzględnij: ${name}"></td>
    <td>${nameCell}</td>
    <td data-label="Moc [W]"><input type="number" class="dev-w" min="0" step="1" value="${w}" inputmode="numeric" aria-label="Moc w watach"></td>
    <td data-label="Godzin dziennie"><input type="number" class="dev-h" min="0" max="24" step="0.05" value="${h}" inputmode="decimal" aria-label="Godzin dziennie"></td>
    <td data-label="Dni w tygodniu"><select class="dev-d" aria-label="Dni w tygodniu">${[1, 2, 3, 4, 5, 6, 7].map((d) => `<option ${d === days ? "selected" : ""}>${d}</option>`).join("")}</select></td>`;
  $("devices").tBodies[0].append(tr);
}

function read() {
  return [...$("devices").tBodies[0].rows].map((tr) => {
    const nameEl = tr.querySelector(".dev-name, .dev-name-text");
    return {
      name: nameEl.value ?? nameEl.textContent,
      on: tr.querySelector(".dev-on").checked,
      w: numVal(tr.querySelector(".dev-w")),
      h: Math.min(24, numVal(tr.querySelector(".dev-h"))),
      days: +tr.querySelector(".dev-d").value,
    };
  });
}

function render() {
  const price = numVal($("price"));
  const devices = read().map((d) => {
    const kwhMonth = (d.w * d.h * d.days * WEEKS_PER_MONTH) / 1000;
    return { ...d, kwhMonth, cost: kwhMonth * price };
  });
  const active = devices.filter((d) => d.on && d.kwhMonth > 0).sort((a, b) => b.cost - a.cost);
  const kwh = active.reduce((s, d) => s + d.kwhMonth, 0);
  const cost = kwh * price;

  renderMeter($("r-monthly"), cost, { unit: "zł / mies.", label: "Koszt pracy urządzeń miesięcznie: " });
  $("r-sub").textContent = `${active.length} ${active.length === 1 ? "urządzenie" : "urządzeń"}, ${pln2.format(price)} za kWh`;
  $("r-kwh").textContent = `${num1.format(kwh)} kWh`;
  $("r-year").textContent = `${pln.format(cost * 12)}, ${num1.format(kwh * 12)} kWh`;
  $("r-table").innerHTML = active.length
    ? `<thead><tr><th>Urządzenie</th><th>kWh / mies.</th><th>Koszt / mies.</th><th>Udział</th></tr></thead><tbody>${active
      .map((d) => `<tr><td>${escapeHtml(d.name)}</td><td>${num1.format(d.kwhMonth)}</td><td>${pln2.format(d.cost)}</td><td>${Math.round((d.cost / cost) * 100)}%</td></tr>`).join("")}</tbody>`
    : `<tbody><tr><td>Zaznacz co najmniej jedno urządzenie.</td></tr></tbody>`;

  const annual = Math.round(kwh * 12);
  $("full-bill").href = `./?${withYear(new URLSearchParams({ dso: $("dso").value, tariff: "G11", mode: "profile", total: annual }))}`;
  $("full-bill").textContent = annual ? `Policz pełny rachunek dla ${annual} kWh rocznie` : "Policz pełny rachunek";
}

const escapeHtml = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

function setPrice() {
  const p = marginalPrice($("dso").value);
  $("price").value = p.toFixed(2);
  $("price-hint").textContent = `Taryfa G11 u sprzedawcy z urzędu: energia i opłaty zmienne, z VAT. Masz inną umowę lub G12? Wpisz swoją cenę.`;
}

for (const [k, d] of Object.entries(DISTRIBUTORS)) $("dso").append(Object.assign(document.createElement("option"), { value: k, textContent: d.name }));
const q = new URLSearchParams(location.search);
if (q.has("dso") && DISTRIBUTORS[q.get("dso")]) $("dso").value = q.get("dso");
DEVICES.forEach((d) => row(d));
setPrice();
$("year-label").textContent = YEAR_LABEL;

$("dso").addEventListener("change", () => { setPrice(); render(); });
$("form").addEventListener("input", render);
$("form").addEventListener("change", render);
$("add").addEventListener("click", () => {
  row(["Własne urządzenie", 500, 1, 7, true], true);
  $("devices").tBodies[0].lastElementChild.querySelector(".dev-name").focus();
  render();
});
render();
renderYearSwitch();
