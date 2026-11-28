"""Consoles and the emulators that play them.

A system lists the file types of its games and its emulators, best first. An emulator
is a standalone program (native or Flatpak) or a RetroArch core; it counts as available
when it is installed. Mesale Play never provides games or BIOS files.
"""
import glob
import os
import re
import shutil
import urllib.parse
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Emulator:
    id: str
    name: str
    programs: tuple = ()        # native commands, first found wins
    flatpak: str = ""           # Flathub id
    args: tuple = ("{rom}",)    # {rom}: the game file; {dir} and {stem}: its folder and name


@dataclass(frozen=True)
class System:
    id: str
    name: str
    extensions: tuple
    emulators: tuple            # emulator ids, best first; "ra:<core>" is a RetroArch core
    folders: tuple = ()         # other folder names for it (ES-DE and common ones)
    directories: bool = False   # games are folders (PS3), not files


EMULATORS = {e.id: e for e in [
    Emulator("dolphin", "Dolphin", ("dolphin-emu",), "org.DolphinEmu.dolphin-emu", ("-b", "-e", "{rom}")),
    Emulator("duckstation", "DuckStation", ("duckstation-qt", "duckstation"), "org.duckstation.DuckStation",
             ("-fullscreen", "--", "{rom}")),
    Emulator("pcsx2", "PCSX2", ("pcsx2-qt", "pcsx2"), "net.pcsx2.PCSX2", ("-fullscreen", "--", "{rom}")),
    Emulator("rpcs3", "RPCS3", ("rpcs3",), "net.rpcs3.RPCS3", ("--no-gui", "{rom}")),
    Emulator("ppsspp", "PPSSPP", ("PPSSPPSDL", "ppsspp"), "org.ppsspp.PPSSPP", ("--fullscreen", "{rom}")),
    Emulator("cemu", "Cemu", ("cemu", "Cemu"), "info.cemu.Cemu", ("-f", "-g", "{rom}")),
    Emulator("ryujinx", "Ryujinx", ("ryujinx", "Ryujinx"), "io.github.ryubing.Ryujinx", ("--fullscreen", "{rom}")),
    Emulator("azahar", "Azahar", ("azahar", "lime3ds", "citra-qt"), "org.azahar_emu.Azahar"),
    Emulator("melonds", "melonDS", ("melonDS", "melonds"), "net.kuribo64.melonDS"),
    Emulator("mgba", "mGBA", ("mgba-qt", "mgba"), "io.mgba.mGBA", ("-f", "{rom}")),
    Emulator("flycast", "Flycast", ("flycast",), "org.flycast.Flycast"),
    Emulator("xemu", "xemu", ("xemu",), "app.xemu.xemu", ("-full-screen", "-dvd_path", "{rom}")),
    Emulator("mame", "MAME", ("mame",), "org.mamedev.MAME", ("-rompath", "{dir}", "{stem}")),
    Emulator("dosbox", "DOSBox Staging", ("dosbox-staging", "dosbox"), "io.github.dosbox-staging", ("{rom}",)),
    Emulator("snes9x", "Snes9x", ("snes9x-gtk",), "com.snes9x.Snes9x", ("{rom}",)),
]}

# Core names RetroArch uses: <core>_libretro.so
CORE_NAMES = {
    "mesen": "Mesen", "fceumm": "FCEUmm", "nestopia": "Nestopia", "snes9x": "Snes9x", "bsnes": "bsnes",
    "mupen64plus_next": "Mupen64Plus-Next", "parallel_n64": "ParaLLEl N64", "gambatte": "Gambatte",
    "mgba": "mGBA", "melonds": "melonDS", "desmume": "DeSmuME", "swanstation": "SwanStation",
    "pcsx_rearmed": "PCSX ReARMed", "mednafen_psx_hw": "Beetle PSX HW", "ppsspp": "PPSSPP",
    "genesis_plus_gx": "Genesis Plus GX", "picodrive": "PicoDrive", "mednafen_saturn": "Beetle Saturn",
    "yabasanshiro": "YabaSanshiro", "flycast": "Flycast", "fbneo": "FinalBurn Neo", "mame": "MAME",
    "mednafen_pce": "Beetle PCE", "stella": "Stella", "dosbox_pure": "DOSBox Pure", "dolphin": "Dolphin",
}

SYSTEMS = {s.id: s for s in [
    System("nes", "NES", (".nes", ".fds", ".unf"), ("ra:mesen", "ra:fceumm", "ra:nestopia"), ("famicom",)),
    System("snes", "SNES", (".sfc", ".smc"), ("ra:snes9x", "ra:bsnes", "snes9x"), ("sfc", "superfamicom")),
    System("n64", "Nintendo 64", (".z64", ".n64", ".v64"), ("ra:mupen64plus_next", "ra:parallel_n64")),
    System("gb", "Game Boy", (".gb",), ("ra:gambatte", "mgba", "ra:mgba")),
    System("gbc", "Game Boy Color", (".gbc",), ("ra:gambatte", "mgba", "ra:mgba")),
    System("gba", "Game Boy Advance", (".gba",), ("mgba", "ra:mgba")),
    System("nds", "Nintendo DS", (".nds",), ("melonds", "ra:melonds", "ra:desmume"), ("ds",)),
    System("3ds", "Nintendo 3DS", (".3ds", ".cci", ".cxi", ".3dsx"), ("azahar",), ("n3ds",)),
    System("gc", "GameCube", (".iso", ".rvz", ".gcm", ".gcz", ".ciso"), ("dolphin", "ra:dolphin"),
           ("gamecube", "ngc")),
    System("wii", "Wii", (".iso", ".rvz", ".wbfs", ".wia", ".gcz"), ("dolphin", "ra:dolphin")),
    System("wiiu", "Wii U", (".wua", ".wux", ".wud", ".rpx"), ("cemu",)),
    System("switch", "Switch", (".nsp", ".xci"), ("ryujinx",)),
    System("psx", "PlayStation", (".cue", ".chd", ".pbp", ".m3u", ".iso", ".bin"),
           ("duckstation", "ra:swanstation", "ra:mednafen_psx_hw", "ra:pcsx_rearmed"), ("ps1", "playstation")),
    System("ps2", "PlayStation 2", (".iso", ".chd", ".cso", ".zso", ".gz"), ("pcsx2",)),
    System("ps3", "PlayStation 3", (), ("rpcs3",), directories=True),
    System("psp", "PSP", (".iso", ".cso", ".pbp", ".chd"), ("ppsspp", "ra:ppsspp")),
    System("megadrive", "Mega Drive", (".md", ".gen", ".smd", ".bin"), ("ra:genesis_plus_gx", "ra:picodrive"),
           ("genesis",)),
    System("mastersystem", "Master System", (".sms",), ("ra:genesis_plus_gx", "ra:picodrive")),
    System("gamegear", "Game Gear", (".gg",), ("ra:genesis_plus_gx",)),
    System("saturn", "Saturn", (".cue", ".chd", ".m3u"), ("ra:mednafen_saturn", "ra:yabasanshiro")),
    System("dreamcast", "Dreamcast", (".gdi", ".chd", ".cdi", ".m3u"), ("flycast", "ra:flycast"), ("dc",)),
    System("arcade", "Arcade", (".zip", ".7z"), ("ra:fbneo", "ra:mame", "mame"), ("mame", "fbneo", "fba")),
    System("pce", "PC Engine", (".pce", ".chd", ".cue"), ("ra:mednafen_pce",), ("pcengine", "tg16", "turbografx16")),
    System("atari2600", "Atari 2600", (".a26", ".bin"), ("ra:stella",)),
    System("dos", "DOS", (".bat", ".exe", ".com", ".conf"), ("dosbox", "ra:dosbox_pure"), ("pc",)),
    System("xbox", "Xbox", (".iso", ".xiso"), ("xemu",)),
]}

# Names in libretro's box art collection (github.com/libretro-thumbnails)
LIBRETRO = {
    "nes": "Nintendo - Nintendo Entertainment System", "snes": "Nintendo - Super Nintendo Entertainment System",
    "n64": "Nintendo - Nintendo 64", "gb": "Nintendo - Game Boy", "gbc": "Nintendo - Game Boy Color",
    "gba": "Nintendo - Game Boy Advance", "nds": "Nintendo - Nintendo DS", "3ds": "Nintendo - Nintendo 3DS",
    "gc": "Nintendo - GameCube", "wii": "Nintendo - Wii", "wiiu": "Nintendo - Wii U",
    "psx": "Sony - PlayStation", "ps2": "Sony - PlayStation 2", "ps3": "Sony - PlayStation 3",
    "psp": "Sony - PlayStation Portable", "megadrive": "Sega - Mega Drive - Genesis",
    "mastersystem": "Sega - Master System - Mark III", "gamegear": "Sega - Game Gear", "saturn": "Sega - Saturn",
    "dreamcast": "Sega - Dreamcast", "arcade": "FBNeo - Arcade Games", "pce": "NEC - PC Engine - TurboGrafx 16",
    "atari2600": "Atari - 2600", "dos": "DOS", "xbox": "Microsoft - Xbox",
}
THUMBNAILS = "https://raw.githubusercontent.com/libretro-thumbnails/{repo}/master/Named_Boxarts/{name}.png"
UNSAFE = re.compile(r'[&*/:`<>?\\|"]')   # characters libretro replaces with _ in file names


def box_art_urls(collection, name):
    """Addresses of a game's box art in libretro's collection, most likely first. Names there
    carry the region, so a name without one is also tried with the usual regions."""
    if not collection or not name:
        return []
    names = [name] if "(" in name else [name, f"{name} (USA)", f"{name} (Europe)", f"{name} (World)"]
    repo = collection.replace(" ", "_")
    return [THUMBNAILS.format(repo=urllib.parse.quote(repo), name=urllib.parse.quote(UNSAFE.sub("_", n)))
            for n in names]


# Folder name (lower case) -> system id, for ROM folders sorted into subfolders
FOLDER_NAMES = {name: s.id for s in SYSTEMS.values() for name in (s.id, *s.folders)}

# RetroArch cores: native packages, then cores RetroArch downloaded itself
CORE_FOLDERS = [
    ("/usr/lib/x86_64-linux-gnu/libretro", False), ("/usr/lib/libretro", False),
    ("~/.config/retroarch/cores", False),
    ("~/.var/app/org.libretro.RetroArch/config/retroarch/cores", True),
]
FLATPAK_APPS = ["/var/lib/flatpak/app", "~/.local/share/flatpak/app"]


def flatpak_installed(app_id):
    return bool(app_id) and any(os.path.isdir(os.path.join(os.path.expanduser(f), app_id)) for f in FLATPAK_APPS)


def retroarch_core(core):
    """[starter, core path] for a RetroArch core that is on disk, or None."""
    for folder, flatpak in CORE_FOLDERS:
        path = os.path.join(os.path.expanduser(folder), f"{core}_libretro.so")
        if not os.path.exists(path):
            continue
        if flatpak and flatpak_installed("org.libretro.RetroArch"):
            return ["flatpak", "run", "org.libretro.RetroArch"], path
        if not flatpak and shutil.which("retroarch"):
            return ["retroarch"], path
    return None


def starter(emulator_id):
    """The command that starts an emulator, before its arguments; None when not installed."""
    if emulator_id.startswith("ra:"):
        found = retroarch_core(emulator_id[3:])
        return [*found[0], "-L", found[1]] if found else None
    emulator = EMULATORS[emulator_id]
    for program in emulator.programs:
        if shutil.which(program):
            return [program]
    if flatpak_installed(emulator.flatpak):
        return ["flatpak", "run", emulator.flatpak]
    return None


def emulator_name(emulator_id):
    if emulator_id.startswith("ra:"):
        core = emulator_id[3:]
        return f"RetroArch: {CORE_NAMES.get(core, core)}"
    return EMULATORS[emulator_id].name


def available(system_id):
    """Installed emulators for a system, best first: [(emulator id, starter)]."""
    found = []
    for emulator_id in SYSTEMS[system_id].emulators:
        command = starter(emulator_id)
        if command:
            found.append((emulator_id, command))
    return found


def command_for(system_id, rom, chosen=None, cache=None):
    """The full command to play a game file, with the chosen emulator if it is installed,
    else the best installed one. None when none is installed. cache: {system: [...]}."""
    options = cache.setdefault(system_id, available(system_id)) if cache is not None else available(system_id)
    if not options:
        return None, None
    emulator_id, command = next(((e, c) for e, c in options if e == chosen), options[0])
    args = EMULATORS[emulator_id].args if not emulator_id.startswith("ra:") else ("{rom}",)
    folder, name = os.path.split(rom)
    stem = os.path.splitext(name)[0]
    return emulator_id, [*command, *(a.format(rom=rom, dir=folder, stem=stem) for a in args)]


def installed_cores():
    """Every RetroArch core on disk, for showing what is there."""
    cores = set()
    for folder, _ in CORE_FOLDERS:
        for path in glob.glob(os.path.join(os.path.expanduser(folder), "*_libretro.so")):
            cores.add(os.path.basename(path)[:-len("_libretro.so")])
    return cores
