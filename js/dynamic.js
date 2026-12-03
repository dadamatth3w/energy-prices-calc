// Dynamic electricity prices: hourly market prices (RCE from PSE, ~ day-ahead market)
// applied to a household load, compared with fixed URE tariffs.
// Pure functions except loadPrices(), which fetches the static JSON once.

import { computeBill, defaultRates, availableTariffs } from "./calc.js";
import { NATIONAL, VAT, DISTRIBUTORS } from "./data/tariffs-2026.js";
import { splitByZones, calendarAt, HOURS } from "./simulate.js";

let pricesPromise;
/** { source, period, unit: "zł/MWh", prices: number[8760] } */
export function loadPrices() {
  pricesPromise ??= fetch(new URL("./data/prices-hourly.json", import.meta.url)).then((r) => {
    if (!r.ok) throw new Error(`Cannot load prices: ${r.status}`);
    return r.json();
  });
  return pricesPromise;
}

/** Export-weighted market value (zł/MWh) of energy sent to the grid; negative hours count as 0. */
export function weightedPrice(series, prices) {
  let kwh = 0, value = 0;
  for (let i = 0; i < series.length; i++) {
    if (!series[i]) continue;
    kwh += series[i];
    value += series[i] * Math.max(0, prices[i]);
  }
  return kwh ? value / kwh : 0;
}

/**
 * Move a share of each day's consumption into that day's cheapest hours
 * (e.g. EV charging, heat pump with a buffer tank, washing machine).
 */
export function shiftLoad(load, prices, share, cheapHours = 4) {
  if (!share) return load;
  const out = Float64Array.from(load);
  for (let d = 0; d < HOURS / 24; d++) {
    const start = d * 24;
    let moved = 0;
    for (let h = 0; h < 24; h++) {
      const cut = out[start + h] * share;
      out[start + h] -= cut;
      moved += cut;
    }
    const order = [...Array(24).keys()].sort((a, b) => prices[start + a] - prices[start + b]).slice(0, cheapHours);
    for (const h of order) out[start + h] += moved / cheapHours;
  }
  return out;
}

/**
 * Annual bill on a dynamic-price contract.
 * Energy: hourly market price + seller margin + excise. Distribution: the user's
 * distributor tariff group (most dynamic contracts keep G11/G12 distribution).
 */
export function dynamicBill({ load, prices, margin, monthlyFee, negativeToZero, dsoKey, distTariff, phases }) {
  let energyNet = 0;
  const monthlyEnergy = new Array(12).fill(0);
  for (let i = 0; i < load.length; i++) {
    const market = negativeToZero ? Math.max(0, prices[i]) : prices[i];
    const cost = load[i] * (market / 1000 + margin + NATIONAL.excisePerKwh);
    energyNet += cost;
    monthlyEnergy[calendarAt(i).m] += cost * (1 + VAT);
  }
  // Dynamic contracts are not URE tariffs: no regulated subscription fee; the
  // seller's monthly fee covers its fixed charges. Distribution stays as usual.
  const rates = { ...defaultRates(dsoKey, defaultSellerOf(dsoKey), distTariff) };
  rates.energy = rates.energy.map(() => 0);
  rates.subscription = [0, 0];
  rates.tradeFee = monthlyFee;
  const rest = computeBill({ drawn: splitByZones(load, distTariff), rates, phases, prosumer: "none", fed: 0, nmRatio: 0.8, rce: 0, rceCoef: false });
  const energyGross = energyNet * (1 + VAT);
  const kwh = load.reduce((a, b) => a + b, 0);
  return {
    toPay: rest.toPay + energyGross,
    energyGross,
    otherGross: rest.toPay,
    avgEnergyPrice: kwh ? energyNet / kwh : 0, // net zł/kWh incl. margin + excise
    monthly: monthlyEnergy.map((e) => e + rest.toPay / 12),
  };
}

/** Annual bill on a fixed URE tariff for an hourly load. */
export function fixedBill({ load, dsoKey, tariff, phases }) {
  const sellerKey = defaultSellerOf(dsoKey);
  const bill = computeBill({
    drawn: splitByZones(load, tariff), rates: defaultRates(dsoKey, sellerKey, tariff),
    phases, prosumer: "none", fed: 0, nmRatio: 0.8, rce: 0, rceCoef: false,
  });
  return bill;
}

/** Monthly breakdown of a fixed-tariff bill (energy and variable parts by month, fixed parts spread evenly). */
export function fixedMonthly({ load, dsoKey, tariff, phases }) {
  const annual = fixedBill({ load, dsoKey, tariff, phases });
  const kwhByMonth = new Array(12).fill(0);
  for (let i = 0; i < load.length; i++) kwhByMonth[calendarAt(i).m] += load[i];
  const total = kwhByMonth.reduce((a, b) => a + b, 0);
  const fixedPart = (annual.netParts.fixed + annual.netParts.sellerFixed) * (1 + VAT);
  const variablePart = annual.toPay - fixedPart;
  return kwhByMonth.map((k) => fixedPart / 12 + variablePart * (k / total));
}

/** Average price (zł/MWh) per hour of day, for winter (Oct–Mar) and summer (Apr–Sep). */
export function dailyPriceCurve(prices) {
  const sum = { winter: new Array(24).fill(0), summer: new Array(24).fill(0) };
  const cnt = { winter: new Array(24).fill(0), summer: new Array(24).fill(0) };
  for (let i = 0; i < prices.length; i++) {
    const c = calendarAt(i);
    const s = c.m >= 3 && c.m <= 8 ? "summer" : "winter";
    sum[s][c.h] += prices[i];
    cnt[s][c.h]++;
  }
  return { winter: sum.winter.map((v, h) => v / cnt.winter[h]), summer: sum.summer.map((v, h) => v / cnt.summer[h]) };
}

export function priceStats(prices) {
  let min = Infinity, max = -Infinity, sum = 0, negative = 0;
  for (const p of prices) { min = Math.min(min, p); max = Math.max(max, p); sum += p; if (p < 0) negative++; }
  return { min, max, avg: sum / prices.length, negativeHours: negative };
}

/** Cheapest fixed tariff for this load and distributor. */
export function bestFixed({ load, dsoKey, phases }) {
  return availableTariffs(dsoKey, defaultSellerOf(dsoKey))
    .map((t) => ({ tariff: t, toPay: fixedBill({ load, dsoKey, tariff: t, phases }).toPay }))
    .sort((a, b) => a.toPay - b.toPay);
}

function defaultSellerOf(dsoKey) { return DISTRIBUTORS[dsoKey].defaultSeller; }
