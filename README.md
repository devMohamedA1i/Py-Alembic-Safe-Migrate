# py-alembic-safe-migrate

Linter for Alembic migration scripts flagging table-locking operations, missing concurrent indexes, volatile defaults, and destructive drops.

Built in Python for FastAPI and modern backend engineering—production-ready, async-friendly, and tested offline without external services.

## Problem

Migrations run with elevated privileges and can lock or destroy production tables. This linter statically flags the risky patterns before they reach an environment.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Lint migrations:

```bash
py-alembic-safe-migrate alembic/versions/001_users.py --fail-on-error
```

3. Emit JSON for CI:

```bash
py-alembic-safe-migrate alembic/versions/*.py --format json
```

## Architecture

The linter parses migration Python with `ast`, detects a `downgrade` function, and applies rules for drops, NOT NULL alterations, volatile server defaults, non-concurrent index creation, and raw DDL strings. Destructive operations are errors without a downgrade and warnings with one.

## Usage

```python
from py_alembic_safe_migrate import lint_file

report = lint_file("alembic/versions/001_users.py")
print(report.ok, report.errors, report.warnings)
```

CLI flags: one or more `files`, `--format {text,json}`, and `--fail-on-error`.

## License

Apache-2.0. See [LICENSE](LICENSE).
