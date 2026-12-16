"""Tests for architecture map generation, formatters, and CLI."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from agent_repo_linter.archmap import generate_architecture_map
from agent_repo_linter.cli import main
from agent_repo_linter.formatters import format_report
from agent_repo_linter.rules import audit_repository


def _populate_sample_repo(root: Path) -> None:
    (root / "README.md").write_text("# Sample\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname='sample'\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "cli.py").write_text("print('hi')\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_cli.py").write_text("def test_hi(): pass\n", encoding="utf-8")


class ArchMapAndCliTests(unittest.TestCase):
    def test_generate_architecture_map_markdown_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _populate_sample_repo(root)

            md = generate_architecture_map(str(root), max_depth=3, max_entries=50, fmt="markdown")
            self.assertIn("# Architecture Map:", md)
            self.assertIn("## Quick Orientation", md)
            self.assertIn("src/cli.py", md)
            self.assertIn("Largest Files (Context Hotspots)", md)

            raw_json = generate_architecture_map(str(root), fmt="json")
            parsed = json.loads(raw_json)
            self.assertEqual(parsed["score"], 100)
            self.assertEqual(parsed["grade"], "A")
            self.assertIn("src/cli.py", parsed["entrypoints"])

    def test_tree_truncation_respects_max_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _populate_sample_repo(root)
            for idx in range(15):
                (root / "src" / f"mod_{idx:02d}.py").write_text("x = 1\n", encoding="utf-8")

            md = generate_architecture_map(str(root), max_entries=5, fmt="markdown")
            self.assertIn("truncated at 5 entries", md)

    def test_formatters_and_cli_subcommands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _populate_sample_repo(root)

            report = audit_repository(root)
            text_out = format_report(report, fmt="text")
            self.assertIn("Score        : 100/100 (Grade A)", text_out)

            json_out = format_report(report, fmt="json")
            data = json.loads(json_out)
            self.assertEqual(data["summary"]["errors"], 0)

            out_file = root / "ARCHITECTURE_MAP.md"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["audit", str(root), "--format", "json", "--fail-on", "error", "--min-score", "90"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["score"], 100)

            rc_map = main(["map", str(root), "-o", str(out_file)])
            self.assertEqual(rc_map, 0)
            self.assertTrue(out_file.is_file())
            self.assertIn("# Architecture Map:", out_file.read_text(encoding="utf-8"))

    def test_cli_fail_gates_and_invalid_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "lonely.py").write_text("x = 1\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_err = main(["audit", str(root), "--fail-on", "error"])
            self.assertEqual(rc_err, 1)

            with redirect_stdout(io.StringIO()):
                rc_score = main(["audit", str(root), "--min-score", "95"])
            self.assertEqual(rc_score, 1)

            rc_missing = main(["audit", str(root / "nope")])
            self.assertEqual(rc_missing, 2)


if __name__ == "__main__":
    unittest.main()
