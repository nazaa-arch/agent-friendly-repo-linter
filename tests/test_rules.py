"""Tests for agent_repo_linter.rules."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_repo_linter.models import AuditConfig, Severity
from agent_repo_linter.rules import audit_repository


def _make_clean_repo(root: Path) -> None:
    (root / "README.md").write_text("# Clean Repo\n", encoding="utf-8")
    (root / "AGENTS.md").write_text("# Agent Guide\n", encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n.venv/\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname='clean'\n", encoding="utf-8")
    (root / "app").mkdir()
    (root / "app" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_app.py").write_text("def test_x(): pass\n", encoding="utf-8")


class RulesTests(unittest.TestCase):
    def test_clean_repo_scores_100_grade_a(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_clean_repo(root)

            report = audit_repository(root)
            self.assertEqual(report.score, 100)
            self.assertEqual(report.grade, "A")
            self.assertEqual(report.findings, [])

    def test_empty_repo_reports_arl000_and_arl001(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = audit_repository(tmp)
            rule_ids = {f.rule_id for f in report.findings}
            self.assertIn("ARL000", rule_ids)
            self.assertIn("ARL001", rule_ids)
            self.assertGreater(report.error_count, 0)
            self.assertLess(report.score, 70)

    def test_missing_anchors_and_hygiene_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text("x = 1\n", encoding="utf-8")

            report = audit_repository(root)
            rule_ids = {f.rule_id for f in report.findings}
            self.assertIn("ARL001", rule_ids)  # missing README
            self.assertIn("ARL002", rule_ids)  # missing AGENTS.md
            self.assertIn("ARL003", rule_ids)  # missing .gitignore
            self.assertIn("ARL004", rule_ids)  # missing tests
            self.assertIn("ARL009", rule_ids)  # missing manifest

    def test_deep_nesting_and_overcrowded_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_clean_repo(root)

            deep = root / "a" / "b" / "c" / "d"
            deep.mkdir(parents=True)
            (deep / "leaf.py").write_text("x = 1\n", encoding="utf-8")

            crowded = root / "many"
            crowded.mkdir()
            for i in range(6):
                (crowded / f"mod_{i}.py").write_text("x = 1\n", encoding="utf-8")

            cfg = AuditConfig(max_depth=3, max_files_per_dir=4)
            report = audit_repository(root, cfg)
            rule_ids = {f.rule_id for f in report.findings}
            self.assertIn("ARL005", rule_ids)
            self.assertIn("ARL006", rule_ids)

    def test_oversized_file_dumping_ground_and_large_binary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_clean_repo(root)

            big_py = root / "app" / "monolith.py"
            big_py.write_text("\n".join(f"line_{i} = {i}" for i in range(60)), encoding="utf-8")

            misc = root / "misc"
            misc.mkdir()
            (misc / "my notes.txt").write_text("note\n", encoding="utf-8")

            # Large binary outside assets -> triggers ARL010
            (root / "app" / "weights.bin").write_bytes(b"\x00" * 2048)
            # Large binary inside assets -> allowed
            assets = root / "assets"
            assets.mkdir()
            (assets / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 2048)

            cfg = AuditConfig(max_file_lines=40, max_binary_bytes=1024)
            report = audit_repository(root, cfg)

            by_rule = {f.rule_id: f for f in report.findings}
            self.assertIn("ARL007", by_rule)
            self.assertIn("ARL008", by_rule)
            self.assertIn("ARL010", by_rule)
            self.assertEqual(by_rule["ARL010"].path, "app/weights.bin")
            self.assertEqual(by_rule["ARL010"].severity, Severity.INFO)


if __name__ == "__main__":
    unittest.main()
