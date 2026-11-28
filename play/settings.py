"""Mesale Play's settings, in ~/.config/mesale-play/settings.json.

sources    {source id: on or off}; sources not listed are on
favorites  [game key]
hidden     [game key]
titles     {game key: title}: names of hidden games, to list them in Settings
games      [{id, title, command or app, cover}]: games the user added
played     {game key: Unix time}: when Play last started each game
rom_folders [{path, system}]: folders of game files; system "auto" finds it from subfolders
emulators  {system id: emulator id}: the emulator chosen for a system
covers     download missing covers (off: Play never uses the network)
edits      {game key: {title, cover, options}}: the user's changes to a game
sort       "recent" or "title"
"""
import json
import os
import time


def default_path():
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(config, "mesale-play", "settings.json")

DEFAULTS = {"sources": {}, "favorites": [], "hidden": [], "titles": {}, "games": [], "played": {}, "sort": "recent",
            "rom_folders": [], "emulators": {}, "covers": False, "edits": {}}


class Settings:
    def __init__(self, path=None):
        self.path = path or default_path()
        self.data = json.loads(json.dumps(DEFAULTS))
        try:
            with open(self.path, encoding="utf-8") as f:
                stored = json.load(f)
            for key, default in DEFAULTS.items():
                if isinstance(stored.get(key), type(default)):
                    self.data[key] = stored[key]
        except (OSError, ValueError):
            pass

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        temporary = self.path + ".part"
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1)
        os.replace(temporary, self.path)

    def enabled(self, source_id):
        return self.data["sources"].get(source_id, True)

    def set_enabled(self, source_id, on):
        self.data["sources"][source_id] = on
        self.save()

    def toggle(self, list_name, key, title=""):
        """Add the key to favorites or hidden, or take it out. Returns whether it is in now."""
        items = self.data[list_name]
        if key in items:
            items.remove(key)
        else:
            items.append(key)
            if title:
                self.data["titles"][key] = title
        self.save()
        return key in items

    def is_in(self, list_name, key):
        return key in self.data[list_name]

    def played(self, key):
        self.data["played"][key] = int(time.time())
        self.save()

    def add_game(self, title, command="", app="", cover=""):
        entry = {"id": f"{int(time.time() * 1000):x}", "title": title, "command": command, "app": app, "cover": cover}
        self.data["games"].append(entry)
        self.save()
        return entry

    def remove_game(self, game_id):
        self.data["games"] = [g for g in self.data["games"] if g["id"] != game_id]
        self.save()

    def add_rom_folder(self, path, system="auto"):
        self.data["rom_folders"] = [f for f in self.data["rom_folders"] if f["path"] != path]
        self.data["rom_folders"].append({"path": path, "system": system})
        self.save()

    def remove_rom_folder(self, path):
        self.data["rom_folders"] = [f for f in self.data["rom_folders"] if f["path"] != path]
        self.save()

    def set_emulator(self, system_id, emulator_id):
        if emulator_id:
            self.data["emulators"][system_id] = emulator_id
        else:
            self.data["emulators"].pop(system_id, None)
        self.save()

    def edit_game(self, key, title="", cover="", options=""):
        """Keep only what differs from the game itself; nothing left means no edit."""
        changes = {k: v for k, v in (("title", title), ("cover", cover), ("options", options)) if v}
        if changes:
            self.data["edits"][key] = changes
        else:
            self.data["edits"].pop(key, None)
        self.save()

    def edits(self, key):
        return self.data["edits"].get(key, {})
