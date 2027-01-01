# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "shapely"]
# ///
"""Draws assets/icon.ico and logo.png: three rated augment cards over the word ARAM.

Run with `uv run assets/make_icon.py`. Original artwork: no Riot Games assets are used.
The lettering is Lilita One (SIL Open Font License), downloaded when the script runs.
"""
import io
import struct
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from shapely import affinity
from shapely.geometry import Polygon, box

FONT_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/lilitaone/LilitaOne-Regular.ttf"
SIZES = (16, 24, 32, 48, 64, 128, 256)
N = 2048                                        # drawn large, then shrunk for smooth edges
U = N / 100                                     # all coordinates are percentages of the icon
BLUE, INK, WHITE = "#2D6BFF", "#14172B", "#FFFFFF"
PRISMATIC = ("#FF5FB4", "#B14CF2", "#5A7BFF", "#27CDE8")
# border, upper half, lower half
SILVERBLUE, GOLD = ("#C9F0FF", "#45B8F2", "#1E9BE0"), ("#FFE6A6", "#F4B942", "#E39A1F")


def rounded(x0, y0, x1, y1, r):
    return box(x0, y0, x1, y1).buffer(-r).buffer(r, quad_segs=48)


def fill(img, shape, colour):
    for part in getattr(shape, "geoms", [shape]):
        if part.geom_type == "Polygon" and not part.is_empty:
            ImageDraw.Draw(img).polygon([(x * U, y * U) for x, y in part.exterior.coords], fill=colour)


def card(img, x, y, angle, w, h, colours, outline=2.4):
    def turned(shape):
        return affinity.rotate(shape, angle, origin=(x, y))

    def frame(grow):
        return turned(rounded(x - w - grow, y - h - grow, x + w + grow, y + h + grow, 4.5 + max(grow, -2)))

    inner = frame(-2.6)
    fill(img, frame(outline), INK)
    if colours is PRISMATIC:
        fill(img, frame(0), "#FFD0F7")
        fill(img, inner, PRISMATIC[0])
        for n in (1, 2, 3):                     # each band covers everything below its slanted top
            top = y - h + n * h / 2
            fill(img, inner.intersection(turned(Polygon(
                [(x - 50, top + 13), (x + 50, top - 13), (x + 50, y + 90), (x - 50, y + 90)]))), PRISMATIC[n])
    else:
        border, upper, lower = colours
        fill(img, frame(0), border)
        fill(img, inner, lower)
        fill(img, inner.intersection(turned(Polygon(
            [(x - w, y - h), (x + w, y - h), (x + w, y - h * .25), (x - w, y + h * .35)]))), upper)


def text(img, font_file, words, x, y, size, angle=0.0, colour=WHITE, outline=2.0):
    layer = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    font = ImageFont.truetype(io.BytesIO(font_file), int(size * U))
    left, top, right, bottom = font.getbbox(words)
    at = (x * U - (left + right) / 2, y * U - (top + bottom) / 2)
    ImageDraw.Draw(layer).text(at, words, font=font, fill=colour, stroke_width=round(outline * U), stroke_fill=INK)
    img.alpha_composite(layer.rotate(angle, Image.Resampling.BICUBIC, center=(x * U, y * U)))


def draw(size: int, font_file: bytes) -> Image.Image:
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    fill(img, rounded(0, 0, 100, 100, 23), BLUE)
    if size <= 32:                              # lettering is unreadable here, so only the cards
        card(img, 25, 54, -11, 15, 26, SILVERBLUE, 3.5)
        card(img, 75, 54, 11, 15, 26, GOLD, 3.5)
        card(img, 50, 49, 0, 19, 34, PRISMATIC, 3.5)
    else:
        card(img, 23.5, 42.5, -12, 15, 22, SILVERBLUE)
        card(img, 76.5, 42.5, 12, 15, 22, GOLD)
        card(img, 50, 35, 0, 20, 26, PRISMATIC)
        text(img, font_file, "D", 18, 46, 21, 12, outline=1.7)
        text(img, font_file, "A", 82, 46, 21, -12, outline=1.7)
        text(img, font_file, "SSS", 50, 30, 22, colour="#FFF3B0", outline=1.9)
        text(img, font_file, "ARAM", 50, 77, 29, outline=2.8)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def png(img) -> bytes:
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def main():
    font_file = urllib.request.urlopen(FONT_URL, timeout=30).read()
    images = [png(draw(s, font_file)) for s in SIZES]
    offset = 6 + 16 * len(images)
    head = struct.pack("<HHH", 0, 1, len(images))
    for size, data in zip(SIZES, images):
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    here = Path(__file__).parent
    (here / "icon.ico").write_bytes(head + b"".join(images))
    (here / "logo.png").write_bytes(png(draw(512, font_file)))


if __name__ == "__main__":
    main()
