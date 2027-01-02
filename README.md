<img src="assets/logo.png" width="140" alt="Mayhem Augs logo, three little monsters piled up after a brawl with the winner on top">

# Mayhem Augs

Mayhem Augs rates every augment you are offered in League of Legends ARAM: Mayhem from SSS to F, so you can tell two good looking augments apart before the timer runs out.

![Three augment cards offered to Nasus in a game. Recursion is S and number 9 of 67, Holy Snowball is E and number 44 of 49, Bread And Butter is S and number 14 of 67](assets/game.jpg)

The letter goes from **SSS** to **F**. The red winner carries the S ratings, the grumpy one A to C, and the squashed one D to F. The number is the exact place among all augments of that rarity on your champion. **Better on** or **Worse on** appears when an augment works out clearly differently on your champion than on most others. That is already part of the rating, so you never have to add it up yourself.

If two numbers are close, treat the augments as equal and take the one that fits your build.

## Get it

**[Download MayhemAugs.exe](https://github.com/jinzhou5042x/mayhem-augs/releases/latest/download/MayhemAugs.exe)** and open it. There is nothing to install. It needs 64-bit Windows 11 and the English League client. For anything else, [ask your agent to adapt it](#ask-your-agent-to-adapt-it).

Windows may warn you the first time because the file is not signed. Choose **More info**, then **Run anyway**, or [build it yourself](#build-it-yourself).

League has to run in Borderless mode, which you find in the game under **Esc**, **Video**, **Window Mode**. Mayhem Augs reminds you if it does not.

<img src="assets/window.png" width="380" alt="The Mayhem Augs window while it waits for a game">

Leave the window open and play. It finds your champion by itself, follows rerolls and gets out of the way once you pick. Close the window to quit.

![The whole screen of a game with the ratings above the augment cards](assets/screen.jpg)

To update, close it and replace the file. To remove it, delete the file and the folder `%LOCALAPPDATA%\MayhemAugs`.

## Is it safe for my account?

No tool from outside Riot can promise that. This one is not registered with, reviewed or approved by Riot, and you use it at your own risk.

It asks [Riot's own interface for running games](https://developer.riotgames.com/docs/lol) which mode you are in, and for your champion and level. It takes a picture of the strip where the cards appear, only while an ARAM: Mayhem game is in front, and never saves or sends it. The ratings are drawn in a separate window that your mouse passes through.

It does not open the game process, read its memory or files, change anything in it, press keys, or show you anything about your opponents.

Riot does not allow apps to show augment win rates or to decide for the player. Mayhem Augs never shows or keeps a win rate and never tells you what to pick, but its ratings are derived from win rates, and Riot's rules do not say whether that is fine.

## Where the ratings come from

Win rates come from [AramMeta](https://arammeta.com/en/?ref=mayhem-augs) under its [terms of use](https://github.com/Lanternko/arammeta#data-use-terms). Augment names and icons come from [CommunityDragon](https://www.communitydragon.org/). Your copy downloads both on its first start and looks for a new patch every six hours and for newer ratings every three days, for as long as it is open. If that fails it tries again after ten minutes and keeps the ratings it has.

Augments are ranked by win rate against others of the same rarity on the same champion. The top 5% are SSS, and the next steps end at 12% (SS), 22% (S), 36% (A), 52% (B), 68% (C), 82% (D) and 93% (E). With fewer than 200 games on your champion, or none published by AramMeta because hardly anybody takes it there, an augment shows **No rating**. A win rate does not know your build or your team.

## When a card has no rating

Nothing is shown when the app is not sure which augment it sees, or when the card is not an augment, such as a Stat Anvil shard. Offers after level 12 can take up to three seconds. The English text recognition of Windows is needed for augments that share an icon and for those that upgrade one of your abilities.

It was tested in a real game at 2560x1440 and on screenshots from 1024x768 to 3440x1440. Other HUD sizes, and four cards on narrow screens, are untested.

## Ask your agent to adapt it

On a Mac, with a League client in another language, or want it to look different? Copy this into Claude Code, Codex or another coding agent. Change the first line to what you want.

```text
I want to use Mayhem Augs on my computer, with my League client in
my language.

It is a small app that shows a rating from SSS to F above each
augment offered in League of Legends ARAM: Mayhem. It was made for
64-bit Windows 11 and the English client, so it may not work on my
computer as it is. Download it from
https://github.com/jinzhou5042x/mayhem-augs, read README.md, look
at which system, screen and client language I have, and adapt it
until it runs here. Install what it needs and decide the technical
questions yourself. Ask me only what you cannot find out.

What depends on the system: taking the picture of the screen,
reading the augment titles (Windows text recognition, English),
the see-through window over the game, and the build. Recognizing
the icons, the ratings and the drawing should work anywhere.

My League account must stay safe. The app may only take pictures
of the screen and ask Riot's Live Client Data API on this
computer. Never read or change the game's memory or files, never
hook into the game, never press keys or move the mouse, and never
show win rates or tell me which augment to pick. If what I want
needs any of that, tell me instead of building it.

Draw nothing over the strip of the screen where the app recognizes
the augments (STRIP_Y in mayhem/vision.py). Keep "Data: AramMeta"
visible beside the ratings and the line about Riot Games in the
window.

The tests use real screenshots, so try your work without starting
a game. When it runs, open it for me and tell me in plain words
how I start it next time, what you changed and what you could not
test.
```

## Build it yourself

With 64-bit Python 3.12

```powershell
.\build.ps1                            # creates .venv and dist\MayhemAugs.exe
.venv\Scripts\python.exe main.py       # runs it without building
.venv\Scripts\python.exe -m pytest     # fetches test screenshots the first time
```

| File | What it does |
| --- | --- |
| `mayhem/vision.py`, `ocr.py` | Finds the cards, compares the icons and confirms with the title |
| `mayhem/live.py` | Asks the running game for champion and level |
| `mayhem/update.py`, `db.py` | Downloads, ranks and stores the ratings |
| `mayhem/paint.py` | Draws the ratings and the window |
| `mayhem/app.py`, `win.py` | Window, overlay and timing |
| `assets/draw.py` | Turns the drawings into the icon and the pictures, see the first lines of the file |

Cards are offered at fixed levels, so the screen is checked five times a second up to level 3, at levels 6, 7, 10 and 11, and while cards are visible. At other times it is checked every three seconds. If a patch moves the cards, change the numbers at the top of `mayhem/vision.py` and `mayhem/paint.py`.

Mayhem Augs is free to use, change and share under the [MIT License](LICENSE). The test screenshots come from [Reroll](https://github.com/spkesDE/Reroll) (MIT). The lettering is [Lilita One](https://fonts.google.com/specimen/Lilita+One) and [Fredoka](https://fonts.google.com/specimen/Fredoka), both under the SIL Open Font License.

Mayhem Augs isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
