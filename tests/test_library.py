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
from sources import bottles, heroic, itch, lutris, prism, retroarch, steam  # noqa: E402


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

    def tearDown(self):
        os.environ["HOME"] = self.old_home
        if self.old_config is not None:
            os.environ["XDG_CONFIG_HOME"] = self.old_config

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
        self.assertEqual(games["Fortnite"].cover, "https://cdn.example/fn.jpg")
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
