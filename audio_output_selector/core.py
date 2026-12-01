# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
"""Core logic: pactl wrapper, settings and automatic switching.

This module does not depend on GTK, so it can also be run without a user interface
(`--headless`) and tested with unit tests.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional, Protocol

from .i18n import AUTO, is_valid_setting

# Log messages and error messages are always in English (for developers); the user interface is translated.
log = logging.getLogger("audio-output-selector")

APP_NAME = "audio-output-selector"
# Application ID. The same name is used for the icon and the .desktop file so that GNOME
# matches the window to the right icon (otherwise a generic gear icon is shown).
APP_ID = "fi.mika.AudioOutputSelector"
BLUEZ_PREFIX = "bluez_output."

# Delay used to merge consecutive device events (a BT device often sends several).
DEBOUNCE_SECONDS = 0.5
# Tick interval of the watchdog loop. If the loop "jumps" clearly longer than this, the machine has slept.
WATCHDOG_SECONDS = 5.0
# After waking up we wait a moment so that the BT device has time to reconnect.
WAKE_DELAY_SECONDS = 3.0

_PACTL_ENV = {**os.environ, "LC_ALL": "C"}


# --------------------------------------------------------------------------- pactl


class PactlError(RuntimeError):
    """A pactl command failed."""


@dataclass(frozen=True)
class Sink:
    name: str
    description: str
    state: str = ""


def _usable_name(value: object) -> bool:
    """Some BT devices report an empty name or the string "(null)" as their name."""
    return isinstance(value, str) and value.strip() not in ("", "(null)")


def sink_description(item: dict) -> str:
    """Picks a readable name for the device from pactl's JSON data; the technical name is the last resort."""
    properties = item.get("properties") or {}
    candidates = (
        item.get("description"),
        properties.get("device.alias"),
        properties.get("device.description"),
        properties.get("node.description"),
        properties.get("node.nick"),
    )
    for candidate in candidates:
        if _usable_name(candidate):
            return candidate.strip()
    return item["name"]


class Backend(Protocol):
    """Interface to the audio server. Replaced with a fake in the tests."""

    def list_sinks(self) -> list[Sink]: ...

    def get_default_sink(self) -> str: ...

    def set_default_sink(self, name: str) -> None: ...

    def move_inputs(self, name: str) -> None: ...


class PactlBackend:
    """Controls audio with the `pactl` command (works with both PipeWire and PulseAudio)."""

    @staticmethod
    def _run(*args: str, timeout: float = 5.0) -> str:
        try:
            result = subprocess.run(
                ["pactl", *args],
                capture_output=True,
                text=True,
                env=_PACTL_ENV,
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            raise PactlError("pactl not found (install pulseaudio-utils)") from exc
        except subprocess.TimeoutExpired as exc:
            raise PactlError(f"pactl {' '.join(args)} timed out") from exc
        if result.returncode != 0:
            raise PactlError(result.stderr.strip() or f"pactl {' '.join(args)} failed")
        return result.stdout

    def list_sinks(self) -> list[Sink]:
        data = json.loads(self._run("--format=json", "list", "sinks"))
        return [
            Sink(name=item["name"], description=sink_description(item), state=str(item.get("state", "")))
            for item in data
        ]

    def get_default_sink(self) -> str:
        return self._run("get-default-sink").strip()

    def set_default_sink(self, name: str) -> None:
        self._run("set-default-sink", name)

    def move_inputs(self, name: str) -> None:
        """Moves all playing streams to the given device."""
        try:
            listing = self._run("list", "short", "sink-inputs")
        except PactlError as exc:
            log.warning("Listing playing streams failed: %s", exc)
            return
        for line in listing.splitlines():
            input_id = line.split("\t", 1)[0].strip()
            if not input_id:
                continue
            try:
                self._run("move-sink-input", input_id, name)
            except PactlError as exc:
                log.debug("Moving stream %s failed: %s", input_id, exc)


# --------------------------------------------------------------------------- settings


def config_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / APP_NAME / "config.json"


@dataclass
class Config:
    """User settings.

    `priority` is a list of device names in priority order. A name that ends with a
    dot (e.g. `bluez_output.`) matches all devices whose name starts with it. Other
    names match only a device with exactly the same name.
    """

    enabled: bool = True
    priority: list[str] = field(default_factory=lambda: [BLUEZ_PREFIX])
    language: str = AUTO  # "auto" (system language) or a language code, e.g. "fi" / "en"
    path: Path = field(default_factory=config_path, repr=False, compare=False)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        path = path or config_path()
        config = cls(path=path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return config
        except (OSError, ValueError) as exc:
            log.warning("Reading config file %s failed (%s), using defaults", path, exc)
            return config
        if isinstance(raw, dict):
            if isinstance(raw.get("enabled"), bool):
                config.enabled = raw["enabled"]
            if is_valid_setting(raw.get("language")):
                config.language = raw["language"]
            priority = raw.get("priority")
            if isinstance(priority, list) and all(isinstance(p, str) and p for p in priority):
                config.priority = _dedupe(priority)
        return config

    def save(self) -> None:
        payload = {"enabled": self.enabled, "priority": list(self.priority), "language": self.language}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary file and rename it, so that the file is never left half-written.
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".config-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise


def _dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


# --------------------------------------------------------------------------- selection logic


def entry_matches(entry: str, sink_name: str) -> bool:
    if entry.endswith("."):
        return sink_name.startswith(entry)
    return sink_name == entry


def rank(sink_name: str, priority: list[str]) -> Optional[int]:
    """The device's position in the priority list (0 = highest), or None if it is not on the list."""
    for index, entry in enumerate(priority):
        if entry_matches(entry, sink_name):
            return index
    return None


def best_sink(candidates: Iterable[str], priority: list[str]) -> Optional[str]:
    """Returns the candidate with the highest priority."""
    best: Optional[tuple[int, str]] = None
    for name in candidates:
        r = rank(name, priority)
        if r is not None and (best is None or r < best[0]):
            best = (r, name)
    return best[1] if best else None


# --------------------------------------------------------------------------- switcher


@dataclass(frozen=True)
class State:
    sinks: tuple[Sink, ...]
    default: str


class Switcher:
    """Listens for audio device changes and switches the default device by priority.

    Rules:
    - On startup the best available device by priority is selected.
    - When a new device appears, we switch to it if its priority is higher than that
      of the current default device.
    - When a device that was in use disappears, we return to the best remaining one.
    - Manual choices are not changed unless the set of devices changes.
    """

    def __init__(
        self,
        config: Config,
        backend: Optional[Backend] = None,
        on_update: Optional[Callable[[State], None]] = None,
    ) -> None:
        self.config = config
        self.backend: Backend = backend or PactlBackend()
        self.on_update = on_update
        self._queue: "queue.Queue[str]" = queue.Queue()
        self._stop = threading.Event()
        self._proc: Optional[subprocess.Popen] = None
        self._threads: list[threading.Thread] = []
        self._known: Optional[set[str]] = None
        self._last_default: Optional[str] = None

    # -- lifecycle

    def start(self) -> None:
        self._seed_fallback()
        self._queue.put("reconcile")
        for target in (self._subscriber, self._worker):
            thread = threading.Thread(target=target, name=target.__name__, daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self) -> None:
        self._stop.set()
        self._queue.put("stop")
        proc = self._proc
        if proc is not None:
            try:
                proc.terminate()
            except OSError:
                pass

    def apply_now(self) -> None:
        """Selects the best device by priority right away (overrides a manual choice)."""
        self._queue.put("force")

    def snapshot(self) -> State:
        return State(tuple(self.backend.list_sinks()), self.backend.get_default_sink())

    # -- internal

    def _seed_fallback(self) -> None:
        """On first start, adds the current device as the fallback device (e.g. HDMI)."""
        if any(not entry.endswith(".") for entry in self.config.priority):
            return
        try:
            default = self.backend.get_default_sink()
        except PactlError as exc:
            log.warning("Reading the default sink failed: %s", exc)
            return
        if default and rank(default, self.config.priority) is None:
            log.info("Adding %s as the fallback device", default)
            self.config.priority.append(default)
            try:
                self.config.save()
            except OSError as exc:
                log.warning("Saving the config failed: %s", exc)

    def _subscriber(self) -> None:
        """Reads `pactl subscribe` events and restarts the command if it dies."""
        while not self._stop.is_set():
            try:
                self._proc = subprocess.Popen(
                    ["pactl", "subscribe"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    env=_PACTL_ENV,
                )
                assert self._proc.stdout is not None
                for line in self._proc.stdout:
                    if " on sink #" in line and ("'new'" in line or "'remove'" in line):
                        self._queue.put("reconcile")
                    elif " on server" in line:
                        self._queue.put("refresh")
                self._proc.wait()
            except OSError as exc:
                log.error("Starting pactl subscribe failed: %s", exc)
            if self._stop.is_set():
                break
            log.warning("pactl subscribe exited, retrying")
            # The audio server may have restarted: check the situation afterwards.
            if self._stop.wait(2.0):
                break
            self._queue.put("reconcile")

    def _worker(self) -> None:
        pending: set[str] = set()
        deadline: Optional[float] = None
        last_wall = time.time()
        while not self._stop.is_set():
            timeout = WATCHDOG_SECONDS if deadline is None else max(0.0, deadline - time.monotonic())
            try:
                item: Optional[str] = self._queue.get(timeout=timeout)
            except queue.Empty:
                item = None
            if self._stop.is_set():
                break

            # time.time() keeps running while the machine sleeps, time.monotonic() does not.
            now_wall = time.time()
            if now_wall - last_wall > WATCHDOG_SECONDS * 3:
                log.info("Wake from suspend detected")
                pending.add("reconcile")
                deadline = time.monotonic() + WAKE_DELAY_SECONDS
            last_wall = now_wall

            if item == "force":
                pending.add("force")
                deadline = time.monotonic()
            elif item in ("reconcile", "refresh"):
                pending.add(item)
                if "force" not in pending:
                    deadline = time.monotonic() + DEBOUNCE_SECONDS

            if deadline is not None and time.monotonic() >= deadline:
                todo, pending, deadline = pending, set(), None
                self._process(todo)

    def _process(self, todo: set[str]) -> None:
        try:
            if "force" in todo or "reconcile" in todo:
                self.reconcile(force="force" in todo)
            else:
                self._notify(self.snapshot())
        except PactlError as exc:
            log.warning("Reading the audio server state failed: %s", exc)
        except Exception:  # the thread must not die from an unexpected error
            log.exception("Unexpected error")

    def reconcile(self, force: bool = False) -> None:
        state = self.snapshot()
        names = [s.name for s in state.sinks]
        current = set(names)
        priority = list(self.config.priority)

        first = self._known is None
        added = set() if first else current - self._known
        removed = set() if first else self._known - current
        self._known = current

        target: Optional[str] = None
        if self.config.enabled:
            if force or first:
                target = best_sink(names, priority)
            else:
                if added:
                    candidate = best_sink(added, priority)
                    if candidate is not None:
                        default_rank = rank(state.default, priority)
                        if default_rank is None or (rank(candidate, priority) or 0) < default_rank:
                            target = candidate
                if target is None and self._last_default in removed:
                    target = best_sink(names, priority)

        self._last_default = state.default
        if target is not None and target != state.default:
            log.info("Switching the audio output to %s", target)
            self.backend.set_default_sink(target)
            self.backend.move_inputs(target)
            self._last_default = target
            state = State(state.sinks, target)
        elif target is not None:
            # The device is already the default, but playing streams may be elsewhere.
            self.backend.move_inputs(target)
        self._notify(state)

    def _notify(self, state: State) -> None:
        if self.on_update is not None:
            try:
                self.on_update(state)
            except Exception:
                log.exception("on_update callback failed")


# --------------------------------------------------------------------------- autostart


def autostart_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "autostart" / f"{APP_NAME}.desktop"


def _desktop_quote(arg: str) -> str:
    escaped = arg.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return f'"{escaped}"'


def autostart_exec(launcher: Path, python: str) -> str:
    return " ".join(_desktop_quote(part) for part in (python, str(launcher))) + " --background"


def is_autostart_enabled() -> bool:
    return autostart_path().exists()


def set_autostart(enabled: bool, launcher: Path, python: str) -> None:
    path = autostart_path()
    if not enabled:
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Audio Output Switcher\n"
        "Name[fi]=Äänilähdön vaihtaja\n"
        "Comment=Automatically switches the audio output to Bluetooth headphones\n"
        "Comment[fi]=Vaihtaa äänilähdön automaattisesti BT-kuulokkeisiin\n"
        f"Exec={autostart_exec(launcher, python)}\n"
        f"Icon={APP_ID}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )
