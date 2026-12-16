"""Module entrypoint for `python -m agent_repo_linter`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
