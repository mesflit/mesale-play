"""Steam: native and Flatpak installs, every library folder, covers from Steam's own cache."""
import glob
import os
import re

from .base import Game, Source

STEAM_ROOTS = [
    "~/.local/share/Steam",
    "~/.steam/steam",
    "~/.var/app/com.valvesoftware.Steam/.local/share/Steam",
    "~/.var/app/com.valvesoftware.Steam/data/Steam",
]
# Proton, runtimes and redistributables are installed like games but are not games
STEAM_TOOLS = re.compile(r"^(Proton|Steam Linux Runtime|Steamworks Common|SteamVR|Steam Audio)", re.I)
STEAM_INSTALLED = 4   # StateFlags bit: fully installed


def parse_vdf(text):
    """Valve's text KeyValues format into nested dicts. Keys are kept as written."""
    tokens = re.findall(r'"((?:[^"\\]|\\.)*)"|([{}])', text)
    root, stack, key = {}, [], None
    current = root
    for string, brace in tokens:
        if brace == "{":
            child = {}
            current[key] = child
            stack.append(current)
            current, key = child, None
        elif brace == "}":
            current = stack.pop() if stack else root
            key = None
        elif key is None:
            key = string
        else:
            current[key] = string.replace('\\"', '"').replace("\\\\", "\\")
            key = None
    return root


def lower_keys(tree):
    return {k.lower(): lower_keys(v) if isinstance(v, dict) else v for k, v in tree.items()}


def read_vdf(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return lower_keys(parse_vdf(f.read()))


def steam_libraries(root):
    folders = {os.path.join(root, "steamapps")}
    for name in ("steamapps/libraryfolders.vdf", "config/libraryfolders.vdf"):
        path = os.path.join(root, name)
        if not os.path.exists(path):
            continue
        for entry in read_vdf(path).get("libraryfolders", {}).values():
            if isinstance(entry, dict) and entry.get("path"):
                folders.add(os.path.join(entry["path"], "steamapps"))
    return sorted(f for f in folders if os.path.isdir(f))


def steam_last_played(root):
    """{appid: time} from every user's localconfig.vdf."""
    played = {}
    for path in glob.glob(os.path.join(root, "userdata", "*", "config", "localconfig.vdf")):
        try:
            apps = (read_vdf(path).get("userlocalconfigstore", {}).get("software", {})
                    .get("valve", {}).get("steam", {}).get("apps", {}))
        except OSError:
            continue
        for appid, values in apps.items():
            if isinstance(values, dict) and values.get("lastplayed", "").isdigit():
                played[appid] = max(played.get(appid, 0), int(values["lastplayed"]))
    return played


def steam_art(root, appid, name):
    """Library artwork: the old flat cache and the newer per-app folders."""
    cache = os.path.join(root, "appcache", "librarycache")
    found = glob.glob(os.path.join(cache, f"{appid}_{name}.jpg"))
    found += glob.glob(os.path.join(cache, appid, f"{name}.jpg"))
    found += glob.glob(os.path.join(cache, appid, "*", f"{name}.jpg"))
    return found[0] if found else ""


def steam_games(_settings=None):
    games, seen_roots = {}, set()
    for root in (os.path.expanduser(r) for r in STEAM_ROOTS):
        real = os.path.realpath(root)
        if not os.path.isdir(root) or real in seen_roots:
            continue
        seen_roots.add(real)
        played = steam_last_played(root)
        for library in steam_libraries(root):
            for manifest in glob.glob(os.path.join(library, "appmanifest_*.acf")):
                try:
                    state = read_vdf(manifest).get("appstate", {})
                except OSError:
                    continue
                appid, name = state.get("appid", ""), state.get("name", "")
                flags = int(state.get("stateflags", "0") or 0)
                if not appid or not name or STEAM_TOOLS.match(name) or appid == "228980" or not flags & STEAM_INSTALLED:
                    continue
                last = max(played.get(appid, 0), int(state.get("lastplayed", "0") or 0))
                games[appid] = Game(
                    key=f"steam:{appid}", title=name, source="Steam", uri=f"steam://rungameid/{appid}",
                    cover=steam_art(root, appid, "library_600x900"), hero=steam_art(root, appid, "library_hero"),
                    cover_urls=[f"https://shared.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900.jpg"],
                    last_played=last)
    return list(games.values())


SOURCE = Source("steam", "Steam", "Installed games, native and Flatpak", steam_games)
