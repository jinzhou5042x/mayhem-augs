"""The window, the badges over the game and the two background loops."""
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

from PIL import ImageTk

from . import __version__, live, ocr, paint, win
from .db import Database, Rating
from .update import update_all
from .vision import Scanner, strip_rect

LOCK = Path("assets") / "mayhem-augs.lock"
ICON = Path(__file__).parents[1] / "assets" / "icon.ico"
MODE = "KIWI"                                   # Live Client name of ARAM: Mayhem
UPDATE_EVERY, RETRY_EVERY = 6 * 3600, 600       # seconds; most checks only ask whether there is a new patch
UNRATED = Rating("?", 0, 0, 0)
SOURCE_URL = "https://arammeta.com/en/?ref=mayhem-augs"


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
        self.state = ("Waiting for a game", "")     # title, and what to do about it
        self.busy = False                       # an update is running
        self.progress: float | None = None      # share of the first download, while it runs
        self.errors: list[str] = []
        self.checked = 0.0                      # when an update asked for by the user succeeded
        self.next_update = float("inf")         # set when an update ends
        self.date = self._date()
        self.reads_titles = True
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

    def _date(self) -> str:
        """Day of the ratings in use, such as "31 Dec 2026"."""
        return (self.db.meta("ratings_date") or "")[5:16].lstrip("0")

    def message(self) -> tuple[str, str]:
        """What the window says: the game first, then whatever needs the user."""
        title, note = self.state
        if self.busy and not self.date:
            return "Getting the ratings", note
        if self.errors and not note:
            return title if self.date else "No ratings yet", "\n".join(["The update failed."] * bool(self.date) + self.errors)
        if not self.reads_titles and not note:
            return title, "Some augments stay unrated. To rate them all,\nadd English in Windows language settings."
        return title, note

    def update(self, force=False):
        if not self.updating.acquire(blocking=False):
            return
        self.busy = True
        try:
            if force:
                self.errors = []
            self.errors = update_all(self.db, lambda share: setattr(self, "progress", share), force)
            self.matcher = self.db.matcher()
            if self.champion:
                self.ratings = self.db.ratings(self.champion[0])
            self.date = self._date()
            if force and not self.errors:
                self.checked = time.time()
        finally:
            self.next_update = time.time() + (RETRY_EVERY if self.errors else UPDATE_EVERY)
            self.progress, self.busy = None, False
            self.updating.release()

    def _live_loop(self):
        while True:
            self.state = self._poll()
            if time.time() > self.next_update and not self.cards:
                self.next_update = float("inf")
                threading.Thread(target=self.update, daemon=True).start()
            if self.stop.wait(2):
                return

    def _poll(self) -> tuple[str, str]:
        window = win.game_window(self.title)
        if window is None:
            self.champion, self.level = None, 0
            return "Waiting for a game", ""
        mode, alias, self.level = (MODE, self.fixed, 0) if self.fixed else (live.current() or (None, None, 0))
        found = self.db.champion(alias) if alias and mode == MODE else None
        if found is None:
            self.champion = None
            return ("Only for ARAM: Mayhem" if mode not in (None, MODE) else "The game is loading"), ""
        if found != self.champion:
            self.ratings = self.db.ratings(found[0])
            self.champion = found
        if win.exclusive_fullscreen():
            return "Switch to Borderless", "In League press Esc, open Video\nand set Window Mode to Borderless."
        if self.date and not self.ratings:
            return found[1], f"Too few games with {found[1]} to rate augments."
        return found[1], ""

    def _scan_loop(self):
        reader = ocr.create_reader()
        self.reads_titles = reader is not None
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
    """The window. Everything in it is one picture with three places that react."""

    def __init__(self, engine: Engine):
        self.engine, self.db = engine, engine.db
        self.hidden = self.db.meta("hidden") == "1"
        self.ring = None                        # control reached with Tab
        self.drawn = self.painted = None
        self.root = root = tk.Tk()
        root.withdraw()
        root.title(f"Mayhem Augs {__version__}")
        root.iconbitmap(default=str(ICON))
        root.resizable(False, False)
        self.view = tk.Label(root, bd=0, highlightthickness=0, bg=paint.WHITE)
        self.view.pack()
        self.controls = ((paint.SHOW, self.toggle), (paint.UPDATE, self.update),
                         (paint.SOURCE, lambda: webbrowser.open(SOURCE_URL)))
        self.view.bind("<Button-1>", self.click)
        self.view.bind("<Motion>", lambda e: self.view.configure(cursor="hand2" if self.at(e) is not None else ""))
        root.bind("<Tab>", lambda e: self.move(1))
        root.bind("<Shift-Tab>", lambda e: self.move(-1))
        for key in ("<space>", "<Return>"):
            root.bind(key, lambda e: self.ring is not None and self.press(self.ring))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.update_idletasks()
        place = [int(n) for n in (self.db.meta("window") or "").split(",") if n]
        if len(place) == 2 and win.on_a_screen(place[0] + 60, place[1] + 20):
            root.geometry(f"+{place[0]}+{place[1]}")
        self.overlay = win.Overlay()
        self.tick()
        win.colour_title_bar(root, paint.WHITE, paint.DARK)
        root.deiconify()

    def at(self, event) -> int | None:
        x, y = event.x / self.scale, event.y / self.scale
        return next((i for i, ((x0, y0, x1, y1), _) in enumerate(self.controls) if x0 <= x <= x1 and y0 <= y <= y1), None)

    def click(self, event):
        self.ring = None
        if (found := self.at(event)) is not None:
            self.press(found)

    def press(self, control: int):
        self.controls[control][1]()
        self.paint()

    def move(self, step: int):
        self.ring = (0 if step > 0 else 2) if self.ring is None else (self.ring + step) % 3
        self.paint()
        return "break"

    def toggle(self):
        self.hidden = not self.hidden
        self.db.set_meta(hidden=int(self.hidden))
        self.show_badges()

    def update(self):
        if not self.engine.busy:
            self.engine.busy = True
            threading.Thread(target=self.engine.update, args=(True,), daemon=True).start()

    def close(self):
        self.engine.stop.set()
        if self.root.state() == "normal":
            self.db.set_meta(window=f"{self.root.winfo_x()},{self.root.winfo_y()}")
        self.root.destroy()

    def tick(self):
        if win.asked_forward():
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        self.show_badges()
        self.paint()
        self.root.after(50, self.tick)

    def paint(self):
        e = self.engine
        title, note = e.message()
        loading = e.busy and not e.date
        share = e.progress or 0
        count = 3 if self.hidden or not loading else int(share * 3)
        update = (f"Updating {share:.0%}" if loading else "Updating" if e.busy else "Try again" if e.errors
                  else "Up to date" if time.time() < e.checked + 3 else "Update")
        source = "Ratings by AramMeta" + (f", {e.date}" if e.date else "")
        self.scale = win.scale(self.root)
        want = (self.scale, title, note, count, self.hidden, "Show in game" if self.hidden else "Hide in game", update, source, self.ring)
        if want != self.painted:
            self.painted = want
            self.picture = ImageTk.PhotoImage(paint.window(*want))
            self.view.configure(image=self.picture)

    def show_badges(self):
        e = self.engine
        want = (e.window, e.cards, e.champion) if e.cards and e.champion and not self.hidden else None
        if want == self.drawn:
            return
        self.drawn = want
        if want is None:
            self.overlay.hide()
            return
        (x, y, w, h), cards, champion = want
        image, top = paint.badges(w, h, champion[1], [(cx - x, rating) for cx, rating in cards])
        self.overlay.show(image, x, y + top)


def main():
    parser = argparse.ArgumentParser(prog="MayhemAugs")
    parser.add_argument("--window-title", default=win.GAME_TITLE, help="development: window to watch")
    parser.add_argument("--champion", help="development: skip the Live Client API and use this champion")
    args = parser.parse_args()
    win.set_dpi_aware()
    if not win.only_copy(args.window_title):
        return
    if getattr(sys, "frozen", False):
        held = open(Path(sys._MEIPASS) / LOCK)  # kept open until exit
        threading.Thread(target=remove_stale_unpacks, daemon=True,
                         args=(Path(tempfile.gettempdir()), Path(sys._MEIPASS))).start()
    engine = Engine(Database(), args.window_title, args.champion)
    app = App(engine)
    engine.start()
    app.root.mainloop()
