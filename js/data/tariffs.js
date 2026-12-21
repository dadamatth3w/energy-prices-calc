// Loads the tariff data for one year from tariffs-<year>.json (the single source of truth,
// also used by scripts/build_pages.py). Edit the JSON, not this file.
// The year comes from ?rok= in the address; anything else gets DEFAULT_YEAR.
export const YEARS = [2027, 2026];
export const DEFAULT_YEAR = YEARS[0];

const asked = Number(new URLSearchParams(location.search).get("rok"));
export const YEAR = YEARS.includes(asked) ? asked : DEFAULT_YEAR;

const cache = new Map();
/** Tariff data of any year in YEARS (cached). JSON has no Infinity: an open band is stored as upTo: null. */
export function loadYear(year) {
  if (!cache.has(year)) {
    cache.set(year, fetch(new URL(`./tariffs-${year}.json`, import.meta.url)).then((r) => {
      if (!r.ok) throw new Error(`Cannot load tariff data: ${r.status}`);
      return r.json();
    }).then((d) => {
      for (const band of d.NATIONAL.capacityFeeBands) if (band.upTo === null) band.upTo = Infinity;
      return d;
    }));
  }
  return cache.get(year);
}

const data = await loadYear(YEAR);
/** The year this page compares against: 2026 for the 2027 version and the other way round. */
export const OTHER_YEAR = YEAR === DEFAULT_YEAR ? YEARS[1] : DEFAULT_YEAR;

export const {
  YEAR_LABEL, VAT, NATIONAL, TARIFFS, PROFILES, SOLAR_ZONE_SHARE, DISTRIBUTORS, SELLERS, BUSINESS,
} = data;

/** Keep the chosen year in a query string that a calculator rewrites (only when it isn't the default). */
export function withYear(params) {
  if (YEAR !== DEFAULT_YEAR) params.set("rok", String(YEAR));
  return params;
}

/** Fill every [data-year-switch] element with a "Taryfy: 2027 | 2026" toggle that reloads the page in that year. */
export function renderYearSwitch() {
  // The static headings name the default year; show the chosen one instead.
  if (YEAR !== DEFAULT_YEAR) {
    const h1 = document.querySelector("h1");
    if (h1) h1.textContent = h1.textContent.replaceAll(String(DEFAULT_YEAR), String(YEAR));
    document.title = document.title.replaceAll(String(DEFAULT_YEAR), String(YEAR));
  }
  for (const el of document.querySelectorAll("[data-year-switch]")) {
    el.innerHTML = `<span class="year-switch-label">Taryfy na rok</span>` + YEARS.map((y) => {
      const q = new URLSearchParams(location.search);
      if (y === DEFAULT_YEAR) q.delete("rok"); else q.set("rok", String(y));
      const href = `${location.pathname}${q.size ? `?${q}` : ""}`;
      return y === YEAR
        ? `<span class="year-opt" aria-current="true">${y}</span>`
        : `<a class="year-opt" href="${href}" rel="nofollow">${y}</a>`;
    }).join("");
  }
}
