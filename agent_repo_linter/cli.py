"""Command-line interface for agent_repo_linter."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .archmap import generate_architecture_map
from .formatters import format_report
from .models import AuditConfig, AuditReport, Severity
from .rules import audit_repository


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="agent-repo-linter",
        description="Audit repository structure for AI coding agent readiness and generate concise architecture maps.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # audit subcommand
    audit_cmd = subparsers.add_parser(
        "audit",
        help="Audit a repository and report agent-readiness score and findings.",
    )
    audit_cmd.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Path to repository root (default: current directory).",
    )
    audit_cmd.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        default="text",
        help="Output format (default: text).",
    )
    audit_cmd.add_argument(
        "--max-depth",
        type=int,
        default=5,
        help="Maximum recommended directory nesting depth (default: 5).",
    )
    audit_cmd.add_argument(
        "--max-files-per-dir",
        type=int,
        default=25,
        help="Maximum recommended direct files per directory (default: 25).",
    )
    audit_cmd.add_argument(
        "--max-file-lines",
        type=int,
        default=500,
        help="Maximum recommended lines per source file (default: 500).",
    )
    audit_cmd.add_argument(
        "--ignore",
        action="append",
        default=[],
        help="Additional directory/file glob or name to ignore (repeatable).",
    )
    audit_cmd.add_argument(
        "--fail-on",
        choices=("none", "error", "warning"),
        default="none",
        help="Return non-zero exit code if findings at or above severity exist.",
    )
    audit_cmd.add_argument(
        "--min-score",
        type=int,
        default=None,
        help="Return non-zero exit code if score is below this threshold (0-100).",
    )
    audit_cmd.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to write the rendered output.",
    )

    # map subcommand
    map_cmd = subparsers.add_parser(
        "map",
        help="Generate a concise architecture map optimized for coding agents.",
    )
    map_cmd.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Path to repository root (default: current directory).",
    )
    map_cmd.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Architecture map format (default: markdown).",
    )
    map_cmd.add_argument(
        "--max-depth",
        type=int,
        default=3,
        help="Maximum directory depth included in tree view (default: 3).",
    )
    map_cmd.add_argument(
        "--max-entries",
        type=int,
        default=80,
        help="Maximum entries rendered in the directory tree (default: 80).",
    )
    map_cmd.add_argument(
        "--ignore",
        action="append",
        default=[],
        help="Additional directory/file glob or name to ignore (repeatable).",
    )
    map_cmd.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to write the architecture map (e.g. ARCHITECTURE_MAP.md).",
    )

    return parser


def _should_fail(report: AuditReport, fail_on: str, min_score: int | None) -> bool:
    if min_score is not None and report.score < min_score:
        return True
    if fail_on == "error" and report.error_count > 0:
        return True
    if fail_on == "warning" and (report.error_count > 0 or report.warning_count > 0):
        return True
    return False


def _write_or_print(content: str, output_path: str | None) -> None:
    if output_path:
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content + ("\n" if not content.endswith("\n") else ""), encoding="utf-8")
    else:
        print(content)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning process exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    config = AuditConfig(
        max_depth=getattr(args, "max_depth", 5),
        max_files_per_dir=getattr(args, "max_files_per_dir", 25),
        max_file_lines=getattr(args, "max_file_lines", 500),
        extra_ignores=tuple(getattr(args, "ignore", [])),
    )

    try:
        if args.command == "audit":
            report = audit_repository(args.path, config=config)
            rendered = format_report(report, fmt=args.format)
            _write_or_print(rendered, args.output)
            return 1 if _should_fail(report, args.fail_on, args.min_score) else 0

        if args.command == "map":
            rendered = generate_architecture_map(
                args.path,
                config=config,
                max_depth=args.max_depth,
                max_entries=args.max_entries,
                fmt=args.format,
            )
            _write_or_print(rendered, args.output)
            return 0
    except (FileNotFoundError, NotADirectoryError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
