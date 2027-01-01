<img src="assets/logo.png" width="160" alt="Mayhem Tiers logo: three augment cards rated D, SSS and A above the word ARAM">

# Mayhem Tiers

**Two augments look equally good. Which one is better on *your* champion?**

A small Windows 11 overlay for **League of Legends ARAM: Mayhem** (English client). When augment cards appear, it shows a tier from **SSS to F**, the exact rank, and whether the augment suits your champion better than most, above each card. It detects your champion by itself, follows rerolls and disappears once you pick.

## Download

**[Download MayhemTiers.exe](https://github.com/jinzhou5042x/League-augments-recommendation/releases/latest/download/MayhemTiers.exe)** (about 55 MB, one file, nothing to install)

All versions, with SHA-256 checksums, are on the [Releases page](https://github.com/jinzhou5042x/League-augments-recommendation/releases).

- **Requires** 64-bit Windows 11 and the English League client.
- **SmartScreen** may warn on first run because the exe is not code-signed: choose **More info → Run anyway**, or [build it yourself](#build-from-source).
- **To update**, close the app and replace the exe. Ratings update on their own.
- **To uninstall**, delete the exe and the folder `%LOCALAPPDATA%\MayhemTiers`.

Read [Account safety and Riot policy](#account-safety-and-riot-policy) before using it.

## Use it

1. In a game: **Esc → Video → Window Mode → Borderless**. Overlays cannot draw over exclusive fullscreen.
2. Run `MayhemTiers.exe`. The first start downloads the icon catalogue and ratings (a few seconds).
3. Play. The status window shows `Playing <champion>, level <n>` once it has recognised you. Close that window to quit.

| Badge | Meaning |
| --- | --- |
| **SSS** pink, **SS** red, **S** orange | Top 5%, next 7%, next 10% |
| **A** amber, **B** yellow, **C** green | Next 14%, next 16%, next 16% |
| **D** blue, **E** grey, **F** dark grey | Next 14%, next 11%, last 7% |
| **#8** | Exact rank among your champion's augments of that rarity; #1 is best |
| **▲** / **▼** | Does clearly better / worse on your champion than on a typical champion |
| **?** | Recognised, but there is no data for it on your champion |
| no badge | Not recognised with confidence, or not an augment (Stat Anvil shards, for example) |

### Two similar cards?

1. Compare the **#** numbers. They separate two cards with the same letter.
2. If the numbers are close, treat the cards as equal and prefer the one with **▲**, or the one that fits your build. Neighbouring ranks are often within the noise of the data.

The arrow and the rank answer different questions. An augment can be strong on everyone (**S**, no arrow), or middling overall yet unusually good on you (**B ▲**). The rank already includes that effect, so a **B ▲** is still a B.

### What a tier means

A tier ranks augments by **win rate on your champion**, compared with others of the same rarity. Augments with fewer than 200 recorded games on that champion show **?**. Win rate is correlation, not proof: it does not know your build or team.

Riot prohibits *displaying* augment win rates in any app or overlay. The app never shows or stores the numbers, only the letter, rank and arrow, but ratings derived from win rate are a grey area that Riot's policy does not address. Ranking by pick rate would be the more cautious choice.

## Account safety and Riot policy

What the app does:

- Asks Riot's documented [Live Client Data API](https://developer.riotgames.com/docs/lol) (`127.0.0.1:2999`) for the game mode and your own champion and level. Other players' entries are discarded.
- Takes an ordinary screen capture of one strip across the cards, only while an ARAM: Mayhem game is the foreground window (see [Schedule](#schedule)). Images stay in memory and are never saved or sent.
- Draws its own separate, click-through window.

What it never does: open the game process, read its memory, inject, hook, send input, use the League Client (LCU) API, read game files, or show enemy information.

Things to know:

- **No third-party tool can promise zero risk.** Riot does not approve screen-reading overlays in general, and its policy does not mention tiers or ranks; it bans augment *win rates* and apps that *dictate* decisions. This app shows a tier on every card and never tells you which to pick.
- **This project is not registered with, reviewed or approved by Riot.** Riot's policy asks products that serve players to [register](https://developer.riotgames.com/). Use it at your own risk.

## Data

| Data | Source | Updated |
| --- | --- | --- |
| Augment names, icons, Mayhem pool, champions | [CommunityDragon](https://www.communitydragon.org/) (extracted Riot game files) | Checked at start; downloaded when the patch changes |
| Augment win rate per champion (reduced to tier, rank and arrow) | [Data: AramMeta](https://arammeta.com/en/?ref=mayhem-tiers), under its [data-use terms](https://github.com/Lanternko/arammeta#data-use-terms) | One conditional request every 3 days, or soon after a patch |

- AramMeta's numbers are a sample of games, not Riot's full population, and its JSON is not a guaranteed-stable API. If a download fails or looks incomplete, the previous data stays in use and the status window says so.
- Its terms forbid republishing the raw tables, so neither this repository nor the exe contains ratings. Each user's copy downloads them.
- Everything lives in `%LOCALAPPDATA%\MayhemTiers\data.db` (SQLite). Delete it to start fresh. Nothing else is kept: the exe unpacks to a temporary folder that it removes on exit, and a folder left by a crash is removed at the next start.

## How recognition works

1. **Find the cards** by their bright frame and dark panel, in the 3- and 4-card layouts.
2. **pHash the icon** (OpenCV DCT, 255 bits) and list every augment with matching art.
3. **Confirm with the title**, read by Windows' built-in offline OCR. This is necessary: Riot reuses identical art for different augments and for Stat Anvils, and some augments show your champion's spell icon instead.

If the two disagree, no badge is shown. Cards are only re-read when their pixels change. A reroll or hover effect can hide a card for a moment, so a badge is held briefly instead of flickering.

### Schedule

Augments are offered at fixed levels, so the app looks often only around them:

| Your level | Screen checked every |
| --- | --- |
| 1 to 3 | 200 ms |
| 4 to 5 | 3 s |
| 6 to 7 | 200 ms |
| 8 to 9 | 3 s |
| 10 to 11 | 200 ms |
| 12 and up | 3 s |
| any, while cards are on screen | 200 ms |

## Limits

- Tested on real screenshots from 1024x768 to 3440x1440. Other HUD scales, and a 4-card offer on narrow (5:4, 4:3) screens, are untested.
- Offers after level 12 can take up to 3 s to get a badge.
- English client only. Needs Windows' English OCR (included with English Windows). Without it, only augments with unique art are rated.
- If a patch moves the cards, adjust the numbers at the top of `mayhem/vision.py`.

## Build from source

Python 3.12, 64-bit:

```powershell
.\build.ps1                                  # creates .venv and dist\MayhemTiers.exe
.venv\Scripts\python.exe main.py             # run without building
.venv\Scripts\python.exe -m pytest           # downloads test screenshots on first run
```

| File | Role |
| --- | --- |
| `mayhem/vision.py` | Card detection, pHash, matching |
| `mayhem/ocr.py` | Windows OCR |
| `mayhem/live.py` | Live Client Data API |
| `mayhem/update.py`, `db.py` | Downloads, tiers, SQLite |
| `mayhem/win.py`, `app.py` | Window lookup, overlay, UI, scan schedule |
| `assets/make_icon.py` | Draws the icon and logo (`uv run assets/make_icon.py`) |

Test screenshots come from [Reroll](https://github.com/spkesDE/Reroll) (MIT) and are downloaded, not included here.

The logo is original artwork, lettered in [Lilita One](https://fonts.google.com/specimen/Lilita+One) (SIL Open Font License).

---

Mayhem Tiers isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
