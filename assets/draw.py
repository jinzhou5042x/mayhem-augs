"""Turns the drawings into pictures: icon.ico, logo.png and everything in art/. All artwork is original.

uv run --no-project --with resvg-py --with pillow assets/draw.py
"""
import io
import re
import struct
from pathlib import Path

import resvg_py
from PIL import Image

HERE = Path(__file__).parent
LOGO, SMALL = ((HERE / name).read_text(encoding="utf-8") for name in ("logo.svg", "logo-small.svg"))
SIZES = (16, 24, 32, 48, 64, 128, 256)          # the small drawing is used up to 32
DEEP, PALE, CORAL, WHITE, DARK, GREY = "#14707c", "#8fd3cb", "#fb4b3e", "#f6f8f6", "#0c4c57", "#b9c4c2"

shapes = re.findall(r"<path.*?/>", LOGO)
AWAKE = {"bottom": shapes[:3], "middle": shapes[3:7], "top": shapes[7:]}


def line(d, width=13, colour=DARK):
    return f'<path fill="none" stroke="{colour}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" d="{d}"/>'


def fill(d, colour):
    return f'<path fill="{colour}" d="{d}"/>'


ASLEEP = {"bottom": [shapes[0], line("M88 452C102 464 122 464 134 452M382 448C396 460 414 460 426 447M236 466C252 472 268 472 284 465", 15, WHITE)],
          "middle": [shapes[3], line("M134 330C152 352 206 354 228 332M302 330C324 350 376 346 396 320M250 388L292 386")],
          "top": [shapes[7], line("M214 118C226 138 264 140 280 120M298 122C306 134 326 135 336 123M250 196C264 206 288 206 302 195")]}

# The same three creatures with room for a letter, 200 x 230. They wear a white edge so that they stand out in the game.
BODY = {"top": ("M112 10C110 32 128 50 142 70C172 86 186 124 189 212C150 221 50 221 11 214C13 134 28 92 56 70C66 46 86 24 112 10Z", CORAL),
        "middle": ("M16 58L152 50C166 44 178 30 184 12C198 36 196 62 184 78C190 122 190 170 186 212C130 221 62 221 16 214C10 160 10 110 16 58Z", PALE),
        "bottom": ("M32 92C26 78 18 68 8 62C26 52 50 58 62 72L158 68C186 74 193 108 192 158C191 200 184 213 158 216C120 220 72 220 38 216C14 212 8 196 8 158C8 128 14 102 32 92Z", DEEP)}
FACE = {"top": fill("M76 62C90 61 99 71 99 85C98 98 89 107 76 106C63 106 54 97 54 84C55 71 64 63 76 62ZM124 70C133 70 139 77 139 86C138 95 132 101 123 100C114 100 108 94 108 85C109 76 115 70 124 70Z", WHITE)
        + fill("M82 74C89 74 93 79 92 85C92 92 87 95 81 95C75 94 72 90 72 84C73 78 76 74 82 74ZM127 77C132 77 134 80 134 85C134 89 131 92 127 91C122 91 120 88 120 84C121 80 123 77 127 77Z", DARK),
        "middle": fill("M34 76L88 78C88 94 78 104 62 104C45 103 35 93 34 76ZM112 78L166 72C166 90 156 100 142 101C126 102 114 94 112 78Z", WHITE)
        + fill("M58 77L80 78C80 88 76 93 69 93C62 93 58 87 58 77ZM118 77L140 75C141 85 137 91 130 91C123 92 118 86 118 77Z", DARK),
        "bottom": line("M50 88L72 98L51 109M150 85L128 96L151 107", 10, WHITE),
        "none": line("M40 88C50 100 74 101 84 89M118 88C128 99 152 98 162 85", 9)}


def badge(body, face, colour=None):
    d, own = BODY[body]
    return (f'<path d="{d}" fill="{WHITE}" stroke="{WHITE}" stroke-width="16" stroke-linejoin="round"/>'
            + fill(d, colour or own) + FACE[face])


def svg(parts, w=512, h=512):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{"".join(parts)}</svg>'


def picture(source: str, width: int, height: int) -> Image.Image:
    data = resvg_py.svg_to_bytes(svg_string=source, width=width * 4, height=height * 4)
    return Image.open(io.BytesIO(bytes(data))).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)


def png(img) -> bytes:
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def main():
    images = [png(picture(SMALL if s <= 32 else LOGO, s, s)) for s in SIZES]
    offset = 6 + 16 * len(images)
    head = struct.pack("<HHH", 0, 1, len(images))
    for size, data in zip(SIZES, images):
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    (HERE / "icon.ico").write_bytes(head + b"".join(images))
    (HERE / "logo.png").write_bytes(png(picture(LOGO, 512, 512)))
    for name in AWAKE:
        (HERE / "art" / f"{name}.png").write_bytes(png(picture(svg(AWAKE[name]), 640, 640)))
        (HERE / "art" / f"{name}-asleep.png").write_bytes(png(picture(svg(ASLEEP[name]), 640, 640)))
        (HERE / "art" / f"badge-{name}.png").write_bytes(png(picture(svg([badge(name, name)], 200, 230), 400, 460)))
    (HERE / "art" / "badge-none.png").write_bytes(png(picture(svg([badge("middle", "none", GREY)], 200, 230), 400, 460)))


if __name__ == "__main__":
    main()
