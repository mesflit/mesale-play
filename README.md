# Mesale Play

Every game you have, in one fullscreen library made for gamepads.

Mesale Play finds your games and starts each through its own launcher:

- **Steam**, native and Flatpak, every library folder
- **Heroic**: Epic, GOG, Amazon and sideloaded games
- **Lutris**
- **Minecraft**: each Prism Launcher, PolyMC or MultiMC instance starts directly
- **Bottles**: the programs you added to a bottle
- **itch.io**: games installed with the itch app
- **RetroArch**: the games in your playlists, with their cores and box art
- **Your games**: any installed app or any command

Each source can be turned off in Settings. Games can be marked as favorites or hidden.
Emulators with ROM folders you choose are on the way.

- **Gamepad:** A play, B back, X sort, Y filter, Select options, bumpers switch filter, Start menu.
- **Keyboard:** arrows, Enter, Esc, S, F, O, M, F5.
- Only local files are read: no accounts, no tracking.

Mesale Play is part of [Mesale OS](https://github.com/mesflit/mesaleos), where it is an
optional feature: Mesale Center, Features, Gaming, Mesale Play.

## Development

```sh
nix flake check          # the tests
python3 play/main.py --windowed
```

See [AGENTS.md](AGENTS.md) for how the code is laid out.

## License

Mesale Play is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation, either
version 3 of the License, or (at your option) any later version. See [LICENSE](LICENSE).

SPDX-License-Identifier: GPL-3.0-or-later
