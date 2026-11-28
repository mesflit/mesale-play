# Working on Mesale Play

Rules for people and coding agents. Mesale Play ships with Mesale OS
([mesflit/mesaleos](https://github.com/mesflit/mesaleos)), whose rules apply too.

## Principles

- Everything is in English: code, comments, file names, commits, user interface.
- Everything runs through Nix: `nix flake check` runs the tests.
- Only local files are read to find games: no accounts, no network. The only network
  use is downloading cover art, and only when the user turns it on: a source puts web
  addresses in `Game.cover_urls`, never in `Game.cover`.
- Mesale Play never provides or downloads games, ROMs or BIOS files.
- A source (launcher or emulator) that breaks must never hide the others.
- The gamepad is ignored while a game has the focus.
- Keep the look Mesale's own: sky colours, glass. Never copy another launcher's names, art or layout.

## Layout

| Path | What |
|---|---|
| `play/` | The app; installed to `/usr/lib/mesale/play/` |
| `play/sources/` | Finding games: one module per source, each with a `SOURCE` entry |
| `play/systems.py` | Consoles, their file types and emulators (standalone, Flatpak or RetroArch cores) |
| `play/sources/roms.py` | ROM folders (ES-DE subfolders or one system), and the game folders emulators know |
| `play/settings.py` | `~/.config/mesale-play/settings.json`: sources on or off, favorites, hidden, added games, play times |
| `play/preferences.py` | The Settings dialog |
| `play/gamepad.py` | Gamepads through libmanette, as actions |
| `play/covers.py` | Cover images: the game's own, else one downloaded earlier, else a download when the user allows it (cached in `~/.cache/mesale-play/covers`; addresses without a picture rest a week) |
| `data/` | Desktop entry and icon |
| `tests/` | Readers tested against copies of each launcher's real files |
| `flake.nix` | `packages.tree`: the installed file tree; `checks`: the tests |

## Adding a launcher or emulator

1. Add a module to `play/sources/` with a reader that returns `Game`s from the
   launcher's own files, for native and Flatpak installs (`base.roots` tells which).
   A game starts through `uri`, `command` or `app`.
2. Give it a `SOURCE` and list it in `play/sources/__init__.py`. Its `Game.source`
   label becomes a filter; add the label to `LABELS` in `main.py` for its place, and
   a `.source-<label>` colour in `style.css`.
3. Add a test with small copies of the real files, including the cases that must be
   skipped (tools, uninstalled, hidden).
4. Settings lists it by itself, with a switch.

## Adding a system or an emulator

Add it to `SYSTEMS` or `EMULATORS` in `play/systems.py`: file types, folder names ES-DE
uses, and emulators best first, with their native commands, Flathub id and arguments.
Check the Flathub id exists and is not end-of-life. Settings and the ROM source pick it
up by themselves; add a case to the ROM tests.

## Gamepad in dialogs

Use rows that open a page of choices (`Preferences.choice_page`), not drop-downs: their
popovers do not take the d-pad.

GTK's lists ignore plain focus moves, so `Window.move_in_dialog` moves row by row
and Tab-like past a list. Check every new dialog with the gamepad actions.

## Releasing into Mesale OS

Mesale OS takes this repository as the flake input `play`. After pushing here, update
it there with `nix flake update play` and push; its apt repository then publishes the
new `mesale-play`.
