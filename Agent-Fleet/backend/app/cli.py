"""Command-line entry points.

Usage::

    python -m app.cli summary ../data --out ../results/summary.json   # no database needed
    python -m app.cli import ../data                                  # load into the database
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.config import get_settings
from app.logging_config import configure_logging

FILE_KINDS = ("agents", "employees", "connectors", "exemptions")


def read_data_dir(data_dir: Path) -> dict[str, bytes]:
    """Read the four CSV exports from a folder."""
    return {kind: (data_dir / f"{kind}.csv").read_bytes() for kind in FILE_KINDS}


def _summary(args: argparse.Namespace) -> int:
    from app.domain.pipeline import run_pipeline_from_bytes

    result = run_pipeline_from_bytes(read_data_dir(Path(args.data_dir)), get_settings().rule_settings())
    text = json.dumps(result.summary, indent=2) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        sys.stdout.write(text)
    return 0


def _import(args: argparse.Namespace) -> int:
    from app.db.session import session_scope
    from app.services.import_service import import_files

    with session_scope() as session:
        outcome = import_files(session, read_data_dir(Path(args.data_dir)), get_settings())
    print(json.dumps(outcome, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    configure_logging(get_settings().log_level)
    parser = argparse.ArgumentParser(prog="fleetwatch")
    commands = parser.add_subparsers(dest="command", required=True)

    summary = commands.add_parser("summary", help="print the section 8 summary for a data folder")
    summary.add_argument("data_dir")
    summary.add_argument("--out", help="write to this file instead of stdout")
    summary.set_defaults(handler=_summary)

    load = commands.add_parser("import", help="import a data folder into the database")
    load.add_argument("data_dir")
    load.set_defaults(handler=_import)

    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
