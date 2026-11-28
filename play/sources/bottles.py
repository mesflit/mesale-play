"""Bottles: the programs added to each bottle, started in their bottle."""
import os

from .base import Game, Source, roots

try:
    import yaml
except ImportError:   # without PyYAML there are simply no Bottles games
    yaml = None

FOLDERS = ["~/.local/share/bottles/bottles", "~/.var/app/com.usebottles.bottles/data/bottles/bottles"]


def bottles_games(_settings=None):
    if yaml is None:
        return []
    games = {}
    for folder, flatpak in roots(*FOLDERS):
        starter = ["flatpak", "run", "--command=bottles-cli", "com.usebottles.bottles"] if flatpak else ["bottles-cli"]
        for bottle in sorted(os.listdir(folder)):
            try:
                with open(os.path.join(folder, bottle, "bottle.yml"), encoding="utf-8") as f:
                    config = yaml.safe_load(f) or {}
            except (OSError, yaml.YAMLError):
                continue
            name = config.get("Name") or bottle
            for program_id, program in (config.get("External_Programs") or {}).items():
                if not isinstance(program, dict) or not program.get("name"):
                    continue
                key = f"bottles:{name}:{program_id}"
                games[key] = Game(key=key, title=program["name"], source="Bottles",
                                  command=[*starter, "run", "-b", name, "-p", program["name"]])
    return list(games.values())


SOURCE = Source("bottles", "Bottles", "Windows programs you added to a bottle", bottles_games)
