"""Recognition on real screenshots, downloaded from the MIT-licensed Reroll project (not redistributed)."""
import time
import urllib.request

import cv2
import numpy as np
import pytest

from conftest import CACHE
from mayhem import ocr
from mayhem.vision import Scanner, strip_rect

URL = ("https://raw.githubusercontent.com/spkesDE/Reroll/85f2904cf306c52a61fb0fcbe4f2cad0c74f3216/"
       "crates/mayhem-vision/tests/fixtures/screens/")
# The third card, Combusting Interest, has since left the Mayhem pool, so it must stay unrated.
GOLD = ["Scopier Weapons", "Vulnerability", None]
ZIGGS = ["Overflow", "Ravenous Bind", "Upgrade Sheen"]
SCREENS = {
    "augments_1920x1080_gold.jpg": GOLD, "augments_2000x844_gold.jpg": GOLD,
    "augments_1024x768_gold.webp": GOLD, "augments_1280x1024_gold.webp": GOLD,
    "augments_1600x900_gold.webp": GOLD,
    "augments_1920x1080_rerolls.png": ZIGGS, "augments_1280x1024_rerolls.png": ZIGGS,
    "augments_1440x900_rerolls.png": ZIGGS, "augments_1680x1050_rerolls.png": ZIGGS,
    "augments_3440x1440_rerolls.png": ZIGGS,
    "augments_3440x1440_four.png": ["Urf's Champion", "Bouncing Bees", "Blade Waltz", "Titan's Resolve"],
    **{f"anvil_{n}.png": [None] * 3 for n in (
        "1920x1080_gold", "1280x1024_gold", "1440x900_gold", "1680x1050_gold",
        "3440x1440_gold", "3440x1440_silver", "3440x1440_prismatic")},
}


def load(name):
    path = CACHE / name
    if not path.exists():
        path.write_bytes(urllib.request.urlopen(URL + name, timeout=60).read())
    return cv2.imread(str(path))


def strip(img):
    h, w = img.shape[:2]
    x, y, sw, sh = strip_rect(w, h)
    return img[y:y + sh, x:x + sw], w, h


@pytest.fixture(scope="session")
def reader():
    r = ocr.create_reader()
    assert r, "Windows English OCR is not installed"
    return r


@pytest.mark.parametrize("name", SCREENS)
def test_screen(db, reader, name):
    cards = Scanner(db.matcher(), reader).scan(*strip(load(name)))
    assert [c.augment and c.augment.name for c in cards] == SCREENS[name]


def test_reroll_then_selection(db, reader):
    scanner = Scanner(db.matcher(), reader)
    before = load("augments_1920x1080_gold.jpg")
    after = before.copy()
    other = load("augments_1920x1080_rerolls.png")
    after[190:725, 430:765] = other[190:725, 430:765]           # first card rerolled
    names = lambda img: [c.augment and c.augment.name for c in scanner.scan(*strip(img))]
    assert names(before) == GOLD
    assert names(after) == ["Overflow"] + GOLD[1:]
    blank = np.full_like(before, 40)
    assert names(blank) == ["Overflow"] + GOLD[1:]              # one missed scan may be a flash
    assert names(blank) == [] and names(blank) == []


def test_reroll_flash_keeps_badges(db, reader):
    """Measured in a real match: a reroll makes the panel beside one icon bright and uneven."""
    scanner = Scanner(db.matcher(), reader)
    names = lambda img: [c.augment and c.augment.name for c in scanner.scan(*strip(img))]
    before, other = load("augments_1920x1080_rerolls.png"), load("augments_1920x1080_gold.jpg")
    flash = before.copy()
    flash[190:725:2, 430:765] = 255                             # first card unreadable
    after = before.copy()
    after[190:725, 430:765] = other[190:725, 430:765]
    assert names(before) == ZIGGS
    assert names(flash) == names(flash) == ZIGGS
    assert names(after) == [GOLD[0]] + ZIGGS[1:]
    for _ in range(10):
        last = names(flash)
    assert last == []                                           # not held for ever


def test_changed_card_that_stays_unknown_loses_its_badge(db, reader):
    scanner = Scanner(db.matcher(), reader)
    names = lambda img: [c.augment and c.augment.name for c in scanner.scan(*strip(img))]
    before = load("augments_1920x1080_rerolls.png")
    after = before.copy()
    after[190:725, 430:765] = load("anvil_1920x1080_gold.png")[190:725, 430:765]
    assert names(before) == ZIGGS
    for _ in range(4):
        last = names(after)
    assert last == [None] + ZIGGS[1:]


def test_ability_card_is_read_after_a_slow_animation_and_a_reroll(db):
    """Ability cards look alike but for the title, so nothing else may decide whether to read again."""
    titles = iter(["Overflow", "", "Upgrade Sheen"] * 10 + ["Overflow", "Siphon", "Upgrade Sheen"]
                  + ["Overflow", "Recoil", "Upgrade Sheen"])
    scanner = Scanner(db.matcher(), lambda gray: next(titles))
    frame = strip(load("augments_1920x1080_rerolls.png"))
    middle = lambda: (a := scanner.scan(*frame)[1].augment) and a.name
    assert [middle() for _ in range(12)] == [None] * 10 + ["Siphon", "Recoil"]


def test_scans_are_fast(db, reader):
    scanner = Scanner(db.matcher(), reader)
    frame = strip(load("augments_3440x1440_four.png"))
    scanner.scan(*frame)
    began = time.perf_counter()
    for _ in range(20):
        scanner.scan(*frame)
    assert (time.perf_counter() - began) / 20 < 0.1             # of the 0.2 seconds between scans


def test_gameplay_shows_nothing(db, reader):
    img = load("augments_1920x1080_gold.jpg")
    for shifted in (np.roll(img, 184, axis=1), np.roll(img, 300, axis=0), cv2.flip(img, 0)):
        assert Scanner(db.matcher(), reader).scan(*strip(shifted)) == []
