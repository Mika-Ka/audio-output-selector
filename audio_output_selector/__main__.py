"""Käynnistyspiste: `python3 -m audio_output_selector` tai `./audio-output-selector`."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading

from . import __version__
from .core import Config, Switcher


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="audio-output-selector",
        description="Vaihtaa äänilähdön automaattisesti BT-kuulokkeisiin ja takaisin.",
    )
    parser.add_argument("--background", action="store_true",
                        help="käynnistä taustalle ilman ikkunaa (käytetään automaattikäynnistyksessä)")
    parser.add_argument("--headless", action="store_true",
                        help="aja ilman käyttöliittymää (esim. systemd --user -palveluna)")
    parser.add_argument("-v", "--verbose", action="store_true", help="tulosta lisätietoja")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    config = Config.load()

    if args.headless:
        switcher = Switcher(config)
        stop = threading.Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        switcher.start()
        stop.wait()
        switcher.stop()
        return 0

    from .gui import run  # tuodaan vasta tässä, ettei --headless vaadi GTK:ta

    return run(config, args.background)


if __name__ == "__main__":
    sys.exit(main())
