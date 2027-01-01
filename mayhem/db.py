"""Local SQLite store: augment catalogue, icon hashes and ratings. Win rates are never stored."""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from dataclasses import astuple, dataclass
from pathlib import Path

import numpy as np

from .vision import Augment, Matcher


@dataclass(frozen=True)
class Rating:
    tier: str
    rank: int                           # 1 is best among the champion's augments of that rarity
    fit: int                            # 1 suits this champion better than most, -1 worse, 0 typical
    total: int                          # how many were ranked


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS champions(id INTEGER PRIMARY KEY, alias TEXT NOT NULL, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS augments(id INTEGER PRIMARY KEY, name TEXT NOT NULL, rarity TEXT NOT NULL, hash BLOB NOT NULL);
DROP TABLE IF EXISTS scores;
CREATE TABLE IF NOT EXISTS places(champion INTEGER, augment INTEGER, tier TEXT NOT NULL, rank INTEGER NOT NULL,
  fit INTEGER NOT NULL, total INTEGER NOT NULL, PRIMARY KEY(champion, augment)) WITHOUT ROWID;
"""


def default_path() -> Path:
    home = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    folder, earlier = home / "MayhemAugs", home / "MayhemTiers"     # the app's name up to 1.5.0
    if earlier.exists() and not folder.exists():
        earlier.rename(folder)
    return folder / "data.db"


class Database:
    """Opens a short-lived connection per call, so it is safe to share between threads."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path or default_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._open()) as con:
            con.executescript(SCHEMA)

    def _open(self):
        return sqlite3.connect(self.path, timeout=10)

    def _rows(self, sql, args=()):
        with closing(self._open()) as con:
            return con.execute(sql, args).fetchall()

    def meta(self, key: str) -> str | None:
        rows = self._rows("SELECT value FROM meta WHERE key=?", (key,))
        return rows[0][0] if rows else None

    def set_meta(self, **values) -> None:
        with closing(self._open()) as con, con:
            self._put_meta(con, values)

    @staticmethod
    def _put_meta(con, values):
        con.executemany("INSERT OR REPLACE INTO meta VALUES(?,?)", [(k, str(v)) for k, v in values.items()])

    def replace_catalog(self, champions, augments, **meta) -> None:
        """augments: iterable of (Augment, hash). Atomic: readers see all of it or none."""
        with closing(self._open()) as con, con:
            con.execute("DELETE FROM champions")
            con.executemany("INSERT INTO champions VALUES(?,?,?)", champions)
            con.execute("DELETE FROM augments")
            con.executemany("INSERT INTO augments VALUES(?,?,?,?)",
                            [(a.id, a.name, a.rarity, np.packbits(h).tobytes()) for a, h in augments])
            self._put_meta(con, meta)

    def replace_ratings(self, rows, **meta) -> None:
        """rows: iterable of (champion id, augment id, Rating)."""
        with closing(self._open()) as con, con:
            con.execute("DELETE FROM places")
            con.executemany("INSERT INTO places VALUES(?,?,?,?,?,?)", [(c, a, *astuple(r)) for c, a, r in rows])
            self._put_meta(con, meta)

    def champion(self, key: str) -> tuple[int, str] | None:
        """Look up by internal alias or English display name."""
        rows = self._rows("SELECT id, name FROM champions WHERE alias=? COLLATE NOCASE OR name=? COLLATE NOCASE ORDER BY id",
                          (key, key))
        return rows[0] if rows else None

    def ratings(self, champion_id: int) -> dict[int, Rating]:
        rows = self._rows("SELECT augment, tier, rank, fit, total FROM places WHERE champion=?", (champion_id,))
        return {r[0]: Rating(*r[1:]) for r in rows}

    def matcher(self) -> Matcher | None:
        rows = self._rows("SELECT id, name, rarity, hash FROM augments")
        if not rows:
            return None
        hashes = np.array([np.unpackbits(np.frombuffer(r[3], np.uint8))[:255] for r in rows]).astype(bool)
        return Matcher([Augment(*r[:3]) for r in rows], hashes)
