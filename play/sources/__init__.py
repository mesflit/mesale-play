"""Where games come from. Each module here is one source with a SOURCE entry; a source
reads only local files, and one that fails never hides the others."""
import shlex

from . import bottles, custom, heroic, itch, lutris, prism, retroarch, roms, steam
from .base import Game, Source  # noqa: F401

SOURCES = [steam.SOURCE, heroic.SOURCE, lutris.SOURCE, prism.SOURCE, bottles.SOURCE, itch.SOURCE,
           retroarch.SOURCE, roms.SOURCE, custom.SOURCE]


def apply_edits(game, edits):
    """The user's name, cover and launch options for a game. Options only fit games
    started as a program; an address (steam://…) cannot take any. They go before "--"
    (after it everything is a file name), else before an emulated game's file, else last."""
    if edits.get("title"):
        game.title = edits["title"]
    if edits.get("cover"):
        game.cover, game.cover_urls = edits["cover"], []
    if edits.get("options") and game.command:
        try:
            options = shlex.split(edits["options"])
        except ValueError:
            return   # an unclosed quote: the game starts as it would without
        command = game.command
        at = command.index("--") if "--" in command else len(command) - 1 if game.key.startswith("rom:") else len(command)
        game.command = [*command[:at], *options, *command[at:]]


def load(settings=None):
    """Every game from the sources that are on, except hidden ones: recently played
    first, then by title. Returns (games, {source id: error text})."""
    games, errors = [], {}
    for source in SOURCES:
        if settings and not settings.enabled(source.id):
            continue
        try:
            found = source.read(settings)
            for game in found:
                game.origin = source.id
            games += found
        except Exception as error:   # one broken launcher must not hide the rest
            errors[source.id] = str(error)
            print(f"Mesale Play: {source.id}: {error}")
    if settings:
        played = settings.data["played"]
        for game in games:
            game.last_played = max(game.last_played, played.get(game.key, 0))
            apply_edits(game, settings.edits(game.key))
        games = [g for g in games if not settings.is_in("hidden", g.key)]
    return sorted(games, key=lambda g: (-g.last_played, g.title.casefold())), errors
