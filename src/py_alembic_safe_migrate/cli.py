"""CLI for py-alembic-safe-migrate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import lint_file


def build_parser():
    p = argparse.ArgumentParser(
        prog="py-alembic-safe-migrate",
        description="Lint Alembic migrations for locking and destructive operations.",
    )
    p.add_argument("files", nargs="+", type=Path, help="migration Python files")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--fail-on-error", action="store_true", help="exit 1 when error findings exist")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    reports = []
    try:
        for path in args.files:
            reports.append(lint_file(path))
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.format == "json":
        print(json.dumps([r.to_dict() for r in reports], indent=2))
    else:
        for report in reports:
            if not report.findings:
                print(f"{report.filename}: ok")
            for finding in report.findings:
                print(
                    f"{report.filename}:{finding.line}: "
                    f"{finding.severity} {finding.rule}: {finding.message}"
                )
    if args.fail_on_error and any(not r.ok for r in reports):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
