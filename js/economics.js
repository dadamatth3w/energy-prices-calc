// Turns simulation results into bills, investment payback and recommendations.
// New installations are always settled in net-billing (net-metering closed in 2022).

import { pvProfile, loadProfile, simulate } from "./simulate.js";
import { computeBill, defaultRates, availableTariffs } from "./calc.js";
import { weightedPrice } from "./dynamic.js";

export const DEFAULTS = {
  yieldSouth: 1000,       // kWh per kWp per year, south-facing, Poland
  yieldEW: 900,
  costPerKwp: 3800,       // zł gross, installed, small residential (estimate)
  costPerBatteryKwh: 2500,// zł gross, installed (estimate)
  batteryEfficiency: 0.9,
  priceGrowth: 0.03,      // yearly electricity price growth
  degradation: 0.005,     // yearly PV output loss
  horizon: 25,            // years
  batteryLife: 15,        // years; after that the battery's extra savings stop
};

/**
 * Value of exported energy (zł/MWh). With hourly prices: weighted by when this
 * household actually exports (midday summer hours are cheap). Otherwise the manual average.
 */
export function exportValue(sim, { prices, rce }) {
  return prices ? weightedPrice(sim.exportByHour, prices) : rce;
}

function billFor(sim, { dsoKey, sellerKey, tariff, phases, rce, rceCoef, prices }, withPv) {
  rce = withPv ? exportValue(sim, { prices, rce }) : rce;
  return computeBill({
    drawn: sim.importByZone[tariff],
    rates: defaultRates(dsoKey, sellerKey, tariff),
    phases,
    prosumer: withPv ? "netbilling" : "none",
    fed: withPv ? sim.exported : 0,
    nmRatio: 0.8,
    rce,
    rceCoef,
  });
}

/**
 * Year-by-year cumulative cash flow; returns payback year (fractional) or null.
 * firstYearSaving may be a function (year) => first-year-equivalent saving, used
 * when the saving changes over time (e.g. the battery reaching end of life).
 */
export function cashflow(investment, firstYearSaving, { priceGrowth, degradation, horizon }) {
  const base = typeof firstYearSaving === "function" ? firstYearSaving : () => firstYearSaving;
  const points = [-investment];
  let cumulative = -investment, payback = null;
  for (let y = 1; y <= horizon; y++) {
    const saving = base(y) * Math.pow(1 + priceGrowth, y - 1) * Math.pow(1 - degradation, y - 1);
    const prev = cumulative;
    cumulative += saving;
    if (payback === null && cumulative >= 0 && saving > 0) payback = y - 1 + -prev / saving;
    points.push(cumulative);
  }
  return { points, payback, total: cumulative };
}

/**
 * Full analysis for one household.
 * p: { annualKwh, profile, kwp, orientation, battery, dsoKey, sellerKey, tariff, phases,
 *      rce, rceCoef, costPerKwp, costPerBatteryKwh, subsidy, priceGrowth, degradation, horizon }
 */
export function analyse(p) {
  const opts = { ...DEFAULTS, ...p };
  const yieldPerKwp = opts.orientation === "ew" ? opts.yieldEW : opts.yieldSouth;
  const load = loadProfile({ annualKwh: opts.annualKwh, profile: opts.profile });
  const pv = pvProfile({ kwp: opts.kwp, yieldPerKwp, orientation: opts.orientation });
  const batt = (capacity) => ({ capacity, efficiency: opts.batteryEfficiency });

  const simNone = simulate(load, null, batt(0));
  const simPv = simulate(load, pv, batt(0));
  const simBat = simulate(load, pv, batt(opts.battery));

  const ctx = { ...opts };
  const billNone = billFor(simNone, ctx, false);
  const billPv = billFor(simPv, ctx, true);
  const billBat = billFor(simBat, ctx, true);

  const costPv = opts.kwp * opts.costPerKwp;
  const costBat = opts.battery * opts.costPerBatteryKwh;
  const subsidy = opts.subsidy || 0;

  const scenario = (sim, bill, investment, savingByYear) => {
    const saving = billNone.toPay - bill.toPay;
    return { sim, bill, investment, saving, rce: exportValue(sim, ctx), ...cashflow(investment, savingByYear ?? saving, opts) };
  };

  const pvOnly = scenario(simPv, billPv, Math.max(0, costPv - subsidy));
  // After its lifetime the battery stops adding savings (no replacement assumed).
  const savingPv = billNone.toPay - billPv.toPay, savingBat = billNone.toPay - billBat.toPay;
  const withBattery = scenario(simBat, billBat, Math.max(0, costPv + costBat - subsidy),
    (y) => (y <= opts.batteryLife ? savingBat : savingPv));

  // Battery sizes: what does each extra kWh of storage earn?
  const batterySweep = [0, 5, 10, 15, 20].map((cap) => {
    const sim = cap === 0 ? simPv : cap === opts.battery ? simBat : simulate(load, pv, batt(cap));
    const bill = billFor(sim, ctx, true);
    const extraSaving = billPv.toPay - bill.toPay;
    const extraCost = cap * opts.costPerBatteryKwh;
    return {
      capacity: cap,
      toPay: bill.toPay,
      autarky: sim.autarky,
      extraSaving,
      batteryPayback: cap && extraSaving > 0 ? extraCost / extraSaving : null,
    };
  });

  // Which tariff is cheapest once solar + battery change when you draw from the grid?
  const tariffs = availableTariffs(opts.dsoKey, opts.sellerKey)
    .map((t) => ({
      tariff: t,
      isCurrent: t === opts.tariff,
      without: billFor(simNone, { ...ctx, tariff: t }, false).toPay,
      withPv: billFor(simBat, { ...ctx, tariff: t }, true).toPay,
    }))
    .sort((a, b) => a.withPv - b.withPv);

  return { billNone, pvOnly, withBattery, batterySweep, tariffs, yieldPerKwp, simNone };
}

/** Suggested PV size: roughly covers annual consumption (net-billing favours not oversizing). */
export function suggestKwp(annualKwh, yieldPerKwp) {
  return Math.max(2, Math.round((annualKwh / yieldPerKwp) * 2) / 2);
}
