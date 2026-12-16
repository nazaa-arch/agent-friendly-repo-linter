"""Output formatters for AuditReport."""

from __future__ import annotations

import json

from .archmap import generate_architecture_map
from .models import AuditReport, Severity


def format_text_report(report: AuditReport) -> str:
    """Format an AuditReport as a clear, terminal-friendly summary."""
    scan = report.scan
    lines: list[str] = [
        f"Agent-Friendly Repo Linter :: {scan.repo_name}",
        "=" * 60,
        f"Path         : {scan.root_path}",
        f"Score        : {report.score}/100 (Grade {report.grade})",
        f"Inventory    : {len(scan.files)} files across {len(scan.directories)} dirs ({scan.total_lines} lines)",
        f"Max Depth    : {scan.max_observed_depth} (limit: {report.config.max_depth})",
        f"Entrypoints  : {', '.join(scan.entrypoints) if scan.entrypoints else 'none detected'}",
        f"Tests        : {', '.join(scan.test_locations[:5]) if scan.test_locations else 'none detected'}",
        f"Findings     : {report.error_count} errors, {report.warning_count} warnings, {report.info_count} info",
    ]

    if not report.findings:
        lines.extend(["", "No structural issues found. Repository is well-structured for coding agents."])
        return "\n".join(lines)

    order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    sorted_findings = sorted(report.findings, key=lambda f: (order[f.severity], f.rule_id, f.path))

    lines.append("")
    lines.append("Findings:")
    for finding in sorted_findings:
        sev = finding.severity.value.upper().ljust(7)
        lines.append(f"  [{sev}] {finding.rule_id} ({finding.path}): {finding.message}")
        lines.append(f"            Fix: {finding.recommendation}")

    return "\n".join(lines)


def format_json_report(report: AuditReport) -> str:
    """Serialize an AuditReport to indented JSON."""
    return json.dumps(report.to_dict(), indent=2)


def format_report(report: AuditReport, fmt: str = "text") -> str:
    """Render an AuditReport in the requested format ('text', 'json', 'markdown')."""
    if fmt == "text":
        return format_text_report(report)
    if fmt == "json":
        return format_json_report(report)
    if fmt == "markdown":
        return generate_architecture_map(report, fmt="markdown")
    raise ValueError(f"Unsupported report format: {fmt}")
