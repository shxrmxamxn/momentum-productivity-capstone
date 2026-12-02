"""Momentum entry point.

Run without arguments for the interactive menu, or use one of the scripted
commands to generate the evidence used in the report.

Examples
--------
    python main.py
    python main.py --all
    python main.py --demo
    python main.py --analyze
    python main.py --charts
"""

from __future__ import annotations

import argparse
import sys

from momentum.analytics import ProductivityAnalyzer
from momentum.charts import ChartGenerator
from momentum.cli import ProductivityCLI
from momentum.config import CHARTS_DIR, TASKS_FILE
from momentum.runner import (
    build_report,
    generate_charts,
    run_demo,
    seed_tasks,
    show_analytics,
)
from momentum.console import configure_console
from momentum.service import TaskService
from momentum.formatting import banner


def _service() -> TaskService:
    service = TaskService()
    service.load()
    return service


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="momentum",
        description="Momentum - integrated productivity management system",
    )
    parser.add_argument("--seed", action="store_true", help="load the 90-day sample dataset")
    parser.add_argument("--days", type=int, default=90, help="days of sample data (default 90)")
    parser.add_argument("--demo", action="store_true", help="run the scripted feature walkthrough")
    parser.add_argument("--analyze", action="store_true", help="print metrics and insights")
    parser.add_argument("--charts", action="store_true", help="regenerate the chart pack")
    parser.add_argument("--report", action="store_true", help="rebuild REPORT.md from live data")
    parser.add_argument("--all", action="store_true", help="seed, demo, analyse, chart and report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    configure_console()
    args = parse_args(argv)
    scripted = any([args.seed, args.demo, args.analyze, args.charts, args.report, args.all])

    if not scripted:
        ProductivityCLI().run()
        return 0

    service = _service()
    print(banner(f"Scripted run | store: {TASKS_FILE}"))

    if args.all or args.seed:
        count = seed_tasks(service, days=args.days, force=True)
        print(f"\n  Seeded {count} sample tasks over {args.days} days.")

    if args.all or args.demo:
        if not service.tasks:
            seed_tasks(service, days=args.days, force=True)
        run_demo(service)

    if args.all or args.analyze:
        show_analytics(ProductivityAnalyzer(service.tasks))

    analyzer = ProductivityAnalyzer(service.tasks)
    paths = []
    if args.all or args.charts:
        paths = generate_charts(analyzer)

    if args.all or args.report:
        if not paths:
            paths = ChartGenerator(analyzer, CHARTS_DIR).generate_all()
        report = build_report(analyzer, paths)
        print(f"\n  Report written to {report}")
        print(f"  Charts available in {CHARTS_DIR}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
