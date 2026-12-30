#!/usr/bin/env python3
"""Load-check every AutoHotkey file and every ```ahk example in this plugin.

An example must load on its own with no error and no warning. Set AHK_EXE, and
AHK_WINE where Wine is not on PATH; see scripts/ahk-validate.sh.

    python3 tests/check_examples.py            # everything
    python3 tests/check_examples.py objects    # only paths that contain "objects"
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PLUGIN = Path(__file__).resolve().parent.parent
VALIDATE = PLUGIN / "scripts" / "ahk-validate.sh"
EXAMPLE = re.compile(r"^```ahk\n(.*?)^```$", re.MULTILINE | re.DOTALL)
HEADER = "#Requires AutoHotkey v2.0\n"


def check(item: tuple[str, Path]) -> tuple[str, str]:
    """Return the label and what the validator printed, empty when it is clean."""
    label, path = item
    run = subprocess.run(
        ["bash", str(VALIDATE), str(path)], capture_output=True, text=True, check=False
    )
    output = (run.stdout + run.stderr).strip()
    return label, output or ("" if run.returncode == 0 else f"exit status {run.returncode}")


def main() -> int:
    """Check the files and examples, print the failures, and return the exit status."""
    wanted = sys.argv[1] if len(sys.argv) > 1 else ""
    with tempfile.TemporaryDirectory() as folder:
        items = [(str(path.relative_to(PLUGIN)), path) for path in sorted(PLUGIN.rglob("*.ahk"))]
        for page in sorted((PLUGIN / "skills").rglob("*.md")):
            text = page.read_text(encoding="utf-8")
            for match in EXAMPLE.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                script = Path(folder) / f"example{len(items)}.ahk"
                script.write_text("\ufeff" + HEADER + match[1], encoding="utf-8")
                items.append((f"{page.relative_to(PLUGIN)}:{line}", script))
        items = [item for item in items if wanted in item[0]]
        if not items:
            print("Nothing to check.")
            return 1
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(check, items))
    failures = [(label, output) for label, output in results if output]
    for label, output in failures:
        print(f"FAIL {label}\n{output}\n")
    print(f"{len(results)} checked, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
