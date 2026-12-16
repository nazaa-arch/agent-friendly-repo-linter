"""Deterministic repository filesystem scanner."""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path

from .models import AuditConfig, DirectorySummary, FileStats, RepoScan

LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript (JSX)",
    ".js": "JavaScript",
    ".jsx": "JavaScript (JSX)",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".cpp": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".swift": "Swift",
    ".sh": "Shell",
    ".bash": "Shell",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".md": "Markdown",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
}

BINARY_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".bmp",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".7z",
        ".rar",
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".bin",
        ".whl",
        ".pyc",
        ".pyo",
        ".class",
        ".jar",
        ".wasm",
        ".mp3",
        ".mp4",
        ".wav",
        ".mov",
        ".ttf",
        ".otf",
        ".woff",
        ".woff2",
        ".sqlite",
        ".db",
        ".parquet",
    }
)

MANIFEST_NAMES: frozenset[str] = frozenset(
    {
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        "requirements.txt",
        "package.json",
        "tsconfig.json",
        "cargo.toml",
        "go.mod",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "gemfile",
        "composer.json",
        "makefile",
        "dockerfile",
    }
)

AGENT_DOC_PATHS: frozenset[str] = frozenset(
    {
        "agents.md",
        "claude.md",
        "gemini.md",
        ".cursorrules",
        ".windsurfrules",
        "copilot-instructions.md",
        ".github/copilot-instructions.md",
        "architecture.md",
        "architecture_map.md",
        "contributing.md",
    }
)

ENTRYPOINT_BASENAMES: frozenset[str] = frozenset(
    {
        "__main__.py",
        "main.py",
        "cli.py",
        "app.py",
        "server.py",
        "index.ts",
        "main.ts",
        "cli.ts",
        "server.ts",
        "index.js",
        "main.js",
        "cli.js",
        "main.go",
        "main.rs",
        "page.tsx",
    }
)

DIR_PURPOSE_HINTS: dict[str, str] = {
    "src": "Primary source code",
    "lib": "Core library modules",
    "app": "Application routes & UI",
    "api": "API handlers & routes",
    "cli": "CLI entrypoint & commands",
    "core": "Core domain logic",
    "utils": "Shared utility helpers",
    "helpers": "Helper functions",
    "models": "Data models & schemas",
    "schemas": "Validation & data schemas",
    "services": "Service & business logic layer",
    "components": "UI components",
    "tests": "Automated test suite",
    "test": "Automated test suite",
    "__tests__": "Automated test suite",
    "spec": "Test specifications",
    "docs": "Documentation",
    "doc": "Documentation",
    "scripts": "Automation & maintenance scripts",
    "config": "Configuration files",
    "assets": "Static media & assets",
    "public": "Public static files",
    "examples": "Usage examples",
}


def _to_posix(rel_path: str) -> str:
    return rel_path.replace("\\", "/")


def _load_gitignore_patterns(root: Path) -> tuple[bool, list[str]]:
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return False, []
    patterns: list[str] = []
    try:
        text = gitignore.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return True, []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        patterns.append(line.rstrip("/"))
    return True, patterns


def _is_ignored(name: str, rel_posix: str, config: AuditConfig) -> bool:
    if name in config.ignore_dirs or name in config.extra_ignores:
        return True
    for pattern in config.extra_ignores:
        if fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(rel_posix, pattern):
            return True
    return False


def _detect_binary_and_lines(path: Path, ext: str, size_bytes: int) -> tuple[bool, int | None]:
    if ext in BINARY_EXTENSIONS:
        return True, None
    if size_bytes == 0:
        return False, 0
    try:
        with path.open("rb") as fh:
            sample = fh.read(4096)
            if b"\x00" in sample:
                return True, None
        # Count lines cleanly across large files using buffered text reads
        line_count = 0
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for _ in fh:
                line_count += 1
        return False, line_count
    except OSError:
        return False, None


def scan_repository(root_path: str | Path, config: AuditConfig | None = None) -> RepoScan:
    """Scan a repository directory and collect structural and file metrics."""
    cfg = config or AuditConfig()
    root = Path(root_path).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Repository path does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Repository path is not a directory: {root}")

    has_gitignore, gitignore_patterns = _load_gitignore_patterns(root)
    scan = RepoScan(
        root_path=str(root),
        repo_name=root.name,
        has_gitignore=has_gitignore,
        gitignore_patterns=gitignore_patterns,
    )

    dir_direct_counts: dict[str, tuple[int, int, int]] = {}
    dir_recursive_totals: dict[str, list[int]] = {}  # rel_dir -> [files, lines]

    for current_root, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current_root)
        rel_dir_raw = os.path.relpath(current_path, root)
        rel_dir = "." if rel_dir_raw == "." else _to_posix(rel_dir_raw)
        depth = 0 if rel_dir == "." else rel_dir.count("/") + 1

        # Filter ignored subdirectories deterministically in-place
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            child_rel = d if rel_dir == "." else f"{rel_dir}/{d}"
            if not _is_ignored(d, child_rel, cfg):
                kept_dirs.append(d)
        dirnames[:] = kept_dirs

        kept_files: list[str] = []
        for fname in sorted(filenames):
            file_rel = fname if rel_dir == "." else f"{rel_dir}/{fname}"
            if not _is_ignored(fname, file_rel, cfg):
                kept_files.append(fname)

        dir_direct_counts[rel_dir] = (depth, len(kept_files), len(kept_dirs))
        dir_recursive_totals.setdefault(rel_dir, [0, 0])

        lower_dir_parts = [p.lower() for p in rel_dir.split("/")] if rel_dir != "." else []
        if rel_dir != "." and any(
            p in {"tests", "test", "__tests__", "spec", "specs"} for p in lower_dir_parts
        ):
            if rel_dir not in scan.test_locations:
                scan.test_locations.append(rel_dir)

        for fname in kept_files:
            fpath = current_path / fname
            file_rel = fname if rel_dir == "." else f"{rel_dir}/{fname}"
            file_depth = depth + 1
            if file_depth > scan.max_observed_depth:
                scan.max_observed_depth = file_depth

            try:
                size_bytes = fpath.stat().st_size
            except OSError:
                size_bytes = 0

            ext = fpath.suffix.lower()
            is_binary, line_count = _detect_binary_and_lines(fpath, ext, size_bytes)
            language = LANGUAGE_BY_EXT.get(ext)

            fstats = FileStats(
                rel_path=file_rel,
                name=fname,
                extension=ext,
                size_bytes=size_bytes,
                line_count=line_count,
                is_binary=is_binary,
                depth=file_depth,
                language=language,
            )
            scan.files.append(fstats)
            scan.total_bytes += size_bytes
            if line_count is not None:
                scan.total_lines += line_count

            if language:
                scan.language_counts[language] = scan.language_counts.get(language, 0) + 1
                if line_count is not None:
                    scan.language_lines[language] = scan.language_lines.get(language, 0) + line_count

            lower_rel = file_rel.lower()
            lower_name = fname.lower()

            if rel_dir == "." and lower_name in {"readme.md", "readme.rst", "readme.txt", "readme"}:
                scan.has_readme = True

            if lower_name in MANIFEST_NAMES and depth <= 1:
                scan.manifests.append(file_rel)

            if lower_rel in AGENT_DOC_PATHS or (rel_dir == "." and lower_name in AGENT_DOC_PATHS):
                scan.agent_docs.append(file_rel)

            if lower_name in ENTRYPOINT_BASENAMES and depth <= 2:
                scan.entrypoints.append(file_rel)

            if (
                lower_name.startswith("test_")
                or lower_name.endswith("_test.py")
                or ".test." in lower_name
                or ".spec." in lower_name
            ):
                if rel_dir not in scan.test_locations:
                    scan.test_locations.append(rel_dir)

            # Accumulate recursive totals for this directory and every ancestor
            ancestors = ["."]
            if rel_dir != ".":
                parts = rel_dir.split("/")
                for idx in range(1, len(parts) + 1):
                    ancestors.append("/".join(parts[:idx]))
            for anc in ancestors:
                totals = dir_recursive_totals.setdefault(anc, [0, 0])
                totals[0] += 1
                if line_count is not None:
                    totals[1] += line_count

    for rel_dir in sorted(dir_direct_counts.keys()):
        depth, direct_files, direct_subdirs = dir_direct_counts[rel_dir]
        total_files, total_lines = dir_recursive_totals.get(rel_dir, [0, 0])
        dir_name = scan.repo_name if rel_dir == "." else rel_dir.rsplit("/", 1)[-1]
        hint = "Repository root" if rel_dir == "." else DIR_PURPOSE_HINTS.get(dir_name.lower())
        scan.directories.append(
            DirectorySummary(
                rel_path=rel_dir,
                depth=depth,
                direct_files=direct_files,
                direct_subdirs=direct_subdirs,
                total_files=total_files,
                total_lines=total_lines,
                purpose_hint=hint,
            )
        )

    return scan
