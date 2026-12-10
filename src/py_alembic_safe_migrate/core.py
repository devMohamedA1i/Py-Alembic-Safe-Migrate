"""Static checks for Alembic migration safety."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

_RAW_DDL = re.compile(
    r"(?i)\b(drop\s+table|truncate\s+table|alter\s+table\b[^;]*drop\b|delete\s+from)\b"
)


@dataclass(frozen=True, slots=True)
class Finding:
    rule: str
    severity: str
    message: str
    line: int

    def to_dict(self):
        return {
            "rule": self.rule,
            "severity": self.severity,
            "message": self.message,
            "line": self.line,
        }


@dataclass(frozen=True, slots=True)
class LintReport:
    findings: tuple[Finding, ...]
    filename: str = "<memory>"

    @property
    def ok(self):
        return not any(f.severity == "error" for f in self.findings)

    @property
    def errors(self):
        return sum(1 for f in self.findings if f.severity == "error")

    @property
    def warnings(self):
        return sum(1 for f in self.findings if f.severity == "warning")

    def to_dict(self):
        return {
            "file": self.filename,
            "ok": self.ok,
            "errors": self.errors,
            "warnings": self.warnings,
            "findings": [f.to_dict() for f in self.findings],
        }


def _call_name(node):
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return ""


def _keyword(call, name):
    for kw in call.keywords:
        if kw.arg == name:
            return kw.value
    return None


def lint_source(source, filename="<memory>"):
    findings = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return LintReport(
            (Finding("syntax-error", "error", str(exc), exc.lineno or 1),),
            filename,
        )
    has_downgrade = any(
        isinstance(n, ast.FunctionDef) and n.name == "downgrade" for n in ast.walk(tree)
    )
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _call_name(node)
            line = node.lineno
            if name in {"drop_table", "drop_column", "drop_constraint"}:
                severity = "error" if not has_downgrade else "warning"
                findings.append(
                    Finding(name, severity, f"{name} can destroy data or compatibility", line)
                )
            if name == "alter_column" and _keyword(node, "nullable") is not None:
                value = _keyword(node, "nullable")
                if isinstance(value, ast.Constant) and value.value is False:
                    findings.append(
                        Finding(
                            "alter_column_not_null",
                            "warning",
                            "adding NOT NULL can fail on existing rows",
                            line,
                        )
                    )
            if name in {"add_column", "alter_column"}:
                server_default = _keyword(node, "server_default")
                if server_default is not None:
                    text = ast.unparse(server_default).lower()
                    if "now()" in text or "random" in text or "uuid" in text:
                        findings.append(
                            Finding(
                                "volatile_server_default",
                                "warning",
                                "volatile server default may lock or rewrite rows",
                                line,
                            )
                        )
            if name == "create_index" and _keyword(node, "postgresql_concurrently") is None:
                findings.append(
                    Finding(
                        "create_index_not_concurrent",
                        "warning",
                        "consider creating indexes concurrently in production",
                        line,
                    )
                )
            if name in {"execute", "op_execute"}:
                try:
                    first = ast.unparse(node.args[0]) if node.args else ""
                except Exception:
                    first = ""
                if _RAW_DDL.search(first):
                    findings.append(
                        Finding(
                            "raw_ddl",
                            "error",
                            "raw DDL/DML in migration is difficult to audit",
                            line,
                        )
                    )
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and _RAW_DDL.search(node.value)
        ):
            findings.append(
                Finding(
                    "raw_ddl",
                    "error",
                    "raw DDL/DML in migration is difficult to audit",
                    node.lineno,
                )
            )
    findings.sort(key=lambda f: (f.line, f.rule))
    seen = set()
    unique = []
    for finding in findings:
        ident = (finding.rule, finding.line, finding.message)
        if ident not in seen:
            seen.add(ident)
            unique.append(finding)
    return LintReport(tuple(unique), filename)


def lint_file(path):
    from pathlib import Path

    text = Path(path).read_text(encoding="utf-8")
    return lint_source(text, str(path))
