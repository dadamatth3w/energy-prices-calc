import { DISTRIBUTORS, SELLERS, TARIFFS, PROFILES, YEAR_LABEL, YEAR, OTHER_YEAR, loadYear, withYear, renderYearSwitch } from "./data/tariffs.js";
import { availableTariffs, defaultRates, computeBill, computeWithoutSolar, compareTariffs, splitByShares } from "./calc.js";
import { renderMeter } from "./meter.js";

const $ = (id) => document.getElementById(id);
const form = $("form");
const pln = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", maximumFractionDigits: 0 });
const pln2 = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 0 });
const rateFmt = (x) => (Math.round(x * 10000) / 10000).toString();

const CUSTOM = "custom";
let rates = null;          // current (possibly user-edited) net rates
let ratesEdited = false;

// ---------- helpers ----------
const radio = (name) => form.querySelector(`input[name="${name}"]:checked`).value;
const setRadio = (name, value) => {
  const el = form.querySelector(`input[name="${name}"][value="${value}"]`);
  if (el) el.checked = true;
};
const numVal = (el) => Math.max(0, parseFloat(String(el.value).replace(",", ".")) || 0);
const option = (value, label) => Object.assign(document.createElement("option"), { value, textContent: label });

function sellerKey() {
  const v = $("seller").value;
  return v === CUSTOM ? DISTRIBUTORS[$("dso").value].defaultSeller : v;
}

// ---------- building selects & fields ----------
function fillDso() {
  for (const [key, d] of Object.entries(DISTRIBUTORS)) $("dso").append(option(key, d.name));
  for (const [key, p] of Object.entries(PROFILES)) $("profile").append(option(key, p.label));
}

function fillSellers() {
  const dso = DISTRIBUTORS[$("dso").value];
  const prev = $("seller").value;
  $("seller").replaceChildren(
    option(dso.defaultSeller, SELLERS[dso.defaultSeller].name),
    option(CUSTOM, "Inny sprzedawca / oferta wolnorynkowa (wpisz ceny)"),
  );
  if (prev === CUSTOM) $("seller").value = CUSTOM;
  $("dso-region").textContent = dso.region;
}

function fillTariffs() {
  const prev = $("tariff").value;
  const list = availableTariffs($("dso").value, sellerKey());
  $("tariff").replaceChildren(...list.map((t) => option(t, TARIFFS[t].name)));
  $("tariff").value = list.includes(prev) ? prev : list.includes("G11") ? "G11" : list[0];
}

function buildZoneInputs(keepValues) {
  const t = $("tariff").value;
  const zones = TARIFFS[t].zones;
  const old = keepValues ? [...$("zones-inputs").querySelectorAll("input")].map((i) => i.value) : [];
  const total = numVal($("total")) || 2500;
  const shares = PROFILES[$("profile").value].split[t];
  $("zones-inputs").replaceChildren(
    ...zones.map((z, i) => {
      const label = document.createElement("label");
      label.className = "field";
      const value = old.length === zones.length ? old[i] : Math.round(total * shares[i]);
      label.innerHTML = `<span>${zones.length > 1 ? `Strefa ${i + 1}: ${z}` : "Pobór z sieci"} [kWh]</span>
        <input type="number" min="0" step="1" inputmode="numeric" data-zone="${i}" value="${value}">`;
      return label;
    }),
  );
}

function rateRow(key, label, value, unit, idx) {
  const id = `rate-${key}${idx ?? ""}`;
  return `<label class="rate"><span>${label}</span>
    <input id="${id}" type="number" step="0.0001" min="0" data-key="${key}" ${idx !== undefined ? `data-idx="${idx}"` : ""} value="${rateFmt(value)}">
    <em>${unit}</em></label>`;
}

function buildRateFields() {
  const t = $("tariff").value;
  const zones = TARIFFS[t].zones;
  const z = (i) => (zones.length > 1 ? ` – ${zones[i].toLowerCase()}` : "");
  const html = [
    `<h3>Sprzedaż energii</h3>`,
    ...rates.energy.map((v, i) => rateRow("energy", `Energia czynna${z(i)}`, v, "zł/kWh", i)),
    rateRow("subscription", "Opłata abonamentowa", rates.subscription[0], "zł/mc", 0),
    rateRow("subscription", "Opłata abonamentowa (prosument)", rates.subscription[1], "zł/mc", 1),
    rateRow("tradeFee", "Opłata handlowa", rates.tradeFee, "zł/mc"),
    `<h3>Dystrybucja</h3>`,
    ...rates.distVariable.map((v, i) => rateRow("distVariable", `Opłata sieciowa zmienna${z(i)}`, v, "zł/kWh", i)),
    rateRow("quality", "Opłata jakościowa", rates.quality, "zł/kWh"),
    rateRow("fixed1", "Opłata sieciowa stała (1-faz.)", rates.fixed1, "zł/mc"),
    rateRow("fixed3", "Opłata sieciowa stała (3-faz.)", rates.fixed3, "zł/mc"),
  ];
  $("rates-fields").innerHTML = html.join("");
  const dso = DISTRIBUTORS[$("dso").value];
  const seller = SELLERS[sellerKey()];
  $("rates-source").textContent = `Źródła: ${dso.source}. ${seller.source}. Opłata OZE, kogeneracyjna i mocowa: stawki krajowe na 2026.`;
}

function loadDefaultRates() {
  rates = defaultRates($("dso").value, sellerKey(), $("tariff").value);
  ratesEdited = false;
  buildRateFields();
}

function readRateFields() {
  for (const input of $("rates-fields").querySelectorAll("input")) {
    const { key, idx } = input.dataset;
    const v = numVal(input);
    if (idx !== undefined) rates[key][+idx] = v;
    else rates[key] = v;
  }
}

// ---------- state ----------
function readInputs() {
  const months = +$("months").value;
  const scale = 12 / months;
  const t = $("tariff").value;
  const profile = $("profile").value;
  let drawn;
  if (radio("mode") === "zones") {
    drawn = [...$("zones-inputs").querySelectorAll("input")].map((i) => numVal(i) * scale);
  } else {
    drawn = splitByShares(numVal($("total")) * scale, PROFILES[profile].split[t]);
  }
  return {
    dsoKey: $("dso").value,
    sellerKey: sellerKey(),
    tariff: t,
    profile,
    drawn,
    base: {
      phases: +radio("phases"),
      prosumer: radio("prosumer"),
      fed: numVal($("fed")) * scale,
      nmRatio: +$("nmRatio").value,
      rce: numVal($("rce")),
      rceCoef: $("rceCoef").checked,
    },
    selfConsumed: numVal($("self")) * scale,
  };
}

// ---------- rendering ----------
const PARTS = [
  { key: "energy", label: "Energia (sprzedaż)", color: "var(--c1)" },
  { key: "networkVariable", label: "Dystrybucja zmienna", color: "var(--c2)" },
  { key: "otherVariable", label: "Opłaty: jakościowa, OZE, kogeneracyjna", color: "var(--c3)" },
  { key: "fixed", label: "Opłaty stałe: sieciowa i mocowa", color: "var(--c4)" },
  { key: "sellerFixed", label: "Abonament i opłata handlowa", color: "var(--c5)" },
];

function render() {
  const s = readInputs();
  readRateFields();
  const bill = computeBill({ ...s.base, drawn: s.drawn, rates });

  renderMeter($("r-monthly"), bill.monthly, { unit: "zł / mies.", label: "Do zapłaty miesięcznie: " });
  $("r-annual").textContent = pln.format(bill.toPay);
  $("r-perkwh").textContent = bill.drawnTotal ? `${pln2.format(bill.effectivePerKwh)}` : "–";
  $("r-kwh").textContent = `${num.format(bill.drawnTotal)} kWh`;

  // Breakdown bar + table (gross)
  const totalGross = bill.totalGross || 1;
  $("r-bar").innerHTML = PARTS.map((p) => {
    const pct = (bill.gross[p.key] / totalGross) * 100;
    return pct > 0.3 ? `<span style="width:${pct}%;background:${p.color}" title="${p.label}: ${pct.toFixed(0)}%"></span>` : "";
  }).join("");
  const rows = PARTS.map((p) => `<tr><td><i style="background:${p.color}"></i>${p.label}</td><td>${pln.format(bill.gross[p.key])}</td><td>${((bill.gross[p.key] / totalGross) * 100).toFixed(0)}%</td></tr>`);
  rows.push(`<tr class="sum"><td>Razem brutto</td><td>${pln.format(bill.totalGross)}</td><td></td></tr>`);
  if (bill.depositUsed > 0) {
    rows.push(`<tr class="minus"><td>Pokryte z depozytu prosumenckiego</td><td>−${pln.format(bill.depositUsed)}</td><td></td></tr>`);
    rows.push(`<tr class="sum"><td>Do zapłaty</td><td>${pln.format(bill.toPay)}</td><td></td></tr>`);
  }
  $("r-table").innerHTML = `<tbody>${rows.join("")}</tbody>`;

  renderYearDiff(s, bill);
  renderPv(s, bill);
  renderCompare(s);
  syncUrl();
}

// Same household on the other year's tariffs (2027 vs 2026). Hidden when the visitor edited rates
// or the other year has no such tariff. The other year's data loads in the background.
let otherYear = null;
loadYear(OTHER_YEAR).then((d) => { otherYear = d; render(); }).catch(() => {});
function renderYearDiff(s, bill) {
  const el = $("r-vs");
  const r = otherYear && !ratesEdited && $("seller").value !== CUSTOM ? defaultRates(s.dsoKey, s.sellerKey, s.tariff, otherYear) : null;
  el.hidden = !r || !bill.drawnTotal;
  if (el.hidden) return;
  const other = computeBill({ ...s.base, drawn: s.drawn, rates: r, national: otherYear.NATIONAL });
  // Positive = this year is more expensive than the year it is compared with.
  const diff = bill.toPay - other.toPay;
  const later = YEAR > OTHER_YEAR;
  const change = later ? diff : -diff; // change from the earlier year to the later one
  const pct = Math.abs(change) / (later ? other.toPay : bill.toPay) * 100;
  const what = Math.abs(change) < 1 ? "bez zmian"
    : `${change < 0 ? "taniej" : "drożej"} o ${pln.format(Math.abs(change))} rocznie (${pct.toFixed(1).replace(".", ",")}%)`;
  el.innerHTML = later
    ? `W porównaniu z ${OTHER_YEAR} r.: <b>${what}</b>`
    : `W ${OTHER_YEAR} r. ten sam rachunek: <b>${what}</b>`;
}

function renderPv(s, bill) {
  const isPv = s.base.prosumer !== "none";
  $("pv-card").hidden = !isPv;
  $("pv-promo").hidden = isPv;
  if (!isPv) return;
  const items = [];
  if (s.base.prosumer === "netbilling") {
    items.push(["Wartość depozytu za rok", pln.format(bill.deposit)]);
    items.push(["Wykorzystane na energię", pln.format(bill.depositUsed)]);
    items.push([bill.depositLeft > 0 ? "Niewykorzystany depozyt" : "Energia nie pokryta depozytem",
      bill.depositLeft > 0 ? pln.format(bill.depositLeft) : pln.format(bill.gross.energy - bill.depositUsed)]);
  } else {
    items.push(["Energia odebrana w ramach opustu", `${num.format(bill.offsetKwh)} kWh`]);
    items.push(["Energia płatna (po opuście)", `${num.format(bill.billableTotal)} kWh`]);
    const unused = s.base.fed * s.base.nmRatio - bill.offsetKwh;
    if (unused > 1) items.push(["Niewykorzystana nadwyżka", `${num.format(unused)} kWh`]);
  }
  let saving = "";
  if (s.selfConsumed > 0 || s.base.fed > 0) {
    const without = computeWithoutSolar({ ...s.base, drawn: s.drawn, rates }, s.tariff, s.selfConsumed);
    const diff = without.toPay - bill.toPay;
    saving = `<div class="saving"><span>Bez fotowoltaiki rachunek wyniósłby około <b>${pln.format(without.toPay)}</b> rocznie.</span>
      <span class="saving-val">Oszczędzasz ~${pln.format(diff)} / rok</span></div>`;
  }
  $("pv-body").innerHTML = `<dl class="kv">${items.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>${saving}`;
}

function renderCompare(s) {
  const results = compareTariffs({
    dsoKey: s.dsoKey, sellerKey: s.sellerKey, currentTariff: s.tariff, drawn: s.drawn,
    profileKey: s.profile, base: s.base, rateOverrides: ratesEdited ? rates : null,
  });
  const best = results[0];
  const current = results.find((r) => r.isCurrent);
  $("compare-hint").textContent = `Dla innych taryf zużycie podzieliliśmy według profilu „${PROFILES[s.profile].label.toLowerCase()}”. Ceny: ${SELLERS[s.sellerKey].name}.`;
  $("r-compare").innerHTML = `<thead><tr><th>Taryfa</th><th>Rocznie</th><th>Różnica</th></tr></thead><tbody>${results
    .map((r) => {
      const diff = r.toPay - current.toPay;
      const cls = [r === best ? "best" : "", r.isCurrent ? "current" : ""].join(" ");
      const tag = r.isCurrent ? ' <span class="pill">Twoja</span>' : r === best ? ' <span class="pill pill-best">Najtańsza</span>' : "";
      return `<tr class="${cls}"><td>${r.name}${tag}</td><td>${pln.format(r.toPay)}</td><td>${r.isCurrent ? "–" : (diff > 0 ? "+" : "−") + pln.format(Math.abs(diff))}</td></tr>`;
    })
    .join("")}</tbody>`;
}

function syncProsumerFields() {
  const p = radio("prosumer");
  $("pv-fields").hidden = p === "none";
  $("nb-fields").hidden = p !== "netbilling";
  $("nm-fields").hidden = p !== "netmetering";
}

function syncMode() {
  const zones = radio("mode") === "zones";
  $("zones-inputs").hidden = !zones;
  $("total-input").hidden = zones;
}

// ---------- URL state (shareable links) ----------
const URL_FIELDS = ["dso", "seller", "tariff", "profile", "months", "total", "fed", "self", "nmRatio", "rce"];
// Only rewrite the address after the visitor changes something: rewriting it on
// page load looks like a redirect to Googlebot, which then skips indexing the page.
let touched = false;
for (const t of ["input", "change"]) document.addEventListener(t, () => { touched = true; }, true);
function syncUrl() {
  if (!touched) return;
  const q = new URLSearchParams();
  for (const f of URL_FIELDS) q.set(f, $(f).value);
  for (const r of ["phases", "mode", "prosumer"]) q.set(r, radio(r));
  q.set("rceCoef", $("rceCoef").checked ? "1" : "0");
  q.set("z", [...$("zones-inputs").querySelectorAll("input")].map((i) => i.value).join("-"));
  if (ratesEdited) q.set("r", JSON.stringify(rates));
  history.replaceState(null, "", `?${withYear(q)}`);
}

function restoreFromUrl() {
  const q = new URLSearchParams(location.search);
  if (!q.has("dso") || !DISTRIBUTORS[q.get("dso")]) return null;
  $("dso").value = q.get("dso");
  fillSellers();
  if (q.get("seller") === CUSTOM) $("seller").value = CUSTOM;
  fillTariffs();
  if ([...$("tariff").options].some((o) => o.value === q.get("tariff"))) $("tariff").value = q.get("tariff");
  for (const f of ["profile", "months", "total", "fed", "self", "nmRatio", "rce"]) if (q.has(f)) $(f).value = q.get(f);
  for (const r of ["phases", "mode", "prosumer"]) if (q.has(r)) setRadio(r, q.get(r));
  $("rceCoef").checked = q.get("rceCoef") !== "0";
  return q;
}

// ---------- events ----------
function updateNotes() {
  $("tariff-desc").textContent = TARIFFS[$("tariff").value].desc;
  const seller = SELLERS[sellerKey()];
  $("seller-note").textContent = $("seller").value === CUSTOM
    ? "Wpisz ceny ze swojej umowy w sekcji „Ceny i stawki”. Na start wstawiliśmy ceny z taryfy URE."
    : seller.incomplete ? "Uwaga: część cen tego sprzedawcy trzeba sprawdzić w umowie (sekcja „Ceny i stawki”)." : "";
  if ($("seller").value === CUSTOM || seller.incomplete) $("rates-box").open = true;
}

function onStructureChange(level) {
  if (level === "dso") fillSellers();
  if (level === "dso" || level === "seller") fillTariffs();
  updateNotes();
  buildZoneInputs(false);
  loadDefaultRates();
  render();
}

function init() {
  $("year-label").textContent = YEAR_LABEL;
  fillDso();
  const q = restoreFromUrl();
  if (!q) { fillSellers(); fillTariffs(); }
  updateNotes();
  buildZoneInputs(false);
  if (q?.get("z")) {
    const vals = q.get("z").split("-");
    const inputs = $("zones-inputs").querySelectorAll("input");
    if (vals.length === inputs.length) inputs.forEach((el, i) => (el.value = vals[i]));
  }
  loadDefaultRates();
  if (q?.get("r")) {
    try {
      const r = JSON.parse(q.get("r"));
      if (r.energy?.length === rates.energy.length) { rates = r; ratesEdited = true; buildRateFields(); }
    } catch { /* ignore malformed link */ }
  }
  syncProsumerFields();
  syncMode();

  $("dso").addEventListener("change", () => onStructureChange("dso"));
  $("seller").addEventListener("change", () => onStructureChange("seller"));
  $("tariff").addEventListener("change", () => onStructureChange("tariff"));
  $("profile").addEventListener("change", () => { if (radio("mode") === "profile") buildZoneInputs(false); render(); });
  $("rates-fields").addEventListener("input", () => { ratesEdited = true; render(); });
  $("reset-rates").addEventListener("click", () => { loadDefaultRates(); render(); });
  form.addEventListener("change", (e) => {
    if (e.target.name === "prosumer") syncProsumerFields();
    if (e.target.name === "mode") syncMode();
  });
  form.addEventListener("input", (e) => { if (!e.target.closest("#rates-fields")) render(); });
  form.addEventListener("change", () => render());
  $("share").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(location.href); $("share-msg").textContent = "Skopiowano!"; }
    catch { $("share-msg").textContent = "Skopiuj adres z paska przeglądarki."; }
  });

  render();
}

init();
renderYearSwitch();
