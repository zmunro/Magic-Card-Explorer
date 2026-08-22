# Magic Card Viewer

A tiny, minimal local desktop app (Qt / PySide6, no browser) that shows a random
Magic: The Gathering card from [Scryfall](https://scryfall.com/docs/api).

## Run it

```bash
uv run magic_card.py
```

or double-click `Magic Card.command` in Finder.

The first run downloads the two dependencies (PySide6, requests) into an
isolated environment — PySide6 is a large download the first time, but after
that it starts quickly. No install step needed beyond having
[uv](https://docs.astral.sh/uv/) on the machine.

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
- **Save** records the current card to `saved_cards.json` (next to the app) for
  keeping — name, mana cost, type, oracle text, set, Scryfall id/link and a
  timestamp. Duplicates are skipped. (Shortcut: `Ctrl+S`.)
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
# Magic-Card-Explorer
