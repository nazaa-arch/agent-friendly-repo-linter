"""Tests for agent_repo_linter.scanner."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agent_repo_linter.models import AuditConfig
from agent_repo_linter.scanner import scan_repository


class ScannerTests(unittest.TestCase):
    def test_scan_well_structured_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\nOverview\n", encoding="utf-8")
            (root / "AGENTS.md").write_text("# Agents\n", encoding="utf-8")
            (root / ".gitignore").write_text("__pycache__/\nnode_modules/\n", encoding="utf-8")
            (root / "pyproject.toml").write_text("[project]\nname = 'demo'\n", encoding="utf-8")

            src_dir = root / "src"
            src_dir.mkdir()
            (src_dir / "main.py").write_text("def run():\n    return 1\n", encoding="utf-8")

            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_main.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")

            # Should be ignored by default
            ignored = root / "__pycache__"
            ignored.mkdir()
            (ignored / "main.cpython-313.pyc").write_bytes(b"\x00\x01\x02")

            scan = scan_repository(root)

            self.assertTrue(scan.has_readme)
            self.assertTrue(scan.has_gitignore)
            self.assertIn("pyproject.toml", scan.manifests)
            self.assertIn("AGENTS.md", scan.agent_docs)
            self.assertIn("src/main.py", scan.entrypoints)
            self.assertIn("tests", scan.test_locations)
            self.assertEqual(scan.language_counts.get("Python"), 2)
            self.assertEqual(len(scan.files), 6)
            self.assertTrue(all("__pycache__" not in f.rel_path for f in scan.files))

    def test_extra_ignores_and_binary_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Bin Test\n", encoding="utf-8")
            (root / "blob.dat").write_bytes(b"abc\x00def\x00")
            skip_dir = root / "generated"
            skip_dir.mkdir()
            (skip_dir / "out.py").write_text("x = 1\n", encoding="utf-8")

            cfg = AuditConfig(extra_ignores=("generated",))
            scan = scan_repository(root, cfg)

            rel_paths = {f.rel_path for f in scan.files}
            self.assertEqual(rel_paths, {"README.md", "blob.dat"})
            blob = next(f for f in scan.files if f.rel_path == "blob.dat")
            self.assertTrue(blob.is_binary)
            self.assertIsNone(blob.line_count)

    def test_invalid_path_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does_not_exist"
            with self.assertRaises(FileNotFoundError):
                scan_repository(missing)

            file_path = Path(tmp) / "file.txt"
            file_path.write_text("hello", encoding="utf-8")
            with self.assertRaises(NotADirectoryError):
                scan_repository(file_path)


if __name__ == "__main__":
    unittest.main()
