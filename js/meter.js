// Renders a number as electricity-meter digit drums: white windows for whole
// złoty, red windows for grosze. Digits roll to their new value when it changes
// (the site's only motion), starting from zero on the first render.
// Screen readers get the formatted amount through aria-label; drums are hidden.

const SPAN_DIGITS = Array.from({ length: 10 }, (_, d) => `<span>${d}</span>`).join("");
const fmt = new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN", minimumFractionDigits: 2, maximumFractionDigits: 2 });

/**
 * @param {HTMLElement} el   container (the old .big element)
 * @param {number} value     amount in zł
 * @param {object} [opts]
 * @param {boolean} [opts.signed]  show "+" / "−" in front
 * @param {string}  [opts.unit]    small unit text after the digits, e.g. "zł / mies."
 * @param {string}  [opts.label]   accessible description prefix
 */
export function renderMeter(el, value, { signed = false, unit = "zł", label = "" } = {}) {
  const negative = value < 0;
  const abs = Math.abs(value);
  const whole = Math.floor(abs + 1e-9);
  const grosze = Math.round((abs - whole) * 100) % 100;
  const wholeDigits = String(whole).padStart(3, "0").split("");
  const chars = [...wholeDigits, ",", ...String(grosze).padStart(2, "0").split("")];
  const shape = `${signed ? "s" : ""}${chars.length}`;

  // Rebuild the drums only when the number of digits changes; otherwise just roll them.
  if (el.dataset.meterShape !== shape) {
    const groupStart = wholeDigits.length % 3;
    let html = `<span class="meter" aria-hidden="true">`;
    if (signed) html += `<span class="meter-sign"></span>`;
    wholeDigits.forEach((_, i) => {
      if (i > 0 && (i - groupStart) % 3 === 0) html += `<span class="meter-gap"></span>`;
      html += `<span class="meter-digit"><span class="meter-strip">${SPAN_DIGITS}</span></span>`;
    });
    html += `<span class="meter-sep">,</span>`;
    html += `<span class="meter-digit frac"><span class="meter-strip">${SPAN_DIGITS}</span></span>`.repeat(2);
    html += `<span class="meter-unit">${unit}</span></span>`;
    el.innerHTML = html;
    el.dataset.meterShape = shape;
    el.classList.add("is-meter");
  }

  const strips = el.querySelectorAll(".meter-strip");
  const digits = chars.filter((c) => c !== ",");
  // On first render the strips sit at 0; the next frame rolls them to the value.
  requestAnimationFrame(() => {
    strips.forEach((strip, i) => { strip.style.transform = `translateY(-${Number(digits[i]) * 10}%)`; });
  });
  const sign = el.querySelector(".meter-sign");
  if (sign) sign.textContent = negative ? "−" : "+";
  el.setAttribute("role", "img");
  el.setAttribute("aria-label", `${label}${signed ? (negative ? "minus " : "plus ") : ""}${fmt.format(abs)}`);
}
