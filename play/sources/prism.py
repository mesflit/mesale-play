"""Minecraft instances from Prism Launcher, PolyMC and MultiMC: each one starts directly."""
import os

from .base import Game, Source, first_file, read_ini, roots

# (data folder, config file, program, Flatpak id)
LAUNCHERS = [
    ("~/.local/share/PrismLauncher", "prismlauncher.cfg", "prismlauncher", None),
    ("~/.var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher", "prismlauncher.cfg", None,
     "org.prismlauncher.PrismLauncher"),
    ("~/.local/share/PolyMC", "polymc.cfg", "polymc", None),
    ("~/.var/app/org.polymc.PolyMC/data/PolyMC", "polymc.cfg", None, "org.polymc.PolyMC"),
    ("~/.local/share/multimc", "multimc.cfg", "multimc", None),
]


def instances_folder(root, config):
    """The instances folder: InstanceDir in the launcher's config, relative or absolute."""
    folder = read_ini(os.path.join(root, config)).get("InstanceDir", "instances") or "instances"
    return folder if os.path.isabs(folder) else os.path.join(root, folder)


def prism_games(_settings=None):
    games = {}
    for path, config, program, flatpak in LAUNCHERS:
        for root, _ in roots(path):
            folder = instances_folder(root, config)
            if not os.path.isdir(folder):
                continue
            starter = ["flatpak", "run", flatpak] if flatpak else [program]
            for instance in sorted(os.listdir(folder)):
                if instance.startswith((".", "_")):
                    continue
                cfg = read_ini(os.path.join(folder, instance, "instance.cfg"))
                if not cfg:
                    continue
                icon_key = cfg.get("iconKey", "")
                icon = first_file(os.path.join(root, "icons"), [f"{icon_key}.png", f"{icon_key}.svg", f"{icon_key}.jpg"]) \
                    if icon_key and icon_key != "default" else ""
                last = cfg.get("lastLaunchTime", "0")
                key = f"prism:{root}:{instance}"
                games[key] = Game(
                    key=key, title=cfg.get("name") or instance, source="Minecraft",
                    command=[*starter, "--launch", instance], icon=icon,
                    last_played=int(last) // 1000 if last.isdigit() else 0)
    return list(games.values())


SOURCE = Source("prism", "Minecraft", "Instances from Prism Launcher, PolyMC and MultiMC", prism_games)
