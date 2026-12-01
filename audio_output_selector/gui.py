# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
"""GTK4 user interface for the settings and for showing the current audio output."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from .core import (  # noqa: E402
    APP_ID,
    BLUEZ_PREFIX,
    Config,
    State,
    Switcher,
    entry_matches,
    is_autostart_enabled,
    set_autostart,
)
from .i18n import AUTO, LANGUAGES, set_language, tr  # noqa: E402

PROJECT_DIR = Path(__file__).resolve().parent.parent
LAUNCHER = PROJECT_DIR / "audio-output-selector"
ICON_DIR = PROJECT_DIR / "data" / "icons"  # contains hicolor/scalable/apps/<APP_ID>.svg


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app: "Application", switcher: Switcher, config: Config) -> None:
        super().__init__(application=app)
        self.app = app
        self.switcher = switcher
        self.config = config
        self.state: Optional[State] = None
        self._descriptions: dict[str, str] = {}
        self._add_options: list[str] = []
        # Language choices: "auto" first, then the supported languages.
        self._language_codes: list[str] = [AUTO, *LANGUAGES]

        self.set_default_size(480, 640)
        self.connect("close-request", self._on_close_request)
        self._build()

    # -- building the window (called again when the language changes)

    def _build(self) -> None:
        self.set_title(tr("app_title"))

        header = Gtk.HeaderBar()
        self.set_titlebar(header)
        quit_button = Gtk.Button(label=tr("quit_button"))
        quit_button.set_tooltip_text(tr("quit_tooltip"))
        quit_button.connect("clicked", lambda _b: self.app.quit())
        header.pack_end(quit_button)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for side in ("top", "bottom", "start", "end"):
            getattr(root, f"set_margin_{side}")(16)
        self.set_child(root)

        # Current audio output
        caption = Gtk.Label(label=tr("current_output"), xalign=0)
        caption.add_css_class("dim-label")
        self.current_label = Gtk.Label(label="–", xalign=0, wrap=True, selectable=True)
        self.current_label.add_css_class("title-3")
        root.append(caption)
        root.append(self.current_label)

        # Switches
        root.append(self._switch_row(tr("auto_switch"), self.config.enabled, self._on_enabled_toggled))
        root.append(self._switch_row(tr("autostart"), is_autostart_enabled(), self._on_autostart_toggled))
        root.append(self._language_row())

        # Priority list
        title = Gtk.Label(label=tr("priority_title"), xalign=0)
        title.add_css_class("heading")
        root.append(title)

        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        frame = Gtk.Frame()
        scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.set_child(self.listbox)
        frame.set_child(scroller)
        root.append(frame)

        # Adding a device
        add_box = Gtk.Box(spacing=6)
        self.add_dropdown = Gtk.DropDown(model=Gtk.StringList(), hexpand=True)
        add_button = Gtk.Button(label=tr("add_button"))
        add_button.connect("clicked", self._on_add_clicked)
        add_box.append(self.add_dropdown)
        add_box.append(add_button)
        root.append(add_box)

        apply_button = Gtk.Button(label=tr("apply_button"))
        apply_button.set_tooltip_text(tr("apply_tooltip"))
        apply_button.connect("clicked", lambda _b: self.switcher.apply_now())
        root.append(apply_button)

        self._rebuild()

    def _language_row(self) -> Gtk.Box:
        box = Gtk.Box(spacing=12)
        box.append(Gtk.Label(label=tr("language"), xalign=0, hexpand=True))
        names = [tr("language_auto") if code == AUTO else LANGUAGES[code] for code in self._language_codes]
        dropdown = self.language_dropdown = Gtk.DropDown(
            model=Gtk.StringList.new(names), valign=Gtk.Align.CENTER)
        current = self.config.language if self.config.language in self._language_codes else AUTO
        dropdown.set_selected(self._language_codes.index(current))
        dropdown.connect("notify::selected", self._on_language_selected)  # only after the selection is set
        box.append(dropdown)
        return box

    @staticmethod
    def _switch_row(text: str, active: bool, handler) -> Gtk.Box:
        box = Gtk.Box(spacing=12)
        box.append(Gtk.Label(label=text, xalign=0, hexpand=True))
        switch = Gtk.Switch(active=active, valign=Gtk.Align.CENTER)
        switch.connect("notify::active", handler)
        box.append(switch)
        return box

    # -- helpers

    def _label_for(self, name: str) -> str:
        if name == BLUEZ_PREFIX:
            return tr("bluetooth_all")
        return self._descriptions.get(name, name)

    def _save(self) -> None:
        try:
            self.config.save()
        except OSError as exc:
            self._show_error(tr("err_save", error=exc))

    def _show_error(self, message: str) -> None:
        Gtk.AlertDialog(message=message).show(self)

    # -- event handlers

    def _on_close_request(self, _window) -> bool:
        self.set_visible(False)  # keep running in the background
        return True

    def _on_enabled_toggled(self, switch: Gtk.Switch, _pspec) -> None:
        self.config.enabled = switch.get_active()
        self._save()
        if self.config.enabled:
            self.switcher.apply_now()

    def _on_autostart_toggled(self, switch: Gtk.Switch, _pspec) -> None:
        try:
            set_autostart(switch.get_active(), LAUNCHER, sys.executable)
        except OSError as exc:
            self._show_error(tr("err_autostart", error=exc))

    def _on_language_selected(self, dropdown: Gtk.DropDown, _pspec) -> None:
        index = dropdown.get_selected()
        if index == Gtk.INVALID_LIST_POSITION or index >= len(self._language_codes):
            return
        code = self._language_codes[index]
        if code == self.config.language:
            return
        self.config.language = code
        self._save()
        set_language(code)
        # Rebuild the window only after this signal has been handled (the old dropdown gets destroyed).
        GLib.idle_add(self._rebuild_ui)

    def _rebuild_ui(self) -> bool:
        self._build()
        return GLib.SOURCE_REMOVE

    def _on_add_clicked(self, _button) -> None:
        index = self.add_dropdown.get_selected()
        if index == Gtk.INVALID_LIST_POSITION or index >= len(self._add_options):
            return
        self.config.priority.append(self._add_options[index])
        self._save()
        self._rebuild()

    def _move(self, index: int, delta: int) -> None:
        target = index + delta
        items = self.config.priority
        if 0 <= target < len(items):
            items[index], items[target] = items[target], items[index]
            self._save()
            self._rebuild()

    def _remove(self, index: int) -> None:
        del self.config.priority[index]
        self._save()
        self._rebuild()

    # -- state updates

    def update_state(self, state: State) -> None:
        self.state = state
        for sink in state.sinks:
            self._descriptions[sink.name] = sink.description
        self._rebuild()

    def _rebuild(self) -> None:
        state = self.state
        available = {s.name for s in state.sinks} if state else set()
        default = state.default if state else ""

        self.current_label.set_text(self._label_for(default) if default else "–")

        self.listbox.remove_all()
        priority = self.config.priority
        for index, entry in enumerate(priority):
            self.listbox.append(self._build_row(index, entry, available, default, len(priority)))

        # Suggestions for adding: those that do not already match any entry in the list.
        options: list[str] = []
        if BLUEZ_PREFIX not in priority:
            options.append(BLUEZ_PREFIX)
        if state:
            for sink in state.sinks:
                if not any(entry_matches(e, sink.name) for e in priority):
                    options.append(sink.name)
        self._add_options = options
        self.add_dropdown.set_model(Gtk.StringList.new([self._label_for(n) for n in options]))

    def _build_row(self, index: int, entry: str, available: set[str], default: str, total: int) -> Gtk.Widget:
        box = Gtk.Box(spacing=6)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(6)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        title = Gtk.Label(label=f"{index + 1}. {self._label_for(entry)}", xalign=0, wrap=True)
        in_use = bool(default) and entry_matches(entry, default)
        connected = any(entry_matches(entry, name) for name in available)
        status = tr("status_in_use") if in_use else (
            tr("status_connected") if connected else tr("status_disconnected"))
        subtitle = Gtk.Label(label=status, xalign=0)
        subtitle.add_css_class("dim-label")
        subtitle.add_css_class("caption")
        text.append(title)
        text.append(subtitle)
        box.append(text)

        for icon, tooltip, handler, enabled in (
            ("go-up-symbolic", tr("move_up"), lambda _b, i=index: self._move(i, -1), index > 0),
            ("go-down-symbolic", tr("move_down"), lambda _b, i=index: self._move(i, 1), index < total - 1),
            ("list-remove-symbolic", tr("remove"), lambda _b, i=index: self._remove(i), True),
        ):
            button = Gtk.Button.new_from_icon_name(icon)
            button.set_tooltip_text(tooltip)
            button.set_valign(Gtk.Align.CENTER)
            button.set_sensitive(enabled)
            button.connect("clicked", handler)
            box.append(button)
        return box


class Application(Gtk.Application):
    def __init__(self, config: Config, background: bool) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.config = config
        self._skip_first_window = background
        self._window: Optional[MainWindow] = None
        self._last_state: Optional[State] = None
        self.switcher = Switcher(config, on_update=self._on_update_threadsafe)

    def _on_update_threadsafe(self, state: State) -> None:
        GLib.idle_add(self._apply_state, state)

    def _apply_state(self, state: State) -> bool:
        self._last_state = state
        if self._window is not None:
            self._window.update_state(state)
        return GLib.SOURCE_REMOVE

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        # The window icon also works without installation when the icon directory is added to the search path.
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.IconTheme.get_for_display(display).add_search_path(str(ICON_DIR))
            Gtk.Window.set_default_icon_name(APP_ID)
        self.hold()  # keep the program running even without a window
        self.switcher.start()

    def do_activate(self) -> None:
        if self._skip_first_window:
            self._skip_first_window = False
            return
        if self._window is None:
            self._window = MainWindow(self, self.switcher, self.config)
            if self._last_state is not None:
                self._window.update_state(self._last_state)
            else:
                try:
                    self._window.update_state(self.switcher.snapshot())
                except Exception:
                    pass
        self._window.present()

    def do_shutdown(self) -> None:
        self.switcher.stop()
        Gtk.Application.do_shutdown(self)


def run(config: Config, background: bool) -> int:
    app = Application(config, background)
    return app.run([sys.argv[0]])
