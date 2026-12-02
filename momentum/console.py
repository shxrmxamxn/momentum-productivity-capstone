"""Console encoding setup.

Windows terminals often default to a legacy code page. Reconfiguring stdout and
stderr to UTF-8 (with replacement for unsupported glyphs) keeps output stable
regardless of the machine locale or the characters in the project path.
"""

from __future__ import annotations

import sys


def configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):  # pragma: no cover - non-standard streams
            continue
