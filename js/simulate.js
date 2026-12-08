// Hourly (8760 h) simulation of a household with solar panels and an optional battery.
// Pure module, no DOM. The weather/consumption model is deliberately simple and
// deterministic (seeded), so results are stable and explainable:
//  - PV: monthly yield shares typical for Poland, a sine-shaped day between
//    sunrise and sunset, and day-to-day cloudiness from a seeded random sequence.
//  - Load: hourly shape per profile, weekday/weekend, seasonal factor.
//  - Battery: charges only from PV surplus, discharges to cover the home's load.

const DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
// Share of annual PV yield per month, Poland, south-facing (normalised below).
const PV_MONTH_SHARE = [2.5, 4.5, 8, 11.5, 13, 13, 13.5, 12, 9, 6, 3, 2];
// East-west arrays: flatter day, slightly less in winter.
const PV_MONTH_SHARE_EW = [2.2, 4.2, 7.8, 11.6, 13.3, 13.4, 13.8, 12.2, 8.9, 5.8, 2.7, 1.8];

const FIRST_WEEKDAY = 4; // 1 Jan 2027 is a Friday (0 = Monday)

// Hourly load shapes (relative), index = hour of day.
const SHAPES = {
  standard: {
    weekday: [.45, .4, .38, .37, .38, .45, .8, 1.1, .9, .6, .55, .55, .6, .6, .6, .7, .95, 1.25, 1.45, 1.5, 1.45, 1.25, .95, .65],
    weekend: [.5, .45, .4, .38, .38, .42, .55, .8, 1.1, 1.2, 1.15, 1.15, 1.25, 1.15, 1.0, .95, 1.05, 1.25, 1.4, 1.45, 1.4, 1.2, .95, .65],
    season: 0.25, // winter months use up to 25% more
  },
  homeDay: {
    weekday: [.45, .4, .38, .37, .38, .45, .75, 1.0, 1.0, 1.0, 1.0, 1.05, 1.2, 1.15, 1.0, .95, 1.05, 1.25, 1.4, 1.45, 1.35, 1.15, .9, .6],
    weekend: [.5, .45, .4, .38, .38, .42, .55, .8, 1.1, 1.2, 1.15, 1.15, 1.25, 1.15, 1.0, .95, 1.05, 1.25, 1.4, 1.45, 1.4, 1.2, .95, .65],
    season: 0.25,
  },
  heatPump: {
    weekday: [.9, .85, .85, .85, .9, 1.0, 1.15, 1.2, 1.05, .95, .9, .9, .9, .9, .9, .95, 1.05, 1.15, 1.2, 1.2, 1.15, 1.05, .95, .9],
    weekend: [.9, .85, .85, .85, .9, .95, 1.05, 1.15, 1.15, 1.05, 1.0, 1.0, 1.0, .95, .95, .95, 1.05, 1.15, 1.2, 1.2, 1.15, 1.05, .95, .9],
    season: 2.2, // heating: winter months dominate
  },
  evNight: {
    weekday: [1.6, 1.6, 1.5, 1.3, 1.0, .5, .7, .9, .7, .5, .45, .45, .5, .5, .5, .6, .8, 1.0, 1.15, 1.2, 1.15, 1.0, 1.3, 1.6],
    weekend: [1.3, 1.3, 1.2, 1.0, .8, .45, .5, .7, .9, 1.0, 1.0, 1.0, 1.05, 1.0, .9, .85, .9, 1.05, 1.15, 1.2, 1.15, 1.0, 1.1, 1.3],
    season: 0.3,
  },
  // ---- business profiles (C tariffs)
  office: { // biuro, pn–pt ok. 8–17
    weekday: [.2, .2, .2, .2, .2, .22, .35, .7, 1.0, 1.0, 1.0, 1.0, .95, 1.0, 1.0, 1.0, .9, .55, .3, .25, .22, .2, .2, .2],
    weekend: [.2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2, .2],
    season: 0.25,
  },
  shop: { // sklep lub usługi, pn–sob ok. 9–20, chłodnictwo w nocy
    weekday: [.3, .3, .3, .3, .3, .3, .35, .5, .85, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, .95, .7, .4, .32, .3],
    weekend: [.3, .3, .3, .3, .3, .3, .3, .35, .55, .7, .7, .7, .7, .7, .6, .45, .35, .32, .3, .3, .3, .3, .3, .3],
    season: 0.15,
  },
  gastro: { // gastronomia, codziennie ok. 11–23
    weekday: [.3, .25, .25, .25, .25, .25, .3, .4, .5, .6, .75, .95, 1.1, 1.1, .95, .85, .9, 1.05, 1.15, 1.15, 1.05, .9, .6, .4],
    weekend: [.3, .25, .25, .25, .25, .25, .3, .35, .45, .6, .8, 1.0, 1.2, 1.2, 1.05, .95, 1.0, 1.15, 1.25, 1.25, 1.1, .95, .65, .45],
    season: 0.1,
  },
  workshop: { // warsztat lub produkcja na jedną zmianę, pn–pt ok. 6–15
    weekday: [.12, .12, .12, .12, .12, .3, .9, 1.0, 1.0, 1.0, 1.0, 1.0, .95, 1.0, 1.0, .5, .2, .15, .12, .12, .12, .12, .12, .12],
    weekend: [.12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12, .12],
    season: 0.2,
  },
  allDay: { // praca całodobowa (chłodnia, serwerownia)
    weekday: [.95, .95, .95, .95, .95, .95, .98, 1.0, 1.02, 1.03, 1.04, 1.05, 1.05, 1.05, 1.04, 1.03, 1.02, 1.0, 1.0, .99, .98, .97, .96, .95],
    weekend: [.95, .95, .95, .95, .95, .95, .96, .98, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, .99, .98, .97, .96, .96, .95, .95],
    season: 0.1,
  },
};

/** Business profile labels (Polish), in display order. */
export const BUSINESS_PROFILES = {
  office: "Biuro (pn–pt ok. 8–17)",
  shop: "Sklep lub usługi (pn–sob ok. 9–20)",
  gastro: "Gastronomia (codziennie ok. 11–23)",
  workshop: "Warsztat / produkcja na 1 zmianę (pn–pt ok. 6–15)",
  allDay: "Praca całodobowa (chłodnia, serwerownia)",
};

/** Deterministic pseudo-random generator (mulberry32). */
function rng(seed) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Calendar for one year: month, day-of-year, weekday, hour for every hour. */
function calendar() {
  const hours = [];
  let doy = 0;
  for (let m = 0; m < 12; m++) {
    for (let d = 0; d < DAYS_IN_MONTH[m]; d++, doy++) {
      const weekday = (FIRST_WEEKDAY + doy) % 7; // 0 Mon … 6 Sun
      for (let h = 0; h < 24; h++) hours.push({ m, doy, weekday, h, weekend: weekday >= 5 });
    }
  }
  return hours;
}
const CAL = calendar();

/** Seasonal weight: 1 in mid-January (coldest), 0 in mid-July. */
const winterness = (doy) => (1 + Math.cos((2 * Math.PI * (doy - 15)) / 365)) / 2;

export function pvProfile({ kwp, yieldPerKwp, orientation = "south", seed = 7 }) {
  const shares = orientation === "ew" ? PV_MONTH_SHARE_EW : PV_MONTH_SHARE;
  const shareSum = shares.reduce((a, b) => a + b, 0);
  const rand = rng(seed);
  const out = new Float64Array(CAL.length);
  const noon = 12.75; // solar noon in clock time, averaged over CET/CEST
  const flat = orientation === "ew" ? 0.7 : 1; // e-w: wider, flatter curve

  // Per day: sine curve × cloudiness; then scale each month to its yield share.
  const dayWeights = [];
  for (let day = 0; day < 365; day++) {
    const daylen = 12.2 - 4.4 * Math.cos((2 * Math.PI * (day + 10)) / 365);
    const cloud = 0.25 + 1.1 * Math.pow(rand(), 0.8);
    dayWeights.push({ daylen, cloud });
  }
  const monthTotals = new Array(12).fill(0);
  CAL.forEach((c, i) => {
    const { daylen, cloud } = dayWeights[c.doy];
    const rise = noon - daylen / 2, set = noon + daylen / 2;
    const t = c.h + 0.5;
    if (t <= rise || t >= set) return;
    const x = Math.sin((Math.PI * (t - rise)) / daylen);
    out[i] = Math.pow(x, flat * 1.6) * cloud;
    monthTotals[c.m] += out[i];
  });
  const annual = kwp * yieldPerKwp;
  CAL.forEach((c, i) => {
    if (out[i]) out[i] = (out[i] / monthTotals[c.m]) * annual * (shares[c.m] / shareSum);
  });
  return out;
}

export function loadProfile({ annualKwh, profile = "standard" }) {
  const s = SHAPES[profile];
  const out = new Float64Array(CAL.length);
  let total = 0;
  CAL.forEach((c, i) => {
    const shape = c.weekend ? s.weekend[c.h] : s.weekday[c.h];
    out[i] = shape * (1 + s.season * winterness(c.doy));
    total += out[i];
  });
  for (let i = 0; i < out.length; i++) out[i] = (out[i] / total) * annualKwh;
  return out;
}

/** Index of tariff zone for a given hour (approximate zone hours, see TARIFFS desc). */
export function zoneOf(tariff, c) {
  const { h, weekend, weekday, m } = c;
  const g12cheap = h >= 22 || h < 6 || h === 13 || h === 14;
  switch (tariff) {
    case "G11": return 0;
    case "G12": return g12cheap ? 1 : 0;
    case "G12w": return g12cheap || weekend ? 1 : 0;
    case "G12n": return (h >= 1 && h < 5) || weekday === 6 ? 1 : 0;
    case "G12r": return h >= 22 || h < 7 || (h >= 13 && h < 16) ? 1 : 0;
    case "G13": {
      if (weekend) return 2;
      if (h >= 7 && h < 13) return 0;
      const summer = m >= 3 && m <= 8;
      if (summer ? h >= 19 && h < 22 : h >= 16 && h < 21) return 1;
      return 2;
    }
    case "C11": return 0;
    case "C12b": return g12cheap ? 1 : 0;
    case "C12a": { // peak: working days, morning 7–13 and evening peak (winter 16–21, summer 19–22)
      if (weekend) return 1;
      const summer = m >= 3 && m <= 8;
      const peak = (h >= 7 && h < 13) || (summer ? h >= 19 && h < 22 : h >= 16 && h < 21);
      return peak ? 0 : 1;
    }
    default: throw new Error(`Unknown tariff ${tariff}`);
  }
}

const ZONE_COUNT = { G11: 1, G12: 2, G12w: 2, G12n: 2, G12r: 2, G13: 3, C11: 1, C12a: 2, C12b: 2 };

/** kWh used on working days 07:00–22:00: the base of the business capacity fee. */
export function capacityHoursKwh(load) {
  let kwh = 0;
  for (let i = 0; i < CAL.length; i++) {
    const c = CAL[i];
    if (!c.weekend && c.h >= 7 && c.h < 22) kwh += load[i];
  }
  return kwh;
}

/**
 * Run the year. Returns totals and grid import split by tariff zones for every tariff.
 * @param {Float64Array} load  kWh per hour
 * @param {Float64Array} pv    kWh per hour (or null)
 * @param {object} battery     { capacity kWh usable, efficiency round-trip }
 */
export function simulate(load, pv, battery = { capacity: 0, efficiency: 0.9 }) {
  const cap = battery.capacity;
  const effIn = Math.sqrt(battery.efficiency), effOut = Math.sqrt(battery.efficiency);
  const power = Math.max(2.5, cap * 0.5); // kW limit per hour
  let soc = 0;
  let pvTotal = 0, loadTotal = 0, imported = 0, exported = 0, fromBattery = 0, toBattery = 0;
  const importByHour = new Float64Array(load.length);
  const exportByHour = new Float64Array(load.length);

  for (let i = 0; i < load.length; i++) {
    const p = pv ? pv[i] : 0;
    const l = load[i];
    pvTotal += p; loadTotal += l;
    let net = p - l;
    if (net > 0) {
      const charge = cap ? Math.min(net, power, (cap - soc) / effIn) : 0;
      soc += charge * effIn; toBattery += charge;
      exportByHour[i] = net - charge;
      exported += net - charge;
    } else {
      const need = -net;
      const discharge = cap ? Math.min(need, power, soc * effOut) : 0;
      soc -= discharge / effOut; fromBattery += discharge;
      importByHour[i] = need - discharge;
      imported += need - discharge;
    }
  }

  const importByZone = {};
  for (const t of Object.keys(ZONE_COUNT)) {
    const z = new Array(ZONE_COUNT[t]).fill(0);
    for (let i = 0; i < CAL.length; i++) if (importByHour[i]) z[zoneOf(t, CAL[i])] += importByHour[i];
    importByZone[t] = z;
  }

  const selfConsumed = loadTotal - imported; // load covered by PV directly or via battery
  return {
    pvTotal, loadTotal, imported, exported, selfConsumed,
    toBattery, fromBattery, batteryLosses: toBattery - fromBattery - soc,
    selfConsumptionRate: pvTotal ? (pvTotal - exported) / pvTotal : 0,
    autarky: loadTotal ? selfConsumed / loadTotal : 0,
    importByZone, importByHour, exportByHour,
  };
}

/** Grid import split into tariff zones for an arbitrary hourly series (e.g. a shifted load). */
export function splitByZones(series, tariff) {
  const z = new Array(ZONE_COUNT[tariff]).fill(0);
  for (let i = 0; i < CAL.length; i++) if (series[i]) z[zoneOf(tariff, CAL[i])] += series[i];
  return z;
}

/** Calendar entry for hour index i (month, weekday, hour...). */
export const calendarAt = (i) => CAL[i];
export const HOURS = CAL.length;

/** Monthly sums, for the chart. */
export function monthly(arr) {
  const out = new Array(12).fill(0);
  CAL.forEach((c, i) => (out[c.m] += arr[i]));
  return out;
}
