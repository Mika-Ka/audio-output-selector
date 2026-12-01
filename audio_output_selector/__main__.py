# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Mika Kaukolinna
"""Entry point: `python3 -m audio_output_selector` or `./audio-output-selector`."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading

from . import __version__
from .core import Config, Switcher
from .i18n import set_language, tr


def main(argv: list[str] | None = None) -> int:
    # Load the settings first so that --help is shown in the selected language.
    config = Config.load()
    set_language(config.language)

    parser = argparse.ArgumentParser(prog="audio-output-selector", description=tr("cli_description"))
    parser.add_argument("--background", action="store_true", help=tr("cli_background"))
    parser.add_argument("--headless", action="store_true", help=tr("cli_headless"))
    parser.add_argument("-v", "--verbose", action="store_true", help=tr("cli_verbose"))
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    if args.headless:
        switcher = Switcher(config)
        stop = threading.Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        switcher.start()
        stop.wait()
        switcher.stop()
        return 0

    from .gui import run  # imported only here so that --headless does not require GTK

    return run(config, args.background)


if __name__ == "__main__":
    sys.exit(main())
