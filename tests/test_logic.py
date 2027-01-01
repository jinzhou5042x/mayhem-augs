import numpy as np
import pytest

from mayhem import live, update
from mayhem.app import remove_stale_unpacks, scan_interval
from mayhem.db import Database
from mayhem.vision import Augment, Matcher


def entries(n, games=1000):
    return [dict(id=i, g=games, pick=i / 100, wr=0.6 - i / 100) for i in range(n)]


def test_tiers_rank_by_win_rate():
    rows = update.tiers_from_stats({"103": {"kGold": entries(20) + [dict(id=99, g=50, pick=1, wr=0.9)]}})
    tiers = {a: t for _, a, t in rows}
    assert " ".join(tiers[i] for i in range(20)) == "SSS SS S S A A A B B B C C C C D D E E E F"
    assert 99 not in tiers                          # too few games


def test_ratings_from_an_older_basis_are_dropped(tmp_path, monkeypatch):
    db = Database(tmp_path / "t.db")
    db.replace_ratings([(1, 2, "S")], ratings_etag="old", ratings_checked=9e12)
    sent = []
    monkeypatch.setattr(update, "fetch", lambda url, headers=None: sent.append(headers) or (b"{}", {}))
    with pytest.raises(ValueError):
        update.update_ratings(db, lambda m: None)
    assert sent == [None] and db.tiers(1) == {}


@pytest.mark.parametrize("level,cards,want", [
    (0, False, 0.2), (3, False, 0.2), (4, False, 3), (5, False, 3), (6, False, 0.2), (7, False, 0.2), (8, False, 3), (9, False, 3), (10, False, 0.2), (11, False, 0.2),
    (12, False, 3), (18, False, 3), (8, True, 0.2), (15, True, 0.2)])
def test_scan_interval(level, cards, want):
    assert scan_interval(level, cards) == want


def test_only_our_stale_unpack_folders_are_removed(tmp_path):
    for name in ("_MEI1", "_MEI2", "_MEI3"):
        (tmp_path / name / "assets").mkdir(parents=True)
    for name in ("_MEI1", "_MEI2"):
        (tmp_path / name / "assets" / "mayhem-tiers.marker").touch()
    remove_stale_unpacks(tmp_path, tmp_path / "_MEI2")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["_MEI2", "_MEI3"]


def test_small_samples_are_unrated():
    assert update.tiers_from_stats({"1": {"kGold": entries(20, games=5)}}) == []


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
    db.replace_ratings([(1, 2, "S")], ratings_basis=update.BASIS)
    monkeypatch.setattr(update, "fetch", lambda *a, **k: (b"{}", {}))
    assert len(update.update_all(db, force=True)) == 2
    assert db.tiers(1) == {2: "S"}
