"""Heroic: Epic, GOG, Amazon and sideloaded games, with cover addresses from Heroic's cache."""
import os
from datetime import datetime

from .base import Game, Source, load_json

HEROIC_ROOTS = ["~/.config/heroic", "~/.var/app/com.heroicgameslauncher.hgl/config/heroic"]


def heroic_store(root, *names):
    """{app_name: entry} from Heroic's cached store libraries: titles and artwork URLs."""
    entries = {}
    for name in names:
        data = load_json(os.path.join(root, name), {})
        items = (data.get("library") or data.get("games") or []) if isinstance(data, dict) else data
        for item in items or []:
            if isinstance(item, dict) and item.get("app_name"):
                entries[item["app_name"]] = item
    return entries


def heroic_played(root):
    """{app_name: time} from Heroic's play time records (milliseconds or ISO dates)."""
    played = {}
    data = load_json(os.path.join(root, "store", "timestamp.json"), {})
    for app, record in (data or {}).items():
        value = record.get("lastPlayed") if isinstance(record, dict) else None
        if isinstance(value, (int, float)):
            played[app] = int(value / 1000 if value > 1e11 else value)
        elif isinstance(value, str):
            try:
                played[app] = int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())
            except ValueError:
                pass
    return played


def heroic_game(runner, source, app, title, store, played):
    info = store.get(app, {})
    cover = info.get("art_square") or info.get("art_cover") or ""
    return Game(key=f"heroic:{runner}:{app}", title=title or info.get("title") or app, source=source,
                uri=f"heroic://launch/{runner}/{app}", cover_urls=[cover] if cover else [],
                last_played=played.get(app, 0))


def heroic_games(_settings=None):
    games = {}
    for root in (os.path.expanduser(r) for r in HEROIC_ROOTS):
        if not os.path.isdir(root):
            continue
        played = heroic_played(root)

        epic = heroic_store(root, "store_cache/legendary_library.json", "lib-cache/library.json")
        installed = load_json(os.path.join(root, "legendaryConfig/legendary/installed.json"), {}) or {}
        for app, entry in installed.items():
            if isinstance(entry, dict) and not entry.get("is_dlc"):
                game = heroic_game("legendary", "Epic", app, entry.get("title"), epic, played)
                games[game.key] = game

        gog = heroic_store(root, "store_cache/gog_library.json", "gog_store/library.json")
        for entry in (load_json(os.path.join(root, "gog_store/installed.json"), {}) or {}).get("installed", []):
            app = str(entry.get("appName", ""))
            if app and not entry.get("is_dlc"):
                game = heroic_game("gog", "GOG", app, entry.get("title"), gog, played)
                games[game.key] = game

        amazon = heroic_store(root, "store_cache/nile_library.json")
        for entry in load_json(os.path.join(root, "nile_config/nile/installed.json"), []) or []:
            app = entry.get("id", "") if isinstance(entry, dict) else ""
            if app:
                game = heroic_game("nile", "Amazon", app, None, amazon, played)
                games[game.key] = game

        side = heroic_store(root, "sideload_apps/library.json")
        for app, entry in side.items():
            if entry.get("is_installed", True):
                game = heroic_game("sideload", "Heroic", app, entry.get("title"), side, played)
                games[game.key] = game
    return list(games.values())


SOURCE = Source("heroic", "Heroic", "Epic, GOG, Amazon and sideloaded games", heroic_games)
