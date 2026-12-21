// Pure calculation engine. No DOM access, so it can be tested in isolation.
// All amounts are annual unless stated otherwise. Internally everything is net;
// VAT is applied to the totals, which is how Polish bills are computed.

import { VAT, NATIONAL, DISTRIBUTORS, SELLERS, PROFILES, SOLAR_ZONE_SHARE, TARIFFS, BUSINESS } from "./data/tariffs.js";

const net = (value, isGross) => (isGross ? value / (1 + VAT) : value);
const sum = (arr) => arr.reduce((a, b) => a + b, 0);
const round2 = (x) => Math.round(x * 100) / 100;

export function capacityFeeMonthly(annualKwh, national = NATIONAL) {
  return national.capacityFeeBands.find((b) => annualKwh <= b.upTo).fee;
}

const CURRENT = { NATIONAL, DISTRIBUTORS, SELLERS };

/** Tariffs available for a distributor, filtered to those its seller also prices. */
export function availableTariffs(dsoKey, sellerKey) {
  const dso = DISTRIBUTORS[dsoKey];
  const seller = SELLERS[sellerKey ?? dso.defaultSeller];
  return Object.keys(dso.tariffs).filter((t) => seller.prices[t]);
}

/**
 * Default rates (net) for a distributor + seller + tariff, ready to be overridden by the user.
 * Pass another year's data (from loadYear) as `d` to get that year's rates; null if it lacks the tariff.
 */
export function defaultRates(dsoKey, sellerKey, tariff, d = CURRENT) {
  const dso = d.DISTRIBUTORS[dsoKey];
  const seller = d.SELLERS[sellerKey];
  const dt = dso?.tariffs[tariff];
  if (!dt || !seller?.prices[tariff]) return null;
  const excise = seller.exciseIncluded ? 0 : d.NATIONAL.excisePerKwh;
  return {
    energy: seller.prices[tariff].map((p) => p + excise), // incl. excise
    distVariable: dt.variable.map((v) => net(v, dso.vat)),
    quality: net(dso.quality, dso.vat),
    fixed1: net(dt.fixed1, dso.vat),
    fixed3: net(dt.fixed3, dso.vat),
    subscription: seller.subscription.slice(), // [regular, prosumer]
    tradeFee: seller.tradeFee,
  };
}

/** Split a total across zones by shares, returning kWh per zone. */
export function splitByShares(total, shares) {
  return shares.map((s) => total * s);
}

/**
 * Compute an annual bill.
 * @param {object} p
 * @param {number[]} p.drawn        kWh drawn from grid per zone (pobór)
 * @param {object}   p.rates        from defaultRates(), possibly edited
 * @param {1|3}      p.phases
 * @param {"none"|"netbilling"|"netmetering"} p.prosumer
 * @param {number}   p.fed          kWh sent to grid (oddanie)
 * @param {number}   p.nmRatio      net-metering ratio (0.8 or 0.7)
 * @param {number}   p.rce          average market price for net-billing, zł/MWh
 * @param {boolean}  p.rceCoef      apply the 1.23 coefficient to the deposit
 * @param {object}   [p.national]   national charges of another year (default: this page's year)
 */
export function computeBill(p) {
  const zones = p.drawn.length;
  const drawnTotal = sum(p.drawn);
  const isProsumer = p.prosumer !== "none";

  // Net-metering: a share of fed energy offsets drawn energy, free of energy and
  // volume-based distribution charges. Offset is spread proportionally across zones.
  let billable = p.drawn.slice();
  let offsetKwh = 0;
  if (p.prosumer === "netmetering" && drawnTotal > 0) {
    offsetKwh = Math.min(p.fed * p.nmRatio, drawnTotal);
    billable = p.drawn.map((d) => d - offsetKwh * (d / drawnTotal));
  }
  const billableTotal = sum(billable);

  const r = p.rates;
  const nat = p.national ?? NATIONAL;
  const energy = sum(billable.map((kwh, i) => kwh * r.energy[i]));
  const networkVariable = sum(billable.map((kwh, i) => kwh * r.distVariable[i]));
  const quality = billableTotal * r.quality;
  const oze = billableTotal * nat.ozePerKwh;
  const cogeneration = billableTotal * nat.cogenerationPerKwh;
  const networkFixed = 12 * (p.phases === 3 ? r.fixed3 : r.fixed1);
  const capacity = 12 * capacityFeeMonthly(drawnTotal, nat);
  const subscription = 12 * r.subscription[isProsumer ? 1 : 0];
  const tradeFee = 12 * r.tradeFee;

  const netParts = {
    energy,
    networkVariable,
    otherVariable: quality + oze + cogeneration,
    fixed: networkFixed + capacity,
    sellerFixed: subscription + tradeFee,
  };
  const totalNet = sum(Object.values(netParts));
  const totalGross = totalNet * (1 + VAT);
  const gross = Object.fromEntries(Object.entries(netParts).map(([k, v]) => [k, v * (1 + VAT)]));

  // Net-billing: fed energy earns a PLN deposit that can only pay for the energy
  // part of the bill (not distribution). Unused deposit carries over for 12 months.
  let deposit = 0, depositUsed = 0;
  if (p.prosumer === "netbilling") {
    deposit = (p.fed * p.rce) / 1000 * (p.rceCoef ? 1.23 : 1);
    depositUsed = Math.min(deposit, gross.energy);
  }

  const toPay = totalGross - depositUsed;
  return {
    zones, drawnTotal, billableTotal, offsetKwh,
    netParts, gross, totalNet, totalGross,
    deposit, depositUsed, depositLeft: deposit - depositUsed,
    toPay, monthly: toPay / 12,
    effectivePerKwh: drawnTotal > 0 ? toPay / drawnTotal : 0,
    detail: { energy, networkVariable, quality, oze, cogeneration, networkFixed, capacity, subscription, tradeFee },
  };
}

/** Same household without solar: self-consumed energy would be drawn from the grid. */
export function computeWithoutSolar(p, tariff, selfConsumed) {
  const extra = splitByShares(selfConsumed, SOLAR_ZONE_SHARE[tariff]);
  return computeBill({
    ...p,
    drawn: p.drawn.map((d, i) => d + (extra[i] ?? 0)),
    prosumer: "none",
    fed: 0,
  });
}

/**
 * Price the same household on every tariff the distributor + seller offer.
 * The user's own zone split is used for their current tariff; other tariffs
 * use the selected consumption profile.
 */
export function compareTariffs({ dsoKey, sellerKey, currentTariff, drawn, profileKey, base, rateOverrides }) {
  const total = sum(drawn);
  return availableTariffs(dsoKey, sellerKey)
    .map((t) => {
      const isCurrent = t === currentTariff;
      const rates = isCurrent && rateOverrides ? rateOverrides : defaultRates(dsoKey, sellerKey, t);
      const zonesDrawn = isCurrent ? drawn : splitByShares(total, PROFILES[profileKey].split[t]);
      const bill = computeBill({ ...base, drawn: zonesDrawn, rates });
      return { tariff: t, name: TARIFFS[t].name, isCurrent, toPay: bill.toPay, monthly: bill.monthly };
    })
    .sort((a, b) => a.toPay - b.toPay);
}

// ---------------------------------------------------------------- business (C11/C12a/C12b)

export const BUSINESS_TARIFFS = Object.keys(BUSINESS.tariffs);

/**
 * Annual business bill, all amounts NET (firms deduct VAT); gross given for reference.
 * @param {object} p
 * @param {string} p.dsoKey
 * @param {string} p.tariff        C11 | C12a | C12b
 * @param {number[]} p.drawn       kWh per zone
 * @param {number} p.capacityKwh   kWh used on working days 07:00–22:00 (capacity fee base)
 * @param {number} p.kw            contracted capacity (moc umowna)
 * @param {number[]} p.energyPrices net zł/kWh per zone, incl. excise (as in business offers)
 * @param {number} p.tradeFee      seller's monthly fee, net
 * @param {number} p.coefficient   capacity fee coefficient (1 up to 16 kW)
 */
export function computeBusinessBill(p) {
  const dso = DISTRIBUTORS[p.dsoKey];
  const rates = BUSINESS.distributors[p.dsoKey].tariffs[p.tariff];
  const total = sum(p.drawn);
  const quality = businessQuality(p.dsoKey, p.kw);
  const parts = {
    energy: sum(p.drawn.map((kwh, i) => kwh * p.energyPrices[i])),
    networkVariable: sum(p.drawn.map((kwh, i) => kwh * rates.variable[i])),
    otherVariable: total * (quality + NATIONAL.ozePerKwh + NATIONAL.cogenerationPerKwh),
    fixed: 12 * rates.fixedPerKw * p.kw,
    capacity: p.capacityKwh * BUSINESS.capacityFeePerKwh * p.coefficient,
    sellerFixed: 12 * p.tradeFee,
  };
  const totalNet = sum(Object.values(parts));
  return {
    parts, totalNet, totalGross: totalNet * (1 + VAT),
    monthlyNet: totalNet / 12,
    perKwhNet: total ? totalNet / total : 0,
  };
}

/**
 * Quality rate for a business, net zł/kWh. Above 16 kW of contracted capacity some years
 * (2027) have a different rate that depends on PSE time zones; we use its medium-price zone.
 */
export function businessQuality(dsoKey, kw) {
  const dso = DISTRIBUTORS[dsoKey];
  return kw > 16 && BUSINESS.qualityAbove16kW ? BUSINESS.qualityAbove16kW : net(dso.quality, dso.vat);
}

/** Energy prices for a tariff: per-zone prices if given for a 2-zone tariff, else one price for all zones. */
export function businessEnergyPrices(tariff, single, zonePrices) {
  const zones = BUSINESS.tariffs[tariff].zones.length;
  return zones > 1 && zonePrices ? zonePrices.slice(0, zones) : new Array(zones).fill(single);
}

export { round2 };
