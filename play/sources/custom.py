"""Games the user added in Settings: an installed app, or any command."""
import os
import shlex

from .base import Game, Source


def custom_games(settings=None):
    games = []
    for entry in (settings.data["games"] if settings else []):
        key = f"custom:{entry['id']}"
        try:
            # Run without a shell, so ~ is expanded here, as a shell would
            command = [os.path.expanduser(part) for part in shlex.split(entry.get("command") or "")]
        except ValueError:
            command = []
        if not entry.get("app") and not command:
            continue
        games.append(Game(key=key, title=entry.get("title") or "Game", source="Added",
                          app=entry.get("app", ""), command=command, cover=entry.get("cover", "")))
    return games


SOURCE = Source("custom", "Your games", "Apps and commands you added", custom_games)
