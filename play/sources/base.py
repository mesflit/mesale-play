"""What every source shares: the Game record and small helpers for reading files."""
import configparser
import json
import os
from dataclasses import dataclass, field


@dataclass
class Game:
    key: str               # unique across sources, e.g. "steam:620"
    title: str
    source: str            # the store or launcher shown on the card: Steam, Epic, Minecraft…
    uri: str = ""          # started through its launcher's address, e.g. steam://rungameid/620
    command: list = field(default_factory=list)   # or as a program: ["prismlauncher", "--launch", "x"]
    app: str = ""          # or as an installed app: a desktop file id
    cover: str = ""        # portrait art on this computer
    cover_urls: list = field(default_factory=list)   # where to download one, tried in order, if allowed
    icon: str = ""         # square art, shown in the middle of the card when there is no cover
    hero: str = ""         # wide background
    system: str = ""       # for emulated games: the console
    last_played: int = 0   # Unix time, 0 when never
    origin: str = ""       # the id of the source it came from, set by load()
    problem: str = ""      # why it cannot start yet, e.g. no emulator installed


@dataclass
class Source:
    id: str                # stored in settings
    name: str              # shown in Settings
    description: str
    read: object           # read(settings) -> [Game]


def roots(*paths):
    """The given folders (with ~) that exist, each once, and whether each is a Flatpak's."""
    found, seen = [], set()
    for path in paths:
        path = os.path.expanduser(path)
        real = os.path.realpath(path)
        if os.path.isdir(path) and real not in seen:
            seen.add(real)
            found.append((path, "/.var/app/" in path))
    return found


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def read_ini(path):
    """key=value files, with or without [sections]; keys from every section, first wins."""
    parser = configparser.RawConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return {}
    try:
        parser.read_string(text if text.lstrip().startswith("[") else "[top]\n" + text)
    except configparser.Error:
        return {}
    values = {}
    for section in parser.sections():
        for key, value in parser.items(section):
            values.setdefault(key, value)
    return values


def first_file(folder, names):
    for name in names:
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return path
    return ""
