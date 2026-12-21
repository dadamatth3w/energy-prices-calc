import { DISTRIBUTORS, TARIFFS, YEAR_LABEL, VAT, withYear, renderYearSwitch } from "./data/tariffs.js";
import { availableTariffs } from "./calc.js";
import { loadProfile } from "./simulate.js";
import { renderMeter } from "./meter.js";
import { loadPrices, dynamicBill, fixedBill, fixedMonthly, shiftLoad, dailyPriceCurve, priceStats, bestFixed } from "./dynamic.js";

const $ = (id) => document.getElementById(id);
const form = $("form");
const pln = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", maximumFractionDigits: 0 });
const pln2 = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 0 });
const numVal = (el) => Math.max(0, parseFloat(String(el.value).replace(",", ".")) || 0);
const radio = (name) => form.querySelector(`input[name="${name}"]:checked`).value;
const option = (value, label) => Object.assign(document.createElement("option"), { value, textContent: label });
const MONTHS = ["Sty", "Lut", "Mar", "Kwi", "Maj", "Cze", "Lip", "Sie", "Wrz", "Paź", "Lis", "Gru"];

let market = null;

function fillDso() { for (const [k, d] of Object.entries(DISTRIBUTORS)) $("dso").append(option(k, d.name)); }
function fillTariffs() {
  const dsoKey = $("dso").value;
  const prev = $("tariff").value;
  const list = availableTariffs(dsoKey, DISTRIBUTORS[dsoKey].defaultSeller);
  $("tariff").replaceChildren(...list.map((t) => option(t, TARIFFS[t].name)));
  $("tariff").value = list.includes(prev) ? prev : "G11";
}

function render() {
  const flex = +$("flex").value / 100;
  $("flex-label").textContent = `${Math.round(flex * 100)}%`;
  if (!market) return;
  const prices = market.prices;
  const p = {
    dsoKey: $("dso").value, tariff: $("tariff").value, phases: +radio("phases"),
    margin: numVal($("margin")), monthlyFee: numVal($("fee")), negativeToZero: $("negZero").checked,
  };
  const annual = numVal($("annual"));
  if (annual < 100) return;
  const load = loadProfile({ annualKwh: annual, profile: $("profile").value });
  const shifted = shiftLoad(load, prices, flex, +$("cheapHours").value);

  const common = { prices, margin: p.margin, monthlyFee: p.monthlyFee, negativeToZero: p.negativeToZero, dsoKey: p.dsoKey, distTariff: p.tariff, phases: p.phases };
  const dyn = dynamicBill({ ...common, load });
  const dynFlex = dynamicBill({ ...common, load: shifted });
  const fixed = fixedBill({ load, dsoKey: p.dsoKey, tariff: p.tariff, phases: p.phases });
  // Cheapest fixed tariff for the same (unshifted) habits.
  const fixedRanking = bestFixed({ load, dsoKey: p.dsoKey, phases: p.phases });
  const bestFix = fixedRanking[0];

  const chosen = flex > 0 ? dynFlex : dyn;
  const diff = chosen.toPay - fixed.toPay;
  $("r-label").textContent = `Taryfa dynamiczna${flex > 0 ? ` (z przesunięciem ${Math.round(flex * 100)}%)` : ""} vs Twoja ${p.tariff}`;
  renderMeter($("r-diff"), diff, { signed: true, unit: "zł / rok", label: "Różnica rocznie: " });
  $("r-diff").className = `big is-meter ${diff < 0 ? "good" : "bad"}`;
  $("r-sub").textContent = `${pln.format(chosen.toPay)} na taryfie dynamicznej zamiast ${pln.format(fixed.toPay)} w ${p.tariff}. ${diff < 0 ? "Taryfa dynamiczna byłaby tańsza." : "Taryfa stała byłaby tańsza."}`;
  $("r-avg").textContent = `${pln2.format(chosen.avgEnergyPrice * (1 + VAT))}/kWh`;
  const stats = priceStats(prices);
  $("r-market").textContent = `${pln2.format((stats.avg / 1000) * (1 + VAT))}/kWh`;
  $("r-neg").textContent = num.format(stats.negativeHours);

  const rows = [
    { name: `Twoja taryfa stała (${p.tariff})`, toPay: fixed.toPay, current: true },
    ...(bestFix.tariff !== p.tariff ? [{ name: `Najtańsza taryfa stała (${bestFix.tariff})`, toPay: bestFix.toPay }] : []),
    { name: "Dynamiczna, bez zmiany nawyków", toPay: dyn.toPay },
    ...(flex > 0 ? [{ name: `Dynamiczna, ${Math.round(flex * 100)}% zużycia w tanich godzinach`, toPay: dynFlex.toPay }] : []),
  ];
  const min = Math.min(...rows.map((r) => r.toPay));
  $("r-compare").innerHTML = `<thead><tr><th>Wariant</th><th>Rocznie</th><th>Miesięcznie</th><th>Różnica</th></tr></thead><tbody>${rows
    .map((r) => `<tr class="${r.toPay === min ? "best" : ""} ${r.current ? "current" : ""}"><td>${r.name}${r.toPay === min ? ' <span class="pill pill-best">Najtańsza</span>' : ""}</td>
      <td>${pln.format(r.toPay)}</td><td>${pln.format(r.toPay / 12)}</td><td>${r.current ? "–" : `${r.toPay - fixed.toPay < 0 ? "−" : "+"}${pln.format(Math.abs(r.toPay - fixed.toPay))}`}</td></tr>`)
    .join("")}</tbody>`;

  renderCurve(prices, stats);
  renderMonthly(chosen, fixedMonthly({ load, dsoKey: p.dsoKey, tariff: p.tariff, phases: p.phases }), p.tariff);
  syncUrl();
}

function renderCurve(prices, stats) {
  const curve = dailyPriceCurve(prices);
  const toKwh = (v) => (v / 1000) * (1 + VAT); // gross zł/kWh, energy only
  const series = [
    { label: "Zima (paź–mar)", color: "var(--c2)", values: curve.winter.map(toKwh) },
    { label: "Lato (kwi–wrz)", color: "var(--c4)", values: curve.summer.map(toKwh) },
  ];
  const all = series.flatMap((s) => s.values);
  const min = Math.min(0, ...all), max = Math.max(...all) * 1.08;
  const W = 600, H = 240, L = 48, R = 10, T = 10, B = 26;
  const x = (h) => L + (h / 23) * (W - L - R);
  const y = (v) => T + ((max - v) / (max - min || 1)) * (H - T - B);
  const ticks = [];
  for (let v = 0; v <= max; v += 0.2) ticks.push(v);
  const grid = ticks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" class="grid${v === 0 ? " zero" : ""}"/><text x="${L - 6}" y="${y(v) + 4}" class="axis" text-anchor="end">${v.toFixed(1).replace(".", ",")}</text>`).join("");
  const xt = [0, 3, 6, 9, 12, 15, 18, 21].map((h) => `<text x="${x(h)}" y="${H - 8}" class="axis" text-anchor="middle">${h}:00</text>`).join("");
  const lines = series.map((s) => `<polyline fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linejoin="round" points="${s.values.map((v, h) => `${x(h)},${y(v)}`).join(" ")}"/>`).join("");
  $("r-curve").innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Średnia cena energii w poszczególnych godzinach doby, zima i lato">${grid}${xt}${lines}</svg>`;
  $("r-curve-legend").innerHTML = series.map((s) => `<span><i style="background:${s.color}"></i>${s.label}</span>`).join("") + `<span class="hint">zł/kWh brutto, sama energia (bez marży i dystrybucji)</span>`;
  $("r-curve-hint").textContent = `Średnie ceny z okresu ${market.period}. Najdroższa godzina: ${pln2.format(toKwh(stats.max))}/kWh, najtańsza: ${pln2.format(toKwh(stats.min))}/kWh.`;
}

function renderMonthly(dyn, fixedByMonth, tariff) {
  $("r-monthly").innerHTML = `<thead><tr><th>Miesiąc</th><th>Dynamiczna</th><th>${tariff}</th><th>Różnica</th></tr></thead><tbody>${MONTHS
    .map((m, i) => {
      const d = dyn.monthly[i] - fixedByMonth[i];
      return `<tr><td>${m}</td><td>${pln.format(dyn.monthly[i])}</td><td>${pln.format(fixedByMonth[i])}</td><td class="${d < 0 ? "good" : "bad"}">${d < 0 ? "−" : "+"}${pln.format(Math.abs(d))}</td></tr>`;
    })
    .join("")}</tbody>`;
}

// ---------- URL state ----------
const FIELDS = ["annual", "profile", "dso", "tariff", "flex", "cheapHours", "margin", "fee"];
// Only rewrite the address after the visitor changes something: rewriting it on
// page load looks like a redirect to Googlebot, which then skips indexing the page.
let touched = false;
for (const t of ["input", "change"]) document.addEventListener(t, () => { touched = true; }, true);
function syncUrl() {
  if (!touched) return;
  const q = new URLSearchParams();
  for (const f of FIELDS) q.set(f, $(f).value);
  q.set("phases", radio("phases"));
  q.set("negZero", $("negZero").checked ? "1" : "0");
  history.replaceState(null, "", `?${withYear(q)}`);
}
function restore() {
  const q = new URLSearchParams(location.search);
  if (q.has("dso") && DISTRIBUTORS[q.get("dso")]) $("dso").value = q.get("dso");
  fillTariffs();
  for (const f of FIELDS) if (q.has(f) && f !== "dso") $(f).value = q.get(f);
  const ph = q.get("phases") && form.querySelector(`input[name="phases"][value="${q.get("phases")}"]`);
  if (ph) ph.checked = true;
  if (q.has("negZero")) $("negZero").checked = q.get("negZero") !== "0";
}

let timer;
const schedule = () => { clearTimeout(timer); timer = setTimeout(render, 100); };

async function init() {
  $("year-label").textContent = YEAR_LABEL;
  fillDso();
  restore();
  $("dso").addEventListener("change", fillTariffs);
  form.addEventListener("input", schedule);
  form.addEventListener("change", schedule);
  $("share").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(location.href); $("share-msg").textContent = "Skopiowano!"; }
    catch { $("share-msg").textContent = "Skopiuj adres z paska przeglądarki."; }
  });
  try {
    market = await loadPrices();
    $("price-src").textContent = `${market.source}, ${market.period}`;
    render();
  } catch {
    $("r-sub").textContent = "Nie udało się wczytać cen godzinowych. Odśwież stronę.";
  }
}

init();
renderYearSwitch();
