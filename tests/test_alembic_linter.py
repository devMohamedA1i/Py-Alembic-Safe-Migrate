import json

from py_alembic_safe_migrate import lint_source
from py_alembic_safe_migrate.cli import main


def rules(source):
    return {f.rule for f in lint_source(source).findings}


def test_destructive_without_downgrade_is_error():
    report = lint_source("def upgrade():\n    op.drop_table('users')\n")
    assert not report.ok
    assert "drop_table" in rules("def upgrade():\n    op.drop_table('users')\n")


def test_destructive_with_downgrade_is_warning():
    source = "def upgrade():\n    op.drop_column('t', 'c')\ndef downgrade():\n    pass\n"
    report = lint_source(source)
    assert report.ok
    assert report.warnings == 1


def test_create_index_warning():
    report = lint_source("def upgrade():\n    op.create_index('ix', 't', ['c'])\n")
    assert report.warnings == 1


def test_not_null_and_raw_ddl():
    source = (
        "def upgrade():\n"
        "    op.alter_column('t', 'c', nullable=False)\n"
        "    op.execute('DROP TABLE users')\n"
    )
    found = rules(source)
    assert "alter_column_not_null" in found
    assert "raw_ddl" in found


def test_safe_migration():
    source = (
        "def upgrade():\n"
        "    op.add_column('t', sa.Column('c', sa.String()))\n"
        "def downgrade():\n"
        "    op.drop_column('t', 'c')\n"
    )
    report = lint_source(source)
    assert report.errors == 0


def test_syntax_error():
    report = lint_source("def upgrade(:\n")
    assert not report.ok
    assert report.findings[0].rule == "syntax-error"


def test_cli_json_and_fail(tmp_path, capsys):
    bad = tmp_path / "bad.py"
    bad.write_text("def upgrade():\n    op.drop_table('x')\n")
    assert main([str(bad), "--format", "json", "--fail-on-error"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["findings"][0]["rule"] == "drop_table"
