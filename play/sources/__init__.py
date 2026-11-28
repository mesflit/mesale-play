"""Where games come from. Each module here is one source with a SOURCE entry; a source
reads only local files, and one that fails never hides the others."""
from . import bottles, custom, heroic, itch, lutris, prism, retroarch, roms, steam
from .base import Game, Source  # noqa: F401

SOURCES = [steam.SOURCE, heroic.SOURCE, lutris.SOURCE, prism.SOURCE, bottles.SOURCE, itch.SOURCE,
           retroarch.SOURCE, roms.SOURCE, custom.SOURCE]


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
        games = [g for g in games if not settings.is_in("hidden", g.key)]
    return sorted(games, key=lambda g: (-g.last_played, g.title.casefold())), errors
