"""Mesale Play's sources against small copies of each launcher's real files.

Run: python3 -m unittest discover -s tests
"""
import json
import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../play"))
import sources  # noqa: E402
from settings import Settings  # noqa: E402
from sources import bottles, heroic, itch, lutris, prism, retroarch, roms, steam  # noqa: E402
import struct  # noqa: E402
import time  # noqa: E402
import covers  # noqa: E402
import systems  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def touch(path):
    write(path, "")


def manifest(appid, name, flags=4, last=0):
    return f'''"AppState"
{{
\t"appid"\t\t"{appid}"
\t"Universe"\t\t"1"
\t"name"\t\t"{name}"
\t"StateFlags"\t\t"{flags}"
\t"LastPlayed"\t\t"{last}"
\t"installdir"\t\t"{name}"
}}
'''


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = self.home
        self.old_config = os.environ.pop("XDG_CONFIG_HOME", None)   # settings go into the test home
        self.old_cache = os.environ.pop("XDG_CACHE_HOME", None)

    def tearDown(self):
        os.environ["HOME"] = self.old_home
        if self.old_config is not None:
            os.environ["XDG_CONFIG_HOME"] = self.old_config
        if self.old_cache is not None:
            os.environ["XDG_CACHE_HOME"] = self.old_cache

    def path(self, *parts):
        return os.path.join(self.home, *parts)

    def test_vdf(self):
        tree = steam.parse_vdf('"a" { "b" "1" "c" { "d" "x \\"y\\"" } } ')
        self.assertEqual(tree, {"a": {"b": "1", "c": {"d": 'x "y"'}}})

    def test_steam(self):
        root = self.path(".var/app/com.valvesoftware.Steam/.local/share/Steam")
        other = self.path("Games/SteamLibrary")
        write(f"{root}/steamapps/libraryfolders.vdf", f'''"libraryfolders"
{{
\t"0" {{ "path" "{root}" "apps" {{ "620" "1" }} }}
\t"1" {{ "path" "{other}" }}
}}''')
        write(f"{root}/steamapps/appmanifest_620.acf", manifest(620, "Portal 2", last=1700000000))
        write(f"{other}/steamapps/appmanifest_1091500.acf", manifest(1091500, "Cyberpunk 2077"))
        write(f"{root}/steamapps/appmanifest_2348590.acf", manifest(2348590, "Proton 9.0"))
        write(f"{root}/steamapps/appmanifest_228980.acf", manifest(228980, "Steamworks Common Redistributables"))
        write(f"{root}/steamapps/appmanifest_400.acf", manifest(400, "Portal", flags=1026))   # still downloading
        write(f"{root}/userdata/123/config/localconfig.vdf", '''"UserLocalConfigStore" { "Software" { "Valve" {
            "Steam" { "apps" { "1091500" { "LastPlayed" "1710000000" } } } } } }''')
        touch(f"{root}/appcache/librarycache/620_library_600x900.jpg")
        touch(f"{root}/appcache/librarycache/1091500/a1b2c3/library_600x900.jpg")
        touch(f"{root}/appcache/librarycache/1091500/library_hero.jpg")

        games = {g.title: g for g in steam.steam_games()}
        self.assertEqual(set(games), {"Portal 2", "Cyberpunk 2077"})
        self.assertEqual(games["Portal 2"].uri, "steam://rungameid/620")
        self.assertTrue(games["Portal 2"].cover.endswith("620_library_600x900.jpg"))
        self.assertTrue(games["Cyberpunk 2077"].cover.endswith("a1b2c3/library_600x900.jpg"))
        self.assertTrue(games["Cyberpunk 2077"].hero.endswith("library_hero.jpg"))
        self.assertEqual(games["Cyberpunk 2077"].last_played, 1710000000)
        self.assertEqual(games["Portal 2"].last_played, 1700000000)

    def test_heroic(self):
        root = self.path(".config/heroic")
        write(f"{root}/legendaryConfig/legendary/installed.json", json.dumps({
            "Fortnite": {"app_name": "Fortnite", "title": "Fortnite", "is_dlc": False},
            "SomeDLC": {"app_name": "SomeDLC", "title": "A DLC", "is_dlc": True}}))
        write(f"{root}/store_cache/legendary_library.json", json.dumps({"library": [
            {"app_name": "Fortnite", "title": "Fortnite", "art_square": "https://cdn.example/fn.jpg"}]}))
        write(f"{root}/gog_store/installed.json", json.dumps({"installed": [
            {"appName": "1207658924", "platform": "linux", "install_path": "/games/witcher"}]}))
        write(f"{root}/store_cache/gog_library.json", json.dumps({"games": [
            {"app_name": "1207658924", "title": "The Witcher: Enhanced Edition", "art_cover": "https://cdn.example/w.jpg"}]}))
        write(f"{root}/nile_config/nile/installed.json", json.dumps([{"id": "amzn1.adg", "path": "/games/x"}]))
        write(f"{root}/store_cache/nile_library.json", json.dumps({"library": [
            {"app_name": "amzn1.adg", "title": "Amazon Game"}]}))
        write(f"{root}/sideload_apps/library.json", json.dumps({"games": [
            {"app_name": "abc", "title": "My Emulator", "is_installed": True}]}))
        write(f"{root}/store/timestamp.json", json.dumps({"Fortnite": {"lastPlayed": "2024-05-01T10:00:00.000Z"}}))

        games = {g.title: g for g in heroic.heroic_games()}
        self.assertEqual(set(games), {"Fortnite", "The Witcher: Enhanced Edition", "Amazon Game", "My Emulator"})
        self.assertEqual(games["Fortnite"].uri, "heroic://launch/legendary/Fortnite")
        self.assertEqual(games["Fortnite"].cover_urls, ["https://cdn.example/fn.jpg"])   # downloaded only when allowed
        self.assertGreater(games["Fortnite"].last_played, 1700000000)
        self.assertEqual(games["The Witcher: Enhanced Edition"].source, "GOG")
        self.assertEqual(games["Amazon Game"].uri, "heroic://launch/nile/amzn1.adg")

    def test_lutris(self):
        root = self.path(".local/share/lutris")
        os.makedirs(root)
        db = sqlite3.connect(f"{root}/pga.db")
        db.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, name TEXT, slug TEXT, runner TEXT, "
                   "installed INTEGER, lastplayed INTEGER, hidden INTEGER)")
        db.executemany("INSERT INTO games VALUES (?, ?, ?, ?, ?, ?, ?)", [
            (1, "Diablo II", "diablo-ii", "wine", 1, 1720000000, 0),
            (2, "Portal 2", "portal-2", "steam", 1, 0, 0),        # imported from Steam: skipped
            (3, "Not installed", "not-installed", "wine", 0, 0, 0),
            (4, "Hidden", "hidden", "wine", 1, 0, 1),
        ])
        db.commit()
        db.close()
        touch(f"{root}/coverart/diablo-ii.jpg")

        games = lutris.lutris_games()
        self.assertEqual([g.title for g in games], ["Diablo II"])
        self.assertEqual(games[0].uri, "lutris:rungameid/1")
        self.assertTrue(games[0].cover.endswith("coverart/diablo-ii.jpg"))

    def test_prism(self):
        root = self.path(".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher")
        write(f"{root}/prismlauncher.cfg", "[General]\nInstanceDir=instances\n")
        write(f"{root}/instances/1.21 Survival/instance.cfg",
              "[General]\nInstanceType=OneSix\nname=Survival World\niconKey=grass\nlastLaunchTime=1764000000000\n")
        write(f"{root}/instances/Modded/instance.cfg", "InstanceType=OneSix\nname=All the Mods\n")   # old, no section
        write(f"{root}/instances/_LAUNCHER_TEMP/instance.cfg", "name=Temporary\n")
        write(f"{root}/instances/.tmp/instance.cfg", "name=Hidden\n")
        touch(f"{root}/icons/grass.png")
        games = {g.title: g for g in prism.prism_games()}
        self.assertEqual(set(games), {"Survival World", "All the Mods"})
        self.assertEqual(games["Survival World"].command,
                         ["flatpak", "run", "org.prismlauncher.PrismLauncher", "--launch", "1.21 Survival"])
        self.assertEqual(games["Survival World"].last_played, 1764000000)
        self.assertTrue(games["Survival World"].icon.endswith("icons/grass.png"))
        self.assertEqual(games["All the Mods"].source, "Minecraft")

    def test_prism_native_custom_folder(self):
        root = self.path(".local/share/PrismLauncher")
        write(f"{root}/prismlauncher.cfg", f"InstanceDir={self.home}/Minecraft\n")
        write(f"{self.home}/Minecraft/Skyblock/instance.cfg", "name=Skyblock\n")
        games = prism.prism_games()
        self.assertEqual([g.command for g in games], [["prismlauncher", "--launch", "Skyblock"]])

    def test_bottles(self):
        if bottles.yaml is None:
            self.skipTest("PyYAML is not installed")
        folder = self.path(".var/app/com.usebottles.bottles/data/bottles/bottles")
        write(f"{folder}/Gaming/bottle.yml", """Name: Gaming
Runner: soda-9.0
External_Programs:
  0a1b:
    executable: Launcher.exe
    name: Battle Launcher
    path: C:\\Games\\Launcher.exe
  9z9z: broken
""")
        write(f"{folder}/Broken/bottle.yml", "Name: [unclosed")
        games = bottles.bottles_games()
        self.assertEqual([g.title for g in games], ["Battle Launcher"])
        self.assertEqual(games[0].command, ["flatpak", "run", "--command=bottles-cli", "com.usebottles.bottles",
                                            "run", "-b", "Gaming", "-p", "Battle Launcher"])

    def test_itch(self):
        path = self.path(".config/itch/db/butler.db")
        os.makedirs(os.path.dirname(path))
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, title TEXT, cover_url TEXT, classification TEXT)")
        db.execute("CREATE TABLE caves (id TEXT PRIMARY KEY, game_id INTEGER, last_touched_at DATETIME)")
        db.executemany("INSERT INTO games VALUES (?, ?, ?, ?)", [
            (1, "Celeste Classic", "https://img.itch.zone/c.png", "game"),
            (2, "Pixel Assets", "", "assets")])
        db.executemany("INSERT INTO caves VALUES (?, ?, ?)", [
            ("cave-a", 1, "2025-10-01T12:00:00Z"), ("cave-b", 2, None)])
        db.commit()
        db.close()
        games = itch.itch_games()
        self.assertEqual([g.title for g in games], ["Celeste Classic"])
        self.assertEqual(games[0].uri, "itch://caves/cave-a/launch")
        self.assertGreater(games[0].last_played, 1700000000)

    def test_retroarch(self):
        root = self.path(".config/retroarch")
        write(f"{root}/playlists/Nintendo - Super Nintendo Entertainment System.lpl", json.dumps({
            "version": "1.5", "default_core_path": "/usr/lib/libretro/snes9x_libretro.so",
            "items": [
                {"path": "/roms/snes/Super Game.sfc", "label": "Super Game: Part 1", "core_path": "DETECT"},
                {"path": "/roms/snes/Other.sfc", "label": "Other", "core_path": "/cores/bsnes_libretro.so"}]}))
        write(f"{root}/playlists/Unknown.lpl", json.dumps({"items": [{"path": "/roms/x.bin", "label": "X",
                                                                     "core_path": "DETECT"}]}))
        write(f"{root}/playlists/content_history.lpl", json.dumps({"items": [{"path": "/roms/snes/Other.sfc",
                                                                             "core_path": "/c.so"}]}))
        write(f"{root}/playlists/Old.lpl", "/roms/a.bin\nA\nDETECT\nDETECT\n0|crc\nOld.lpl\n")
        touch(f"{root}/thumbnails/Nintendo - Super Nintendo Entertainment System/Named_Boxarts/Super Game_ Part 1.png")
        games = {g.title: g for g in retroarch.retroarch_games()}
        self.assertEqual(set(games), {"Super Game: Part 1", "Other"})
        self.assertEqual(games["Super Game: Part 1"].command,
                         ["retroarch", "-L", "/usr/lib/libretro/snes9x_libretro.so", "/roms/snes/Super Game.sfc"])
        self.assertTrue(games["Super Game: Part 1"].cover.endswith("Super Game_ Part 1.png"))
        self.assertEqual(games["Other"].system, "Nintendo - Super Nintendo Entertainment System")

    def fake_programs(self, *names):
        """Executables named like emulators, first on PATH for the test."""
        folder = self.path("bin")
        for name in names:
            write(f"{folder}/{name}", "#!/bin/sh\n")
            os.chmod(f"{folder}/{name}", 0o755)
        self.old_path = os.environ["PATH"]
        os.environ["PATH"] = folder
        self.addCleanup(lambda: os.environ.__setitem__("PATH", self.old_path))

    @staticmethod
    def sfo(title):
        """A minimal PARAM.SFO with one TITLE entry."""
        key, value = b"TITLE\0", title.encode() + b"\0"
        keys, values = 20 + 16, 20 + 16 + 8
        head = struct.pack("<4sIIII", b"\0PSF", 0x101, keys, values, 1)
        entry = struct.pack("<HHIII", 0, 0x0204, len(value), 128, 0)
        return head + entry + key.ljust(8, b"\0") + value

    def test_rom_folders(self):
        self.fake_programs("retroarch", "pcsx2-qt", "duckstation-qt")
        touch(self.path(".config/retroarch/cores/snes9x_libretro.so"))
        es = self.path("ROMs")
        touch(f"{es}/snes/Super Game (USA) [!].sfc")
        touch(f"{es}/snes/notes.txt")
        touch(f"{es}/psx/Long Game/Long Game (Disc 1).cue")
        touch(f"{es}/psx/Long Game/Long Game (Disc 1).bin")
        touch(f"{es}/psx/Long Game/Long Game (Disc 2).cue")
        write(f"{es}/psx/Long Game/Long Game.m3u", "Long Game (Disc 1).cue\nLong Game (Disc 2).cue\n")
        touch(f"{es}/ps2/Racer.iso")
        touch(f"{es}/n64/Kart.z64")
        os.makedirs(f"{es}/ps3/BLUS00001/PS3_GAME")
        with open(f"{es}/ps3/BLUS00001/PS3_GAME/PARAM.SFO", "wb") as f:
            f.write(self.sfo("Space Hero"))
        touch(f"{es}/ps3/BLUS00001/PS3_GAME/USRDIR/EBOOT.BIN")
        touch(f"{es}/dos/Quest/QUEST.EXE")
        touch(f"{es}/dos/quest.conf")
        touch(f"{es}/notasystem/x.sfc")
        mine = self.path("Handhelds")
        touch(f"{mine}/Puzzle.gba")
        touch(f"{mine}/deeper/Other.gba")
        settings = Settings()
        settings.add_rom_folder(mine, "gba")

        games = {g.title: g for g in roms.rom_games(settings)}
        self.assertEqual(set(games), {"Super Game", "Long Game", "Racer", "Kart", "Space Hero", "quest",
                                      "Puzzle", "Other"})
        self.assertEqual(games["Super Game"].source, "SNES")
        self.assertEqual(games["Super Game"].command[:3], ["retroarch", "-L", self.path(".config/retroarch/cores/snes9x_libretro.so")])
        self.assertEqual(games["Long Game"].command[-1], f"{es}/psx/Long Game/Long Game.m3u")
        self.assertEqual(games["Racer"].command, ["pcsx2-qt", "-fullscreen", "--", f"{es}/ps2/Racer.iso"])
        self.assertEqual(games["Kart"].command, [])
        self.assertIn("No emulator for Nintendo 64", games["Kart"].problem)
        self.assertEqual(games["Space Hero"].system, "PlayStation 3")
        self.assertEqual(games["Puzzle"].source, "Game Boy Advance")

    def test_chosen_emulator(self):
        self.fake_programs("retroarch", "snes9x-gtk")
        touch(self.path(".config/retroarch/cores/snes9x_libretro.so"))
        touch(self.path("Games/ROMs/snes/A.sfc"))
        settings = Settings()
        self.assertEqual(roms.rom_games(settings)[0].command[0], "retroarch")   # best installed
        settings.set_emulator("snes", "snes9x")
        self.assertEqual(roms.rom_games(settings)[0].command, ["snes9x-gtk", self.path("Games/ROMs/snes/A.sfc")])
        settings.set_emulator("snes", "ra:bsnes")   # chosen but not installed: the best one instead
        self.assertEqual(roms.rom_games(settings)[0].command[0], "retroarch")

    def test_emulator_folders(self):
        self.fake_programs("dolphin-emu", "duckstation-qt", "rpcs3")
        games_dir = self.path("Dolphin Games")
        with open(f"{self.home}/gc.iso", "wb"):
            pass
        os.makedirs(games_dir)
        with open(f"{games_dir}/Cube Game.iso", "wb") as f:
            f.write(b"\0" * 0x1C + b"\xc2\x33\x9f\x3d" + b"\0" * 32)
        with open(f"{games_dir}/Wii Game.iso", "wb") as f:
            f.write(b"\0" * 0x18 + b"\x5d\x1c\x9e\xa3" + b"\0" * 36)
        with open(f"{games_dir}/Packed.rvz", "wb") as f:
            f.write(b"RVZ\x01" + b"\0" * 0x44 + struct.pack(">I", 2) + b"\0" * 8)
        write(self.path(".var/app/org.DolphinEmu.dolphin-emu/config/dolphin-emu/Dolphin.ini"),
              f"[General]\nISOPaths = 1\nISOPath0 = {games_dir}\nRecursiveISOPaths = False\n")
        write(self.path(".local/share/duckstation/settings.ini"),
              f"[GameList]\nRecursivePaths = {self.home}/psx-a\nRecursivePaths = {self.home}/psx-b\n")
        touch(f"{self.home}/psx-a/One.chd")
        touch(f"{self.home}/psx-b/sub/Two.cue")
        os.makedirs(f"{self.home}/rpcs3/dev_hdd0/game/NPUB30001")
        with open(f"{self.home}/rpcs3/dev_hdd0/game/NPUB30001/PARAM.SFO", "wb") as f:
            f.write(self.sfo("Downloaded Game"))
        write(self.path(".config/rpcs3/games.yml"), f"NPUB30001: {self.home}/rpcs3/dev_hdd0/game/NPUB30001/\n")

        games = {g.title: g for g in roms.rom_games(Settings())}
        self.assertEqual(set(games), {"Cube Game", "Wii Game", "Packed", "One", "Two", "Downloaded Game"})
        self.assertEqual(games["Cube Game"].system, "GameCube")
        self.assertEqual(games["Wii Game"].system, "Wii")
        self.assertEqual(games["Packed"].system, "Wii")
        self.assertEqual(games["Cube Game"].command, ["dolphin-emu", "-b", "-e", f"{games_dir}/Cube Game.iso"])
        self.assertEqual(games["Two"].command[0], "duckstation-qt")
        self.assertEqual(games["Downloaded Game"].command, ["rpcs3", "--no-gui", f"{self.home}/rpcs3/dev_hdd0/game/NPUB30001"])

    def test_box_art_addresses(self):
        urls = systems.box_art_urls("Sony - PlayStation", "Final Fantasy VII (USA) (Disc 1)")
        self.assertEqual(urls, ["https://raw.githubusercontent.com/libretro-thumbnails/Sony_-_PlayStation/master/"
                                "Named_Boxarts/Final%20Fantasy%20VII%20%28USA%29%20%28Disc%201%29.png"])
        urls = systems.box_art_urls("Nintendo - Nintendo 64", "Mario: Kart & Co")
        self.assertEqual(len(urls), 4)   # no region in the name: the usual ones are tried too
        self.assertIn("Mario_%20Kart%20_%20Co%20%28USA%29.png", urls[1])
        self.assertEqual(systems.box_art_urls(None, "x"), [])

    def test_cover_addresses_from_sources(self):
        self.fake_programs("duckstation-qt")
        touch(self.path("ROMs/psx/Long Game (USA)/Long Game (USA) (Disc 1).cue"))
        write(self.path("ROMs/psx/Long Game (USA)/Long Game (USA).m3u"), "Long Game (USA) (Disc 1).cue\n")
        touch(self.path("ROMs/snes/Plain.sfc"))
        games = {g.title: g for g in roms.rom_games(Settings())}
        self.assertTrue(games["Long Game"].cover_urls[0].endswith("Long%20Game%20%28USA%29%20%28Disc%201%29.png"))
        self.assertTrue(games["Plain"].cover_urls[1].endswith("Plain%20%28USA%29.png"))
        root = self.path(".local/share/Steam")
        write(f"{root}/steamapps/appmanifest_620.acf", manifest(620, "Portal 2"))
        self.assertIn("/apps/620/library_600x900.jpg", steam.steam_games()[0].cover_urls[0])

    def test_cover_plan(self):
        local = self.path("art/local.jpg")
        touch(local)
        url, other = "https://example.org/a.jpg", "https://example.org/b.jpg"
        self.assertEqual(covers.plan(local, [url], False), ("file", local))       # its own cover first
        self.assertIsNone(covers.plan("", [url], False))                         # downloads off: nothing
        self.assertEqual(covers.plan("", [url, other], True), ("download", [url, other]))
        touch(covers.cached(other))
        self.assertEqual(covers.plan("", [url, other], False), ("file", covers.cached(other)))   # earlier download
        os.remove(covers.cached(other))
        touch(covers.cached(url) + ".missing")
        self.assertEqual(covers.plan("", [url, other], True), ("download", [other]))   # missing: not for a week
        old = time.time() - 8 * 86400
        os.utime(covers.cached(url) + ".missing", (old, old))
        self.assertEqual(covers.plan("", [url, other], True), ("download", [url, other]))
        self.assertIsNone(covers.plan("", ["http://insecure.example/a.jpg"], True))
        covers.clear()
        self.assertFalse(os.path.exists(covers.cache_folder()))

    def test_edits(self):
        settings = Settings()
        settings.edit_game("rom:/r/Game.iso", title="My Name", cover="/pics/c.png", options="-nogui --fast")
        settings.edit_game("steam:620", options="-novid")
        settings.edit_game("rom:/r/Cleared.iso")
        self.assertNotIn("rom:/r/Cleared.iso", Settings().data["edits"])
        ps2 = sources.Game("rom:/r/Game.iso", "Game", "PlayStation 2", command=["pcsx2-qt", "-fullscreen", "--", "/r/Game.iso"],
                           cover_urls=["https://x/y.png"])
        sources.apply_edits(ps2, Settings().edits(ps2.key))
        self.assertEqual(ps2.title, "My Name")
        self.assertEqual((ps2.cover, ps2.cover_urls), ("/pics/c.png", []))
        self.assertEqual(ps2.command, ["pcsx2-qt", "-fullscreen", "-nogui", "--fast", "--", "/r/Game.iso"])
        snes = sources.Game("rom:/r/A.sfc", "A", "SNES", command=["retroarch", "-L", "core.so", "/r/A.sfc"])
        sources.apply_edits(snes, {"options": "--verbose"})
        self.assertEqual(snes.command, ["retroarch", "-L", "core.so", "--verbose", "/r/A.sfc"])
        mc = sources.Game("prism:x", "World", "Minecraft", command=["prismlauncher", "--launch", "x"])
        sources.apply_edits(mc, {"options": "--server mc.example.org"})
        self.assertEqual(mc.command[-2:], ["--server", "mc.example.org"])
        portal = sources.Game("steam:620", "Portal 2", "Steam", uri="steam://rungameid/620")
        sources.apply_edits(portal, {"options": "-novid"})
        self.assertEqual((portal.uri, portal.command), ("steam://rungameid/620", []))   # an address takes none
        sources.apply_edits(snes, {"options": "unclosed 'quote"})
        self.assertEqual(snes.command[-1], "/r/A.sfc")

    def test_settings_and_custom_games(self):
        settings = Settings()
        settings.add_game("My Emulator", command="dolphin-emu -b -e '/games/my game.iso'")
        settings.add_game("Broken quote", command="run 'unclosed")
        settings.add_game("An App", app="org.example.Game.desktop")
        settings.add_game("From home", command="retroarch ~/Games/x.sfc")
        settings = Settings()   # read back from disk
        games = {g.title: g for g in sources.custom.custom_games(settings)}
        self.assertEqual(set(games), {"My Emulator", "An App", "From home"})
        self.assertEqual(games["From home"].command, ["retroarch", f"{self.home}/Games/x.sfc"])
        self.assertEqual(games["My Emulator"].command, ["dolphin-emu", "-b", "-e", "/games/my game.iso"])
        self.assertEqual(games["An App"].app, "org.example.Game.desktop")

    def test_load_sources_off_hidden_played_and_errors(self):
        def broken(_settings):
            raise RuntimeError("bad library")
        saved = sources.SOURCES
        sources.SOURCES = [
            sources.Source("broken", "Broken", "", broken),
            sources.Source("a", "A", "", lambda _s: [sources.Game("a:1", "Beta", "A"), sources.Game("a:2", "alpha", "A"),
                                                       sources.Game("a:3", "Recent", "A", last_played=5)]),
            sources.Source("b", "B", "", lambda _s: [sources.Game("b:1", "From B", "B")]),
        ]
        try:
            settings = Settings()
            games, errors = sources.load(settings)
            self.assertEqual([g.title for g in games], ["Recent", "alpha", "Beta", "From B"])
            self.assertIn("broken", errors)
            settings.set_enabled("b", False)
            settings.toggle("hidden", "a:2")
            settings.played("a:1")
            games, _ = sources.load(Settings())
            self.assertEqual([g.title for g in games], ["Beta", "Recent"])   # played now, then by time
        finally:
            sources.SOURCES = saved

    def test_nothing_installed(self):
        games, errors = sources.load(Settings())
        self.assertEqual((games, errors), ([], {}))


if __name__ == "__main__":
    unittest.main()
