"""Agent-Friendly Repo Structure Linter.

Audits repository folder structure for AI coding agent readiness and
generates concise architecture maps.
"""

from .archmap import generate_architecture_map
from .models import (
    AuditConfig,
    AuditReport,
    DirectorySummary,
    FileStats,
    LintFinding,
    RepoScan,
    Severity,
)
from .rules import audit_repository

__all__ = [
    "AuditConfig",
    "AuditReport",
    "DirectorySummary",
    "FileStats",
    "LintFinding",
    "RepoScan",
    "Severity",
    "audit_repository",
    "generate_architecture_map",
]

__version__ = "0.1.0"
