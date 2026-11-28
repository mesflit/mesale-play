"""Mesale Play's Settings: where games come from, games you add, hidden games.

Works with a gamepad too: the window moves the focus with the d-pad, A activates the
focused row, B goes back a page or closes."""
from gi.repository import Adw, Gio, Gtk

import sources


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
