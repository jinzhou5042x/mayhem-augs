"""Draws assets/icon.ico and logo.png with the cards of the app itself: D, SSS and A held up behind the word ARAM.

Run with `.venv\\Scripts\\python.exe assets\\make_icon.py`. Original artwork: no Riot Games assets are used.
"""
import io
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from mayhem import paint  # noqa: E402

SIZES = (16, 24, 32, 48, 64, 128, 256)
N = 1024                                        # drawn large, then shrunk for smooth edges
U = N / 100                                     # all coordinates are percentages of the icon


def draw(size: int) -> Image.Image:
    img = Image.new("RGBA", (N, N), paint.BLUE)

    def card(tier, w, h, tilt, x, y, letter=False):
        paint.put(img, paint.card(tier, w * U, h * U, tilt, letter), x * U, y * U)

    def letter(text, x, y, tilt):
        layer = Image.new("RGBA", (N, N))
        ImageDraw.Draw(layer).text((x * U, y * U), text, font=paint.lettering(round(27 * U)), fill=paint.WHITE,
                                   anchor="mm", stroke_width=round(2.2 * U), stroke_fill=paint.INK)
        img.alpha_composite(layer.rotate(tilt, Image.Resampling.BICUBIC, center=(x * U, y * U)))

    if size <= 32:                              # lettering is unreadable here, so only the cards
        card("D", 42, 62, 14, 21, 58)
        card("A", 42, 62, -14, 79, 58)
        card("SSS", 46, 74, 0, 50, 50)
    else:
        card("D", 38, 56, 12, 23, 53)
        card("A", 38, 56, -12, 77, 53)
        card("SSS", 43, 64, 0, 50, 41, letter=True)
        letter("D", 16, 50, 12)
        letter("A", 84, 50, -12)
        d = ImageDraw.Draw(img)
        d.rectangle((0, 73 * U, N, N), fill=paint.INK)
        d.text((50 * U, 85.5 * U), "ARAM", font=paint.lettering(round(27 * U)), fill=paint.WHITE, anchor="mm")
    mask = Image.new("L", img.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, N - 1, N - 1), 23 * U, fill=255)
    img.putalpha(mask)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def png(img) -> bytes:
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def main():
    images = [png(draw(s)) for s in SIZES]
    offset = 6 + 16 * len(images)
    head = struct.pack("<HHH", 0, 1, len(images))
    for size, data in zip(SIZES, images):
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    (HERE / "icon.ico").write_bytes(head + b"".join(images))
    (HERE / "logo.png").write_bytes(png(draw(512)))


if __name__ == "__main__":
    main()
