# Magic Card Viewer

A tiny, minimal desktop app (Qt / PySide6, no browser) that shows a random
Magic: The Gathering card from [Scryfall](https://scryfall.com/docs/api).

## Download

**[⬇ Download page](https://zmunro.github.io/Magic-Card-Explorer/)** — picks the
right file for your computer automatically.

Or take one directly:

| Your computer | Download |
| --- | --- |
| **Mac** — Apple silicon (M1 and later) | [Magic-Card-Explorer-macOS-Apple-Silicon.dmg](https://github.com/zmunro/Magic-Card-Explorer/releases/latest/download/Magic-Card-Explorer-macOS-Apple-Silicon.dmg) |
| **Mac** — older Intel Macs | [Magic-Card-Explorer-macOS-Intel.dmg](https://github.com/zmunro/Magic-Card-Explorer/releases/latest/download/Magic-Card-Explorer-macOS-Intel.dmg) |
| **Windows** 10 & 11 (64-bit) | [Magic-Card-Explorer-Windows-Setup.exe](https://github.com/zmunro/Magic-Card-Explorer/releases/latest/download/Magic-Card-Explorer-Windows-Setup.exe) |

Nothing else is needed — Python, Qt and every dependency are already inside the
download. No setup, no account, no command line.

*Not sure which Mac you have?*  menu → About This Mac. If the *Chip* line
mentions Apple, take the Apple silicon one.

### Installing

- **Mac** — open the `.dmg` and drag the spiral onto **Applications**.
- **Windows** — run the `.exe`. It installs for just you, so it never asks for
  an administrator password, and lands in your Start menu.

### The first time you open it

These builds aren't signed with a paid Apple or Microsoft certificate, so each
system warns **once** that it can't verify who made the app. That's a statement
about the certificate, not about the app. To get past it:

- **macOS** — click *Done* on the warning, then open **System Settings →
  Privacy & Security**, scroll down, and click **Open Anyway**.
- **Windows** — click **More info**, then **Run anyway**.

After that it opens normally forever.

## Using it

- Click the **purple spiral** button to draw another random card.
- **Info panel** at the top shows the card's name, mana cost, type line and
  oracle text as plain, readable text — handy for stylised printings where the
  art makes the card face hard to read. For double-faced and split cards it
  shows every face: the side you're looking at first, then the other side's
  text below it. It's a fixed height (so long rules text never grows the
  window — it just scrolls), and you can drag the divider below it to make it
  taller or shorter.
- The caption under the card shows its name, set, and current price (USD from
  Scryfall; falls back to the foil/etched or EUR price for printings that only
  have those, and is omitted if Scryfall has no price).
- **‹ Back / › Forward** step through cards you've already drawn. Drawing a new
  card from partway back replaces the forward history. (Left/Right arrow keys
  work too.)
- **⤺ Flip** turns over double-faced cards (transform / modal DFC), swapping
  both the image and the info panel to the other face — clicking the card
  image flips it too. For split/adventure cards it flips the info panel
  between halves. (Shortcut: `f`.)
- **Save** records the current card for keeping — name, mana cost, type, oracle
  text, set, Scryfall id/link and a timestamp. Duplicates are skipped.
  (Shortcut: `Ctrl+S`.)
- **Saved** opens the collection in its own resizable window (shortcut:
  `Ctrl+L`):
  - **Filter** box narrows the list by name, type or set as you type.
  - Selecting a card shows its mana cost, type, rules text, when you saved it,
    and a link through to Scryfall.
  - **Open in app** puts that card back in the viewer — double-clicking the row
    does the same.
  - **Remove** drops a card from the list, after asking. It only changes your
    saved list; nothing else is touched.
  - **Export…** writes the list out as a spreadsheet (`.csv`, opens straight in
    Excel or Numbers) or as `.json`. With a filter active it exports just the
    cards you can see, and the button says how many.
- **Right-click the card image** to copy it: *Copy Image* puts the picture on
  the clipboard at full Scryfall resolution, *Copy Image URL* copies the direct
  link. Both act on the face currently shown, so flip first to copy the back.
- **Filters** is tucked behind the *Filters* toggle to keep things minimal.
  Reveal it and any change re-draws immediately:
  - **Search box** — a free-form [Scryfall
    query](https://scryfall.com/docs/syntax), e.g. `m={1}{B}` for cards costing
    exactly one generic and one black, `t:goblin`, `c:rg pow>=4`. Press Enter to
    draw a card matching it. (Shortcut: `Ctrl+F` opens the panel and jumps to
    the box.)
  - **Rarity** — Any / Common / Uncommon / Rare / Mythic
  - **Age** — Any / New (printed 2023 or later) / Old (pre-2003, the original
    card-frame era)
  - **Secret Lair** — only cards from the Secret Lair Drop series

  The search box combines with the dropdowns — typing `m={1}{B}` and picking
  *Rare* draws rare cards costing `{1}{B}`. A query containing a top-level `OR`
  is parenthesised first so the dropdowns still apply to the whole thing.

Some combinations match nothing (e.g. Secret Lair + Old) — the app just says
so; loosen a filter and draw again. If a query is malformed, the caption shows
Scryfall's own explanation of what it couldn't parse.

### Where saved cards live

Saved cards go in a per-user folder, so they survive reinstalling and updating.
You never need to go looking for the file — **Saved → Export…** writes a copy
wherever you want — but it lives here:

| | |
| --- | --- |
| macOS | `~/Library/Application Support/Magic Card Explorer/saved_cards.json` |
| Windows | `%APPDATA%\Magic Card Explorer\saved_cards.json` |

Running from source picks up a `saved_cards.json` sitting next to the script
and copies it across on first run. The installed app can't do that — it has no
idea where you used to keep the script — so if you have an older collection to
carry over, move it yourself once:

```bash
mkdir -p ~/Library/Application\ Support/Magic\ Card\ Explorer
cp saved_cards.json ~/Library/Application\ Support/Magic\ Card\ Explorer/
```

## Developing

Run straight from source — the script's inline dependency header means
[uv](https://docs.astral.sh/uv/) fetches PySide6 and requests into an isolated
environment on first run:

```bash
uv run magic_card.py
```

Check that a build is healthy without clicking through the UI:

```bash
uv run magic_card.py --selftest
```

That exercises the things that break in a packaged app — TLS to Scryfall, image
decoding, and a writable data directory — and exits non-zero on failure. The
release builds run it against the frozen binary and refuse to package a build
that fails.

### Building the downloads

```bash
./packaging/build_macos.sh
```

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
```

Each script renders the icons, freezes the app with PyInstaller, smoke-tests the
result, and wraps it up (a drag-to-install `.dmg`, or an Inno Setup installer).
Both need only `uv`; the Windows one also needs Inno Setup 6.

### Cutting a release

```bash
git tag v1.0.1 && git push origin v1.0.1
```

[The release workflow](.github/workflows/release.yml) builds all three
downloads, smoke-tests each, and publishes them as a GitHub Release. The
download links above point at `releases/latest`, so they pick up the new
version on their own.

The artwork is generated from the app's own spiral, so it can't drift:

```bash
uv run packaging/make_icons.py          # .icns + .ico
uv run packaging/make_dmg_background.py # installer window art
```

### A note on signing

The builds are unsigned, which is what causes the one-time warning described
above. Removing it means paying for a certificate on each platform — an [Apple
Developer](https://developer.apple.com/programs/) membership ($99/year) for
notarization, and a code-signing certificate for Windows. If you get an Apple
one, add `codesign_identity` in [`packaging/magic_card.spec`](packaging/magic_card.spec)
and a `notarytool submit --wait` step after the `.dmg` is built.
