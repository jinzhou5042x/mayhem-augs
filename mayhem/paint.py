"""Everything the app draws: rated cards and outlined lettering, as in the logo."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .db import Rating

FONTS = Path(__file__).parents[1] / "assets" / "fonts"
BLUE, INK, WHITE, CREAM, MIST = "#2D6BFF", "#14172B", "#FFFFFF", "#FFF3B0", "#D5DCF5"
# Bands of a card face, top to bottom. Pink and violet are the best tiers, then gold, blue and slate.
FACES = {"SSS": ("#FF5FB4", "#B14CF2", "#5A7BFF", "#27CDE8"),
         "SS": ("#FF7CC4", "#F0489F"), "S": ("#C46BFA", "#9B3BDD"),
         "A": ("#F9B53C", "#E58E17"), "B": ("#FFE070", "#F3C233"),
         "C": ("#4FD3F0", "#1FAFD6"), "D": ("#4A9CFF", "#2375E0"),
         "E": ("#A3ABC9", "#808AAE"), "F": ("#6A7397", "#4C5579"),
         "?": ("#6A7397", "#4C5579"), "": ("#2C3357", "#232946")}       # "" is the back of a card
TIERS = ("SSS", "SS", "S", "A", "B", "C", "D", "E", "F")
LETTER = {0: 0, 1: 0.74, 2: 0.58, 3: 0.42}      # letter height by length, as a share of the card height
FINE = 3                                        # cards are drawn larger, then shrunk for smooth edges

# In the game, 1080p units. A badge is a card on the top edge of the augment card, with words beside it.
BADGE_TOP, BADGE_BOTTOM = 84, 214
CARD_W, CARD_H, CARD_X, CARD_Y = 82, 98, -92, 145
WORDS_X, WORDS_W = -38, 206
TILT = (6, 2, 5, 1)

# The window, in 96 dpi pixels.
WIDTH, HEIGHT = 460, 368
SHOW, UPDATE, SOURCE = (130, 252, 330, 298), (326, 318, 436, 350), (24, 312, 250, 334)


@lru_cache(64)
def lettering(size: int):
    return ImageFont.truetype(FONTS / "LilitaOne.ttf", size)


@lru_cache(16)
def reading(size: int):
    font = ImageFont.truetype(FONTS / "Fredoka.ttf", size)
    font.set_variation_by_axes([500, 100])
    return font


@lru_cache(128)
def card(tier: str, width: float, height: float, tilt: float, letter: bool = True) -> Image.Image:
    w, h = round(width * FINE), round(height * FINE)
    line, pad, r = round(w * 0.05), round(h * 0.3), round(w * 0.16)
    img = Image.new("RGBA", (w + 2 * pad, h + 2 * pad))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((pad - line, pad - line, pad + w + line, pad + h + line), r + line, fill=INK)
    d.rounded_rectangle((pad, pad, pad + w, pad + h), r, fill="#FFE3F8" if tier == "SSS" else WHITE if tier else "#4A5488")
    inset = round(w * 0.075)
    mask, face = Image.new("L", img.size), Image.new("RGBA", img.size)
    ImageDraw.Draw(mask).rounded_rectangle((pad + inset, pad + inset, pad + w - inset, pad + h - inset),
                                           r - inset // 2, fill=255)
    bands, paint = FACES[tier], ImageDraw.Draw(face)
    for i, colour in enumerate(bands):
        y = pad + h * i / len(bands) if i else -img.height
        paint.polygon([(0, y + w * 0.16), (img.width, y - w * 0.16), (img.width, img.height), (0, img.height)], fill=colour)
    img.paste(face, (0, 0), mask)
    if tier and letter:
        d.text((pad + w / 2, pad + h / 2), tier, font=lettering(round(h * LETTER[len(tier)])), anchor="mm",
               fill=CREAM if tier == "SSS" else WHITE, stroke_width=round(w * 0.045), stroke_fill=INK)
    img = img.rotate(tilt, Image.Resampling.BICUBIC)
    return img.resize((round(img.width / FINE), round(img.height / FINE)), Image.Resampling.LANCZOS)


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
                             stroke_width=max(1, round(size * 0.13)), stroke_fill=INK)


def badges(width: int, height: int, champion: str, cards: list[tuple[float, Rating]]) -> tuple[Image.Image, int]:
    """The picture over the game and its distance from the top. cards: (centre x, rating)."""
    s = height / 1080
    top = round(BADGE_TOP * s)
    img = Image.new("RGBA", (width, round(BADGE_BOTTOM * s) - top))
    for i, (x, r) in enumerate(cards):
        put(img, card(r.tier, CARD_W * s, CARD_H * s, TILT[i % len(TILT)]), x + CARD_X * s, CARD_Y * s - top)
        at, room = x + WORDS_X * s, WORDS_W * s
        if not r.rank:
            words(img, at, 146 * s - top, "No rating", 27 * s, room, MIST)
            continue
        words(img, at, (130 if r.fit else 146) * s - top, f"#{r.rank} of {r.total}", 30 * s, room)
        if r.fit:
            words(img, at, 164 * s - top, f"{'Better' if r.fit > 0 else 'Worse'} on {champion}", 21 * s, room,
                  CREAM if r.fit > 0 else MIST)
    size = max(11, 14 * s)
    x = min(cards[-1][0] + 176 * s, width - lettering(round(size)).getlength("Data: AramMeta") - 4)
    words(img, x, 203 * s - top, "Data: AramMeta", size, width)
    return img, top


def button(img, s, place, text, size, main, ring) -> None:
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = (v * s for v in place)
    if ring:
        d.rounded_rectangle((x0 - 5 * s, y0 - 5 * s, x1 + 5 * s, y1 + 5 * s), 15 * s, outline=CREAM, width=round(2 * s))
    d.rounded_rectangle((x0, y0, x1, y1), 11 * s, fill=WHITE if main else BLUE, outline=INK, width=round(3 * s))
    d.text(((x0 + x1) / 2, (y0 + y1) / 2), text, font=reading(round(size * s)), fill=INK if main else WHITE, anchor="mm")


def window(s: float, title: str, note: str, shown: int, show: str, update: str, source: str,
           ring: int | None = None) -> Image.Image:
    """shown: how many of the nine cards lie face up. ring: which control the keyboard is on."""
    big = Image.new("RGBA", (round(WIDTH * s), round(HEIGHT * s)), BLUE)
    d = ImageDraw.Draw(big)
    words(big, WIDTH * s / 2, (36 if note else 58) * s, title, 34 * s, (WIDTH - 48) * s, anchor="mm")
    d.multiline_text((WIDTH * s / 2, 78 * s), note, font=reading(round(15 * s)), fill=WHITE, anchor="mm",
                     align="center", spacing=3 * s)
    for i, tier in reversed(list(enumerate(TIERS))):    # the best card lies on top
        out = i - 4
        put(big, card(tier if i < shown else "", 55 * s, 74 * s, -4 * out), (WIDTH / 2 + 46.5 * out) * s,
            (164 + 1.9 * out * out) * s)
    button(big, s, SHOW, show, 18, True, ring == 0)
    button(big, s, UPDATE, update, 14, False, ring == 1)
    small = reading(round(14 * s))
    d.text((24 * s, 324 * s), source, font=small, fill=WHITE, anchor="lm")
    line = 333 * s
    d.line((24 * s, line, 24 * s + small.getlength(source), line), fill=CREAM if ring == 2 else WHITE, width=max(1, round((2 if ring == 2 else 1) * s)))
    d.text((24 * s, 346 * s), "Not endorsed by Riot Games", font=small, fill=WHITE, anchor="lm")
    return big.convert("RGB")
