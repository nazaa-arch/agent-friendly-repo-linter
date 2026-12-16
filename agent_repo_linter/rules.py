"""Lint rules and scoring engine for AI-agent repository readiness."""

from __future__ import annotations

from pathlib import Path

from .models import AuditConfig, AuditReport, LintFinding, RepoScan, Severity
from .scanner import scan_repository

DUMPING_GROUND_NAMES: frozenset[str] = frozenset(
    {
        "misc",
        "temp",
        "tmp",
        "stuff",
        "old",
        "backup",
        "backups",
        "junk",
        "scratch",
        "dump",
        "untitled",
    }
)

ASSET_DIR_NAMES: frozenset[str] = frozenset({"assets", "public", "static", "media", "images", "img"})

RECOMMENDED_IGNORE_TOKENS: tuple[str, ...] = (
    "__pycache__",
    "node_modules",
    ".venv",
    ".env",
    "dist",
)

SOURCE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".go",
        ".rs",
        ".java",
        ".kt",
        ".rb",
        ".php",
        ".cs",
        ".cpp",
        ".c",
        ".swift",
    }
)


def _compute_grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def evaluate_scan(scan: RepoScan, config: AuditConfig | None = None) -> AuditReport:
    """Evaluate a RepoScan against agent-readiness lint rules."""
    cfg = config or AuditConfig()
    findings: list[LintFinding] = []

    if len(scan.files) == 0:
        findings.append(
            LintFinding(
                rule_id="ARL000",
                severity=Severity.ERROR,
                category="structure",
                message="Repository contains no scannable files.",
                path=".",
                recommendation="Add source files, a README.md, and project manifests before onboarding coding agents.",
                penalty=40,
            )
        )

    # ARL001: Root README
    if not scan.has_readme:
        findings.append(
            LintFinding(
                rule_id="ARL001",
                severity=Severity.ERROR,
                category="documentation",
                message="Missing root README.md file.",
                path="README.md",
                recommendation="Add a concise README.md documenting project purpose, setup, test commands, and architecture.",
                penalty=15,
            )
        )

    # ARL002: Agent instructions / architecture anchor
    if not scan.agent_docs:
        findings.append(
            LintFinding(
                rule_id="ARL002",
                severity=Severity.WARNING,
                category="agent-context",
                message="No AI agent instruction or architecture guide found (e.g. AGENTS.md, CLAUDE.md, ARCHITECTURE_MAP.md).",
                path="AGENTS.md",
                recommendation="Create AGENTS.md or ARCHITECTURE_MAP.md with conventions, key entrypoints, and verification commands.",
                penalty=10,
            )
        )

    # ARL003: .gitignore presence & coverage
    if not scan.has_gitignore:
        findings.append(
            LintFinding(
                rule_id="ARL003",
                severity=Severity.WARNING,
                category="hygiene",
                message="Missing .gitignore file.",
                path=".gitignore",
                recommendation="Add .gitignore so build outputs, caches, and dependencies do not pollute agent file searches.",
                penalty=10,
            )
        )
    else:
        joined_patterns = "\n".join(scan.gitignore_patterns).lower()
        has_any_standard = any(tok in joined_patterns for tok in RECOMMENDED_IGNORE_TOKENS)
        if not has_any_standard:
            findings.append(
                LintFinding(
                    rule_id="ARL003",
                    severity=Severity.INFO,
                    category="hygiene",
                    message=".gitignore does not exclude common build/cache directories (e.g. node_modules, __pycache__, .venv, dist).",
                    path=".gitignore",
                    recommendation="Ignore dependency and build folders in .gitignore to keep grep/glob outputs clean for agents.",
                    penalty=3,
                )
            )

    # ARL004: Automated test presence
    if len(scan.files) > 0 and not scan.test_locations:
        findings.append(
            LintFinding(
                rule_id="ARL004",
                severity=Severity.WARNING,
                category="verification",
                message="No tests directory or test files detected.",
                path="tests",
                recommendation="Add a tests/ directory with automated tests so coding agents can self-verify changes.",
                penalty=10,
            )
        )

    # ARL005: Excessive nesting depth
    deep_dirs = [d for d in scan.directories if d.depth > cfg.max_depth]
    if deep_dirs:
        deepest = max(deep_dirs, key=lambda d: d.depth)
        findings.append(
            LintFinding(
                rule_id="ARL005",
                severity=Severity.WARNING,
                category="hierarchy",
                message=(
                    f"{len(deep_dirs)} director{'y' if len(deep_dirs) == 1 else 'ies'} exceed max depth "
                    f"{cfg.max_depth} (deepest: {deepest.rel_path} at depth {deepest.depth})."
                ),
                path=deepest.rel_path,
                recommendation=f"Flatten nested folders to <= {cfg.max_depth} levels to reduce path ambiguity and tool round-trips.",
                penalty=min(15, 5 + 2 * len(deep_dirs)),
            )
        )

    # ARL006: Overcrowded directories
    crowded_dirs = [d for d in scan.directories if d.direct_files > cfg.max_files_per_dir]
    for cdir in crowded_dirs[:5]:
        findings.append(
            LintFinding(
                rule_id="ARL006",
                severity=Severity.WARNING,
                category="modularity",
                message=f"Directory '{cdir.rel_path}' contains {cdir.direct_files} direct files (threshold: {cfg.max_files_per_dir}).",
                path=cdir.rel_path,
                recommendation="Split overcrowded directories into cohesive feature or domain subpackages.",
                penalty=6,
            )
        )

    # ARL007: Oversized source files (context-window pressure)
    oversized_files = [
        f
        for f in scan.files
        if not f.is_binary
        and f.extension in SOURCE_EXTENSIONS
        and (
            (f.line_count is not None and f.line_count > cfg.max_file_lines)
            or f.size_bytes > cfg.max_file_bytes
        )
    ]
    for ofile in sorted(oversized_files, key=lambda x: x.line_count or 0, reverse=True)[:5]:
        lines_info = f"{ofile.line_count} lines" if ofile.line_count is not None else f"{ofile.size_bytes} bytes"
        findings.append(
            LintFinding(
                rule_id="ARL007",
                severity=Severity.WARNING,
                category="context-budget",
                message=f"Oversized source file '{ofile.rel_path}' ({lines_info}; limit: {cfg.max_file_lines} lines).",
                path=ofile.rel_path,
                recommendation="Refactor large files into smaller single-responsibility modules so agents can read them in one pass.",
                penalty=5,
            )
        )

    # ARL008: Ambiguous dumping-ground names or whitespace in paths
    for d in scan.directories:
        if d.rel_path == ".":
            continue
        leaf = d.rel_path.rsplit("/", 1)[-1]
        if leaf.lower() in DUMPING_GROUND_NAMES or " " in leaf:
            findings.append(
                LintFinding(
                    rule_id="ARL008",
                    severity=Severity.WARNING,
                    category="naming",
                    message=f"Ambiguous or space-containing directory name '{d.rel_path}'.",
                    path=d.rel_path,
                    recommendation="Rename to a descriptive kebab-case or snake_case domain name.",
                    penalty=4,
                )
            )
    for f in scan.files:
        if " " in f.name:
            findings.append(
                LintFinding(
                    rule_id="ARL008",
                    severity=Severity.INFO,
                    category="naming",
                    message=f"Filename contains spaces: '{f.rel_path}'.",
                    path=f.rel_path,
                    recommendation="Use snake_case or kebab-case filenames to avoid shell quoting issues for agents.",
                    penalty=2,
                )
            )

    # ARL009: Missing project manifest
    if len(scan.files) > 0 and not scan.manifests:
        findings.append(
            LintFinding(
                rule_id="ARL009",
                severity=Severity.INFO,
                category="discoverability",
                message="No standard project manifest found (e.g. pyproject.toml, package.json, Cargo.toml, go.mod).",
                path=".",
                recommendation="Add a standard manifest so agents can immediately infer runtime, dependencies, and scripts.",
                penalty=5,
            )
        )

    # ARL010: Large binary files outside asset directories
    for f in scan.files:
        if not f.is_binary or f.size_bytes <= cfg.max_binary_bytes:
            continue
        parts = {p.lower() for p in f.rel_path.split("/")[:-1]}
        if not (parts & ASSET_DIR_NAMES):
            kb = round(f.size_bytes / 1024, 1)
            findings.append(
                LintFinding(
                    rule_id="ARL010",
                    severity=Severity.INFO,
                    category="hygiene",
                    message=f"Large binary file '{f.rel_path}' ({kb} KB) stored outside assets/public directories.",
                    path=f.rel_path,
                    recommendation="Move large binaries to assets/ or external storage (Git LFS) to keep source tree clean.",
                    penalty=3,
                )
            )

    total_penalty = sum(f.penalty for f in findings)
    score = max(0, min(100, 100 - total_penalty))
    grade = _compute_grade(score)

    return AuditReport(
        scan=scan,
        config=cfg,
        findings=findings,
        score=score,
        grade=grade,
    )


def audit_repository(root_path: str | Path, config: AuditConfig | None = None) -> AuditReport:
    """Scan and evaluate a repository directory in one call."""
    cfg = config or AuditConfig()
    scan = scan_repository(root_path, cfg)
    return evaluate_scan(scan, cfg)
