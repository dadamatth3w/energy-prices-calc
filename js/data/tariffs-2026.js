// Loads tariff data from tariffs-2026.json (the single source of truth, also used by
// scripts/build_pages.py). Edit the JSON, not this file. See notes inside the JSON.
const data = await fetch(new URL("./tariffs-2026.json", import.meta.url)).then((r) => {
  if (!r.ok) throw new Error(`Cannot load tariff data: ${r.status}`);
  return r.json();
});

// JSON has no Infinity: an open-ended capacity band is stored as upTo: null.
for (const band of data.NATIONAL.capacityFeeBands) if (band.upTo === null) band.upTo = Infinity;

export const {
  YEAR_LABEL, VAT, NATIONAL, TARIFFS, PROFILES, SOLAR_ZONE_SHARE, DISTRIBUTORS, SELLERS, BUSINESS,
} = data;
