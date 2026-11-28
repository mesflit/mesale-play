"""RetroArch: the games in its playlists, each started with its playlist's core."""
import glob
import os
import re

from systems import box_art_urls

from .base import Game, Source, first_file, load_json, roots

FOLDERS = ["~/.config/retroarch", "~/.var/app/org.libretro.RetroArch/config/retroarch"]
# RetroArch's own lists: history and favorites repeat games from the real playlists
OWN = re.compile(r"^(content_|builtin_)")
# Characters RetroArch replaces in thumbnail file names
UNSAFE = re.compile(r'[&*/:`<>?\\|"]')


def retroarch_games(_settings=None):
    games = {}
    for root, flatpak in roots(*FOLDERS):
        starter = ["flatpak", "run", "org.libretro.RetroArch"] if flatpak else ["retroarch"]
        for path in sorted(glob.glob(os.path.join(root, "playlists", "*.lpl"))):
            name = os.path.splitext(os.path.basename(path))[0]
            playlist = load_json(path, {})
            if OWN.match(name) or not isinstance(playlist, dict):
                continue   # also skips the old line-based format
            default_core = playlist.get("default_core_path", "")
            for item in playlist.get("items", []):
                content, core = item.get("path", ""), item.get("core_path", "")
                if not core or core == "DETECT":
                    core = default_core
                if not content or not core or core == "DETECT":
                    continue   # no core chosen yet: RetroArch itself would have to ask
                label = item.get("label") or os.path.splitext(os.path.basename(content))[0]
                thumbnails = os.path.join(root, "thumbnails", name)
                cover = first_file(os.path.join(thumbnails, "Named_Boxarts"), [UNSAFE.sub("_", label) + ".png"])
                key = f"retroarch:{content}"
                games[key] = Game(key=key, title=label, source="RetroArch", system=name,
                                  command=[*starter, "-L", core, content], cover=cover,
                                  cover_urls=box_art_urls(name, label))
    return list(games.values())


SOURCE = Source("retroarch", "RetroArch", "Games in your RetroArch playlists", retroarch_games)
