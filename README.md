# Manual catalogue

What game manuals say, for games whose manual can't be read anywhere reliable: what every button does, and the story,
characters, items, places and tips, in our own words. Each game links to a scan of its real manual.

Read it at `https://raw.githubusercontent.com/adamPlusPlus/manual-catalogue/main/v1/index.json`.

| File | What it holds |
|---|---|
| `v1/index.json` | Each console's file, with its version, sha256, size and record count. Read this first. |
| `v1/<console>.json` | One record per game edition. The console ids are those of [emulator-catalogue](https://github.com/adamPlusPlus/emulator-catalogue). |
| `v1/extras.json` | What else came in the box: maps, reference cards, posters, overlays. See [Extras](#extras). |
| `games/<console>/<id>.json` | The files people edit. `v1` is built from them and from `sets/`. |
| `sets/*.json` | Long lists of scans that have no contents yet, one manual on each line. A game's own file in `games/` replaces its line here. The `all-*` lists are made by `scripts/import/lists.py`. |
| `buttons.json` | Each console's buttons, named as the console prints them. |

## A record

| Field | Meaning |
|---|---|
| `id`, `title`, `alt`, `region`, `serial` | The game's edition. `alt` lists other names it goes by. `region` is missing when the scan's region hasn't been looked at. |
| `about` | `console` marks the console's own manual, such as the PlayStation's. It is missing for games. |
| `manual` | A scan on archive.org: `archive` (the item), `file` (when the item holds many manuals), `pack` (when `file` is inside a zip or 7z of the item: the PDF is at `https://archive.org/download/<archive>/<pack>/<file>`, with every part URL-encoded and a slash in `file` as `%2F`), `cover` and `pages` (scan pictures, counted from 0), `coverSide` (when that picture shows the back cover too, the half with the front), `spreads` (true: two pages in one picture; missing: not looked at), `lang`, `others` (more scans of the same manual). `unseen: true` means nobody has opened this scan yet, so its title is what the source calls it. No `pages` means archive.org has no page pictures of it: only the file itself can be downloaded. |
| `controls` | `button` is the line to print. `press` lists the same buttons one by one, `how` says hold, twice or together, `mode` says when it applies, `does` says what happens, and `short` says it in 24 characters. |
| `sections` | The manual's contents, in its own order. See below. |
| `palette` | Colours that suit the game, picked from its cover or pages: `paper`, `panel`, `ink`, `accent`, `accent2`. |
| `related` | Other games worth knowing: `title`, `year`, `text`, `source`, and `id` when that game is here too. |
| `sources` | The scan pictures the controls and sections were read from. |
| `checks` | How the record was confirmed. |
| `checked` | **Print controls only when this is true.** |
| `sectionsChecked` | **Print sections only when this is true.** |

### A section

Small enough to read at a glance: aim for 300 characters or less.

| Field | Meaning |
|---|---|
| `chapter` | The title bar it sits under. Sections in a row with the same chapter belong together. |
| `heading` | 28 characters at most. |
| `kind` | `story`, `start`, `screen`, `modes`, `moves`, `characters`, `items`, `enemies`, `places`, `saving`, `tips` or `other`. |
| `text`, `list` | A paragraph, a list of `name`, `text` and `icon`, or both. In a `screen` section, `at` gives an entry's place on the picture, from 0 to 1. |
| `tip` | One hint or warning. |
| `icon` | One of the names in `ICONS` in [`scripts/build.js`](scripts/build.js). |
| `page` | The scan picture it was read from. |

### Pictures

`https://archive.org/download/<archive>/page/n<number>_w1000.jpg`, or for an item with a `file`,
`https://archive.org/download/<archive>/<file without .pdf>/page/n<number>_w1000.jpg`. Try `_w600` if that fails. Write
spaces as `%20` and leave every other character as it is: archive.org fails on `%28`, `%5B`, `%26` and `%27`. A file with
`#` in its name has no working address, so it isn't listed.

Two ids aren't consoles: `computer` holds manuals whose source doesn't say which computer, and `handheld` holds
electronic handheld games. `pc` is Windows, or a PC game whose source doesn't say more.

The US PlayStation 2 and Super Nintendo scans are Kirkland's Manual Labor sets. The PlayStation list in
`sets/psx-us.json` holds only scans whose first picture was looked at and is the manual's front cover.

## Extras

One record per scan in `v1/extras.json`. `index.json` names the file under `extras`, not under `files`. The list
`extras/all.json` is made by `scripts/import/extras.py`; nobody has opened most of these scans yet, so the kind comes from
what the source calls them.

| Field | Meaning |
|---|---|
| `kind` | What it is, so an app can show each its own way. See below. |
| `system`, `game` | The console, and the id of the game's record in `v1/<system>.json`. `game` is missing when that game isn't here. |
| `title`, `name` | The game's title, and what the source calls the scan. |
| `archive`, `pack`, `file`, `pages`, `lang`, `region` | As in a record's `manual`. |

| Kind | What it is | A fitting way to show it |
|---|---|---|
| `map`, `poster` | One large sheet, sometimes scanned in parts | Unfold it, then pan and zoom |
| `reference-card`, `registration-card`, `insert` | A card or small sheet, often two-sided | Flip it over |
| `overlay` | A sheet laid over a controller's or keyboard's keys | On the controller |
| `code-wheel` | Discs or a sheet for copy protection | Flat; turning it needs the discs cut apart |
| `quick-start`, `addendum`, `advert` | A leaflet or a loose sheet | Fold it open |
| `story`, `hint-book` | A booklet: a journal, comic, newspaper or hints | Page through it like a manual |
| `other` | Anything else, or a kind its name doesn't tell | By its page count |

## What "checked" means

Someone read the controls from a picture of the manual's page, and one of these agreed: the same page in another
language, the scan's text (OCR), a second source, or the game itself. OCR counts only when it shows the same button symbols,
not when it loses them. A source that disagrees on any button means the record stays unchecked.

The page's picture is required because the easier sources get buttons wrong. Reading Metroid Fusion's OCR text alone
muddled missiles with Power Bombs. For Gunstar Super Heroes, a guide site gives R as a second weapon switch; in the
manual, R fires the Supercharge.

`sectionsChecked` means that every section names a scan picture that someone looked at. The build works out both; nobody
writes them.

## Add a game

1. Find a scan on archive.org and add `games/<console>/<id>.json`. A record with only a `manual` is welcome.
2. Read the controls and contents from the pages' pictures and write them in your own words.
3. Run `node scripts/build.js`, then open a pull request with the new `v1` files.

Or [open an issue](https://github.com/adamPlusPlus/manual-catalogue/issues/new?template=game-manual.yml) with a link.

## Licence

[CC-BY-4.0](LICENSE): reuse it freely, crediting "Manual catalogue (github.com/adamPlusPlus/manual-catalogue)". Manuals
belong to their publishers. This repository links to scans and never holds pages, pictures or copied text.
