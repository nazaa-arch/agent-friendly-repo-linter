# Agent-Friendly Repo Structure Linter

[![CI](https://github.com/nazaa-arch/agent-friendly-repo-linter/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/agent-friendly-repo-linter/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

A zero-dependency CLI linter that audits repository structure for **AI coding agent readiness** and generates concise, token-efficient **architecture maps** (`ARCHITECTURE_MAP.md` / JSON).

## Why This Exists

AI coding agents orient themselves by reading folder trees, manifests, entrypoints, and key documentation. Repositories with missing context anchors, deeply nested folders, overcrowded directories, or oversized monolithic files burn context tokens and cause agents to miss critical files.

`agent-friendly-repo-linter` scores any repository from `0` to `100` (`A`–`F`), flags structural friction points with actionable recommendations, and emits a compact architecture map you can commit or feed directly into agent prompts.

## Key Features

- **10 Structural & Context-Budget Rules (`ARL000`–`ARL010`)**:
  - `ARL001` — Root `README.md` presence
  - `ARL002` — Agent context anchors (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `ARCHITECTURE_MAP.md`, etc.)
  - `ARL003` — `.gitignore` presence and standard build/cache exclusions
  - `ARL004` — Automated test directory/file discovery
  - `ARL005` — Excessive directory nesting depth (configurable `--max-depth`)
  - `ARL006` — Overcrowded directories (configurable `--max-files-per-dir`)
  - `ARL007` — Oversized source files that pressure agent context windows (`--max-file-lines`)
  - `ARL008` — Ambiguous dumping-ground folder names (`misc`, `temp`, `stuff`, `old`) and spaces in paths
  - `ARL009` — Standard project manifest discovery (`pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`, etc.)
  - `ARL010` — Large binary files outside `assets/` or `public/`
- **Concise Architecture Map Generator**: Produces a bounded Markdown or JSON map containing language breakdown, manifests, agent docs, entrypoints, test locations, annotated directory tree, and context hotspot files.
- **CI-Ready Exit Gates**: Enforce quality bars with `--fail-on error|warning` and `--min-score <0-100>`.
- **Zero Dependencies**: Runs on Python 3.10+ using only the standard library, plus a TypeScript mirror under `src/` runnable on Node.js 22.6+.

## Architecture

```text
agent_repo_linter/
  __init__.py      # Public Python API exports
  __main__.py      # `python -m agent_repo_linter` entrypoint
  models.py        # Dataclasses: AuditConfig, FileStats, DirectorySummary, RepoScan, LintFinding, AuditReport
  scanner.py       # Deterministic filesystem walker, binary/line detector, manifest/entrypoint discovery
  rules.py         # Lint rule evaluation (ARL000-ARL010) and 0-100 scoring engine
  archmap.py       # Bounded Markdown / JSON architecture map builder
  formatters.py    # Terminal text, JSON, and Markdown report formatters
  cli.py           # argparse CLI (`audit` and `map` subcommands)
src/
  cli.ts           # TypeScript CLI entrypoint
  lib/             # TypeScript mirror (types.ts, scanner.ts, rules.ts, archmap.ts)
tests/
  ...              # Comprehensive Python unittest suite
```

## Installation

Clone the repository and run directly with Python 3.10+ (no `pip install` needed):

```bash
git clone <repo-url>
cd agent-friendly-repo-linter
python -m agent_repo_linter --help
```

Optional editable install to expose the `agent-repo-linter` command globally:

```bash
pip install -e . --no-build-isolation
```

## Usage Examples

### 1. Audit a repository

```bash
python -m agent_repo_linter audit .
```

With custom thresholds and CI gate:

```bash
python -m agent_repo_linter audit /path/to/repo \
  --max-depth 4 \
  --max-files-per-dir 20 \
  --max-file-lines 400 \
  --fail-on error \
  --min-score 80
```

Output machine-readable JSON:

```bash
python -m agent_repo_linter audit . --format json
```

### 2. Generate a concise Architecture Map

```bash
python -m agent_repo_linter map . --max-depth 3 --max-entries 60 -o ARCHITECTURE_MAP.md
```

Or JSON format:

```bash
python -m agent_repo_linter map . --format json
```

### 3. Run the TypeScript CLI (Node.js 22.6+)

```bash
node src/cli.ts audit .
node src/cli.ts map . --json
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT License — Copyright (c) 2026 Muhammad Naza Firmansyah. See [LICENSE](LICENSE).
