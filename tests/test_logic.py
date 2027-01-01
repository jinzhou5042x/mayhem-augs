import time
import urllib.error

import numpy as np
import pytest

from mayhem import app, live, paint, update
from mayhem.app import LOCK, remove_stale_unpacks, scan_interval
from mayhem.db import Database, Rating
from mayhem.vision import Augment, Matcher, strip_rect


def entries(n, games=1000):
    return [dict(id=i, g=games, pick=i / 100, wr=0.6 - i / 100, lift=0.1 - i / 100) for i in range(n)]


def test_tiers_rank_by_win_rate():
    rows = update.ratings_from_stats({"103": {"kGold": entries(20) + [dict(id=99, g=50, pick=1, wr=0.9, lift=0.4)]}})
    tiers = {a: r.tier for _, a, r in rows}
    assert [r.rank for *_, r in rows] == list(range(1, 21)) and not any(r.fit for *_, r in rows)
    assert " ".join(tiers[i] for i in range(20)) == "SSS SS S S A A A B B B C C C C D D E E E F"
    assert 99 not in tiers and {r.total for *_, r in rows} == {20}      # too few games, so not counted


def test_ratings_from_an_older_basis_are_dropped(tmp_path, monkeypatch):
    db = Database(tmp_path / "t.db")
    db.replace_ratings([(1, 2, Rating("S", 3, 1, 40))], ratings_etag="old", ratings_checked=9e12)
    sent = []
    monkeypatch.setattr(update, "fetch", lambda url, headers=None: sent.append(headers) or (b"{}", {}))
    with pytest.raises(ValueError):
        update.update_ratings(db)
    assert sent == [None] and db.ratings(1) == {}


@pytest.mark.parametrize("level,cards,want", [
    (0, False, 0.2), (3, False, 0.2), (4, False, 3), (5, False, 3), (6, False, 0.2), (7, False, 0.2), (8, False, 3), (9, False, 3), (10, False, 0.2), (11, False, 0.2),
    (12, False, 3), (18, False, 3), (8, True, 0.2), (15, True, 0.2)])
def test_scan_interval(level, cards, want):
    assert scan_interval(level, cards) == want


def test_only_our_dead_unpack_folders_are_removed(tmp_path, monkeypatch):
    for name in ("dead", "own", "running", "other"):
        (tmp_path / f"_MEI{name}" / "assets").mkdir(parents=True)
        if name != "other":
            (tmp_path / f"_MEI{name}" / LOCK).touch()
    left = lambda: sorted(p.name[4:] for p in tmp_path.iterdir())
    with open(tmp_path / "_MEIrunning" / LOCK):
        remove_stale_unpacks(tmp_path, tmp_path / "_MEIown")
        assert left() == ["dead", "other", "own", "running"]    # too new: may still be starting
        now = time.time()
        monkeypatch.setattr(time, "time", lambda: now + 600)
        remove_stale_unpacks(tmp_path, tmp_path / "_MEIown")
        assert left() == ["other", "own", "running"]


def test_fit_compares_with_other_champions():
    def stats(lift, games=10000):
        return {"kGold": [dict(id=7, g=games, wr=0.5 + lift, lift=lift)]}
    others = {str(i): stats(0.01) for i in range(100, 125)}
    rows = update.ratings_from_stats({**others, "1": stats(0.05), "2": stats(-0.03), "3": stats(0.02),
                                      "4": stats(0.05, games=1000)})
    fit = {c: r.fit for c, _, r in rows}
    assert [fit[c] for c in (1, 2, 3, 4, 100)] == [1, -1, 0, 1, 0]
    assert all(r.fit == 0 for *_, r in update.ratings_from_stats({"1": stats(0.05), "2": stats(-0.03)}))


def test_badges_stay_out_of_the_captured_strip():
    for height in (768, 1080, 1440, 2160):
        image, top = paint.badges(1920, height, "Nunu & Willump", [(900, Rating("SSS", 1, 1, 50))])
        assert top + image.height <= strip_rect(1920, height)[1]


def test_failures_are_told_in_plain_words(tmp_path, monkeypatch):
    def offline(*args):
        raise urllib.error.URLError("[Errno 11001] getaddrinfo failed")
    monkeypatch.setattr(update, "fetch", offline)
    assert update.update_all(Database(tmp_path / "t.db")) == ["There is no internet connection."]


def test_settings_survive_the_new_name(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    Database(tmp_path / "MayhemTiers" / "data.db").set_meta(hidden=1)
    assert Database().meta("hidden") == "1" and not (tmp_path / "MayhemTiers").exists()
    assert Database().meta("hidden") == "1"


def test_an_open_window_keeps_updating_and_retries(tmp_path, monkeypatch):
    results = [["No connection to arammeta.com."], [], []]
    calls = []
    monkeypatch.setattr(app, "update_all", lambda *args: calls.append(1) or results.pop(0))
    monkeypatch.setattr(app, "RETRY_EVERY", 0)
    engine = app.Engine(Database(tmp_path / "t.db"), "no such window", None)
    monkeypatch.setattr(engine, "_poll", lambda: ("Waiting for a game", ""))
    monkeypatch.setattr(engine.stop, "wait", lambda seconds: time.sleep(0.05) or len(calls) > 1 and not engine.busy)
    engine.update()
    assert engine.errors
    engine._live_loop()
    assert len(calls) == 2 and not engine.errors
    assert engine.next_update > time.time() + 5 * 3600


def test_small_samples_are_unrated():
    assert update.ratings_from_stats({"1": {"kGold": entries(20, games=5)}}) == []


def test_own_player_ignores_others():
    players = [{"riotId": "Foe#1", "rawChampionName": "game_character_displayname_Zed", "level": 9},
               {"riotId": "Me#NA1", "rawChampionName": "game_character_displayname_MonkeyKing", "level": 11}]
    assert live.own_player("Me#NA1", players) == ("MonkeyKing", 11)
    assert live.own_player("Ghost#1", players) == (None, 0)
    assert live.own_player("", players) == (None, 0)


@pytest.fixture
def matcher():
    names = ["Overflow", "Ethereal Weapon", "Upgrade Sheen", "Ravenous Bind"]
    return Matcher([Augment(i, n, "kGold") for i, n in enumerate(names)], np.zeros((4, 255), bool))


@pytest.mark.parametrize("icon,title,want", [
    ([0, 1], "Overflow", 0), ([0, 1], "Ethereal Weap0n", 1),
    ([], "Ravenous Bind", 3),                       # spell icon: title alone decides
    ([2], "Magic Penetration Shard", None),         # stat anvil reusing augment art
    ([2], "", None), ([2], None, 2), ([0, 1], None, None),
])
def test_identify(matcher, icon, title, want):
    got = matcher.identify(icon, title)
    assert (got and got.id) == want


def test_failed_update_keeps_old_data(tmp_path, monkeypatch):
    db = Database(tmp_path / "t.db")
    db.replace_ratings([(1, 2, Rating("S", 3, 1, 40))], ratings_basis=update.BASIS)
    monkeypatch.setattr(update, "fetch", lambda *a, **k: (b"{}", {}))
    assert len(update.update_all(db, force=True)) == 2
    assert db.ratings(1) == {2: Rating("S", 3, 1, 40)}
