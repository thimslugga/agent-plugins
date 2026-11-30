#!/usr/bin/env python3
"""Dependency-free structural verification for generated learning pages."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from render_page import ordered_sections, validate


THEMES = (
    "warm-paper",
    "minimal",
    "dark",
)
SOURCE_CLASSES = {
    "note", "story", "question", "timeline-item", "ba-col", "quote",
    "explain", "term-item", "ch-view",
    "matrix-option", "result", "acc-item", "rule-item", "chapter-conclusion",
}


class Inspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.tabs: list[str] = []
        self.panel_ids: list[str] = []
        self.themes: list[str] = []
        self.source_targets = 0
        self.source_marked = 0
        self.scripts: list[str] = []
        self._script_type = ""
        self._script_buffer: list[str] | None = None
        self.page_data_text = ""
        self.body_mode = ""

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = {key: value or "" for key, value in attrs_list}
        classes = set(attrs.get("class", "").split())
        if attrs.get("id"):
            self.ids.append(attrs["id"])
        if tag == "body":
            self.body_mode = attrs.get("data-mode", "")
        if tag == "button" and "tab" in classes:
            self.tabs.append(attrs.get("data-panel", ""))
        if tag == "section" and "panel" in classes:
            self.panel_ids.append(attrs.get("id", ""))
        if tag == "option" and attrs.get("value"):
            self.themes.append(attrs["value"])
        if classes & SOURCE_CLASSES:
            self.source_targets += 1
            if attrs.get("data-source"):
                self.source_marked += 1
        if tag == "script":
            self._script_type = attrs.get("type", "")
            self._script_buffer = []

    def handle_data(self, data: str) -> None:
        if self._script_buffer is not None:
            self._script_buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._script_buffer is not None:
            content = "".join(self._script_buffer)
            if self._script_type == "application/json":
                self.page_data_text += content
            else:
                self.scripts.append(content)
            self._script_buffer = None
            self._script_type = ""


def check_javascript(scripts: list[str], errors: list[str], warnings: list[str]) -> None:
    node = shutil.which("node")
    if not node:
        warnings.append("Node.js was not found. Skipping JavaScript syntax checks.")
        return
    code = "\n".join(scripts)
    result = subprocess.run([node, "--check"], input=code, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        errors.append("JavaScript syntax error: " + (result.stderr.strip().splitlines()[-1] if result.stderr else "unknown error"))


def verify(path: Path) -> tuple[list[str], list[str], dict]:
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []
    if re.search(r"\b(?:TODO|FIXME|XXX)\b", text):
        errors.append("Unresolved TODO/FIXME/XXX markers")

    inspector = Inspector()
    inspector.feed(text)
    if not re.search(r'<html\s[^>]*lang="en"', text):
        errors.append('The page must declare lang="en"')
    duplicate_ids = [item for item, count in Counter(inspector.ids).items() if count > 1]
    if duplicate_ids:
        errors.append("Duplicate HTML IDs: " + ", ".join(duplicate_ids))
    if not inspector.tabs:
        errors.append("No study module tabs found")
    if any(not panel for panel in inspector.tabs):
        errors.append("A tab is missing data-panel")
    if set(inspector.tabs) != set(inspector.panel_ids):
        errors.append("Tabs and panels do not match")
    if set(THEMES) - set(inspector.themes):
        errors.append("Theme menu is missing a supported theme")
    for theme in THEMES:
        if f'body[data-theme="{theme}"]' not in text:
            errors.append(f"Missing scoped CSS for theme: {theme}")
    if inspector.source_targets and inspector.source_marked != inspector.source_targets:
        errors.append(f"Source citations cover {inspector.source_marked}/{inspector.source_targets} content blocks")
    if "@media (hover: none)" not in text:
        errors.append("Missing touch-screen visibility rule for follow-up buttons")
    if "overflow-y: auto" not in text or "-webkit-overflow-scrolling: touch" not in text:
        errors.append("Missing mobile scrolling rules")
    if inspector.body_mode == "overview":
        if not re.search(r'<article class="ch-view"[^>]*>\s*<div class="ch-view-label">', text):
            errors.append("First unit content must be rendered before JavaScript runs")
        if 'id="glossarySearch"' not in text or "filterGlossary" not in text:
            errors.append("Glossary search is missing")
        if 'id="termAskFab"' not in text or "term-ask-fab" not in text:
            errors.append("Glossary question button is missing")
        if ".term-ask-fab" not in text or "position:fixed" not in text.replace(" ", ""):
            errors.append("Glossary question button must be fixed at the bottom right")
        assessment_markers = (
            'id="assessmentCopy"', 'name="assessmentScope"', 'id="assessmentUnit"',
            'id="assessmentCustom"', "buildAssessmentPrompt", "assessmentPromptPreview",
            "Ask one question at a time", "KLA_MISTAKES_JSON", "question-bank.json",
            "report detection details", "Prefer complete, gradable original exercises", "When insufficient",
        )
        missing_assessment_markers = [marker for marker in assessment_markers if marker not in text]
        if missing_assessment_markers:
            errors.append("Assessment is missing: " + ", ".join(missing_assessment_markers))
        mistake_markers = (
            'id="mistakeList"', 'id="mistakeImportText"', "mistakesStorageKey",
            "parseMistakePayload", "mergeMistakes", "renderMistakes", "mistakeRetryPrompt",
            "exportMistakesJson", "importMistakeFile",
        )
        missing_mistake_markers = [marker for marker in mistake_markers if marker not in text]
        if missing_mistake_markers:
            errors.append("Local missed-question log is missing: " + ", ".join(missing_mistake_markers))
        if 'class="practice-card"' in text:
            errors.append("Assessment displays pregenerated questions inline")
    if 'id="notesList"' not in text or 'id="noteOverlay"' not in text:
        errors.append("Missing notes list or editor")
    note_markers = (
        "notesStorageKey", "localStorage", "renderPersonalNotes", "quickSaveNote",
        "captureKey", "exportNotesMarkdown", "exportNotesJson", "importNotesJson", "note-capture-btn",
    )
    missing_note_markers = [marker for marker in note_markers if marker not in text]
    if missing_note_markers:
        errors.append("Notes are missing: " + ", ".join(missing_note_markers))
    if "copyNotePrompt" in text or 'id="noteCopyAi"' in text:
        errors.append("Quick notes still depend on the obsolete copy-and-paste workflow")
    if 'id="guideOverlay"' not in text or 'id="guideBtn"' not in text:
        errors.append("Missing guided tour or reopen control")
    if text.count('class="guide-step"') != 6:
        errors.append("The tour must explain all six page interactions")
    guide_markers = (
        "makeReaderStorageScope", "readerStorageScope", "readerProfileStorageKey", "readerGuideSeenKey", "readerProfileContext",
        "profileProfession", "profileInterests", "saveReaderProfile",
        "knowledgeSourceProtocol", "progressiveExplanationProtocol", "xiaobaPromptHeader",
    )
    missing_guide_markers = [marker for marker in guide_markers if marker not in text]
    if missing_guide_markers:
        errors.append("Learner profile is missing: " + ", ".join(missing_guide_markers))
    if 'knowledge-learning-assistant-reader-profile:v1' in text or 'knowledge-learning-assistant-guide-seen:v1' in text:
        errors.append("Learner profile uses the shared v1 storage key")
    if 'knowledge-learning-assistant-reader-profile:v2:" + readerStorageScope' not in text:
        errors.append("Learner profile storage must be scoped to this page")
    if 'knowledge-learning-assistant-guide-seen:v2:" + readerStorageScope' not in text:
        errors.append("Guided tour state must be scoped to this page")
    if "stablePageIdentity" not in text:
        errors.append("Local data needs a stable pageId to survive updates")
    protocol_markers = (
        "[Material evidence]", "[Not covered by material]", "[Model supplement]", "[External verification]",
        "First answer: provide precise definitions", "If the user asks for a simpler explanation", "If the user still needs help or requests a visual", "Do not introduce profile analogies", "available visualization tools",
    )
    missing_protocol_markers = [marker for marker in protocol_markers if marker not in text]
    if missing_protocol_markers:
        errors.append("Missing source boundary or explanation instruction: " + ", ".join(missing_protocol_markers))

    data: dict = {}
    try:
        data = json.loads(inspector.page_data_text)
    except json.JSONDecodeError as exc:
        errors.append(f"Cannot parse pageData JSON: {exc}")
    if data:
        supplied_tokens = set(re.findall(r"\{\{[^{}]+\}\}", json.dumps(data, ensure_ascii=False)))
        if set(re.findall(r"\{\{[^{}]+\}\}", text)) - supplied_tokens:
            errors.append("Unresolved template placeholders")
        try:
            validate(data)
        except ValueError as exc:
            errors.append(str(exc))
        depth = (data.get("meta") or {}).get("learningDepth")
        if depth == "quick" and ('Quick overview mode' not in text or 'id="upgradeDepthCopy"' not in text):
            errors.append("Quick overview is missing its scope notice or upgrade control")
        if depth == "systematic" and "Systematic study mode" not in text:
            errors.append("Systematic study is missing its depth notice")
        mode = (data.get("meta") or {}).get("mode")
        if mode != inspector.body_mode:
            errors.append("body data-mode differs from pageData.meta.mode")
        if mode == "overview":
            expected = ["frameworks", "content", "glossary", "rules", "practice", "notes"]
            if inspector.tabs != expected:
                errors.append("Overview modules appear out of order")
            if "processPath" in data or "concepts" in data or "conceptRelations" in data:
                errors.append("Overview contains obsolete method path or concept relationship data")
            if "practice" in data:
                errors.append("Overview contains an obsolete static practice bank")
            if not isinstance(data.get("assessment"), dict) or not data["assessment"].get("focusAreas"):
                errors.append("Overview needs assessment focus areas")
            framework_orders = [item.get("sourceOrder") for item in data.get("frameworks", [])]
            glossary_orders = [item.get("sourceOrder") for item in data.get("glossary", [])]
            if all(isinstance(item, int) and not isinstance(item, bool) for item in framework_orders) and framework_orders != sorted(framework_orders):
                errors.append("Frameworks appear out of source order")
            if all(isinstance(item, int) and not isinstance(item, bool) for item in glossary_orders) and glossary_orders != sorted(glossary_orders):
                errors.append("Glossary terms appear out of source order")
            if not re.search(r'<details class="term-item"[^>]*data-term-entry', text):
                errors.append("Glossary entries must be expandable and pre-rendered")
        elif mode in {"topic", "unit"}:
            expected = [section.get("id", "") for section in ordered_sections(data.get("sections", []))] + ["notes"]
            if inspector.tabs != expected:
                errors.append(f"{mode} module order does not match the section signatures")
        if inspector.tabs and inspector.tabs[-1] != "notes":
            errors.append("Notes must be the last module")
    check_javascript(inspector.scripts, errors, warnings)
    return errors, warnings, data


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify generated knowledge learning HTML")
    parser.add_argument("html", type=Path)
    args = parser.parse_args()
    try:
        errors, warnings, data = verify(args.html)
    except OSError as exc:
        print(f"Cannot read page: {exc}")
        raise SystemExit(2)
    print(f"Page mode: {(data.get('meta') or {}).get('mode', 'unknown')}")
    for warning in warnings:
        print(f"⚠️  {warning}")
    if errors:
        for error in errors:
            print(f"❌ {error}")
        raise SystemExit(1)
    print("Static validation passed")


if __name__ == '__main__':
    from cli_output import configure_output
    configure_output()
    main()
