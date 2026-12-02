"""Render captured console traces as terminal-style PNG screenshots.

Matplotlib is used as a text renderer so the images are real captures of the
application's output (from docs/output_traces) rather than mock-ups.
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TRACE_DIR = PROJECT_ROOT / "docs" / "output_traces"
SCREENSHOT_DIR = PROJECT_ROOT / "docs" / "screenshots"

BG = "#0d1117"
BAR = "#161b22"
BORDER = "#30363d"
TEXT = "#c9d1d9"
TITLE_COLOR = "#8b949e"

SCREENS = [
    ("main_menu.txt", "01_main_menu.png", "python main.py  -  interactive menu"),
    ("demo.txt", "02_demo_session.png", "python main.py --demo  -  scripted walkthrough"),
    ("analytics.txt", "03_analytics.png", "python main.py --analyze  -  pandas metrics"),
    ("pytest.txt", "04_test_results.png", "python -m pytest  -  automated test suite"),
]


def _wrap(lines: list[str], width: int) -> list[str]:
    wrapped: list[str] = []
    for line in lines:
        while len(line) > width:
            wrapped.append(line[:width])
            line = "  " + line[width:]
        wrapped.append(line)
    return wrapped


def _sanitise(text: str) -> str:
    """Shorten the local project path and drop glyphs the mono font lacks."""

    text = text.replace(str(PROJECT_ROOT), "~/momentum-productivity")
    text = text.replace(str(PROJECT_ROOT.parent), "~")
    return "".join(char if ord(char) < 128 else "?" for char in text)


def render(trace: Path, out: Path, title: str, *, max_lines: int = 46, width: int = 112) -> Path:
    text = _sanitise(trace.read_text(encoding="utf-8", errors="replace"))
    lines = _wrap(text.splitlines(), width)[:max_lines]
    if not lines:
        lines = ["(trace was empty)"]

    height = max(4.2, 0.148 * len(lines) + 1.35)
    figure = plt.figure(figsize=(13.2, height), facecolor=BG)

    figure.patches.extend(
        [
            Rectangle(
                (0, 0.948), 1, 0.052, transform=figure.transFigure, facecolor=BAR, edgecolor=BORDER
            ),
            Rectangle(
                (0, 0), 1, 1, transform=figure.transFigure, facecolor="none", edgecolor=BORDER, linewidth=1.5
            ),
        ]
    )
    for index, color in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        figure.patches.append(
            Circle((0.018 + index * 0.014, 0.974), 0.0038, transform=figure.transFigure, color=color)
        )

    figure.text(
        0.5, 0.974, title, ha="center", va="center", color=TITLE_COLOR, fontsize=9.5,
        family="DejaVu Sans",
    )
    figure.text(
        0.014,
        0.928,
        "\n".join(lines),
        ha="left",
        va="top",
        color=TEXT,
        fontsize=7.6,
        family="DejaVu Sans Mono",
        linespacing=1.22,
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(out, dpi=150, facecolor=BG)
    plt.close(figure)
    return out


def main() -> int:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    missing = []
    for trace_name, image_name, title in SCREENS:
        trace = TRACE_DIR / trace_name
        if not trace.exists():
            missing.append(trace_name)
            continue
        path = render(trace, SCREENSHOT_DIR / image_name, title)
        print(f"Rendered {path.relative_to(PROJECT_ROOT)}")
    if missing:
        print(f"Missing traces: {', '.join(missing)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
