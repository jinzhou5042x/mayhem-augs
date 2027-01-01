"""Find augment cards in a screenshot strip and identify them.

All coordinates below are in "1080p units": the picker scales with window height and is
centred horizontally, so one set of numbers covers every resolution tested.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

import cv2
import numpy as np

SPACING = 368                       # distance between neighbouring card centres
LAYOUTS = ((3, 6), (4, 0))          # (card count, horizontal offset from window centre)
ICON_Y, ICON_HALF = 311, 80.5
TITLE = (-140, 396, 140, 461)       # x0, y0, x1, y1 relative to the card centre
STRIP_Y = (255, 485)                # the only rows ever captured (below the overlay badges)
STRIP_HALF_W = 1.5 * SPACING + 170
MAX_DIST = 44                       # of 255 bits; correct icons measure 0-34, unrelated ones 78+
# Rerolls and hover effects flash a card for a scan or two, which must not blank the badges.
HOLD_NONE = 1                       # scans to keep badges when no card is visible (picked, or a flash)
HOLD_SOME = 7                       # the same while at least one card is still visible
HOLD_UNREAD = 3                     # scans a changed card keeps its old badge until the new one is read
TIE_MARGIN = 12                     # icons this close to the best are treated as the same art


def phash(gray: np.ndarray) -> np.ndarray:
    """DCT perceptual hash: 255 booleans (16x16 low frequencies without the DC term)."""
    small = cv2.resize(gray, (64, 64), interpolation=cv2.INTER_AREA).astype(np.float32)
    low = cv2.dct(small)[:16, :16].ravel()[1:]
    return low > np.median(low)


def icon_hash(png: bytes) -> np.ndarray:
    """Hash a reference icon composited on the card's dark background."""
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError("not an image")
    if img.ndim == 2:
        return phash(img)
    if img.shape[2] == 4:
        a = img[..., 3:] / 255.0
        img = (img[..., :3] * a + np.array([20, 16, 0]) * (1 - a)).astype(np.uint8)
    return phash(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))


def strip_rect(width: int, height: int) -> tuple[int, int, int, int]:
    """Client-area rectangle (x, y, w, h) that must be captured."""
    s = height / 1080
    x0 = max(0, int(width / 2 - STRIP_HALF_W * s))
    x1 = min(width, int(width / 2 + STRIP_HALF_W * s))
    y0, y1 = int(STRIP_Y[0] * s), int(STRIP_Y[1] * s)
    return x0, y0, x1 - x0, y1 - y0


def normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


@dataclass(frozen=True)
class Augment:
    id: int
    name: str
    rarity: str


class Matcher:
    def __init__(self, augments: list[Augment], hashes: np.ndarray):
        self.augments = augments
        self.hashes = hashes
        self.names = [normalise(a.name) for a in augments]

    def by_icon(self, gray: np.ndarray, cx: float, cy: float, half: float, s: float) -> list[int]:
        """Indices of every augment whose art matches; several augments can share one icon."""
        best = None
        for dy in (-3, 0, 3):
            for dx in (-3, 0, 3):
                x, y = cx + dx * s, cy + dy * s
                crop = gray[max(0, int(y - half)):int(y + half), max(0, int(x - half)):int(x + half)]
                if not crop.size:
                    continue
                dist = (self.hashes != phash(crop)).sum(axis=1)
                if best is None or dist.min() < best.min():
                    best = dist
        if best is None or best.min() > MAX_DIST:
            return []
        return [int(i) for i in np.flatnonzero(best <= min(MAX_DIST, best.min() + TIE_MARGIN))]

    def _closest(self, title: str, indices, cutoff: float) -> int | None:
        scored = sorted(((difflib.SequenceMatcher(None, title, self.names[i]).ratio(), i)
                         for i in indices), reverse=True)
        if not scored or scored[0][0] < cutoff:
            return None
        if len(scored) > 1 and scored[0][0] - scored[1][0] < 0.03:
            return None                         # two names equally plausible: do not guess
        return scored[0][1]

    def identify(self, icon: list[int], title: str | None) -> Augment | None:
        """Combine icon candidates with the title (None means no OCR engine is available)."""
        if title is None:
            return self.augments[icon[0]] if len(icon) == 1 else None
        key = normalise(title)
        if len(key) < 3:
            return None
        hit = self._closest(key, icon, 0.75)
        if hit is None:                         # spell-icon augments have no reference art
            hit = self._closest(key, range(len(self.names)), 0.88)
        return None if hit is None else self.augments[hit]


@dataclass
class Card:
    x: float                                    # card centre in client pixels
    augment: Augment | None


@dataclass
class _Slot:
    icon: np.ndarray
    title: np.ndarray
    augment: Augment | None             # what the badge shows
    read: bool = False                  # the card itself was identified, not held over
    tries: int = 0


class Scanner:
    """Turns successive strips into the current list of cards, re-reading only what changed."""

    def __init__(self, matcher: Matcher, read_title):
        self.matcher = matcher
        self.read_title = read_title            # callable(gray image) -> str, or None
        self.slots: list[_Slot] = []
        self.missed = 0

    def reset(self) -> None:
        self.slots = []
        self.missed = 0

    def scan(self, strip: np.ndarray, width: int, height: int) -> list[Card]:
        gray = cv2.cvtColor(strip, cv2.COLOR_BGRA2GRAY if strip.shape[2] == 4 else cv2.COLOR_BGR2GRAY)
        s = height / 1080
        ox, oy, _, _ = strip_rect(width, height)

        def patch(cx, x0, y0, x1, y1):
            ys = slice(max(0, int(y0 * s) - oy), max(0, int(y1 * s) - oy))
            return gray[ys, max(0, int(cx + x0 * s) - ox):max(0, int(cx + x1 * s) - ox)]

        def look(count, offset):
            centres = [width / 2 + (offset + (i - (count - 1) / 2) * SPACING) * s for i in range(count)]
            return centres, [self._is_card(patch, cx) for cx in centres]

        for count, offset in LAYOUTS:
            centres, visible = look(count, offset)
            if all(visible):
                self.missed = 0
                break
        else:
            count = len(self.slots)
            if not count:
                return []
            centres, visible = look(count, dict(LAYOUTS)[count])
            self.missed += 1
            if self.missed > (HOLD_SOME if any(visible) else HOLD_NONE):
                self.reset()
                return []

        if len(self.slots) != count:
            self.slots = [None] * count
        cards = []
        for i, cx in enumerate(centres):
            old = self.slots[i]
            if not visible[i]:
                cards.append(Card(cx, old.augment))
                continue
            title = patch(cx, *TITLE)
            thumb = cv2.resize(title, (140, 32), interpolation=cv2.INTER_AREA).astype(np.int16)
            icon = phash(patch(cx, -ICON_HALF, ICON_Y - ICON_HALF + 1, ICON_HALF, ICON_Y + ICON_HALF))
            same = (old is not None and np.abs(old.title - thumb).mean() < 5
                    and (old.icon != icon).sum() < 50)
            # An unreadable card is retried a few times (fade-in), then left alone until it changes.
            if not same or (not old.read and old.tries < 6):
                found = self.matcher.by_icon(gray, cx - ox, ICON_Y * s - oy, ICON_HALF * s, s)
                text = self.read_title(title) if self.read_title else None
                augment, tries = self.matcher.identify(found, text), old.tries + 1 if same else 1
                shown = old.augment if augment is None and old and tries <= HOLD_UNREAD else augment
                old = self.slots[i] = _Slot(icon, thumb, shown, augment is not None, tries)
            cards.append(Card(cx, old.augment))
        return cards

    @staticmethod
    def _is_card(patch, cx) -> bool:
        """Dark flat panel beside the icon, enclosed by a bright vertical frame on both sides."""
        sides = [patch(cx, -112, 290, -92, 380), patch(cx, 92, 290, 112, 380)]
        frame = [patch(cx, -150, 300, -142, 480), patch(cx, 142, 300, 150, 480)]
        if any(p.size == 0 for p in sides + frame):
            return False
        dark = max(float(p.mean()) for p in sides)
        return (dark < 60 and max(float(p.std()) for p in sides) < 8
                and min(float(p.mean()) for p in frame) > dark + 60)
