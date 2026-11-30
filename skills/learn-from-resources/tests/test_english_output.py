"""Exercise the English CLI and preserve original-language evidence."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def cli(script, *args):
    return subprocess.run(
        [sys.executable, ROOT / "scripts" / script, *args],
        text=True, capture_output=True, encoding="utf-8",
    )


class EnglishOutputTests(unittest.TestCase):
    def test_dependency_report(self):
        result = cli("extract.py", "--check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("learn-from-resources dependency check", result.stdout)
        self.assertNotRegex(result.stdout + result.stderr, r"[\u3400-\u9fff]")

    def test_invalid_page(self):
        with TemporaryDirectory() as directory:
            page = json.loads((ROOT / "examples/method-lab/page.json").read_text())
            page["meta"]["pageId"] = "1invalid"
            path = Path(directory) / "page.json"
            path.write_text(json.dumps(page), encoding="utf-8")
            result = cli("prepare_quick.py", path, "-k", directory)
        self.assertEqual(result.returncode, 2)
        self.assertIn("meta.pageId must start with an ASCII letter", result.stderr)
        self.assertNotRegex(result.stderr, r"[\u3400-\u9fff]")

    def test_slide_labels_and_original_evidence(self):
        with TemporaryDirectory() as directory:
            deck = Path(directory) / "原文.pptx"
            kb = Path(directory) / "study.learnkb"
            passage = "保留原文"
            with ZipFile(deck, "w") as archive:
                archive.writestr("ppt/slides/slide1.xml", f'<slide xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>{passage}</a:t></slide>')
            result = cli("extract.py", deck, "--output-dir", kb)
            self.assertEqual(result.returncode, 0, result.stderr)
            markdown = (kb / "full_text.md").read_text(encoding="utf-8")
            self.assertIn("# Source: 原文.pptx", markdown)
            self.assertIn(f"[Slide 1]\n{passage}", markdown)
            self.assertIn("<!-- Slide 1 -->", markdown)


if __name__ == "__main__":
    unittest.main()
