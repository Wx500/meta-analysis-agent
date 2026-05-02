"""Structured console logging via rich."""

from __future__ import annotations

import sys

from rich.console import Console
from rich.logging import RichHandler
from rich.theme import Theme

import logging


_theme = Theme({
    "info": "cyan",
    "success": "green bold",
    "warning": "yellow",
    "error": "red bold",
    "step": "magenta bold",
    "data": "blue",
})

_console = Console(theme=_theme, stderr=True)

LOG_FORMAT = "%(message)s"

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    datefmt="[%X]",
    handlers=[RichHandler(console=_console, rich_tracebacks=True, show_path=False)],
)

log = logging.getLogger("meta_agent")


def console() -> Console:
    return _console


def set_verbosity(verbose: bool = False) -> None:
    log.setLevel(logging.DEBUG if verbose else logging.INFO)
