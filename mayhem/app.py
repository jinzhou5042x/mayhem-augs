"""Status window, overlay and the two background loops."""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path

import mss
import mss.exception
import numpy as np

from . import __version__, live, ocr, win
from .db import Database, Rating
from .update import update_all
from .vision import Scanner, strip_rect

LOCK = Path("assets") / "mayhem-tiers.lock"
ICON = Path(__file__).parents[1] / "assets" / "icon.ico"
MODE = "KIWI"                                   # Live Client name of ARAM: Mayhem
FITS = {1: ("▲", "#7ddc6b"), -1: ("▼", "#ff7a3d")}   # suits this champion better / worse than most
UNRATED = Rating("?", 0, 0)
COLORS = {"SSS": "#ff4fd8", "SS": "#ff3b4a", "S": "#ff7a3d", "A": "#ffb13d", "B": "#ffe34d", "C": "#7ddc6b",
          "D": "#4dabf7", "E": "#9aa3ad", "F": "#6f7882"}
KEY = "#010203"                                 # transparent colour
BADGE_TOP, BADGE_H, BADGE_W = 136, 50, 140       # 1080p units, above the cards (top edge 193)
SOURCE_URL = "https://arammeta.com/en/?ref=mayhem-tiers"


def scan_interval(level: int, cards_visible: bool) -> float:
    """Seconds between captures. Offers come at the start (level 3), 7 and 11, so look rarely in between."""
    if cards_visible or level <= 3 or level in (6, 7, 10, 11):
        return 0.2                              # visible cards: follow rerolls and hide promptly
    return 3.0


def remove_stale_unpacks(temp: Path, own: Path) -> None:
    """Delete folders a killed copy of this exe left behind. The exe removes its own on a normal exit."""
    for folder in temp.glob("_MEI*"):
        lock = folder / LOCK
        try:
            if folder == own or time.time() - folder.stat().st_ctime < 120:     # may still be starting
                continue
            lock.rename(lock)                   # Windows refuses this while a running copy holds the file
        except OSError:                         # not ours, or in use
            continue
        shutil.rmtree(folder, ignore_errors=True)


class Engine:
    """Shared state. Workers write whole values; the UI thread only reads them."""

    def __init__(self, db: Database, title: str, champion: str | None):
        self.db, self.title, self.fixed = db, title, champion
        self.status = "Starting…"
        self.data_note = ""
        self.cards: tuple = ()                  # ((screen x, Rating), ...)
        self.window = None
        self.champion: tuple[int, str] | None = None
        self.level = 0
        self.ratings: dict[int, Rating] = {}
        self.matcher = db.matcher()
        self.updating = threading.Lock()
        self.stop = threading.Event()

    def start(self):
        for job in (self._scan_loop, self._live_loop, self.update):
            threading.Thread(target=job, daemon=True).start()

    def update(self, force=False):
        if not self.updating.acquire(blocking=False):
            return
        try:
            errors = update_all(self.db, lambda m: setattr(self, "data_note", m), force)
            self.matcher = self.db.matcher()
            if self.champion:
                self.ratings = self.db.ratings(self.champion[0])
            date = (self.db.meta("ratings_date") or "")[5:16]
            note = f"Ratings from {date}" if date else "No ratings downloaded yet"
            self.data_note = note + (f"  (update failed: {'; '.join(errors)[:90]})" if errors else "")
        finally:
            self.updating.release()

    def _live_loop(self):
        while not self.stop.wait(0 if self.status == "Starting…" else 2):
            self.status = self._poll()

    def _poll(self) -> str:
        window = win.game_window(self.title)
        if window is None:
            self.champion, self.level = None, 0
            return "Waiting for a game"
        mode, alias, self.level = (MODE, self.fixed, 0) if self.fixed else (live.current() or (None, None, 0))
        if mode is None:
            self.champion = None
            return "Game loading"
        if mode != MODE:
            self.champion = None
            return "Not an ARAM: Mayhem game. Idle"
        found = self.db.champion(alias) if alias else None
        if found is None:
            self.champion = None
            return "Champion not recognised yet"
        if found != self.champion:
            self.ratings = self.db.ratings(found[0])
            self.champion = found
        if win.exclusive_fullscreen():
            return f"{found[1]}: switch League to Borderless to see ratings"
        return f"Playing {found[1]}" + (f", level {self.level}" if self.level else "") + ("" if self.ratings else " (no ratings)")

    def _scan_loop(self):
        reader = ocr.create_reader()
        scanner = None
        with mss.MSS() as screen:
            while not self.stop.is_set():
                began, found = time.perf_counter(), []
                window = win.game_window(self.title) if self.champion else None
                if window and window[0] and window[1][3] >= 600 and self.matcher:
                    if scanner is None or scanner.matcher is not self.matcher:
                        scanner = Scanner(self.matcher, reader)
                    x, y, w, h = window[1]
                    sx, sy, sw, sh = strip_rect(w, h)
                    try:
                        shot = screen.grab({"left": x + sx, "top": y + sy, "width": sw, "height": sh})
                        found = scanner.scan(np.asarray(shot), w, h)
                    except (mss.exception.ScreenShotError, OSError):
                        found = []
                    ratings = self.ratings
                    self.window = window[1]
                    self.cards = tuple((x + c.x, ratings.get(c.augment.id, UNRATED)) for c in found if c.augment)
                else:
                    self.cards = ()
                    if scanner:
                        scanner.reset()
                self.stop.wait(0.02)
                # Re-evaluated while waiting, so a level-up ends a long pause early.
                while (left := scan_interval(self.level, bool(found)) - (time.perf_counter() - began)) > 0:
                    if self.stop.wait(min(left, 0.2)):
                        break


class App:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.root = root = tk.Tk()
        root.title("Mayhem Tiers")
        root.iconbitmap(default=str(ICON))
        root.resizable(False, False)
        root.configure(bg="#10181d", padx=16, pady=12)
        self.enabled = tk.BooleanVar(value=True)
        self.status, self.note = tk.StringVar(), tk.StringVar()
        label = dict(bg="#10181d", fg="#e8e6e3", anchor="w", font=("Segoe UI", 10))
        small = {**label, "fg": "#9aa3ad", "font": ("Segoe UI", 9)}
        tk.Label(root, textvariable=self.status, width=46, **{**label, "font": ("Segoe UI Semibold", 12)}).pack(fill="x")
        tk.Label(root, textvariable=self.note, wraplength=380, justify="left", **small).pack(fill="x", pady=(2, 8))
        row = tk.Frame(root, bg="#10181d")
        row.pack(fill="x")
        tk.Checkbutton(row, text="Show overlay", variable=self.enabled, selectcolor="#10181d",
                       activebackground="#10181d", activeforeground="#e8e6e3", **label).pack(side="left")
        tk.Button(row, text="Check for updates", relief="flat", bg="#25333b", fg="#e8e6e3", padx=10,
                  command=lambda: threading.Thread(target=engine.update, args=(True,), daemon=True).start()
                  ).pack(side="right")
        link = tk.Label(root, text="Data: AramMeta", cursor="hand2", **{**small, "fg": "#4dabf7"})
        link.pack(fill="x", pady=(8, 0))
        link.bind("<Button-1>", lambda e: webbrowser.open(SOURCE_URL))
        tk.Label(root, wraplength=380, justify="left", text=(
            "Tiers rank augments by win rate on your champion, compared with others of the same rarity. "
            "# is the exact rank. ▲ suits your champion better than most champions, ▼ worse.\n"
            f"v{__version__}. Not endorsed by or affiliated with Riot Games."), **small).pack(fill="x")

        self.overlay = top = tk.Toplevel(root, bg=KEY)
        top.withdraw()
        top.overrideredirect(True)
        top.attributes("-topmost", True, "-transparentcolor", KEY)
        self.canvas = tk.Canvas(top, bg=KEY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        top.update_idletasks()
        win.make_click_through(top)
        self.drawn = None
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()

    def close(self):
        self.engine.stop.set()
        self.root.destroy()

    def tick(self):
        e = self.engine
        self.status.set(e.status)
        self.note.set(e.data_note)
        want = (e.window, e.cards) if e.cards and self.enabled.get() else None
        if want != self.drawn:
            self.drawn = want
            self.draw(want)
        self.root.after(50, self.tick)

    def draw(self, want):
        if want is None:
            self.overlay.withdraw()
            return
        (x, y, w, h), cards = want
        s = h / 1080
        c, bw, bh = self.canvas, BADGE_W * s, BADGE_H * s
        c.delete("all")
        self.overlay.geometry(f"{w}x{int(bh) + 2}+{x}+{y + int(BADGE_TOP * s)}")
        for cx, rating in cards:
            left, tier = cx - x - bw / 2, rating.tier
            c.create_rectangle(left, 1, left + bw, bh, fill="#10181d", outline=COLORS.get(tier, "#9aa3ad"),
                               width=max(2, round(3 * s)))
            c.create_text(left + (bw * 0.34 if rating.rank else bw / 2), bh / 2, text=tier,
                          fill=COLORS.get(tier, "#9aa3ad"), font=("Segoe UI", -int(34 * s), "bold"))
            if rating.rank:
                c.create_text(left + bw * 0.81, bh * (0.72 if rating.fit else 0.5), text=f"#{rating.rank}",
                              fill="#e8e6e3", font=("Segoe UI", -max(10, int(18 * s)), "bold"))
            if rating.fit:
                arrow, colour = FITS[rating.fit]
                c.create_text(left + bw * 0.81, bh * 0.28, text=arrow, fill=colour,
                              font=("Segoe UI", -max(10, int(18 * s)), "bold"))
        right = max(cx for cx, _ in cards) - x + bw / 2 + 8 * s
        size = max(10, int(12 * s))
        c.create_rectangle(right, bh - size * 1.7, right + size * 8.2, bh, fill="#10181d", outline="")
        c.create_text(right + size * 0.5, bh - size * 0.85, text="Data: AramMeta", anchor="w", fill="#c9ced3",
                      font=("Segoe UI", -size))
        self.overlay.deiconify()
        self.overlay.attributes("-topmost", True)


def main():
    parser = argparse.ArgumentParser(prog="MayhemTiers")
    parser.add_argument("--window-title", default=win.GAME_TITLE, help="development: window to watch")
    parser.add_argument("--champion", help="development: skip the Live Client API and use this champion")
    args = parser.parse_args()
    win.set_dpi_aware()
    if getattr(sys, "frozen", False):
        held = open(Path(sys._MEIPASS) / LOCK)  # kept open until exit
        threading.Thread(target=remove_stale_unpacks, daemon=True,
                         args=(Path(tempfile.gettempdir()), Path(sys._MEIPASS))).start()
    engine = Engine(Database(), args.window_title, args.champion)
    app = App(engine)
    engine.start()
    app.root.mainloop()
