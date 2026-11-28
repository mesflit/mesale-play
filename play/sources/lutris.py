"""Lutris: installed games from its database, read only; Steam games it imported are skipped."""
import os
import sqlite3

from .base import Game, Source

LUTRIS_ROOTS = ["~/.local/share/lutris", "~/.var/app/net.lutris.Lutris/data/lutris"]
LUTRIS_CACHES = ["~/.cache/lutris", "~/.var/app/net.lutris.Lutris/cache/lutris"]


def lutris_cover(root, slug):
    folders = [os.path.join(root, "coverart"), os.path.join(root, "banners")]
    folders += [os.path.join(os.path.expanduser(c), "coverart") for c in LUTRIS_CACHES]
    for folder in folders:
        for ext in ("jpg", "png", "webp"):
            path = os.path.join(folder, f"{slug}.{ext}")
            if os.path.exists(path):
                return path
    return ""


def lutris_games(_settings=None):
    games = {}
    for root in (os.path.expanduser(r) for r in LUTRIS_ROOTS):
        path = os.path.join(root, "pga.db")
        if not os.path.exists(path):
            continue
        try:
            # Read only, so a running Lutris is never disturbed
            db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
            db.row_factory = sqlite3.Row
            columns = {row[1] for row in db.execute("PRAGMA table_info(games)")}
            hidden = "AND (hidden IS NULL OR hidden = 0)" if "hidden" in columns else ""
            rows = db.execute(f"SELECT * FROM games WHERE installed = 1 {hidden}").fetchall()
            db.close()
        except sqlite3.Error:
            continue
        for row in rows:
            # Steam games Lutris imported are already listed from Steam itself
            if (row["runner"] or "") == "steam" or not row["name"]:
                continue
            slug = row["slug"] or ""
            games[f"lutris:{row['id']}"] = Game(
                key=f"lutris:{row['id']}", title=row["name"], source="Lutris",
                uri=f"lutris:rungameid/{row['id']}", cover=lutris_cover(root, slug),
                last_played=int(row["lastplayed"] or 0) if "lastplayed" in columns else 0)
    return list(games.values())


SOURCE = Source("lutris", "Lutris", "Installed games from every runner", lutris_games)
