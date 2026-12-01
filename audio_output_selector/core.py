"""Ydinlogiikka: pactl-kääre, asetukset ja automaattinen vaihto.

Tämä moduuli ei riipu GTK:sta, joten sitä voi ajaa myös ilman käyttöliittymää
(`--headless`) ja testata yksikkötesteillä.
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

log = logging.getLogger("audio-output-selector")

APP_NAME = "audio-output-selector"
BLUEZ_PREFIX = "bluez_output."

# Viive, jolla peräkkäiset laitetapahtumat yhdistetään (BT-laite lähettää usein useita).
DEBOUNCE_SECONDS = 0.5
# Valvontasilmukan tahti. Jos silmukka "hyppää" selvästi tätä pidemmän ajan, kone on nukkunut.
WATCHDOG_SECONDS = 5.0
# Herätyksen jälkeen odotetaan hetki, että BT-laite ehtii yhdistyä uudelleen.
WAKE_DELAY_SECONDS = 3.0

_PACTL_ENV = {**os.environ, "LC_ALL": "C"}


# --------------------------------------------------------------------------- pactl


class PactlError(RuntimeError):
    """pactl-komento epäonnistui."""


@dataclass(frozen=True)
class Sink:
    name: str
    description: str
    state: str = ""


class Backend(Protocol):
    """Äänipalvelun rajapinta. Testeissä korvataan feikillä."""

    def list_sinks(self) -> list[Sink]: ...

    def get_default_sink(self) -> str: ...

    def set_default_sink(self, name: str) -> None: ...

    def move_inputs(self, name: str) -> None: ...


class PactlBackend:
    """Ohjaa ääntä `pactl`-komennolla (toimii sekä PipeWiren että PulseAudion kanssa)."""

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
            raise PactlError("pactl-komentoa ei löydy (asenna pulseaudio-utils)") from exc
        except subprocess.TimeoutExpired as exc:
            raise PactlError(f"pactl {' '.join(args)} aikakatkaistiin") from exc
        if result.returncode != 0:
            raise PactlError(result.stderr.strip() or f"pactl {' '.join(args)} epäonnistui")
        return result.stdout

    def list_sinks(self) -> list[Sink]:
        data = json.loads(self._run("--format=json", "list", "sinks"))
        return [
            Sink(
                name=item["name"],
                description=item.get("description") or item["name"],
                state=str(item.get("state", "")),
            )
            for item in data
        ]

    def get_default_sink(self) -> str:
        return self._run("get-default-sink").strip()

    def set_default_sink(self, name: str) -> None:
        self._run("set-default-sink", name)

    def move_inputs(self, name: str) -> None:
        """Siirtää kaikki soivat äänet annettuun laitteeseen."""
        try:
            listing = self._run("list", "short", "sink-inputs")
        except PactlError as exc:
            log.warning("Soivien äänien listaus epäonnistui: %s", exc)
            return
        for line in listing.splitlines():
            input_id = line.split("\t", 1)[0].strip()
            if not input_id:
                continue
            try:
                self._run("move-sink-input", input_id, name)
            except PactlError as exc:
                log.debug("Äänen %s siirto epäonnistui: %s", input_id, exc)


# --------------------------------------------------------------------------- asetukset


def config_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / APP_NAME / "config.json"


@dataclass
class Config:
    """Käyttäjän asetukset.

    `priority` on prioriteettijärjestyksessä oleva lista laitteiden nimiä. Nimi, joka
    päättyy pisteeseen (esim. `bluez_output.`), vastaa kaikkia laitteita, joiden nimi
    alkaa sillä. Muut nimet vastaavat vain täsmälleen samannimistä laitetta.
    """

    enabled: bool = True
    priority: list[str] = field(default_factory=lambda: [BLUEZ_PREFIX])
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
            log.warning("Asetustiedoston %s luku epäonnistui (%s), käytetään oletuksia", path, exc)
            return config
        if isinstance(raw, dict):
            if isinstance(raw.get("enabled"), bool):
                config.enabled = raw["enabled"]
            priority = raw.get("priority")
            if isinstance(priority, list) and all(isinstance(p, str) and p for p in priority):
                config.priority = _dedupe(priority)
        return config

    def save(self) -> None:
        payload = {"enabled": self.enabled, "priority": list(self.priority)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Kirjoitetaan väliaikaistiedostoon ja nimetään uudelleen, ettei tiedosto jää kesken.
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


# --------------------------------------------------------------------------- valintalogiikka


def entry_matches(entry: str, sink_name: str) -> bool:
    if entry.endswith("."):
        return sink_name.startswith(entry)
    return sink_name == entry


def rank(sink_name: str, priority: list[str]) -> Optional[int]:
    """Laitteen sijoitus prioriteettilistalla (0 = ylin) tai None, jos ei listalla."""
    for index, entry in enumerate(priority):
        if entry_matches(entry, sink_name):
            return index
    return None


def best_sink(candidates: Iterable[str], priority: list[str]) -> Optional[str]:
    """Palauttaa ehdokkaista prioriteetiltaan ylimmän laitteen."""
    best: Optional[tuple[int, str]] = None
    for name in candidates:
        r = rank(name, priority)
        if r is not None and (best is None or r < best[0]):
            best = (r, name)
    return best[1] if best else None


# --------------------------------------------------------------------------- vaihtaja


@dataclass(frozen=True)
class State:
    sinks: tuple[Sink, ...]
    default: str


class Switcher:
    """Kuuntelee äänilaitteiden muutoksia ja vaihtaa oletuslaitteen prioriteettien mukaan.

    Säännöt:
    - Käynnistyessä valitaan prioriteetiltaan paras saatavilla oleva laite.
    - Kun uusi laite ilmestyy, siirrytään siihen, jos se on prioriteetiltaan korkeampi
      kuin nykyinen oletuslaite.
    - Kun aiemmin käytössä ollut laite katoaa, palataan parhaaseen jäljellä olevaan.
    - Käsin tehtyjä valintoja ei muuteta, ellei laitejoukko muutu.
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

    # -- elinkaari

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
        """Valitsee prioriteetiltaan parhaan laitteen heti (ohittaa käsin tehdyn valinnan)."""
        self._queue.put("force")

    def snapshot(self) -> State:
        return State(tuple(self.backend.list_sinks()), self.backend.get_default_sink())

    # -- sisäinen

    def _seed_fallback(self) -> None:
        """Lisää ensimmäisellä käynnistyksellä nykyinen laite varalaitteeksi (esim. HDMI)."""
        if any(not entry.endswith(".") for entry in self.config.priority):
            return
        try:
            default = self.backend.get_default_sink()
        except PactlError as exc:
            log.warning("Oletuslaitteen luku epäonnistui: %s", exc)
            return
        if default and rank(default, self.config.priority) is None:
            log.info("Lisätään varalaitteeksi %s", default)
            self.config.priority.append(default)
            try:
                self.config.save()
            except OSError as exc:
                log.warning("Asetusten tallennus epäonnistui: %s", exc)

    def _subscriber(self) -> None:
        """Lukee `pactl subscribe` -tapahtumia ja käynnistää komennon uudelleen, jos se kuolee."""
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
                log.error("pactl subscribe -käynnistys epäonnistui: %s", exc)
            if self._stop.is_set():
                break
            log.warning("pactl subscribe päättyi, yritetään uudelleen")
            # Äänipalvelu on voinut käynnistyä uudelleen: tarkistetaan tilanne sen jälkeen.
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

            # time.time() jatkaa kulkuaan koneen nukkuessa, time.monotonic() ei.
            now_wall = time.time()
            if now_wall - last_wall > WATCHDOG_SECONDS * 3:
                log.info("Herätys unitilasta havaittu")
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
            log.warning("Äänipalvelun luku epäonnistui: %s", exc)
        except Exception:  # säie ei saa kuolla yllättävään virheeseen
            log.exception("Odottamaton virhe")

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
            log.info("Vaihdetaan äänilähdöksi %s", target)
            self.backend.set_default_sink(target)
            self.backend.move_inputs(target)
            self._last_default = target
            state = State(state.sinks, target)
        elif target is not None:
            # Sama laite on jo oletuksena, mutta soivat äänet voivat olla muualla.
            self.backend.move_inputs(target)
        self._notify(state)

    def _notify(self, state: State) -> None:
        if self.on_update is not None:
            try:
                self.on_update(state)
            except Exception:
                log.exception("on_update epäonnistui")


# --------------------------------------------------------------------------- automaattikäynnistys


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
        "Name=Äänilähdön vaihtaja\n"
        "Comment=Vaihtaa äänilähdön automaattisesti BT-kuulokkeisiin\n"
        f"Exec={autostart_exec(launcher, python)}\n"
        "Icon=audio-headphones\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )
