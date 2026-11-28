# Mesale Play

Every game you have, in one fullscreen library made for gamepads.

Mesale Play finds installed games in Steam (native and Flatpak), Heroic (Epic, GOG,
Amazon, sideloaded) and Lutris, shows them with their covers, and starts each through
its own launcher. More launchers, Prism Launcher and emulators are on the way.

- **Gamepad:** A play, B back, X sort, Y filter, bumpers switch store, Start menu.
- **Keyboard:** arrows, Enter, Esc, S, F, M, F5.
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
