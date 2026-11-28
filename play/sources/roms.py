"""Emulated games: files in ROM folders, and the game folders emulators already know.

ROM folders are ~/Games/ROMs and ~/ROMs when they exist, plus the ones the user adds. A
folder is either one system's, or sorted into subfolders named after systems (snes, ps2,
… as ES-DE does). Each game starts with the emulator chosen for its system in Settings,
or the best one installed.
"""
import json
import os
import re
import struct

from systems import FOLDER_NAMES, LIBRETRO, SYSTEMS, box_art_urls, command_for, emulator_name

from .base import Game, Source, roots

DEFAULT_FOLDERS = ["~/Games/ROMs", "~/ROMs"]
MAX_DEPTH = 4
TAGS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")   # (USA), [!], (Disc 1)…


# Titles ---------------------------------------------------------------------------

def title_of(name):
    stem = os.path.splitext(name)[0]
    return TAGS.sub("", stem).strip() or stem


def sfo_title(path):
    """TITLE from a PlayStation PARAM.SFO file."""
    try:
        with open(path, "rb") as f:
            data = f.read(64 * 1024)
        magic, _version, keys, values, count = struct.unpack_from("<4sIIII", data, 0)
        if magic != b"\0PSF":
            return ""
        for i in range(count):
            key_offset, _fmt, length, _max, value_offset = struct.unpack_from("<HHIII", data, 20 + i * 16)
            key = data[keys + key_offset:data.index(b"\0", keys + key_offset)].decode()
            if key == "TITLE":
                return data[values + value_offset:values + value_offset + length].rstrip(b"\0").decode("utf-8", "replace")
    except (OSError, struct.error, ValueError, UnicodeDecodeError):
        pass
    return ""


# GameCube or Wii -------------------------------------------------------------------

def dolphin_system(path):
    """'gc' or 'wii' from the disc itself; the file type when that says enough."""
    extension = os.path.splitext(path)[1].lower()
    if extension in (".wbfs", ".wia"):
        return "wii"
    if extension in (".gcm", ".ciso"):
        return "gc"
    try:
        with open(path, "rb") as f:
            head = f.read(0x50)
    except OSError:
        return "gc"
    if head[:4] == b"RVZ\x01" and len(head) >= 0x4C:
        return "wii" if struct.unpack_from(">I", head, 0x48)[0] == 2 else "gc"   # disc type after the header
    if head[0x18:0x1C] == b"\x5d\x1c\x9e\xa3":
        return "wii"
    return "gc"


# Finding game files ---------------------------------------------------------------

def walk(folder, depth=MAX_DEPTH):
    """(directory, file names, folder names) under folder, hidden ones skipped."""
    base = folder.rstrip("/").count("/")
    for directory, folders, files in os.walk(folder, followlinks=True):
        folders[:] = sorted(f for f in folders if not f.startswith("."))
        if directory.count("/") - base >= depth:
            folders[:] = []
        yield directory, sorted(f for f in files if not f.startswith(".")), folders


def m3u_parts(directory, files):
    """Files a .m3u playlist in this directory points to: its discs, not games of their own."""
    parts = set()
    for name in files:
        if name.lower().endswith(".m3u"):
            try:
                with open(os.path.join(directory, name), encoding="utf-8", errors="replace") as f:
                    parts.update(os.path.basename(line.strip()) for line in f if line.strip() and not line.startswith("#"))
            except OSError:
                pass
    return parts


def game_files(folder, system_id):
    """Game files (or folders, for PS3) of one system under folder."""
    system = SYSTEMS[system_id]
    if system.directories:
        for directory, _files, folders in walk(folder, 2):
            for name in list(folders):
                for sfo in ("PS3_GAME/PARAM.SFO", "PARAM.SFO"):
                    if os.path.exists(os.path.join(directory, name, sfo)):
                        yield os.path.join(directory, name)
                        folders.remove(name)   # its insides are not games
                        break
        return
    for directory, files, _folders in walk(folder):
        lower = {f: os.path.splitext(f)[1].lower() for f in files}
        parts = m3u_parts(directory, files)
        has_cue = any(e in (".cue", ".gdi") for e in lower.values())
        top = directory.rstrip("/") == folder.rstrip("/")
        for name in files:
            extension = lower[name]
            if extension not in system.extensions or name in parts:
                continue
            if extension == ".bin" and has_cue:
                continue   # the tracks of a .cue
            if system_id == "dos" and extension != ".conf" and not top:
                continue   # a DOS game's own programs: only files right in the folder count
            yield os.path.join(directory, name)


def folders_to_read(settings):
    """[(folder, system id or "auto")]: the default folders, then the user's."""
    entries = [(os.path.expanduser(p), "auto") for p in DEFAULT_FOLDERS]
    if settings:
        entries += [(os.path.expanduser(f["path"]), f.get("system", "auto")) for f in settings.data["rom_folders"]]
    seen, result = set(), []
    for path, system in entries:
        real = os.path.realpath(path)
        if os.path.isdir(path) and real not in seen:
            seen.add(real)
            result.append((path, system))
    return result


# What emulators already know -------------------------------------------------------

def ini_values(path):
    """{(section, key): [values]} keeping repeated keys, as DuckStation and PCSX2 write them."""
    values, section = {}, ""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1]
                elif "=" in line and not line.startswith((";", "#")):
                    key, value = (part.strip() for part in line.split("=", 1))
                    values.setdefault((section, key), []).append(value)
    except OSError:
        pass
    return values


def emulator_folders():
    """[(folder, system id or "dolphin", emulator id, recursive)] from emulators' own settings."""
    found = []
    for root, _ in roots("~/.config/dolphin-emu", "~/.var/app/org.DolphinEmu.dolphin-emu/config/dolphin-emu"):
        ini = ini_values(os.path.join(root, "Dolphin.ini"))
        recursive = ini.get(("General", "RecursiveISOPaths"), ["False"])[0].lower() == "true"
        for (section, key), values in ini.items():
            if section == "General" and re.fullmatch(r"ISOPath\d+", key):
                found += [(v, "dolphin", "dolphin", recursive) for v in values]
    for root, _ in roots("~/.local/share/duckstation", "~/.config/duckstation",
                         "~/.var/app/org.duckstation.DuckStation/config/duckstation"):
        ini = ini_values(os.path.join(root, "settings.ini"))
        found += [(v, "psx", "duckstation", True) for v in ini.get(("GameList", "RecursivePaths"), [])]
        found += [(v, "psx", "duckstation", False) for v in ini.get(("GameList", "Paths"), [])]
    for root, _ in roots("~/.config/PCSX2", "~/.var/app/net.pcsx2.PCSX2/config/PCSX2"):
        ini = ini_values(os.path.join(root, "inis", "PCSX2.ini"))
        found += [(v, "ps2", "pcsx2", True) for v in ini.get(("GameList", "RecursivePaths"), [])]
        found += [(v, "ps2", "pcsx2", False) for v in ini.get(("GameList", "Paths"), [])]
    for root, _ in roots("~/.config/Ryujinx", "~/.var/app/io.github.ryubing.Ryujinx/config/Ryujinx"):
        try:
            with open(os.path.join(root, "Config.json"), encoding="utf-8") as f:
                found += [(d, "switch", "ryujinx", True) for d in json.load(f).get("game_dirs", [])]
        except (OSError, ValueError, AttributeError):
            pass
    for root, _ in roots("~/.config/Cemu", "~/.var/app/info.cemu.Cemu/config/Cemu"):
        try:
            with open(os.path.join(root, "settings.xml"), encoding="utf-8", errors="replace") as f:
                block = re.search(r"<GamePaths>(.*?)</GamePaths>", f.read(), re.S)
            found += [(p.strip(), "wiiu", "cemu", True) for p in re.findall(r"<Entry>(.*?)</Entry>", block[1] if block else "")]
        except OSError:
            pass
    return [(os.path.expanduser(folder), system, emulator, recursive) for folder, system, emulator, recursive in found
            if folder and os.path.isdir(os.path.expanduser(folder))]


def rpcs3_games():
    """[(folder, emulator)] of PS3 games RPCS3 installed or knows: its games.yml."""
    games = []
    for root, _ in roots("~/.config/rpcs3", "~/.var/app/net.rpcs3.RPCS3/config/rpcs3"):
        try:
            with open(os.path.join(root, "games.yml"), encoding="utf-8", errors="replace") as f:
                for line in f:
                    match = re.match(r'^([A-Z]{4}\d{5}):\s*"?(.+?)"?\s*$', line)
                    if match and os.path.isdir(os.path.expanduser(match[2])):
                        games.append(os.path.expanduser(match[2]).rstrip("/"))
        except OSError:
            pass
    return games


# The source -----------------------------------------------------------------------

def make_game(path, system_id, settings, cache, preferred=None):
    system = SYSTEMS[system_id]
    chosen = (settings.data["emulators"].get(system_id) if settings else None) or preferred
    _emulator, command = command_for(system_id, path, chosen, cache)
    if system.directories:
        title = sfo_title(os.path.join(path, "PS3_GAME", "PARAM.SFO")) or sfo_title(os.path.join(path, "PARAM.SFO")) \
            or os.path.basename(path)
    else:
        title = title_of(os.path.basename(path))
    names = ", ".join(emulator_name(e) for e in system.emulators[:2])
    # Box art is named like the file, region included; a .m3u is named after its first disc
    stem = title if system.directories else os.path.splitext(os.path.basename(path))[0]
    urls = box_art_urls(LIBRETRO.get(system_id), stem)
    if path.lower().endswith(".m3u"):
        urls = box_art_urls(LIBRETRO.get(system_id), f"{stem} (Disc 1)") + urls
    return Game(key=f"rom:{path}", title=title, source=system.name, system=system.name, cover_urls=urls,
                command=command or [],
                problem="" if command else f"No emulator for {system.name} is installed. Mesale Center has {names}.")


def rom_games(settings=None):
    games, cache = {}, {}

    def add(path, system_id, preferred=None):
        if system_id == "dolphin":
            system_id = dolphin_system(path)
        key = f"rom:{path}"
        if key not in games:
            games[key] = make_game(path, system_id, settings, cache, preferred)

    for folder, system_id in folders_to_read(settings):
        if system_id != "auto" and system_id in SYSTEMS:
            for path in game_files(folder, system_id):
                add(path, system_id)
            continue
        for name in sorted(os.listdir(folder)):   # sorted into one subfolder per system
            sub = os.path.join(folder, name)
            if os.path.isdir(sub) and name.lower() in FOLDER_NAMES:
                for path in game_files(sub, FOLDER_NAMES[name.lower()]):
                    add(path, FOLDER_NAMES[name.lower()])

    for folder, system_id, emulator_id, recursive in emulator_folders():
        systems = ["gc", "wii"] if system_id == "dolphin" else [system_id]
        for one in systems:
            for path in game_files(folder, one):
                if recursive or os.path.dirname(path) == folder.rstrip("/"):
                    add(path, "dolphin" if system_id == "dolphin" else one, emulator_id)

    for path in rpcs3_games():
        add(path, "ps3", "rpcs3")
    return list(games.values())


SOURCE = Source("roms", "Emulators", "Your ROM folders and the games your emulators know", rom_games)
