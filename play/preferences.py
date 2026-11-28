"""Mesale Play's Settings: where games come from, games you add, hidden games.

Works with a gamepad too: the window moves the focus with the d-pad, A activates the
focused row, B goes back a page or closes."""
import os

from gi.repository import Adw, Gio, GLib, Gtk

import covers
import sources
import systems
from sources.roms import DEFAULT_FOLDERS


class Preferences(Adw.PreferencesDialog):
    def __init__(self, settings, games, errors):
        super().__init__(title="Settings", search_enabled=False)
        self.settings = settings
        self.changed = False
        counts = {}
        for game in games:
            counts[game.origin] = counts.get(game.origin, 0) + 1

        page = Adw.PreferencesPage()
        page.add(self.sources_group(counts, errors))
        self.added = Adw.PreferencesGroup(title="Your games",
                                          description="Any app or command, shown with the rest")
        page.add(self.added)
        self.fill_added()
        self.folders = Adw.PreferencesGroup(
            title="ROM folders",
            description="Game files for emulators. Mesale Play never provides games or BIOS files: use copies you own.")
        page.add(self.folders)
        self.fill_folders()
        self.emulators = Adw.PreferencesGroup(title="Emulator for each system")
        page.add(self.emulators)
        self.fill_emulators()
        page.add(self.covers_group())
        self.hidden = Adw.PreferencesGroup(title="Hidden games")
        page.add(self.hidden)
        self.fill_hidden()
        self.add(page)

    def mark_changed(self):
        self.changed = True

    # Sources ----------------------------------------------------------------------

    def sources_group(self, counts, errors):
        group = Adw.PreferencesGroup(title="Where games come from",
                                     description="Only files on this computer are read. Turn off what you do not use.")
        for source in sources.SOURCES:
            if source.id in errors:
                subtitle = f"Could not be read: {errors[source.id]}"
            elif counts.get(source.id):
                n = counts[source.id]
                subtitle = f"{n} game{'s' if n != 1 else ''}. {source.description}"
            else:
                subtitle = source.description
            row = Adw.SwitchRow(title=source.name, subtitle=subtitle, active=self.settings.enabled(source.id))
            row.connect("notify::active", self.on_source, source.id)
            group.add(row)
        return group

    def on_source(self, row, _param, source_id):
        self.settings.set_enabled(source_id, row.get_active())
        self.mark_changed()

    # Your games -------------------------------------------------------------------

    def fill_added(self):
        for row in getattr(self, "added_rows", []):
            self.added.remove(row)
        self.added_rows = []
        for entry in self.settings.data["games"]:
            row = Adw.ActionRow(title=entry["title"], subtitle=entry.get("command") or "App")
            remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Remove",
                                css_classes=["flat"])
            remove.connect("clicked", self.on_remove, entry["id"])
            row.add_suffix(remove)
            self.added_rows.append(row)
        for title, subtitle, handler in [("Add an app…", "A game or launcher installed on this computer", self.pick_app),
                                         ("Add a command…", "For an emulator or a script", self.enter_command)]:
            row = Adw.ActionRow(title=title, subtitle=subtitle, activatable=True)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, h=handler: h())
            self.added_rows.append(row)
        for row in self.added_rows:
            self.added.add(row)

    def on_remove(self, _button, game_id):
        self.settings.remove_game(game_id)
        self.fill_added()
        self.mark_changed()

    def pick_app(self):
        """A page listing installed apps, games first."""
        apps = [a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id()]
        is_game = lambda a: "Game" in (a.get_categories() or "")   # noqa: E731
        apps.sort(key=lambda a: (not is_game(a), a.get_display_name().casefold()))
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(title="Choose an app")
        for app in apps:
            row = Adw.ActionRow(title=app.get_display_name(), activatable=True,
                                subtitle="Game" if is_game(app) else "")
            if app.get_icon():
                row.add_prefix(Gtk.Image(gicon=app.get_icon(), pixel_size=32))
            row.connect("activated", self.on_app_chosen, app)
            group.add(row)
        page.add(group)
        self.push_subpage(Adw.NavigationPage(title="Add an app", child=self.toolbar(page)))

    def on_app_chosen(self, _row, app):
        self.settings.add_game(app.get_display_name(), app=app.get_id())
        self.fill_added()
        self.mark_changed()
        self.pop_subpage()

    def enter_command(self):
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup(
            description="The command runs as it is typed, for example: dolphin-emu -b -e ~/Games/game.iso")
        title = Adw.EntryRow(title="Name")
        command = Adw.EntryRow(title="Command")
        add = Gtk.Button(label="Add", halign=Gtk.Align.CENTER, margin_top=18, css_classes=["pill", "suggested-action"])
        add.connect("clicked", self.on_command_added, title, command)
        group.add(title)
        group.add(command)
        group.add(add)
        page.add(group)
        self.push_subpage(Adw.NavigationPage(title="Add a command", child=self.toolbar(page)))

    def on_command_added(self, _button, title, command):
        name, line = title.get_text().strip(), command.get_text().strip()
        if not line:
            command.add_css_class("error")
            return
        self.settings.add_game(name or line.split()[0], command=line)
        self.fill_added()
        self.mark_changed()
        self.pop_subpage()

    # Covers -----------------------------------------------------------------------

    def covers_group(self):
        group = Adw.PreferencesGroup(
            title="Covers",
            description="Off: Mesale Play never uses the network. On: covers games do not have come from Steam's "
                        "store, the addresses Heroic and itch.io list, and libretro's box art collection on GitHub. "
                        "Only the pictures are asked for.")
        download = Adw.SwitchRow(title="Download missing covers", active=self.settings.data["covers"])
        download.connect("notify::active", self.on_covers)
        group.add(download)
        clear = Adw.ActionRow(title="Remove downloaded covers", activatable=True)
        clear.add_suffix(Gtk.Image(icon_name="user-trash-symbolic"))
        clear.connect("activated", lambda _r: (covers.clear(), self.mark_changed()))
        group.add(clear)
        return group

    def on_covers(self, row, _param):
        self.settings.data["covers"] = row.get_active()
        self.settings.save()
        self.mark_changed()

    # ROM folders ------------------------------------------------------------------

    def fill_folders(self):
        for row in getattr(self, "folder_rows", []):
            self.folders.remove(row)
        self.folder_rows = []
        for path in DEFAULT_FOLDERS:
            if os.path.isdir(os.path.expanduser(path)):
                self.folder_rows.append(Adw.ActionRow(title=path, subtitle="Always read, sorted into one folder per system"))
        for entry in self.settings.data["rom_folders"]:
            system = systems.SYSTEMS.get(entry.get("system"))
            row = Adw.ActionRow(title=entry["path"].replace(GLib.get_home_dir(), "~", 1),
                                subtitle=system.name if system else "Sorted into one folder per system")
            remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Remove",
                                css_classes=["flat"])
            remove.connect("clicked", self.on_folder_removed, entry["path"])
            row.add_suffix(remove)
            self.folder_rows.append(row)
        add = Adw.ActionRow(title="Add a folder…", subtitle="Then choose its system", activatable=True)
        add.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        add.connect("activated", lambda _r: self.choose_folder())
        self.folder_rows.append(add)
        for row in self.folder_rows:
            self.folders.add(row)

    def on_folder_removed(self, _button, path):
        self.settings.remove_rom_folder(path)
        self.fill_folders()
        self.mark_changed()

    def choose_folder(self):
        dialog = Gtk.FileDialog(title="Choose a ROM folder")
        dialog.select_folder(self.get_root(), None, self.on_folder_chosen)

    def on_folder_chosen(self, dialog, result):
        try:
            folder = dialog.select_folder_finish(result).get_path()
        except GLib.Error:
            return   # cancelled
        options = [("auto", "Sorted into subfolders", "snes, ps2, gba… as ES-DE names them")]
        options += [(s.id, s.name, ", ".join(s.extensions) or "game folders")
                    for s in sorted(systems.SYSTEMS.values(), key=lambda s: s.name)]
        self.choice_page(f"What is in {os.path.basename(folder)}?", options,
                         lambda system: self.add_folder(folder, system))

    def add_folder(self, folder, system):
        self.settings.add_rom_folder(folder, system)
        self.fill_folders()
        self.mark_changed()

    # Emulators --------------------------------------------------------------------

    def fill_emulators(self):
        for row in getattr(self, "emulator_rows", []):
            self.emulators.remove(row)
        self.emulator_rows = []
        for system in systems.SYSTEMS.values():
            installed = systems.available(system.id)
            if not installed:
                continue
            chosen = self.settings.data["emulators"].get(system.id)
            names = {e: systems.emulator_name(e) for e, _ in installed}
            current = names.get(chosen) or f"Best installed: {names[installed[0][0]]}"
            row = Adw.ActionRow(title=system.name, subtitle=current, activatable=True)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, s=system, n=names, i=installed: self.choose_emulator(s, n, i))
            self.emulator_rows.append(row)
        if not self.emulator_rows:
            self.emulators.set_description("No emulator is installed yet. Mesale Center, Features, Gaming has them.")
        else:
            self.emulators.set_description("Systems with an emulator installed. More are in Mesale Center, Features.")
        for row in self.emulator_rows:
            self.emulators.add(row)

    def choose_emulator(self, system, names, installed):
        options = [("", "Best installed", names[installed[0][0]])] + [(e, names[e], "") for e, _ in installed]
        self.choice_page(system.name, options, lambda emulator: self.set_emulator(system.id, emulator))

    def set_emulator(self, system_id, emulator_id):
        self.settings.set_emulator(system_id, emulator_id)
        self.fill_emulators()
        self.mark_changed()

    # A page of choices, usable with the d-pad ------------------------------------

    def choice_page(self, title, options, on_choice):
        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        for value, label, subtitle in options:
            row = Adw.ActionRow(title=label, subtitle=subtitle, activatable=True)
            row.connect("activated", lambda _r, v=value: (on_choice(v), self.pop_subpage()))
            group.add(row)
        page.add(group)
        self.push_subpage(Adw.NavigationPage(title=title, child=self.toolbar(page)))

    @staticmethod
    def toolbar(content):
        view = Adw.ToolbarView(content=content)
        view.add_top_bar(Adw.HeaderBar())
        return view

    # Hidden games -----------------------------------------------------------------

    def fill_hidden(self):
        for row in getattr(self, "hidden_rows", []):
            self.hidden.remove(row)
        self.hidden_rows = []
        keys = self.settings.data["hidden"]
        self.hidden.set_description("Nothing hidden. Press Select on a game, or O, to hide it." if not keys else
                                    "Shown again when you take them out of this list")
        for key in keys:
            row = Adw.ActionRow(title=self.settings.data["titles"].get(key, key))
            show = Gtk.Button(label="Show", valign=Gtk.Align.CENTER, css_classes=["flat"])
            show.connect("clicked", self.on_unhide, key)
            row.add_suffix(show)
            self.hidden_rows.append(row)
            self.hidden.add(row)

    def on_unhide(self, _button, key):
        self.settings.toggle("hidden", key)
        self.fill_hidden()
        self.mark_changed()
