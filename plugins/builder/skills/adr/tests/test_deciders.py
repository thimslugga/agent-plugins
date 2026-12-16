"""Regression tests for ADR decision attribution."""

import json
import runpy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

VALIDATOR = Path(__file__).resolve().parents[1] / "scripts/validate_adrs.py"
validate_document = runpy.run_path(str(VALIDATOR))["validate_document"]


class DeciderTests(unittest.TestCase):
    def check_deciders(self, deciders: list[str], expected: list[str]) -> None:
        template = VALIDATOR.parents[1] / "assets/adr-template.md"
        body = template.read_text(encoding="utf-8").split("---", 2)[2]
        body = body.replace("ADR-<NNNN>: <title>", "ADR-0001: test decision")
        document = f"""---
id: "0001"
title: "test decision"
status: accepted
date: "2026-01-01"
decision-makers: {json.dumps(deciders, ensure_ascii=False)}
tags: []
supersedes: []
superseded_by: []
---{body}"""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "0001-test-decision.md"
            path.write_text(document, encoding="utf-8")
            _, errors = validate_document(path)
            self.assertEqual([error["code"] for error in errors], expected)

    def test_people(self) -> None:
        self.check_deciders(["thimslugga", "@alex-2", "Zoë O’Neill", "李雷"], [])

    def test_empty_list(self) -> None:
        self.check_deciders([], ["decision-makers.empty"])

    def test_invalid_entry_among_named_people(self) -> None:
        for label in (
            "buu maintainer",
            "Platform Team",
            "CODEOWNERS",
            "@org/team",
            "<name>",
            "",
            "Name",
            "TBD",
        ):
            with self.subTest(label=label):
                self.check_deciders(["thimslugga", label], ["decision-makers.invalid"])
