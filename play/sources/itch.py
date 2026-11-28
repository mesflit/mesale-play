"""itch.io: games installed with the itch app, from its database, read only."""
import os
import sqlite3
from datetime import datetime

from .base import Game, Source

DATABASES = ["~/.config/itch/db/butler.db", "~/.var/app/io.itch.itch/config/itch/db/butler.db"]


def to_time(value):
    try:
        return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp())
    except ValueError:
        return 0


def itch_games(_settings=None):
    games = {}
    for path in (os.path.expanduser(p) for p in DATABASES):
        if not os.path.exists(path):
            continue
        try:
            db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT caves.id AS cave, caves.last_touched_at AS touched, games.title AS title, "
                "games.cover_url AS cover, games.classification AS kind "
                "FROM caves JOIN games ON games.id = caves.game_id").fetchall()
            db.close()
        except sqlite3.Error:
            continue
        for row in rows:
            if not row["title"] or (row["kind"] and row["kind"] not in ("game", "tool")):
                continue
            key = f"itch:{row['cave']}"
            games[key] = Game(key=key, title=row["title"], source="itch.io", uri=f"itch://caves/{row['cave']}/launch",
                              cover_urls=[row["cover"]] if row["cover"] else [], last_played=to_time(row["touched"]) if row["touched"] else 0)
    return list(games.values())


SOURCE = Source("itch", "itch.io", "Games installed with the itch app", itch_games)
