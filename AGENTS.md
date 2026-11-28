# Working on Mesale Play

Rules for people and coding agents. Mesale Play ships with Mesale OS
([mesflit/mesaleos](https://github.com/mesflit/mesaleos)), whose rules apply too.

## Principles

- Everything is in English: code, comments, file names, commits, user interface.
- Everything runs through Nix: `nix flake check` runs the tests.
- Only local files are read to find games: no accounts, no network. The only network
  use is downloading cover art, and only when the user turns it on.
- Mesale Play never provides or downloads games, ROMs or BIOS files.
- A source (launcher or emulator) that breaks must never hide the others.
- The gamepad is ignored while a game has the focus.
- Keep the look Mesale's own: sky colours, glass. Never copy another launcher's names, art or layout.

## Layout

| Path | What |
|---|---|
| `play/` | The app; installed to `/usr/lib/mesale/play/` |
| `play/library.py` | Finding games: one reader per launcher |
| `play/gamepad.py` | Gamepads through libmanette, as actions |
| `play/covers.py` | Cover images, downloaded ones cached in `~/.cache/mesale-play` |
| `data/` | Desktop entry and icon |
| `tests/` | Readers tested against copies of each launcher's real files |
| `flake.nix` | `packages.tree`: the installed file tree; `checks`: the tests |

## Adding a launcher or emulator

1. Write a reader that returns `Game`s from the launcher's own files, for native and
   Flatpak installs.
2. Add it to `READERS`, and its name to `SOURCES` if it gets a filter.
3. Add a test with small copies of the real files, including the cases that must be
   skipped (tools, uninstalled, hidden).

## Releasing into Mesale OS

Mesale OS takes this repository as the flake input `play`. After pushing here, update
it there with `nix flake update play` and push; its apt repository then publishes the
new `mesale-play`.
