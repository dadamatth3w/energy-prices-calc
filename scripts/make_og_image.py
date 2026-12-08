"""Draws og-image.png (1200x630): the social preview shown when a page is shared.
Same identity as the site: invoice paper, graphite meter with white digit windows
and red grosze. Run from the repo root: python scripts/make_og_image.py"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
LATIN, EXT = ROOT / "fonts/schibsted-grotesk-latin.woff2", ROOT / "fonts/schibsted-grotesk-latin-ext.woff2"
PAPER, INK, MUTED, SHEET, RED, METER, NIGHT = "#eff2f3", "#1b2530", "#586572", "#fbfcfc", "#c42a1f", "#1b2530", "#0f6e5e"
S = 2  # supersample, then downscale for smooth edges


def font(path, size, weight):
    f = ImageFont.truetype(str(path), size * S)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def text(draw, xy, s, size, weight, fill):
    """Draw text, taking each character from the font file that contains it (Polish letters are in latin-ext)."""
    x, y = xy[0] * S, xy[1] * S
    fl, fe = font(LATIN, size, weight), font(EXT, size, weight)
    for ch in s:
        f = fl if ord(ch) <= 0xFF or ord(ch) >= 0x2000 else fe
        draw.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch)
    return x / S


def rrect(draw, box, r, fill):
    draw.rounded_rectangle([v * S for v in box], radius=r * S, fill=fill)


img = Image.new("RGB", (1200 * S, 630 * S), PAPER)
d = ImageDraw.Draw(img)

# headline
text(d, (72, 92), "Ile naprawdę", 84, 850, INK)
text(d, (72, 184), "zapłacisz", 84, 850, INK)
text(d, (72, 276), "za prąd?", 84, 850, INK)
text(d, (74, 392), "Rachunek według taryf 2026: PGE, Tauron,", 28, 500, MUTED)
text(d, (74, 432), "Enea, Energa i Stoen. Także dla firm i z PV.", 28, 500, MUTED)

# meter device
rrect(d, (690, 150, 1130, 420), 28, METER)
for cx in (712, 1108):  # screws
    d.ellipse([(cx - 7) * S, 165 * S, (cx + 7) * S, 179 * S], fill="#3a4651")
text(d, (722, 192), "Do zapłaty miesięcznie", 22, 600, "#c9d3d8")
rrect(d, (716, 236, 1104, 352), 14, "#0e151a")
digits, x = "0268", 728
for ch in digits:
    rrect(d, (x, 246, x + 54, 342), 7, SHEET)
    text(d, (x + 11, 255), ch, 66, 800, INK)
    x += 59
text(d, (x - 1, 268), ",", 66, 800, "#d8e0e4")
x += 18
for ch in "04":
    rrect(d, (x, 246, x + 54, 342), 7, RED)
    text(d, (x + 11, 255), ch, 66, 800, "#ffffff")
    x += 59
text(d, (722, 372), "zł / miesiąc, z dystrybucją i VAT", 21, 500, "#a9b6bd")

# footer: logo mark + domain
rrect(d, (72, 532, 112, 560), 6, INK)
for i, c in enumerate((SHEET, SHEET, RED)):
    rrect(d, (78 + i * 11, 538, 86 + i * 11, 554), 2, c)
text(d, (126, 527), "kalkulatorpradu.com", 30, 800, INK)
d.rectangle([72 * S, 500 * S, 1128 * S, 502 * S], fill=NIGHT)

img.resize((1200, 630), Image.LANCZOS).save(ROOT / "og-image.png", optimize=True)
print("wrote", ROOT / "og-image.png")
