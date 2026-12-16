"""Data models for repository scanning, linting, and architecture mapping."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    """Severity level for lint findings."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True)
class AuditConfig:
    """Configuration thresholds and ignore patterns for auditing."""

    max_depth: int = 5
    max_files_per_dir: int = 25
    max_file_lines: int = 500
    max_file_bytes: int = 64 * 1024
    max_binary_bytes: int = 512 * 1024
    ignore_dirs: tuple[str, ...] = (
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
        "venv",
        "env",
        "node_modules",
        ".next",
        ".nuxt",
        "dist",
        "build",
        "out",
        "coverage",
        "target",
    )
    extra_ignores: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class FileStats:
    """Metadata collected for a single repository file."""

    rel_path: str
    name: str
    extension: str
    size_bytes: int
    line_count: int | None
    is_binary: bool
    depth: int
    language: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DirectorySummary:
    """Aggregated statistics for a single directory."""

    rel_path: str
    depth: int
    direct_files: int
    direct_subdirs: int
    total_files: int
    total_lines: int
    purpose_hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RepoScan:
    """Complete deterministic snapshot of a scanned repository."""

    root_path: str
    repo_name: str
    files: list[FileStats] = field(default_factory=list)
    directories: list[DirectorySummary] = field(default_factory=list)
    language_counts: dict[str, int] = field(default_factory=dict)
    language_lines: dict[str, int] = field(default_factory=dict)
    manifests: list[str] = field(default_factory=list)
    agent_docs: list[str] = field(default_factory=list)
    entrypoints: list[str] = field(default_factory=list)
    test_locations: list[str] = field(default_factory=list)
    has_readme: bool = False
    has_gitignore: bool = False
    gitignore_patterns: list[str] = field(default_factory=list)
    max_observed_depth: int = 0
    total_lines: int = 0
    total_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "root_path": self.root_path,
            "repo_name": self.repo_name,
            "files": [f.to_dict() for f in self.files],
            "directories": [d.to_dict() for d in self.directories],
            "language_counts": dict(self.language_counts),
            "language_lines": dict(self.language_lines),
            "manifests": list(self.manifests),
            "agent_docs": list(self.agent_docs),
            "entrypoints": list(self.entrypoints),
            "test_locations": list(self.test_locations),
            "has_readme": self.has_readme,
            "has_gitignore": self.has_gitignore,
            "gitignore_patterns": list(self.gitignore_patterns),
            "max_observed_depth": self.max_observed_depth,
            "total_lines": self.total_lines,
            "total_bytes": self.total_bytes,
        }


@dataclass(frozen=True)
class LintFinding:
    """Actionable lint issue discovered during repository auditing."""

    rule_id: str
    severity: Severity
    category: str
    message: str
    path: str
    recommendation: str
    penalty: int = 0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["severity"] = self.severity.value
        return data


@dataclass
class AuditReport:
    """Full audit result containing score, grade, findings, and scan metadata."""

    scan: RepoScan
    config: AuditConfig
    findings: list[LintFinding] = field(default_factory=list)
    score: int = 100
    grade: str = "A"

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.INFO)

    def to_dict(self) -> dict[str, Any]:
        return {
            "repo_name": self.scan.repo_name,
            "root_path": self.scan.root_path,
            "score": self.score,
            "grade": self.grade,
            "summary": {
                "total_files": len(self.scan.files),
                "total_directories": len(self.scan.directories),
                "total_lines": self.scan.total_lines,
                "max_depth": self.scan.max_observed_depth,
                "errors": self.error_count,
                "warnings": self.warning_count,
                "info": self.info_count,
                "manifests": self.scan.manifests,
                "agent_docs": self.scan.agent_docs,
                "entrypoints": self.scan.entrypoints,
                "test_locations": self.scan.test_locations,
                "languages": self.scan.language_counts,
            },
            "config": self.config.to_dict(),
            "findings": [f.to_dict() for f in self.findings],
        }
