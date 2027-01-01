"""Keep the local database current.

Catalogue: CommunityDragon (Riot's own game files: names, rarity, icons, the Mayhem pool).
Ratings:   AramMeta aggregates, one conditional request at most every few days.

Tiers rank augments by win rate. Riot forbids displaying augment win rates, so the numbers are
discarded right after ranking: only the letter, the rank and the fit arrow are stored or shown.
"""
from __future__ import annotations

import gzip
import json
import statistics
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .db import Database, Rating
from .vision import Augment, icon_hash

CDRAGON = "https://raw.communitydragon.org/latest/"
ASSETS = CDRAGON + "plugins/rcp-be-lol-game-data/global/default/"
RATINGS = "https://arammeta.com/api/champions/augment-stats.json"
RATINGS_MAX_AGE = 3 * 86400
RETRY_AFTER = 6 * 3600
MIN_GAMES = 1000                    # per champion and rarity, before any tier is given
MIN_AUGMENT_GAMES = 200             # fewer than this and the augment itself stays unrated
FIT_MARGIN = 0.015                  # smallest difference that counts as a better or worse fit
FIT_CHAMPIONS = 20                  # champions needed before "typical" means anything
BASIS = "win rate, rank of total, fit"    # stored with the ratings; a change forces a fresh download
# Cumulative share of the champion's augments of one rarity, best win rate first.
CUTS = ((0.05, "SSS"), (0.12, "SS"), (0.22, "S"), (0.36, "A"), (0.52, "B"), (0.68, "C"), (0.82, "D"),
        (0.93, "E"), (1.01, "F"))


def fetch(url: str, headers: dict | None = None):
    req = urllib.request.Request(url, headers={
        "User-Agent": "MayhemTiers/1.0", "Accept-Encoding": "gzip", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = res.read()
        if res.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
        return body, res.headers


def ratings_from_stats(stats: dict) -> list[tuple[int, int, Rating]]:
    """Rank each champion's augments within their rarity by win rate, and mark unusual fits.

    "lift" is the win rate with the augment minus the champion's own average, so it can be
    compared between champions. An augment fits when its lift here clearly beats its median lift.
    """
    stats = {int(c): rarities for c, rarities in stats.items() if c.isdigit()}
    lifts: dict[int, list[float]] = {}
    for rarities in stats.values():
        for entries in rarities.values():
            for e in entries:
                if e["g"] >= MIN_AUGMENT_GAMES:
                    lifts.setdefault(e["id"], []).append(e["lift"])
    typical = {a: statistics.median(v) for a, v in lifts.items() if len(v) >= FIT_CHAMPIONS}

    def fit(e) -> int:
        if e["id"] not in typical:
            return 0
        gap = e["lift"] - typical[e["id"]]
        margin = max(FIT_MARGIN, 1 / e["g"] ** 0.5)     # two standard errors of a win rate near 50%
        return (gap > margin) - (gap < -margin)

    rows = []
    for champion, rarities in stats.items():
        for entries in rarities.values():
            if sum(e["g"] for e in entries) < MIN_GAMES:
                continue
            ranked = sorted((e for e in entries if e["g"] >= MIN_AUGMENT_GAMES),
                            key=lambda e: (e["wr"], e["g"]), reverse=True)
            for i, e in enumerate(ranked):
                tier = next(t for cut, t in CUTS if (i + 0.5) / len(ranked) < cut)
                rows.append((champion, e["id"], Rating(tier, i + 1, fit(e), len(ranked))))
    return rows


def update_catalog(db: Database, progress) -> None:
    version = json.loads(fetch(CDRAGON + "content-metadata.json")[0])["version"]
    if db.meta("catalog_version") == version:
        return
    progress(0.0)
    v1 = ASSETS + "v1/"
    by_name = {a["augmentNameId"]: a for a in json.loads(fetch(v1 + "cherry-augments.json")[0])}
    lists = {m["modeName"]: m["augmentList"] for m in json.loads(fetch(v1 + "augment-lists.json")[0])}
    pool = [by_name[n] for n in (p.rsplit("/", 1)[-1] for p in lists["KIWI"])
            if n in by_name and by_name[n]["nameTRA"].strip()]
    champions = [(c["id"], c["alias"], c["name"]) for c in json.loads(fetch(v1 + "champion-summary.json")[0])
                 if 0 < c["id"] < 10000]           # higher ids are variants for other modes
    if len(pool) < 100 or len(champions) < 150:
        raise ValueError("catalogue looks incomplete")

    def load(path):
        return icon_hash(fetch(ASSETS + path.lower().replace("/lol-game-data/assets/", ""))[0])

    paths = sorted({a["augmentLargeIconPath"] for a in pool})
    hashes = {}
    with ThreadPoolExecutor(8) as ex:
        for path, found in zip(paths, ex.map(load, paths)):
            hashes[path] = found
            progress(len(hashes) / len(paths))
    db.replace_catalog(
        champions,
        [(Augment(a["id"], a["nameTRA"].strip(), a["rarity"]), hashes[a["augmentLargeIconPath"]]) for a in pool],
        catalog_version=version)


def update_ratings(db: Database, force=False) -> None:
    now = time.time()
    if db.meta("ratings_basis") != BASIS:          # tiers from an older version mean something else
        db.replace_ratings([], ratings_checked=0, ratings_etag="", ratings_date="", ratings_basis=BASIS)
    patch = ".".join((db.meta("catalog_version") or "").split(".")[:2])
    age = now - float(db.meta("ratings_checked") or 0)
    stale = age > RATINGS_MAX_AGE or (db.meta("ratings_patch") != patch and age > RETRY_AFTER)
    if not (force or stale):
        return
    etag = db.meta("ratings_etag")
    try:
        body, headers = fetch(RATINGS, {"If-None-Match": etag} if etag else None)
    except urllib.error.HTTPError as e:
        if e.code != 304:
            raise
        db.set_meta(ratings_checked=now, ratings_patch=patch)
        return
    rows = ratings_from_stats(json.loads(body))
    if len(rows) < 5000 or len({r[0] for r in rows}) < 100:
        raise ValueError("ratings look incomplete")
    db.replace_ratings(rows, ratings_checked=now, ratings_patch=patch,
                       ratings_etag=headers.get("ETag") or "", ratings_date=headers.get("Last-Modified") or "")


def reason(site: str, error: Exception) -> str:
    if isinstance(error, urllib.error.HTTPError):
        return f"{site} is having trouble (error {error.code})."
    if isinstance(error, OSError):
        return f"No connection to {site}."
    return f"{site} sent data this version cannot read."


def update_all(db: Database, progress=lambda share: None, force=False) -> list[str]:
    """Run both updates independently. A failure keeps the previous data and is reported in plain words."""
    errors = []
    for site, job in (("communitydragon.org", lambda: update_catalog(db, progress)),
                      ("arammeta.com", lambda: update_ratings(db, force))):
        try:
            job()
        except (OSError, ValueError, KeyError, TypeError) as e:
            errors.append(reason(site, e))
    if len(errors) == 2 and all(e.startswith("No connection") for e in errors):
        return ["There is no internet connection."]
    return errors
