"""Draw the app icon (PKF blue tile, scan brackets, 'PKF' wordmark) → app/assets/icon.{png,ico,icns}."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "app" / "assets"
BLUE, WHITE = (0, 85, 166, 255), (255, 255, 255, 255)
S = 1024


def font(size):
    for path, idx in [("/System/Library/Fonts/Helvetica.ttc", 1), ("C:/Windows/Fonts/arialbd.ttf", 0),
                      ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0)]:
        if Path(path).exists():
            return ImageFont.truetype(path, size, index=idx)
    sys.exit("No bold font found")


im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle([40, 40, S - 40, S - 40], radius=200, fill=BLUE)
# scan corner brackets
m, L, w = 190, 150, 44
for x, y, dx, dy in [(m, m, 1, 1), (S - m, m, -1, 1), (m, S - m, 1, -1), (S - m, S - m, -1, -1)]:
    d.line([(x, y + dy * L), (x, y), (x + dx * L, y)], fill=WHITE, width=w, joint="curve")
f = font(250)
text = "PKF"
bb = d.textbbox((0, 0), text, font=f)
d.text(((S - (bb[2] - bb[0])) / 2 - bb[0], 380 - bb[1]), text, font=f, fill=WHITE)
# text lines under the wordmark
for i, frac in enumerate([0.62, 0.46]):
    y = 690 + i * 70
    half = (S - 2 * 300) * frac
    d.rounded_rectangle([S / 2 - half / 2 - 120, y, S / 2 + half / 2 + 120, y + 30], radius=15, fill=(255, 255, 255, 200))

OUT.mkdir(parents=True, exist_ok=True)
im.save(OUT / "icon.png")
im.save(OUT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
im.save(OUT / "icon.icns")
print("icons written to", OUT)
