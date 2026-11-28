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
- **Emulators**: your ROM folders and the game folders Dolphin, DuckStation, PCSX2,
  RPCS3, Ryujinx and Cemu already know, for 26 systems from NES to PlayStation 3
- **Your games**: any installed app or any command

Each source can be turned off in Settings. Games can be marked as favorites or hidden,
and each can get its own name, cover and launch options (Select or O, Edit).

### Covers

Covers come from the launchers on this computer. Turn on **Download missing covers** in
Settings to fill the gaps from Steam's store, the addresses Heroic and itch.io list, and
[libretro's box art collection](https://github.com/libretro-thumbnails) for emulated
games. With it off, Mesale Play never uses the network.

### ROM folders

`~/Games/ROMs` and `~/ROMs` are read when they exist. Add any other folder in Settings,
either for one system or sorted into subfolders named after systems (`snes`, `ps2`,
`gba`… as ES-DE names them). Each system starts with the best emulator installed, or
the one you choose in Settings. Multi-disc games are one game through their `.m3u`.

Mesale Play never provides or downloads games or BIOS files: use copies you own.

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
