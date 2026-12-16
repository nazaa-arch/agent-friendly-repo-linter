"""Concise architecture map generator optimized for AI coding agents."""

from __future__ import annotations

import json

from .models import AuditConfig, AuditReport, DirectorySummary, FileStats
from .rules import evaluate_scan
from .scanner import scan_repository


def _format_tree_lines(
    directories: list[DirectorySummary],
    files: list[FileStats],
    max_depth: int,
    max_entries: int,
) -> list[str]:
    """Build a bounded, token-efficient directory & key-file tree."""
    dir_map = {d.rel_path: d for d in directories}
    files_by_dir: dict[str, list[FileStats]] = {}
    for f in files:
        parent = "." if "/" not in f.rel_path else f.rel_path.rsplit("/", 1)[0]
        files_by_dir.setdefault(parent, []).append(f)

    lines: list[str] = []
    root_summary = dir_map.get(".")
    root_name = root_summary.purpose_hint or "root" if root_summary else "root"
    if root_summary:
        lines.append(
            f"./ ({root_summary.total_files} files, {root_summary.total_lines} lines) — {root_name}"
        )

    entries_emitted = 0
    truncated = False

    # Emit directories sorted lexicographically up to max_depth
    sub_dirs = [d for d in directories if d.rel_path != "." and d.depth <= max_depth]
    sub_dirs.sort(key=lambda d: d.rel_path)

    # First list root-level files (key anchors)
    root_files = sorted(files_by_dir.get(".", []), key=lambda f: f.name)
    for rf in root_files[:12]:
        if entries_emitted >= max_entries:
            truncated = True
            break
        loc = f"{rf.line_count}L" if rf.line_count is not None else "bin"
        lines.append(f"  - {rf.name} ({loc})")
        entries_emitted += 1

    if len(root_files) > 12 and not truncated:
        lines.append(f"  - ... (+{len(root_files) - 12} more root files)")

    for d in sub_dirs:
        if entries_emitted >= max_entries:
            truncated = True
            break
        indent = "  " * (d.depth - 1)
        leaf = d.rel_path.rsplit("/", 1)[-1]
        hint = f" — {d.purpose_hint}" if d.purpose_hint else ""
        lines.append(
            f"{indent}- {leaf}/ ({d.total_files} files, {d.total_lines}L){hint}"
        )
        entries_emitted += 1

        # Show up to 5 notable files directly in this directory when within budget
        direct = sorted(files_by_dir.get(d.rel_path, []), key=lambda f: f.name)
        for df in direct[:5]:
            if entries_emitted >= max_entries:
                truncated = True
                break
            loc = f"{df.line_count}L" if df.line_count is not None else "bin"
            lines.append(f"{indent}  - {df.name} ({loc})")
            entries_emitted += 1
        if len(direct) > 5 and not truncated:
            lines.append(f"{indent}  - ... (+{len(direct) - 5} more files)")

    if truncated:
        lines.append(f"... (truncated at {max_entries} entries; increase --max-entries for more)")

    return lines


def generate_architecture_map(
    root_path: str | AuditReport,
    *,
    config: AuditConfig | None = None,
    max_depth: int = 3,
    max_entries: int = 80,
    fmt: str = "markdown",
) -> str:
    """Generate a concise architecture map for a repository or existing AuditReport."""
    if isinstance(root_path, AuditReport):
        report = root_path
    else:
        cfg = config or AuditConfig()
        scan = scan_repository(root_path, cfg)
        report = evaluate_scan(scan, cfg)

    scan = report.scan
    top_languages = sorted(
        scan.language_counts.items(),
        key=lambda item: (-item[1], item[0]),
    )
    hotspots = sorted(
        [f for f in scan.files if not f.is_binary and f.line_count is not None],
        key=lambda f: (-(f.line_count or 0), f.rel_path),
    )[:8]

    if fmt == "json":
        payload = {
            "repo_name": scan.repo_name,
            "score": report.score,
            "grade": report.grade,
            "stats": {
                "total_files": len(scan.files),
                "total_directories": len(scan.directories),
                "total_lines": scan.total_lines,
                "max_depth": scan.max_observed_depth,
            },
            "languages": dict(top_languages),
            "manifests": scan.manifests,
            "agent_docs": scan.agent_docs,
            "entrypoints": scan.entrypoints,
            "test_locations": scan.test_locations,
            "tree": _format_tree_lines(
                scan.directories,
                scan.files,
                max_depth=max_depth,
                max_entries=max_entries,
            ),
            "hotspots": [
                {"path": f.rel_path, "lines": f.line_count, "language": f.language}
                for f in hotspots
            ],
            "findings": [f.to_dict() for f in report.findings],
        }
        return json.dumps(payload, indent=2)

    if fmt != "markdown":
        raise ValueError(f"Unsupported architecture map format: {fmt}")

    lines: list[str] = [
        f"# Architecture Map: {scan.repo_name}",
        "",
        f"> **Agent-Readiness Score:** {report.score}/100 (Grade {report.grade}) | "
        f"**Files:** {len(scan.files)} | **Lines:** {scan.total_lines} | "
        f"**Max Depth:** {scan.max_observed_depth}",
        "",
        "## Quick Orientation",
        "",
        "- **Languages:** "
        + (
            ", ".join(f"{lang} ({cnt})" for lang, cnt in top_languages[:6])
            if top_languages
            else "None detected"
        ),
        "- **Manifests:** " + (", ".join(f"`{m}`" for m in scan.manifests) if scan.manifests else "None"),
        "- **Agent Docs:** " + (", ".join(f"`{d}`" for d in scan.agent_docs) if scan.agent_docs else "None"),
        "- **Entrypoints:** " + (", ".join(f"`{e}`" for e in scan.entrypoints) if scan.entrypoints else "None detected"),
        "- **Test Locations:** "
        + (", ".join(f"`{t}`" for t in scan.test_locations[:6]) if scan.test_locations else "None detected"),
        "",
        "## Directory & Module Map",
        "",
        "```text",
        *_format_tree_lines(
            scan.directories,
            scan.files,
            max_depth=max_depth,
            max_entries=max_entries,
        ),
        "```",
    ]

    if hotspots:
        lines.extend(["", "## Largest Files (Context Hotspots)", ""])
        for hf in hotspots:
            lang = hf.language or "Text"
            lines.append(f"- `{hf.rel_path}` — {hf.line_count} lines ({lang})")

    if report.findings:
        lines.extend(["", "## Top Structural Findings", ""])
        for finding in report.findings[:8]:
            lines.append(
                f"- **[{finding.severity.value.upper()}] {finding.rule_id}** (`{finding.path}`): {finding.message}"
            )

    lines.append("")
    return "\n".join(lines)
