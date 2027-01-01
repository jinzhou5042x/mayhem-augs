"""Everything the app draws, with the three creatures of the logo."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .db import Rating

ASSETS = Path(__file__).parents[1] / "assets"
CORAL, PALE, DEEP, DARK, WHITE = "#FB4B3E", "#8FD3CB", "#14707C", "#0C3A42", "#F6F8F6"
# The three creatures of the logo carry the letters: the winner the best tiers, the squashed one the worst.
CARRIERS = {"S": "top", "A": "middle", "B": "middle", "C": "middle", "D": "bottom", "E": "bottom", "F": "bottom"}
LETTER = {1: 0.50, 2: 0.47, 3: 0.37}            # letter height by length, as a share of the badge height

# In the game, 1080p units. A badge is a creature on the top edge of the augment card, with words beside it.
BADGE_TOP, BADGE_BOTTOM = 84, 214
BODY_H, BODY_X, BODY_Y = 112, -92, 141
WORDS_X, WORDS_W = -38, 206
TILT = (6, 2, 5, 1)
FINE = 2

# The window, in 96 dpi pixels.
WIDTH, HEIGHT = 460, 416
PILE, PILE_Y = 192, 198
SHOW, UPDATE, SOURCE = (130, 306, 330, 350), (314, 366, 436, 398), (24, 360, 250, 382)


@lru_cache(64)
def lettering(size: int):
    return ImageFont.truetype(ASSETS / "fonts" / "LilitaOne.ttf", size)


@lru_cache(16)
def reading(size: int):
    font = ImageFont.truetype(ASSETS / "fonts" / "Fredoka.ttf", size)
    font.set_variation_by_axes([500, 100])
    return font


@lru_cache(64)
def creature(tier: str, height: float, tilt: float) -> Image.Image:
    """A creature with its letter on the belly."""
    name = CARRIERS.get(tier[0], "none")
    img = Image.open(ASSETS / "art" / f"badge-{name}.png").convert("RGBA")
    w, h = img.size
    ImageDraw.Draw(img).text((w * 0.5, h * 0.7), tier, font=lettering(round(h * LETTER[len(tier)])), anchor="mm",
                             fill=WHITE if name in ("top", "bottom") else DARK)
    img = img.rotate(tilt, Image.Resampling.BICUBIC, expand=True)
    k = height / h
    return img.resize((round(img.width * k), round(img.height * k)), Image.Resampling.LANCZOS)


@lru_cache(8)
def pile(size: int, count: int, asleep: bool) -> Image.Image:
    """The creatures on top of each other, from the bottom up."""
    img = Image.new("RGBA", (640, 640))
    for name in ("bottom", "middle", "top")[:count]:
        img.alpha_composite(Image.open(ASSETS / "art" / f"{name}{'-asleep' if asleep else ''}.png").convert("RGBA"))
    return img.resize((size, size), Image.Resampling.LANCZOS)


def put(img: Image.Image, piece: Image.Image, x: float, y: float) -> None:
    """Centre a piece on a point. What falls outside is cut off."""
    left, top = round(x - piece.width / 2), round(y - piece.height / 2)
    img.alpha_composite(piece, (max(left, 0), max(top, 0)), (max(-left, 0), max(-top, 0)))


def words(img, x, y, text, size, width, colour=WHITE, anchor="lm") -> None:
    """Outlined lettering, made smaller when it would not fit."""
    size = round(size)
    while lettering(size).getlength(text) > width and size > 8:
        size -= 1
    ImageDraw.Draw(img).text((x, y), text, font=lettering(size), fill=colour, anchor=anchor,
                             stroke_width=max(1, round(size * 0.13)), stroke_fill=DARK)


def badges(width: int, height: int, champion: str, cards: list[tuple[float, Rating]]) -> tuple[Image.Image, int]:
    """The picture over the game and its distance from the top. cards: (centre x, rating)."""
    s = height / 1080
    top = round(BADGE_TOP * s)
    img = Image.new("RGBA", (width, round(BADGE_BOTTOM * s) - top))
    for i, (x, r) in enumerate(cards):
        put(img, creature(r.tier, BODY_H * s, TILT[i % len(TILT)]), x + BODY_X * s, BODY_Y * s - top)
        at, room = x + WORDS_X * s, WORDS_W * s
        if not r.rank:
            words(img, at, 146 * s - top, "No rating", 27 * s, room)
            continue
        words(img, at, (130 if r.fit else 146) * s - top, f"#{r.rank} of {r.total}", 30 * s, room)
        if r.fit:
            words(img, at, 164 * s - top, f"{'Better' if r.fit > 0 else 'Worse'} on {champion}", 21 * s, room,
                  "#FFB3AA" if r.fit > 0 else PALE)
    size = max(11, 14 * s)
    x = min(cards[-1][0] + 176 * s, width - lettering(round(size)).getlength("Data: AramMeta") - 4)
    words(img, x, 203 * s - top, "Data: AramMeta", size, width)
    return img, top


def button(img, s, place, text, size, back, colour, ring) -> None:
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = (v * s for v in place)
    if ring:
        d.rounded_rectangle((x0 - 5 * s, y0 - 5 * s, x1 + 5 * s, y1 + 5 * s), 15 * s, outline=CORAL, width=round(2 * s))
    d.rounded_rectangle((x0, y0, x1, y1), 11 * s, fill=back)
    d.text(((x0 + x1) / 2, (y0 + y1) / 2), text, font=reading(round(size * s)), fill=colour, anchor="mm")


def window(s: float, title: str, note: str, count: int, asleep: bool, show: str, update: str, source: str,
           ring: int | None = None) -> Image.Image:
    """count: how many of the three creatures are there. ring: which control the keyboard is on."""
    big = Image.new("RGBA", (round(WIDTH * FINE * s), round(HEIGHT * FINE * s)), WHITE)
    real, s = s, s * FINE                       # drawn larger, then shrunk for smooth edges
    d = ImageDraw.Draw(big)
    size = round(34 * s)
    while lettering(size).getlength(title) > (WIDTH - 48) * s:
        size -= 1
    d.text((WIDTH * s / 2, (34 if note else 54) * s), title, font=lettering(size), fill=DARK, anchor="mm")
    d.multiline_text((WIDTH * s / 2, 74 * s), note, font=reading(round(15 * s)), fill=DARK, anchor="mm",
                     align="center", spacing=3 * s)
    put(big, pile(round(PILE * s), count, asleep), WIDTH * s / 2, PILE_Y * s)
    button(big, s, SHOW, show, 18, DARK, WHITE, ring == 0)
    button(big, s, UPDATE, update, 14, "#D3E9E5", DARK, ring == 1)
    small = reading(round(14 * s))
    d.text((24 * s, 372 * s), source, font=small, fill=DARK, anchor="lm")
    d.line((24 * s, 381 * s, 24 * s + small.getlength(source), 381 * s), fill=CORAL if ring == 2 else DARK,
           width=round((2 if ring == 2 else 1) * s))
    d.text((24 * s, 394 * s), "Not endorsed by Riot Games", font=small, fill=DARK, anchor="lm")
    return big.convert("RGB").resize((round(WIDTH * real), round(HEIGHT * real)), Image.Resampling.LANCZOS)
