# AGENTS.md

Repository guidance for AI coding agents working in `agent-friendly-repo-linter`.

## Overview

- **Python implementation** (`agent_repo_linter/`): Zero-dependency standard-library package providing the canonical scanner, rule engine, architecture map generator, and CLI (`python -m agent_repo_linter`).
- **TypeScript implementation** (`src/`): Mirror library and CLI runnable directly on Node.js (`>=22.6.0`) via `node src/cli.ts`.
- **Tests** (`tests/`): Standard-library `unittest` suite.

## Verification Commands

```bash
python -m unittest discover -s tests -v
python -m agent_repo_linter audit . --fail-on error
python -m agent_repo_linter map . --max-depth 3
```

## Conventions

- Keep `agent_repo_linter/` strictly Python standard library only (zero third-party runtime dependencies).
- Normalize relative paths with forward slashes (`/`) for cross-platform determinism.
- Keep modules focused and under 500 lines per file.
