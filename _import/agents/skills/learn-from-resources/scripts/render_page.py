#!/usr/bin/env python3
"""Deterministically render knowledge-learning-assistant JSON into one HTML + Markdown pair."""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

from verify_coverage import verify as verify_coverage
from source_presentation import display_source, original_disclosure, framework_condition, rule_condition, validate_labels
from localization import CATEGORY_EN, ABILITY_EN, with_source_labels, english_enum
from page_extensions import validate_extensions, extension_markup, relations_markdown
from methods import validate_binding, validate_library, read as read_methods


THEMES = (
    "warm-paper",
    "minimal",
    "dark",
)
MODES = {"overview", "topic", "unit"}
SOURCE_TYPES = {"book", "slides", "document", "web", "text", "mixed"}
ASSESSMENT_ABILITIES = frozenset(ABILITY_EN.values())
SIGNATURES = {
    "causal_chain", "type_selector", "matrix", "timeline", "decision_tree",
    "questions", "story_card", "before_after", "accordion", "quote_card",
}
SIGNATURE_ORDER = (
    "quote_card",
    "causal_chain",
    "timeline",
    "before_after",
    "type_selector",
    "matrix",
    "accordion",
    "story_card",
    "decision_tree",
    "questions",
)
ID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
ACRONYM_PATTERN = re.compile(r"^[A-Z][A-Z0-9+./-]{1,15}$")
NUMBERED_LABEL_PATTERN = re.compile(r"^\s*(?:[0-9]+|[一二三四五六七八九十]+)\s*[、.．:：)）-]")
BOOK_SECTION_SOURCE_PATTERN = re.compile(
    r"(?:第\s*(?:[0-9]+|[一二三四五六七八九十百千]+)\s*[章节回卷篇]|Chapter\s+\d+|Part\s+[IVXLC0-9]+|前言|序言|引言|结语|后记|附录)"
    r"\s*(?:《[^》]+》|「[^」]+」|“[^”]+”|[:：]\s*[^·；;]+)",
    re.IGNORECASE,
)
BOOK_PAGE_SOURCE_PATTERN = re.compile(
    r"(?:原书\s*第\s*\d+(?:\s*[–—-]\s*\d+)?\s*页|PDF\s*第\s*\d+(?:\s*[–—-]\s*\d+)?\s*页|EPUB\s*第\s*\d+(?:\s*[–—-]\s*\d+)?\s*节|第\s*\d+(?:\s*[–—-]\s*\d+)?\s*页)",
    re.IGNORECASE,
)
SLIDES_SOURCE_PATTERN = re.compile(
    r".+\s·\s第\s*\d+(?:\s*[–—-]\s*\d+)?\s*页幻灯片(?:《[^》]+》|「[^」]+」|“[^”]+”|[:：]\s*.+)",
)
DOCUMENT_SOURCE_PATTERN = re.compile(
    r".+\s·\s(?:标题路径[:：].+|第\s*\d+\s*(?:段|表|图)).*(?:PDF\s*第\s*\d+(?:\s*[–—-]\s*\d+)?\s*页|第\s*\d+\s*(?:段|表|图))",
    re.IGNORECASE,
)
WEB_SOURCE_PATTERN = re.compile(r".+\s·\s小节(?:《[^》]+》|「[^」]+」|“[^”]+”|[:：]\s*.+)")
TEXT_SOURCE_PATTERN = re.compile(
    r".+\s·\s(?:标题(?:《[^》]+》|「[^」]+」|“[^”]+”|[:：]\s*.+)\s·\s)?第\s*\d+(?:\s*[–—-]\s*\d+)?\s*行",
)


def esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def source_attr(item: dict) -> str:
    return f' data-source="{esc(item.get("source", ""))}" data-source-display="{esc(display_source(item.get("source", "")))}"'


def deep_button(concept: str, source: str) -> str:
    return f'''<button class="deep-dive-btn" data-deep-dive data-concept="{esc(concept)}" data-source-ref="{esc(source)}" aria-label="Ask about: {esc(concept)}" title="Ask about this concept">?</button>'''


def require_text(errors: list[str], obj: dict, field: str, path: str) -> None:
    if not isinstance(obj.get(field), str) or not obj[field].strip():
        errors.append(f"{path}.{field} must be a nonempty string")


def reject_unknown(errors: list[str], obj: dict, allowed: set[str], path: str) -> None:
    unknown = set(obj) - allowed
    if unknown:
        errors.append(f"{path} contains unknown fields: " + ", ".join(sorted(unknown)))


def require_text_list(errors: list[str], obj: dict, field: str, path: str) -> list[str]:
    values = obj.get(field)
    if not isinstance(values, list) or not values or not all(isinstance(value, str) and value.strip() for value in values):
        errors.append(f"{path}.{field} must be a nonempty array of strings")
        return []
    return values


def validate_book_source(errors: list[str], source: object, path: str) -> None:
    """Require a concrete chapter/part title plus a page locator for book sources."""
    if not isinstance(source, str) or not source.strip():
        return
    if not BOOK_SECTION_SOURCE_PATTERN.search(source):
        errors.append(
            f"{path}.source must name the book chapter or section, e.g. Chapter 3: Sampling"
        )
    if not BOOK_PAGE_SOURCE_PATTERN.search(source) and not re.search(r"(?:PDF\s+(?:pp?\.|pages?)|EPUB\s+sections?|(?:Original\s+)?(?:pp?\.|pages?))\s*\d+(?:\s*[–—-]\s*\d+)?", source, re.I):
        errors.append(
            f"{path}.source must identify the pages, e.g. Printed pp. 41–46 · PDF pp. 49–54"
        )


def validate_book_sources_recursively(errors: list[str], value: object, path: str = "") -> None:
    """Validate every source field in topic/unit book JSON, including component items."""
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            if key == "source":
                validate_book_source(errors, child, path or "root")
            else:
                validate_book_sources_recursively(errors, child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            validate_book_sources_recursively(errors, child, f"{path}[{index}]")


def validate_source_for_type(errors: list[str], source: object, path: str, source_type: object) -> None:
    """Validate non-book source locators so every material type remains traceable."""
    if not isinstance(source, str) or not source.strip():
        return
    patterns = {
        "slides": (SLIDES_SOURCE_PATTERN, "slides.pptx · Slide 2: Sampling"),
        "document": (DOCUMENT_SOURCE_PATTERN, "guide.pdf · Heading: Sampling · PDF p. 4"),
        "web": (WEB_SOURCE_PATTERN, "Article title · Section: Sampling · Paragraph 2"),
        "text": (TEXT_SOURCE_PATTERN, "notes.txt · Heading: Sampling · Lines 3–12"),
    }
    rule = patterns.get(source_type)
    english_patterns = {
        "slides": r".+\s·\sSlides?\s+\d+(?:\s*[–—-]\s*\d+)?\s*:\s*\S.+",
        "document": r".+\s·\s(?:Heading:\s*.+\s·\s(?:PDF\s+(?:pp?\.|pages?)\s*\d+(?:\s*[–—-]\s*\d+)?|Paragraph\s+\d+)|(?:Paragraph|Table|Figure)\s+\d+)",
        "web": r".+\s·\sSection:\s*\S.+",
        "text": r".+\s·\s(?:Heading:\s*.+\s·\s)?Lines?\s+\d+(?:\s*[–—-]\s*\d+)?",
    }
    english_match = source_type in english_patterns and re.search(english_patterns[source_type], source, re.I)
    if rule and not rule[0].search(source) and not english_match:
        errors.append(f"{path}.source requires a {source_type} locator, e.g. {rule[1]}")
    if source_type == "mixed" and " · " not in source:
        errors.append(f"{path}.source must include a filename and an internal locator for each source")


def validate_sources_recursively(errors: list[str], value: object, source_type: object, path: str = "") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            if key == "source":
                validate_source_for_type(errors, child, path or "root", source_type)
            else:
                validate_sources_recursively(errors, child, source_type, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            validate_sources_recursively(errors, child, source_type, f"{path}[{index}]")


def validate_items(
    errors: list[str],
    items: object,
    path: str,
    fields: tuple[str, ...],
    allowed: tuple[str, ...] | None = None,
) -> list[dict]:
    if not isinstance(items, list):
        errors.append(f"{path} must be an array")
        return []
    clean = []
    for index, item in enumerate(items):
        item_path = f"{path}[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{item_path} must be an object")
            continue
        for field in fields:
            require_text(errors, item, field, item_path)
        reject_unknown(errors, item, set(allowed or fields), item_path)
        clean.append(item)
    return clean


def validate_ids(errors: list[str], items: list[dict], path: str) -> list[str]:
    ids: list[str] = []
    for index, item in enumerate(items):
        value = item.get("id")
        if isinstance(value, str) and value.strip():
            ids.append(value)
            if not ID_PATTERN.fullmatch(value):
                errors.append(f"{path}[{index}].id must start with an ASCII letter and contain only ASCII letters, digits, hyphens, or underscores")
    duplicates = sorted({value for value in ids if ids.count(value) > 1})
    if duplicates:
        errors.append(f"{path}.id contains duplicates: " + ", ".join(duplicates))
    return ids


def ordered_sections(sections: list[dict]) -> list[dict]:
    """Return the canonical pedagogical order, independent of model array order."""
    ranks = {signature: index for index, signature in enumerate(SIGNATURE_ORDER)}
    return sorted(sections, key=lambda item: (ranks.get(item.get("signature"), len(ranks)), item.get("id", "")))


def ordered_source_items(items: list[dict]) -> list[dict]:
    """Keep learning items in first-appearance order from the source material."""
    return sorted(
        items,
        key=lambda item: (
            item.get("sourceOrder", sys.maxsize),
            item.get("id", ""),
            str(item.get("name") or item.get("term") or "").casefold(),
        ),
    )


def ordered_frameworks(items: list[dict]) -> list[dict]:
    return ordered_source_items(items)


def ordered_glossary(items: list[dict]) -> list[dict]:
    return ordered_source_items(items)


def validate_source_order(errors: list[str], items: list[dict], path: str) -> None:
    values: list[int] = []
    for index, item in enumerate(items):
        value = item.get("sourceOrder")
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            errors.append(f"{path}[{index}].sourceOrder must be a positive integer starting at 1")
        else:
            values.append(value)
    if len(values) == len(items) and sorted(values) != list(range(1, len(items) + 1)):
        errors.append(f"{path}.sourceOrder must cover each integer exactly once from 1 to {len(items)}")


def validate(data: dict) -> None:
    if not isinstance(data, dict):
        raise ValueError("Content validation failed: the root must be an object")
    errors: list[str] = []
    allowed_common = {"schemaVersion", "meta", "hero", "footer", "sourceLabels"}
    if data.get("schemaVersion") not in {"4.2", "4.3"}:
        errors.append('schemaVersion must be "4.2" or "4.3"')
    meta = data.get("meta")
    hero = data.get("hero")
    if not isinstance(meta, dict):
        errors.append("meta must be an object")
        meta = {}
    if not isinstance(hero, dict):
        errors.append("hero must be an object")
        hero = {}
    for field in ("title", "creator", "sourceType", "initialTheme", "knowledgeBase", "pageId", "learningDepth"):
        require_text(errors, meta, field, "meta")
    mode = meta.get("mode")
    if mode not in MODES:
        errors.append("meta.mode must be overview, topic, or unit")
    if meta.get("sourceType") not in SOURCE_TYPES:
        errors.append("meta.sourceType must be book, slides, document, web, text, or mixed")
    theme = meta.get("initialTheme", "warm-paper")
    if theme not in THEMES:
        errors.append("meta.initialTheme is unsupported")
    if meta.get("learningDepth") not in {"quick", "systematic"}:
        errors.append("meta.learningDepth must be quick or systematic")
    if isinstance(meta.get("pageId"), str) and not ID_PATTERN.fullmatch(meta["pageId"]):
        errors.append("meta.pageId must start with an ASCII letter and contain only ASCII letters, digits, hyphens, or underscores")
    allowed_meta = {"title", "creator", "sourceType", "mode", "initialTheme", "knowledgeBase", "pageId", "learningDepth", "language"}
    if mode == "topic":
        allowed_meta.add("topic")
        require_text(errors, meta, "topic", "meta")
    elif mode == "unit":
        allowed_meta.add("unit")
        require_text(errors, meta, "unit", "meta")
    reject_unknown(errors, meta, allowed_meta, "meta")
    reject_unknown(errors, hero, {"eyebrow", "title", "lede", "thesis"}, "hero")
    for field in ("eyebrow", "title", "lede", "thesis"):
        require_text(errors, hero, field, "hero")
    if "footer" in data and (not isinstance(data["footer"], str) or not data["footer"].strip()):
        errors.append("footer must be a nonempty string when provided")

    if mode == "overview":
        unknown = set(data) - (allowed_common | {"frameworks", "contentUnits", "glossary", "decisionRules", "assessment", "relationships", "methodLibrary", "methodology"})
        if unknown:
            errors.append("overview contains unknown top-level fields: " + ", ".join(sorted(unknown)))
        frameworks = validate_items(
            errors,
            data.get("frameworks"),
            "frameworks",
            ("name", "oneLine", "when", "firstUnitId", "source"),
            ("id", "name", "oneLine", "when", "firstUnitId", "sourceOrder", "source"),
        )
        content_units = validate_items(
            errors,
            data.get("contentUnits"),
            "contentUnits",
            ("id", "label", "title", "core", "source"),
            ("id", "label", "title", "core", "frameworks", "takeaways", "conclusions", "source", "sourceDetails"),
        )
        glossary = validate_items(
            errors,
            data.get("glossary"),
            "glossary",
            ("id", "term", "category", "definition", "context", "firstUnitId", "source"),
            ("id", "term", "fullName", "zhMeaning", "category", "definition", "context", "related", "units", "firstUnitId", "sourceOrder", "source"),
        )
        rules = validate_items(errors, data.get("decisionRules"), "decisionRules", ("when", "do", "because", "source"), ("id", "when", "do", "because", "source"))
        assessment = data.get("assessment")
        if not isinstance(assessment, dict):
            errors.append("assessment must be an object")
            assessment = {}
        reject_unknown(errors, assessment, {"focusAreas"}, "assessment")
        focus_areas = validate_items(
            errors,
            assessment.get("focusAreas"),
            "assessment.focusAreas",
            ("id", "title", "unitId", "source"),
            ("id", "title", "unitId", "abilities", "source"),
        )
        if not frameworks:
            errors.append("overview requires at least one framework supported by the material")
        if not content_units:
            errors.append("overview requires at least one content unit")
        if not glossary:
            errors.append("overview requires at least one glossary term")
        if not rules and meta.get("learningDepth") != "quick":
            errors.append("overview requires at least one action rule")
        if not focus_areas:
            errors.append("overview requires at least one assessment focus area")

        unit_ids = validate_ids(errors, content_units, "contentUnits")
        validate_ids(errors, glossary, "glossary")
        validate_ids(errors, focus_areas, "assessment.focusAreas")
        validate_source_order(errors, frameworks, "frameworks")
        validate_source_order(errors, glossary, "glossary")
        for index, unit in enumerate(content_units):
            require_text_list(errors, unit, "frameworks", f"contentUnits[{index}]")
            require_text_list(errors, unit, "takeaways", f"contentUnits[{index}]")
            conclusions = validate_items(
                errors,
                unit.get("conclusions"),
                f"contentUnits[{index}].conclusions",
                ("title", "summary", "source"),
                ("title", "summary", "points", "source"),
            )
            if not conclusions:
                errors.append(f"contentUnits[{index}].conclusions requires at least one expandable conclusion")
            for conclusion_index, conclusion in enumerate(conclusions):
                require_text_list(
                    errors,
                    conclusion,
                    "points",
                    f"contentUnits[{index}].conclusions[{conclusion_index}]",
                )
        seen_terms: set[str] = set()
        covered_units: set[str] = set()
        unit_ranks = {unit_id: index for index, unit_id in enumerate(unit_ids)}
        for index, term in enumerate(glossary):
            term_value = str(term.get("term", "")).strip()
            term_key = term_value.casefold()
            if term_key in seen_terms:
                errors.append(f"glossary[{index}].term duplicates another term: {term_value}")
            seen_terms.add(term_key)
            if english_enum(term.get("category")) not in CATEGORY_EN.values():
                errors.append(
                    f"glossary[{index}].category must be one of: " + ", ".join(CATEGORY_EN.values())
                )
            if "fullName" in term:
                require_text(errors, term, "fullName", f"glossary[{index}]")
            if (
                english_enum(term.get("category")) == "Abbreviations" or ACRONYM_PATTERN.fullmatch(term_value)
            ) and not str(term.get("fullName", "")).strip():
                errors.append(f"glossary[{index}] needs a fullName for this abbreviation")
            if "zhMeaning" in term:
                require_text(errors, term, "zhMeaning", f"glossary[{index}]")
            require_text_list(errors, term, "related", f"glossary[{index}]")
            refs = term.get("units")
            if not isinstance(refs, list) or not refs:
                errors.append(f"glossary[{index}].units must link to at least one content unit")
            elif not all(isinstance(ref, str) and ref.strip() for ref in refs):
                errors.append(f"glossary[{index}].units must be a nonempty array of strings")
            elif any(ref not in unit_ids for ref in refs):
                errors.append(f"glossary[{index}].units refers to an unknown content unit")
            else:
                covered_units.update(refs)
            first_unit_id = term.get("firstUnitId")
            if first_unit_id not in unit_ids:
                errors.append(f"glossary[{index}].firstUnitId refers to an unknown content unit")
            elif isinstance(refs, list) and refs and first_unit_id not in refs:
                errors.append(f"glossary[{index}].firstUnitId must also appear in units")
            elif isinstance(refs, list) and refs and all(ref in unit_ranks for ref in refs):
                earliest = min(refs, key=lambda ref: unit_ranks[ref])
                if first_unit_id != earliest:
                    errors.append(f"glossary[{index}].firstUnitId must identify the first unit containing this term")
        uncovered = [unit_id for unit_id in unit_ids if unit_id not in covered_units]
        if uncovered:
            errors.append("Glossary entries are missing for units: " + ", ".join(uncovered))
        ordered_term_unit_ranks = [
            unit_ranks.get(item.get("firstUnitId"), sys.maxsize)
            for item in ordered_glossary(glossary)
        ]
        if ordered_term_unit_ranks != sorted(ordered_term_unit_ranks):
            errors.append("glossary.sourceOrder must follow the order in which terms first appear in the material")

        framework_names = [str(item.get("name") or "").strip() for item in frameworks]
        if len(set(framework_names)) != len(framework_names):
            errors.append("frameworks.name must be unique")
        expected_frameworks: list[str] = []
        framework_first_units: dict[str, str] = {}
        for unit in content_units:
            for name in unit.get("frameworks", []):
                if name not in framework_first_units:
                    framework_first_units[name] = unit.get("id", "")
                    expected_frameworks.append(name)
        if set(framework_names) != set(expected_frameworks):
            missing = [name for name in expected_frameworks if name not in framework_names]
            extra = [name for name in framework_names if name not in expected_frameworks]
            detail = []
            if missing:
                detail.append("missing: " + ", ".join(missing))
            if extra:
                detail.append("absent from content units: " + ", ".join(extra))
            errors.append("frameworks must match the frameworks introduced in the content units (" + "; ".join(detail) + ")")
        else:
            ordered_framework_names = [item.get("name") for item in ordered_frameworks(frameworks)]
            if ordered_framework_names != expected_frameworks:
                errors.append("frameworks.sourceOrder must follow the order in which frameworks first appear")
        for index, item in enumerate(frameworks):
            name = str(item.get("name") or "").strip()
            first_unit_id = item.get("firstUnitId")
            if first_unit_id not in unit_ids:
                errors.append(f"frameworks[{index}].firstUnitId refers to an unknown content unit")
            elif name in framework_first_units and first_unit_id != framework_first_units[name]:
                errors.append(f"frameworks[{index}].firstUnitId must identify the first unit introducing the framework")

        assessment_units: set[str] = set()
        assessment_abilities: set[str] = set()
        for index, item in enumerate(focus_areas):
            unit_id = item.get("unitId")
            if unit_id not in unit_ids:
                errors.append(f"assessment.focusAreas[{index}].unitId refers to an unknown content unit")
            else:
                assessment_units.add(unit_id)
            abilities = item.get("abilities")
            if not isinstance(abilities, list) or not abilities or not all(
                isinstance(value, str) and value.strip() for value in abilities
            ):
                errors.append(f"assessment.focusAreas[{index}].abilities must be a nonempty array of strings")
            elif any(english_enum(value) not in ASSESSMENT_ABILITIES for value in abilities):
                errors.append(
                    f"assessment.focusAreas[{index}].abilities must be drawn from: "
                    + ", ".join(ABILITY_EN.values())
                )
            else:
                assessment_abilities.update(map(english_enum, abilities))
        missing_assessment_units = [unit_id for unit_id in unit_ids if unit_id not in assessment_units]
        if missing_assessment_units:
            errors.append("assessment.focusAreas is missing units: " + ", ".join(missing_assessment_units))
        missing_abilities = sorted(ASSESSMENT_ABILITIES - assessment_abilities)
        if missing_abilities and meta.get("learningDepth") != "quick":
            errors.append("assessment.focusAreas is missing abilities: " + ", ".join(missing_abilities))

        if meta.get("sourceType") == "book":
            for index, item in enumerate(frameworks):
                validate_book_source(errors, item.get("source"), f"frameworks[{index}]")
            for index, unit in enumerate(content_units):
                validate_book_source(errors, unit.get("source"), f"contentUnits[{index}]")
                for conclusion_index, conclusion in enumerate(unit.get("conclusions", [])):
                    if isinstance(conclusion, dict):
                        validate_book_source(
                            errors,
                            conclusion.get("source"),
                            f"contentUnits[{index}].conclusions[{conclusion_index}]",
                        )
            for index, term in enumerate(glossary):
                validate_book_source(errors, term.get("source"), f"glossary[{index}]")
            for index, item in enumerate(rules):
                validate_book_source(errors, item.get("source"), f"decisionRules[{index}]")
            for index, item in enumerate(focus_areas):
                validate_book_source(errors, item.get("source"), f"assessment.focusAreas[{index}]")
        elif meta.get("sourceType") in {"slides", "document", "web", "text", "mixed"}:
            validate_sources_recursively(
                errors,
                {
                    "frameworks": frameworks,
                    "contentUnits": content_units,
                    "glossary": glossary,
                    "decisionRules": rules,
                    "assessment": assessment,
                },
                meta.get("sourceType"),
                "overview",
            )
    elif mode in {"topic", "unit"}:
        unknown = set(data) - (allowed_common | {"sections"})
        if unknown:
            errors.append(f"{mode} contains unknown top-level fields: " + ", ".join(sorted(unknown)))
        sections = data.get("sections")
        if not isinstance(sections, list) or not sections:
            errors.append(f"{mode} mode requires at least one entry in sections")
        else:
            validate_ids(errors, [section for section in sections if isinstance(section, dict)], "sections")
            for index, section in enumerate(sections):
                if not isinstance(section, dict):
                    errors.append(f"sections[{index}] must be an object")
                    continue
                for field in ("id", "label", "title", "lead", "signature"):
                    require_text(errors, section, field, f"sections[{index}]")
                section_path = f"sections[{index}]"
                if isinstance(section.get("label"), str) and NUMBERED_LABEL_PATTERN.match(section["label"]):
                    errors.append(f"{section_path}.label must omit numbering because the renderer orders sections")
                signature = section.get("signature")
                if signature not in SIGNATURES:
                    errors.append(f"{section_path}.signature is unsupported")
                    continue
                signature_field = {
                    "causal_chain": "chain",
                    "type_selector": "options",
                    "matrix": "rows",
                    "timeline": "events",
                    "decision_tree": "branches",
                    "questions": "questions",
                    "story_card": "stories",
                    "before_after": "before",
                    "accordion": "items",
                    "quote_card": "quote",
                }[signature]
                allowed_section = {"id", "label", "title", "lead", "signature", "notes", signature_field}
                if signature == "matrix":
                    allowed_section.add("dimensions")
                elif signature == "before_after":
                    allowed_section.add("after")
                reject_unknown(errors, section, allowed_section, section_path)
                if "notes" in section:
                    validate_items(errors, section.get("notes"), f"{section_path}.notes", ("title", "body", "source"))
                if signature == "causal_chain":
                    items = validate_items(errors, section.get("chain"), f"{section_path}.chain", ("id", "label", "body", "source"))
                    validate_ids(errors, items, f"{section_path}.chain")
                    if len(items) < 3:
                        errors.append(f"{section_path}.chain requires at least three entries")
                elif signature == "type_selector":
                    items = validate_items(errors, section.get("options"), f"{section_path}.options", ("id", "label", "title", "body", "watch", "source"))
                    validate_ids(errors, items, f"{section_path}.options")
                    if len(items) < 2:
                        errors.append(f"{section_path}.options requires at least two entries")
                elif signature == "matrix":
                    dimensions = section.get("dimensions")
                    if not isinstance(dimensions, list) or not dimensions or not all(isinstance(item, str) and item.strip() for item in dimensions):
                        errors.append(f"{section_path}.dimensions must be a nonempty array of strings")
                        dimensions = []
                    rows = validate_items(
                        errors,
                        section.get("rows"),
                        f"{section_path}.rows",
                        ("option", "source"),
                        ("option", "scores", "source"),
                    )
                    if not rows:
                        errors.append(f"{section_path}.rows requires at least one entry")
                    for row_index, row in enumerate(rows):
                        scores = row.get("scores")
                        if not isinstance(scores, list) or len(scores) != len(dimensions):
                            errors.append(f"{section_path}.rows[{row_index}].scores must have one entry per dimension")
                        elif not all(isinstance(score, str) and score.strip() for score in scores):
                            errors.append(f"{section_path}.rows[{row_index}].scores must be a nonempty array of strings")
                elif signature == "timeline":
                    items = validate_items(errors, section.get("events"), f"{section_path}.events", ("time", "title", "body", "source"))
                    if len(items) < 2:
                        errors.append(f"{section_path}.events requires at least two entries")
                elif signature == "decision_tree":
                    items = validate_items(errors, section.get("branches"), f"{section_path}.branches", ("question", "reasoning", "source"))
                    if len(items) < 2:
                        errors.append(f"{section_path}.branches requires at least two entries")
                elif signature == "questions":
                    items = validate_items(errors, section.get("questions"), f"{section_path}.questions", ("title", "hint", "source"))
                    if len(items) < 2:
                        errors.append(f"{section_path}.questions requires at least two entries")
                elif signature == "story_card":
                    items = validate_items(errors, section.get("stories"), f"{section_path}.stories", ("label", "title", "body", "insight", "source"))
                    if not items:
                        errors.append(f"{section_path}.stories requires at least one entry")
                elif signature == "before_after":
                    for side in ("before", "after"):
                        item = section.get(side)
                        if not isinstance(item, dict):
                            errors.append(f"{section_path}.{side} must be an object")
                        else:
                            reject_unknown(errors, item, {"label", "title", "body", "source"}, f"{section_path}.{side}")
                            for field in ("label", "title", "body", "source"):
                                require_text(errors, item, field, f"{section_path}.{side}")
                elif signature == "accordion":
                    items = validate_items(errors, section.get("items"), f"{section_path}.items", ("title", "body", "source"))
                    if len(items) < 2:
                        errors.append(f"{section_path}.items requires at least two entries")
                elif signature == "quote_card":
                    item = section.get("quote")
                    if not isinstance(item, dict):
                        errors.append(f"{section_path}.quote must be an object")
                    else:
                        reject_unknown(errors, item, {"text", "attribution", "source"}, f"{section_path}.quote")
                        for field in ("text", "attribution", "source"):
                            require_text(errors, item, field, f"{section_path}.quote")
            if meta.get("sourceType") == "book":
                validate_book_sources_recursively(errors, sections, "sections")
            elif meta.get("sourceType") in {"slides", "document", "web", "text", "mixed"}:
                validate_sources_recursively(errors, sections, meta.get("sourceType"), "sections")

    validate_extensions(data, errors)
    if 'methodology' in data:
        from methodology import validate as validate_methodology
        try:
            validate_methodology(data['methodology'], data)
            if meta.get('sourceType') == 'book':
                validate_book_sources_recursively(errors, data['methodology'], 'methodology')
            else:
                validate_sources_recursively(errors, data['methodology'], meta.get('sourceType'), 'methodology')
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(str(exc))
    for unit in data.get('contentUnits', []):
        if 'sourceDetails' in unit:
            details = unit['sourceDetails']
            if not isinstance(details, dict):
                errors.append('sourceDetails must be an object')
                continue
            reject_unknown(errors, details, {'core','frameworks','takeaways','conclusions'}, 'sourceDetails')
            if 'core' in details:
                require_text(errors, details, 'core', 'sourceDetails')
            for key in ('frameworks','takeaways'):
                if key in details:
                    require_text_list(errors, details, key, 'sourceDetails')
                    if len(details[key]) != len(unit[key]): errors.append('sourceDetails.' + key + ' count mismatch')
            if 'conclusions' in details:
                if not isinstance(details['conclusions'], list) or len(details['conclusions']) != len(unit['conclusions']):
                    errors.append('sourceDetails.conclusions count mismatch')
                else:
                    for detail, conclusion in zip(details['conclusions'], unit['conclusions']):
                        if not isinstance(detail, dict):
                            errors.append('sourceDetails conclusion must be an object'); continue
                        reject_unknown(errors, detail, {'summary','points'}, 'sourceDetails conclusion')
                        require_text(errors, detail, 'summary', 'sourceDetails conclusion')
                        require_text_list(errors, detail, 'points', 'sourceDetails conclusion')
                        if len(detail.get('points', [])) != len(conclusion['points']): errors.append('sourceDetails conclusion point count mismatch')
            def check_detail(v):
                if isinstance(v, str):
                    if meta.get('sourceType') == 'book':
                        validate_book_source(errors, v, 'sourceDetails')
                    else:
                        validate_source_for_type(errors, v, 'sourceDetails', meta.get('sourceType'))
                elif isinstance(v, list):
                    for x in v: check_detail(x)
                elif isinstance(v, dict):
                    for x in v.values(): check_detail(x)
            check_detail(details)
    if isinstance(data.get("relationships"), list):
        if meta.get("sourceType") == "book":
            validate_book_sources_recursively(errors, data["relationships"], "relationships")
        else:
            validate_sources_recursively(errors, data["relationships"], meta.get("sourceType"), "relationships")
    if errors:
        raise ValueError("Content validation failed:\n- " + "\n- ".join(errors))
    validate_labels(data, errors)
    if errors:
        raise ValueError("Source label validation failed: " + "; ".join(errors))
    validate_binding(data)


def render_hero(hero: dict) -> str:
    return f"""<section class="hero" aria-labelledby="pageTitle"><div class="hero-stamp" aria-hidden="true"><span>LEARNING</span><strong>01</strong><span>STUDIO</span></div><div class="hero-copy"><p class="eyebrow">{esc(hero['eyebrow'])}</p><h1 id="pageTitle">{esc(hero['title'])}</h1><p class="lede">{esc(hero['lede'])}</p></div><aside class="thesis"><span class="thesis-index">CORE / 01</span><strong>Central thesis</strong><span>{esc(hero['thesis'])}</span></aside></section>"""


def render_card_source(item: dict) -> str:
    return f'<p class="card-source">{esc(display_source(item.get("source", "")))}</p>' + original_disclosure(item['source']) if item.get('source') else ''


def render_learning_depth_banner(meta: dict) -> str:
    if meta['learningDepth'] == 'quick':
        return '<section class="depth-banner depth-quick" aria-label="Learning depth"><div><strong>Quick overview mode</strong><span>A focused overview, not exhaustive coverage. Explore main ideas, essential terms and key limits. Use Ask AI to explain this unit for more detail. See the coverage notes for unverified ranges.</span></div><button id="upgradeDepthCopy" type="button">Switch to systematic study</button></section>'
    return '<section class="depth-banner depth-systematic" aria-label="Learning depth"><div><strong>Systematic study mode</strong><span>Preserve the frameworks, terms, arguments, cases, rules and assessment topics supported by the material as fully as possible.</span></div></section>'


def render_frameworks(items: list[dict]) -> str:
    cards = []
    for index, item in enumerate(ordered_frameworks(items), 1):
        number = item.get('sourceOrder')
        if type(number) is not int or number < 1:  # Legacy 4.2 pages may omit sourceOrder.
            number = index
        cards.append(f'''<article class="note" data-framework-number="{number:02d}"{source_attr(item)}><h3>{esc(item['name'])}</h3><p>{esc(item['oneLine'])}</p><p class="when">{esc(framework_condition(item['when']))}</p>{render_card_source(item)}{deep_button(item['name'], item['source'])}</article>''')
    return '<h2 class="section-title">Understand the structure of the material</h2><p class="section-lead">These frameworks connect the key ideas behind the content units, glossary and action rules.</p><div class="grid">' + ''.join(cards) + '</div>'


def render_unit_contents(unit: dict) -> str:
    frameworks = ''.join((f'<li>{esc(item)}</li>' for item in unit.get('frameworks', [])))
    takeaways = ''.join((f'<li>{esc(item)}</li>' for item in unit.get('takeaways', [])))
    conclusions = []
    for item in unit.get('conclusions', []):
        points = ''.join((f'<li>{esc(point)}</li>' for point in item.get('points', [])))
        conclusions.append(f'''<details class="chapter-conclusion"{source_attr(item)}><summary><span class="conclusion-title">{esc(item['title'])}</span><span class="conclusion-summary">{esc(item['summary'])}</span></summary><div class="conclusion-body"><ul>{points}</ul>{deep_button(item['title'], item['source'])}</div></details>''')
    return f"""<div class="ch-view-label">{esc(unit['label'])} · {esc(unit['title'])}</div><p class="ch-core"><strong>Core idea: </strong>{esc(unit['core'])}</p><div class="ch-block"><h4>Key frameworks</h4><ul>{frameworks}</ul></div><div class="ch-block"><h4>Action points</h4><ul>{takeaways}</ul></div><div class="ch-conclusions"><h4>Expand conclusions to explore further</h4>""" + ''.join(conclusions) + f'''</div><button class="ch-send" type="button" data-ch-send="{esc(unit['id'])}" data-tooltip="Copy the core content, key frameworks and citations. Paste into your material conversation for an in-depth explanation based on the source." aria-label="Ask AI to explain this unit: copy a prompt into your material conversation">Ask AI to explain this unit</button>'''


def render_units(units: list[dict]) -> str:
    nav = ''.join((f'''<button class="ch-nav-btn{(' active' if index == 0 else '')}" data-ch="{esc(item['id'])}">{esc(item['label'])}</button>''' for index, item in enumerate(units)))
    first = units[0]
    return f'''<h2 class="section-title">Learn through the material, unit by unit</h2><p class="section-lead">Units follow the original material: chapters, slide groups or document sections. Start with the core idea, then expand the conclusions.</p><div class="ch-explorer"><div class="ch-nav" aria-label="Content unit navigation">{nav}</div><article class="ch-view" id="chView"{source_attr(first)}>{render_unit_contents(first)}</article></div>'''


def render_glossary(items: list[dict], units: list[dict]) -> str:
    unit_labels = {item['id']: f"{item['label']}·{item['title']}" for item in units}
    cards = []
    for item in ordered_glossary(items):
        full_name = item.get('fullName', '')
        full_name_html = f'<span class="term-full-name">{esc(full_name)}</span>' if full_name else ''
        related = ', '.join(item.get('related', []))
        unit_text = ', '.join((unit_labels.get(unit_id, unit_id) for unit_id in item.get('units', [])))
        cards.append(f"""<details class="term-item" data-term-entry{source_attr(item)}><summary><span class="term-heading"><span class="term-name">{esc(item['term'])}</span>{full_name_html}</span><span class="term-category">{esc(english_enum(item['category']))}</span></summary><div class="term-body"><p><strong>Definition: </strong>{esc(item['definition'])}</p><p><strong>In the material: </strong>{esc(item['context'])}</p><p><strong>Related terms: </strong>{esc(related)}</p><p><strong>Related units: </strong>{esc(unit_text)}</p>{deep_button(item['term'], item['source'])}</div></details>""")
    return f"""<h2 class="section-title">Explore the terminology</h2><p class="section-lead">Total: {len(items)} terms covering abbreviations, concepts, methods, roles and tools. Search or expand each entry for its definition and use in the material.</p><div class="glossary-toolbar"><label class="sr-only" for="glossarySearch">Search glossary</label><input id="glossarySearch" class="glossary-search" type="search" placeholder="Search terms, abbreviations or explanations..." autocomplete="off"><span class="glossary-count" id="glossaryCount" aria-live="polite">Showing {len(items)} / {len(items)}</span></div><div class="glossary-list" id="glossaryList">""" + ''.join(cards) + '</div><p class="glossary-empty" id="glossaryEmpty" hidden>No matching terms. Try another keyword.</p><button class="term-ask-fab" id="termAskFab" type="button" data-deep-dive data-concept="Glossary" data-source-ref="Material glossary" aria-label="Paste an unfamiliar term to ask AI" title="Ask AI about a term">?</button>'


def rule_condition_title(value: str) -> str:
    return rule_condition(value)


def render_rules(items: list[dict]) -> str:
    if not items:
        return '<h2 class="section-title">Action rules</h2><p class="section-lead">No supported action rules were identified in this overview; no extra advice is invented.</p>'
    rules = []
    for item in items:
        title = rule_condition_title(item['when'])
        rules.append(f'''<li class="rule-item"{source_attr(item)}><strong>{esc(title)}</strong> → {esc(item['do'])} <em> ({esc(item['because'])})</em>{deep_button(title, item['source'])}</li>''')
    return f"""<h2 class="section-title">Turn methods into practical actions</h2><p class="section-lead">Total: {len(items)} rules covering decisions and actions in the material. Each states a condition, action and reason.</p><div class="content-stream"><ul class="rules">""" + ''.join(rules) + '</ul></div>'


def render_assessment(assessment: dict, units: list[dict]) -> str:
    options = ''.join((f'''<option value="{esc(item['id'])}">{esc(item['label'])} · {esc(item['title'])}</option>''' for item in units))
    focus_count = len(assessment.get('focusAreas', []))
    return f"""<h2 class="section-title">Build a quiz for your learning goals</h2><p class="section-lead">This page contains {focus_count} assessment topics, rather than a fixed list of questions. Choose a scope and requirements, then paste the copied prompt into your material conversation for a quiz with feedback and adaptive difficulty.</p><div class="assessment-shell"><div class="assessment-steps" aria-label="Quiz steps"><div><strong>1</strong><span>Choose scope and difficulty</span></div><div><strong>2</strong><span>Paste the prompt into your conversation</span></div><div><strong>3</strong><span>Import mistakes after the quiz</span></div></div><fieldset class="assessment-scope"><legend>Quiz scope</legend><label><input type="radio" name="assessmentScope" value="all" checked><span>All content</span><small>Cover the entire material</small></label><label><input type="radio" name="assessmentScope" value="unit"><span>Selected unit</span><small>Choose a content unit</small></label><label><input type="radio" name="assessmentScope" value="custom"><span>Custom requirements</span><small>Focus on your goals</small></label></fieldset><div class="assessment-field" id="assessmentUnitWrap" hidden><label for="assessmentUnit">Choose a chapter or unit</label><select id="assessmentUnit">{options}</select></div><div class="assessment-field" id="assessmentCustomWrap" hidden><label for="assessmentCustom">Tell AI what to focus on</label><textarea id="assessmentCustom" placeholder="For example: focus on chapter 3, with more application and fewer recall questions, or practice confusing concepts."></textarea></div><div class="assessment-settings"><label for="assessmentCount">Question count<select id="assessmentCount"><option value="5">5 questions</option><option value="8" selected>8 questions</option><option value="10">10 questions</option><option value="15">15 questions</option></select></label><label for="assessmentDifficulty">Difficulty<select id="assessmentDifficulty"><option value="Basic">Basic</option><option value="Intermediate">Intermediate</option><option value="Challenging">Challenging</option><option value="Adaptive" selected>Adaptive</option></select></label><label for="assessmentAbility">Ability focus<select id="assessmentAbility"><option value="Mixed: recall, explanation, application and transfer" selected>Mixed abilities</option><option value="Recall and concept distinctions">Recall and distinctions</option><option value="Explain mechanisms and causal relationships">Understanding and explanation</option><option value="Application and case analysis">Application</option><option value="Transfer to new contexts">Transfer</option></select></label></div><button class="assessment-copy" id="assessmentCopy" type="button">Generate and copy quiz prompt</button><details class="assessment-preview"><summary>View or manually copy the prompt</summary><textarea id="assessmentPromptPreview" readonly aria-label="Generated quiz prompt"></textarea></details><p class="assessment-boundary">If your conversation cannot access the material, the prompt asks you to provide it first. Basic quizzes require file-reading and structured-output capabilities; complex material benefits from strong reasoning and a long context window.</p></div><section class="mistake-book" aria-labelledby="mistakeBookTitle"><div class="mistake-book-heading"><div><p class="section-kicker">Review after the quiz</p><h2 id="mistakeBookTitle">My mistakes</h2></div><span id="mistakeCount">0 mistakes</span></div><p class="mistake-book-lead">After the quiz, paste the AI-generated mistake record below. Records stay in this browser; back up JSON before changing devices.</p><div class="mistake-import-box"><label for="mistakeImportText">Paste the AI quiz summary or mistake JSON</label><textarea id="mistakeImportText" placeholder="Paste the full quiz summary. This page will locate the KLA_MISTAKES_JSON markers."></textarea><button id="mistakeImportPaste" type="button">Import pasted content</button></div><div class="mistake-toolbar"><input id="mistakeSearch" type="search" placeholder="Search questions, topics or units..." aria-label="Search mistakes"><select id="mistakeStatusFilter" aria-label="Filter by mastery status"><option value="All">All statuses</option><option value="Not mastered">Not mastered</option><option value="Reviewing">Reviewing</option><option value="Mastered">Mastered</option></select><button id="mistakeRetryVisible" type="button">Copy retry prompt for filtered mistakes</button><button id="mistakeExportJson" type="button">Back up JSON</button><label class="mistake-file-import">Import JSON<input id="mistakeImportFile" type="file" accept="application/json,.json" hidden></label></div><p class="mistake-storage" id="mistakeStorageStatus">Saved in this browser. Back up JSON before changing devices.</p><div class="mistake-list" id="mistakeList"><div class="mistake-empty"><strong>No mistakes yet</strong><span>After an AI quiz, paste the mistake record above.</span></div></div></section>"""


def render_personal_notes() -> str:
    return '<h2 class="section-title">Build your own learning notes</h2><p class="section-lead">Select the star on any content card to save its content and source. Search, expand, edit or delete notes here. Notes stay in this browser; export JSON for backup or transfer.</p><div class="notes-guide" aria-label="Note-taking steps"><div><strong>1</strong><span>Select the star beside content</span></div><div><strong>2</strong><span>Save content instantly</span></div><div><strong>3</strong><span>Return to edit and review</span></div></div><div class="notes-toolbar"><label class="sr-only" for="noteSearch">Search notes</label><input id="noteSearch" class="note-search" type="search" placeholder="Search titles, tags, insights or actions..." autocomplete="off"><button id="freeNoteBtn" class="note-tool primary" type="button">Add a free note</button><button id="exportNotesMd" class="note-tool" type="button">Export Markdown</button><button id="exportNotesJson" class="note-tool" type="button">Back up JSON</button><label class="note-tool note-import">Import JSON<input id="noteImportInput" type="file" accept="application/json,.json" hidden></label></div><div class="notes-meta"><span id="noteCount" aria-live="polite">0 notes</span><span id="notesStorageStatus">Saved in this browser. Back up JSON before changing devices.</span></div><div class="notes-list" id="notesList" aria-live="polite"><div class="notes-empty" id="notesEmpty"><strong>No notes yet</strong><span>Select the star on a content card to save a note.</span></div></div>'


def render_notes(items: list[dict]) -> str:
    cards = []
    for item in items:
        title = item.get('title', 'Key point')
        cards.append(f'''<article class="note"{source_attr(item)}><h3>{esc(title)}</h3><p>{esc(item.get('body'))}</p>{render_card_source(item)}{deep_button(title, item.get('source', ''))}</article>''')
    return '<div class="grid">' + ''.join(cards) + '</div>' if cards else ''


def render_signature(section: dict) -> str:
    signature = section.get('signature')
    if signature == 'causal_chain':
        chain = section.get('chain', [])
        buttons = ''.join((f'''<button class="chain-step{(' active' if index == 0 else '')}" data-section-id="{esc(section['id'])}" data-step-id="{esc(item.get('id'))}">{esc(item.get('label'))}</button>''' for index, item in enumerate(chain)))
        first = chain[0] if chain else {'body': '', 'source': ''}
        return f'''<div class="chain">{buttons}</div><div class="explain section-explain" data-section-explain="{esc(section['id'])}"{source_attr(first)}>{esc(first.get('body'))}{deep_button(first.get('label', 'Causal chain'), first.get('source', ''))}</div>'''
    if signature == 'type_selector':
        options = section.get('options', [])
        buttons = ''.join((f'''<button class="city-btn{(' active' if index == 0 else '')}" data-section-id="{esc(section['id'])}" data-option-id="{esc(item.get('id'))}">{esc(item.get('label'))}</button>''' for index, item in enumerate(options)))
        first = options[0] if options else {}
        return f'''<div class="split"><div class="city-buttons">{buttons}</div><article class="result" data-section-result="{esc(section['id'])}"{source_attr(first)}><h3>{esc(first.get('title'))}</h3><p>{esc(first.get('body'))}</p><p><strong>Focus: </strong>{esc(first.get('watch'))}</p>{deep_button(first.get('title', 'Type analysis'), first.get('source', ''))}</article></div>'''
    if signature == 'matrix':
        dimensions = section.get('dimensions', [])
        rows = section.get('rows', [])
        head = ''.join((f'<th>{esc(item)}</th>' for item in dimensions))
        body = ''.join((f'''<tr><td class="matrix-option"{source_attr(row)}>{esc(row.get('option'))}{deep_button(row.get('option', 'Matrix option'), row.get('source', ''))}</td>''' + ''.join((f'<td>{esc(score)}</td>' for score in row.get('scores', []))) + '</tr>' for row in rows))
        return f"""<div class="table-wrap"><table class="matrix"><thead><tr><th>Option</th>{head}</tr></thead><tbody>{body}</tbody></table></div>"""
    if signature == 'timeline':
        return '<div class="timeline">' + ''.join((f'''<article class="timeline-item"{source_attr(item)}><div class="time">{esc(item.get('time'))}</div><h3>{esc(item.get('title'))}</h3><p>{esc(item.get('body'))}</p>{deep_button(item.get('title', 'Timeline point'), item.get('source', ''))}</article>''' for item in section.get('events', []))) + '</div>'
    if signature in {'decision_tree', 'accordion'}:
        items = section.get('branches', section.get('items', []))
        return '<div class="accordion">' + ''.join((f'''<details class="acc-item"{source_attr(item)}><summary>{esc(item.get('question', item.get('title')))}</summary><div class="acc-body">{esc(item.get('reasoning', item.get('body')))}{deep_button(item.get('question', item.get('title', 'Structured argument')), item.get('source', ''))}</div></details>''' for item in items)) + '</div>'
    if signature == 'questions':
        return '<div class="questions">' + ''.join((f'''<article class="question"{source_attr(item)}><div><h3>{esc(item.get('title'))}</h3><p>{esc(item.get('hint'))}</p></div>{deep_button(item.get('title', 'Self-check question'), item.get('source', ''))}</article>''' for item in section.get('questions', []))) + '</div>'
    if signature == 'story_card':
        return ''.join((f'''<article class="story"{source_attr(item)}><div class="story-label">{esc(item.get('label'))}</div><h3>{esc(item.get('title'))}</h3><p>{esc(item.get('body'))}</p><div class="story-insight">{esc(item.get('insight'))}</div>{deep_button(item.get('title', 'Case'), item.get('source', ''))}</article>''' for item in section.get('stories', [])))
    if signature == 'before_after':
        before = section.get('before', {})
        after = section.get('after', {})
        return f'''<div class="before-after"><article class="ba-col before"{source_attr(before)}><div class="ba-label">{esc(before.get('label', 'Before'))}</div><h3>{esc(before.get('title'))}</h3><p>{esc(before.get('body'))}</p>{deep_button(before.get('title', 'Before'), before.get('source', ''))}</article><article class="ba-col after"{source_attr(after)}><div class="ba-label">{esc(after.get('label', 'After'))}</div><h3>{esc(after.get('title'))}</h3><p>{esc(after.get('body'))}</p>{deep_button(after.get('title', 'After'), after.get('source', ''))}</article></div>'''
    if signature == 'quote_card':
        quote = section.get('quote', {})
        return f'''<figure class="quote"{source_attr(quote)}><blockquote>{esc(quote.get('text'))}</blockquote><figcaption class="q-source">{esc(quote.get('attribution'))}</figcaption>{deep_button('Original quotation', quote.get('source', ''))}</figure>'''
    return ''


def render_sections(sections: list[dict]) -> list[tuple[str, str, str]]:
    output = []
    for section in ordered_sections(sections):
        body = f"""<h2 class="section-title">{esc(section['title'])}</h2><p class="section-lead">{esc(section['lead'])}</p>""" + render_notes(section.get('notes', [])) + render_signature(section)
        output.append((section['id'], section['label'], body))
    return output


def overview_modules(data: dict) -> list[tuple[str, str, str]]:
    return [('frameworks', 'Core frameworks', render_frameworks(data['frameworks'])), ('content', 'Guided content', render_units(data['contentUnits'])), ('glossary', 'Glossary', render_glossary(data['glossary'], data['contentUnits'])), ('rules', 'Action rules', render_rules(data['decisionRules'])), ('practice', 'Self-check', render_assessment(data['assessment'], data['contentUnits']))]


def md_cell(value: object) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", "<br>")


def markdown_signature(section: dict) -> list[str]:
    signature = section['signature']
    lines: list[str] = []
    if signature == 'causal_chain':
        for index, item in enumerate(section['chain'], start=1):
            lines.extend([f"### {index}. {item['label']}", '', item['body'], f"Source: {display_source(item['source'])}", ''])
    elif signature == 'type_selector':
        for item in section['options']:
            lines.extend([f"### {item['label']} · {item['title']}", '', item['body'], '', f"Decision focus: {item['watch']}", f"Source: {display_source(item['source'])}", ''])
    elif signature == 'matrix':
        headers = ['Option', *section['dimensions'], 'Source']
        lines.extend(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |'])
        for item in section['rows']:
            cells = [item['option'], *item['scores'], display_source(item['source'])]
            lines.append('| ' + ' | '.join((md_cell(value) for value in cells)) + ' |')
        lines.append('')
    elif signature == 'timeline':
        for item in section['events']:
            lines.extend([f"### {item['time']} · {item['title']}", '', item['body'], f"Source: {display_source(item['source'])}", ''])
    elif signature == 'decision_tree':
        for item in section['branches']:
            lines.extend([f"### {item['question']}", '', item['reasoning'], f"Source: {display_source(item['source'])}", ''])
    elif signature == 'questions':
        for item in section['questions']:
            lines.extend([f"### {item['title']}", '', item['hint'], f"Source: {display_source(item['source'])}", ''])
    elif signature == 'story_card':
        for item in section['stories']:
            lines.extend([f"### {item['label']} · {item['title']}", '', item['body'], '', f"Case insight: {item['insight']}", f"Source: {display_source(item['source'])}", ''])
    elif signature == 'before_after':
        for item in (section['before'], section['after']):
            lines.extend([f"### {item['label']} · {item['title']}", '', item['body'], f"Source: {display_source(item['source'])}", ''])
    elif signature == 'accordion':
        for item in section['items']:
            lines.extend([f"### {item['title']}", '', item['body'], f"Source: {display_source(item['source'])}", ''])
    elif signature == 'quote_card':
        item = section['quote']
        quoted = '\n> '.join(item['text'].splitlines())
        lines.extend([f'> {quoted}', '', f"— {item['attribution']}", f"Source: {display_source(item['source'])}", ''])
    return lines


def component_styles(tab_count: int) -> str:
    return f"""
    .tabs {{ grid-template-columns: repeat({max(1, min(tab_count, 6))}, minmax(0, 1fr)); }}
    .ch-explorer {{ display:grid; grid-template-columns:190px minmax(0,1fr); gap:18px; margin:20px 0; align-items:start; }}
    .ch-nav {{ display:grid; gap:8px; align-content:start; position:sticky; top:92px; }}
    .ch-nav-btn {{ min-height:48px; padding:12px 14px; border:1px solid var(--line); border-radius:12px; background:var(--surface); color:var(--ink); cursor:pointer; font:800 14px/1.3 var(--font-display); text-align:left; transition:transform .18s ease,background .18s ease,border-color .18s ease; }}
    .ch-nav-btn:hover {{ transform:translateX(3px); border-color:var(--blue); }}
    .ch-nav-btn.active {{ color:var(--white); background:var(--ink); border-color:var(--ink); }}
    .ch-view {{ position:relative; min-height:320px; padding:26px; border:1px solid var(--line); border-radius:20px; background:var(--surface-strong); box-shadow:var(--card-shadow); }}
    .ch-view-label {{ margin-bottom:10px; color:var(--gold); font:700 14px/1.3 var(--font-display); }}
    .ch-view h4 {{ margin:16px 0 8px; color:var(--blue); }}
    .ch-view ul {{ padding-left:20px; line-height:1.75; }}
    .ch-conclusions {{ margin-top:22px; }}
    .chapter-conclusion {{ position:relative; margin:10px 0; border:1px solid var(--line); border-radius:14px; background:var(--surface); overflow:visible; }}
    .chapter-conclusion summary {{ display:grid; gap:5px; min-height:58px; padding:15px 48px 15px 17px; cursor:pointer; list-style:none; }}
    .chapter-conclusion summary::-webkit-details-marker {{ display:none; }}
    .chapter-conclusion summary::after {{ content:"+"; position:absolute; top:18px; right:18px; color:var(--gold); font:900 22px/1 var(--font-display); }}
    .chapter-conclusion[open] summary::after {{ content:"−"; }}
    .conclusion-title {{ color:var(--ink); font:850 17px/1.3 var(--font-display); }}
    .conclusion-summary {{ color:var(--muted); font:14px/1.55 var(--font-display); }}
    .conclusion-body {{ position:relative; padding:0 20px 18px; border-top:1px solid var(--line); }}
    .conclusion-body ul {{ margin:14px 0 0; }}
    .ch-send {{ min-height:46px; margin-top:18px; padding:11px 18px; border:0; border-radius:12px; background:var(--blue); color:var(--white); cursor:pointer; font:700 14px/1.3 var(--font-display); }}
    .ch-send[data-tooltip] {{ position:relative; }}
    .ch-send[data-tooltip]::after {{ content:attr(data-tooltip); position:absolute; left:0; bottom:calc(100% + 10px); z-index:80; width:min(320px,calc(100vw - 48px)); padding:10px 12px; border:1px solid var(--line); border-radius:10px; background:var(--ink); color:var(--white); box-shadow:var(--card-shadow); opacity:0; visibility:hidden; transform:translateY(5px); pointer-events:none; text-align:left; white-space:normal; font:600 12px/1.55 var(--font-display); transition:opacity .16s ease,transform .16s ease,visibility .16s ease; }}
    .ch-send[data-tooltip]:hover::after,.ch-send[data-tooltip]:focus-visible::after {{ opacity:1; visibility:visible; transform:translateY(0); }}
    .glossary-toolbar {{ display:flex; gap:12px; align-items:center; margin:18px 0 14px; }}
    .glossary-search {{ flex:1; min-width:0; min-height:48px; padding:12px 16px; border:1px solid var(--line); border-radius:14px; background:var(--surface-strong); color:var(--ink); box-shadow:var(--card-shadow); font:600 15px/1.4 var(--font-display); }}
    .glossary-search:focus {{ outline:3px solid var(--tint-blue); outline:3px solid color-mix(in srgb,var(--blue) 24%,transparent); border-color:var(--blue); }}
    .glossary-count {{ flex:none; color:var(--muted); font:700 13px/1.3 var(--font-display); }}
    .glossary-list {{ display:grid; gap:10px; }}
    #glossary.panel.active {{ padding-bottom:94px; }}
    .term-item {{ position:relative; border:1px solid var(--line); border-radius:16px; background:var(--surface); box-shadow:var(--card-shadow); overflow:visible; }}
    .term-item[hidden] {{ display:none; }}
    .term-item summary {{ display:flex; gap:14px; align-items:center; justify-content:space-between; min-height:62px; padding:14px 48px 14px 18px; cursor:pointer; list-style:none; }}
    .term-item summary::-webkit-details-marker {{ display:none; }}
    .term-item summary::after {{ content:"+"; position:absolute; top:20px; right:18px; color:var(--gold); font:900 22px/1 var(--font-display); }}
    .term-item[open] summary::after {{ content:"−"; }}
    .term-heading {{ display:grid; gap:3px; min-width:0; }}
    .term-name {{ color:var(--ink); font:850 17px/1.3 var(--font-display); overflow-wrap:anywhere; }}
    .term-zh-meaning {{ color:var(--blue); font:800 13px/1.4 var(--font-display); overflow-wrap:anywhere; }}
    .term-full-name {{ color:var(--muted); font:600 13px/1.4 var(--font-display); overflow-wrap:anywhere; }}
    .term-category {{ flex:none; padding:5px 9px; border-radius:999px; color:var(--blue); background:var(--tint-blue); font:800 11px/1.2 var(--font-display); }}
    .term-body {{ position:relative; padding:14px 50px 18px 20px; border-top:1px solid var(--line); }}
    .term-body p {{ margin:7px 0; color:var(--ink-soft-2); line-height:1.72; }}
    .glossary-empty {{ padding:28px 16px; border:1px dashed var(--line); border-radius:16px; color:var(--muted); text-align:center; }}
    .term-ask-fab {{ position:fixed; right:20px; bottom:20px; right:max(20px,env(safe-area-inset-right)); bottom:max(20px,env(safe-area-inset-bottom)); z-index:120; display:grid; place-items:center; width:58px; height:58px; border:1px solid var(--line); border:1px solid color-mix(in srgb,var(--white) 36%,transparent); border-radius:50%; background:linear-gradient(145deg,var(--blue),var(--ink)); color:var(--white); box-shadow:0 16px 38px rgba(20,28,45,.28); box-shadow:0 16px 38px color-mix(in srgb,var(--ink) 28%,transparent); cursor:pointer; font:900 24px/1 var(--font-display); transition:transform .2s ease,box-shadow .2s ease; }}
    .term-ask-fab:hover {{ transform:translateY(-3px) scale(1.03); box-shadow:0 20px 44px color-mix(in srgb,var(--ink) 34%,transparent); }}
    .notes-guide {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; margin:18px 0; }}
    .notes-guide div {{ display:flex; gap:10px; align-items:center; min-height:56px; padding:12px 14px; border:1px solid var(--line); border-radius:14px; background:var(--surface); }}
    .notes-guide strong {{ display:grid; place-items:center; flex:none; width:28px; height:28px; border-radius:50%; background:var(--ink); color:var(--white); font:800 13px/1 var(--font-display); }}
    .notes-guide span {{ color:var(--ink-soft-2); font:700 13px/1.4 var(--font-display); }}
    .notes-toolbar {{ display:flex; flex-wrap:wrap; gap:9px; align-items:center; margin:18px 0 10px; }}
    .note-search {{ flex:1 1 260px; min-width:0; min-height:46px; padding:11px 15px; border:1px solid var(--line); border-radius:13px; background:var(--surface-strong); color:var(--ink); font:600 14px/1.4 var(--font-display); }}
    .note-search:focus {{ outline:3px solid var(--tint-blue); border-color:var(--blue); }}
    .note-tool {{ display:inline-flex; align-items:center; justify-content:center; min-height:44px; padding:10px 13px; border:1px solid var(--line); border-radius:12px; background:var(--surface); color:var(--ink); cursor:pointer; font:750 12px/1.25 var(--font-display); }}
    .note-tool.primary {{ border-color:var(--blue); background:var(--blue); color:var(--white); }}
    .note-import {{ position:relative; }}
    .notes-meta {{ display:flex; gap:12px; justify-content:space-between; margin:10px 0 16px; color:var(--muted); font:650 12px/1.5 var(--font-display); }}
    .notes-list {{ display:grid; gap:11px; min-height:120px; }}
    .notes-empty {{ display:grid; gap:7px; place-items:center; padding:36px 20px; border:1px dashed var(--line); border-radius:18px; color:var(--muted); text-align:center; }}
    .notes-empty strong {{ color:var(--ink); font:850 18px/1.3 var(--font-display); }}
    .personal-note-card {{ border:1px solid var(--line); border-radius:16px; background:var(--surface); box-shadow:var(--card-shadow); overflow:hidden; }}
    .personal-note-card[hidden] {{ display:none; }}
    .personal-note-card summary {{ display:grid; gap:7px; min-height:64px; padding:15px 48px 15px 18px; cursor:pointer; list-style:none; position:relative; }}
    .personal-note-card summary::-webkit-details-marker {{ display:none; }}
    .personal-note-card summary::after {{ content:"+"; position:absolute; top:21px; right:18px; color:var(--gold); font:900 22px/1 var(--font-display); }}
    .personal-note-card[open] summary::after {{ content:"−"; }}
    .personal-note-title {{ color:var(--ink); font:850 17px/1.35 var(--font-display); }}
    .personal-note-meta {{ display:flex; flex-wrap:wrap; gap:7px; align-items:center; color:var(--muted); font:650 11px/1.35 var(--font-display); }}
    .personal-note-tag {{ padding:4px 8px; border-radius:999px; background:var(--tint-blue); color:var(--blue); }}
    .personal-note-body {{ display:grid; gap:10px; padding:16px 18px 18px; border-top:1px solid var(--line); }}
    .personal-note-section {{ margin:0; color:var(--ink-soft-2); line-height:1.72; white-space:pre-wrap; overflow-wrap:anywhere; }}
    .personal-note-source {{ color:var(--muted); font:650 11px/1.45 var(--font-display); }}
    .personal-note-actions {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:4px; }}
    .personal-note-actions button {{ min-height:38px; padding:8px 11px; border:1px solid var(--line); border-radius:10px; background:var(--surface-strong); color:var(--ink); cursor:pointer; font:700 12px/1.2 var(--font-display); }}
    .personal-note-actions .note-delete {{ color:var(--red); }}
    .note-capture-btn {{ position:absolute; right:42px; bottom:8px; z-index:4; display:grid; place-items:center; width:28px; height:28px; padding:0; border:1px solid var(--line); border-radius:50%; background:var(--white); color:var(--muted); cursor:pointer; font:800 15px/1 var(--font-display); opacity:0; transition:opacity .2s,transform .2s,background .2s; }}
    [data-note-ready]:hover > .note-capture-btn {{ opacity:.72; }}
    .note-capture-btn:hover {{ opacity:1 !important; transform:translateY(-1px); background:var(--gold); color:var(--white); border-color:var(--gold); }}
    .note-capture-btn.saved {{ opacity:.92; background:var(--green); color:var(--white); border-color:var(--green); }}
    .note-overlay {{ display:none; position:fixed; inset:0; z-index:220; padding:18px; background:rgba(17,24,39,.48); backdrop-filter:blur(4px); align-items:center; justify-content:center; }}
    .note-overlay.active {{ display:flex; }}
    .note-popover {{ width:min(680px,100%); max-height:min(90vh,820px); overflow-y:auto; padding:24px; border:1px solid var(--line); border-radius:22px; background:var(--surface-strong); color:var(--ink); box-shadow:0 28px 90px rgba(12,20,34,.32); }}
    .note-dialog-title {{ margin:0 0 7px; font:900 24px/1.25 var(--font-display); }}
    .note-dialog-context {{ margin:0 0 14px; color:var(--muted); line-height:1.6; }}
    .note-source-preview {{ max-height:112px; overflow:auto; margin:12px 0; padding:12px 14px; border:1px solid var(--line); border-radius:12px; background:var(--surface); color:var(--ink-soft-2); font:13px/1.58 var(--font-display); white-space:pre-wrap; }}
    .note-popover label {{ display:block; margin:13px 0 6px; color:var(--ink); font:800 13px/1.3 var(--font-display); }}
    .note-popover input,.note-popover textarea {{ width:100%; padding:12px 14px; border:1px solid var(--line); border-radius:12px; background:var(--surface); color:var(--ink); font:14px/1.6 var(--font-body); }}
    .note-popover textarea {{ min-height:92px; resize:vertical; }}
    #noteInsightInput,#noteActionInput,#notePersonalInput {{ min-height:72px; }}
    .note-dialog-actions {{ display:flex; flex-wrap:wrap; gap:9px; margin-top:16px; }}
    .note-dialog-actions button {{ min-height:44px; padding:10px 14px; border:1px solid var(--line); border-radius:11px; background:var(--surface); color:var(--ink); cursor:pointer; font:750 13px/1.25 var(--font-display); }}
    .note-dialog-actions .note-save {{ border-color:var(--blue); background:var(--blue); color:var(--white); }}
    .rules li {{ position:relative; }}
    .content-stream {{ height:auto; max-height:none; overflow:visible; touch-action:pan-y; }}
    .assessment-shell {{ margin-top:20px; padding:24px; border:1px solid var(--line); border-radius:22px; background:var(--surface-strong); box-shadow:var(--card-shadow); }}
    .assessment-steps {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; margin-bottom:22px; }}
    .assessment-steps div {{ display:flex; gap:10px; align-items:center; padding:12px 14px; border:1px solid var(--line); border-radius:14px; background:var(--surface); }}
    .assessment-steps strong {{ display:grid; place-items:center; flex:none; width:28px; height:28px; border-radius:50%; color:var(--white); background:var(--ink); font:800 13px/1 var(--font-display); }}
    .assessment-steps span {{ color:var(--ink-soft-2); font:750 13px/1.45 var(--font-display); }}
    .assessment-scope {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; margin:0 0 16px; padding:0; border:0; }}
    .assessment-scope legend {{ width:100%; margin-bottom:10px; color:var(--ink); font:850 14px/1.4 var(--font-display); }}
    .assessment-scope label {{ position:relative; display:grid; gap:4px; min-height:86px; padding:15px 15px 15px 44px; border:1px solid var(--line); border-radius:15px; background:var(--surface); cursor:pointer; }}
    .assessment-scope input {{ position:absolute; top:18px; left:16px; width:17px; height:17px; accent-color:var(--blue); }}
    .assessment-scope span {{ font:850 15px/1.35 var(--font-display); }}
    .assessment-scope small {{ color:var(--muted); font:12px/1.45 var(--font-display); }}
    .assessment-field {{ display:grid; gap:7px; margin:14px 0; }}
    .assessment-field label,.assessment-settings label,.mistake-import-box label {{ color:var(--ink); font:800 13px/1.4 var(--font-display); }}
    .assessment-field select,.assessment-field textarea,.assessment-settings select,.assessment-preview textarea,.mistake-import-box textarea,.mistake-toolbar input,.mistake-toolbar select {{ width:100%; min-height:46px; padding:10px 12px; border:1px solid var(--line); border-radius:12px; color:var(--ink); background:var(--surface); font:14px/1.55 var(--font-display); }}
    .assessment-field textarea {{ min-height:100px; resize:vertical; }}
    .assessment-settings {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; margin:15px 0; }}
    .assessment-settings label {{ display:grid; gap:7px; }}
    .assessment-copy {{ width:100%; min-height:50px; margin-top:4px; border:0; border-radius:14px; color:var(--white); background:var(--blue); cursor:pointer; font:850 15px/1.4 var(--font-display); }}
    .assessment-preview {{ margin-top:12px; border:1px solid var(--line); border-radius:13px; background:var(--surface); }}
    .assessment-preview summary {{ padding:12px 14px; cursor:pointer; font:800 13px/1.4 var(--font-display); }}
    .assessment-preview textarea {{ min-height:220px; margin:0 12px 12px; width:calc(100% - 24px); resize:vertical; }}
    .assessment-boundary {{ margin:12px 0 0; color:var(--muted); font:12px/1.6 var(--font-display); }}
    .mistake-book {{ margin-top:30px; padding-top:28px; border-top:1px solid var(--line); }}
    .mistake-book-heading {{ display:flex; align-items:flex-end; justify-content:space-between; gap:16px; }}
    .mistake-book-heading h2 {{ margin:2px 0 0; font:900 28px/1.2 var(--font-display); }}
    .section-kicker {{ margin:0; color:var(--gold); font:800 12px/1.3 var(--font-display); letter-spacing:.06em; }}
    .mistake-book-heading > span {{ padding:7px 11px; border-radius:999px; color:var(--blue); background:var(--tint-accent); font:800 12px/1 var(--font-display); }}
    .mistake-book-lead {{ color:var(--ink-soft-2); line-height:1.7; }}
    .mistake-import-box {{ display:grid; gap:8px; margin:18px 0; padding:18px; border:1px solid var(--line); border-radius:16px; background:var(--surface); }}
    .mistake-import-box textarea {{ min-height:120px; resize:vertical; }}
    .mistake-import-box button,.mistake-toolbar button,.mistake-file-import,.mistake-action {{ min-height:42px; padding:9px 13px; border:1px solid var(--line); border-radius:11px; color:var(--ink); background:var(--surface); cursor:pointer; font:780 12px/1.35 var(--font-display); }}
    .mistake-import-box button {{ border-color:var(--blue); color:var(--white); background:var(--blue); }}
    .mistake-toolbar {{ display:grid; grid-template-columns:minmax(180px,1.3fr) minmax(130px,.7fr) auto auto auto; gap:8px; align-items:center; }}
    .mistake-file-import {{ display:grid; place-items:center; }}
    .mistake-storage {{ margin:10px 0 14px; color:var(--muted); font:12px/1.5 var(--font-display); }}
    .mistake-list {{ display:grid; gap:10px; min-height:110px; }}
    .mistake-empty {{ display:grid; gap:6px; place-items:center; padding:30px 18px; border:1px dashed var(--line); border-radius:16px; color:var(--muted); text-align:center; }}
    .mistake-empty strong {{ color:var(--ink); font:850 17px/1.3 var(--font-display); }}
    .mistake-card {{ border:1px solid var(--line); border-radius:15px; background:var(--surface); overflow:hidden; }}
    .mistake-card summary {{ display:grid; gap:6px; padding:15px 16px; cursor:pointer; }}
    .mistake-question {{ color:var(--ink); font:850 15px/1.5 var(--font-display); }}
    .mistake-meta {{ display:flex; flex-wrap:wrap; gap:7px; color:var(--muted); font:12px/1.4 var(--font-display); }}
    .mistake-status {{ padding:3px 8px; border-radius:999px; color:var(--blue); background:var(--tint-accent); }}
    .mistake-body {{ display:grid; gap:10px; padding:0 16px 16px; color:var(--ink-soft-2); line-height:1.65; }}
    .mistake-body p {{ margin:0; }}
    .mistake-actions {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:4px; }}
    .mistake-action.delete {{ color:var(--red); }}
    .table-wrap {{ overflow-x:auto; }}
    @media (max-width:880px) {{ .tabs {{ grid-template-columns:repeat(2,1fr); }} .ch-explorer {{ grid-template-columns:1fr; }} .ch-nav {{ position:static; grid-template-columns:repeat(3,1fr); }} .assessment-scope,.assessment-settings {{ grid-template-columns:1fr; }} .mistake-toolbar {{ grid-template-columns:1fr 1fr; }} }}
    @media (hover:none) {{ .note-capture-btn {{ right:58px; width:44px; height:44px; opacity:.78; }} }}
    @media (max-width:520px) {{ .tabs {{ grid-template-columns:1fr; }} .ch-nav {{ grid-template-columns:repeat(2,1fr); }} .ch-view {{ padding:20px 16px; }} .chapter-conclusion summary {{ padding-left:14px; }} .glossary-toolbar {{ align-items:stretch; flex-direction:column; }} .glossary-count {{ align-self:flex-end; }} .term-item summary {{ align-items:flex-start; flex-direction:column; }} .term-category {{ margin-top:2px; }} .term-ask-fab {{ width:54px; height:54px; right:max(16px,env(safe-area-inset-right)); bottom:max(16px,env(safe-area-inset-bottom)); }} .assessment-shell {{ padding:18px 14px; }} .assessment-steps,.mistake-toolbar {{ grid-template-columns:1fr; }} .mistake-book-heading {{ align-items:flex-start; flex-direction:column; }} .notes-guide {{ grid-template-columns:1fr; }} .notes-toolbar {{ align-items:stretch; flex-direction:column; }} .note-search,.note-tool {{ width:100%; }} .notes-meta {{ align-items:flex-start; flex-direction:column; }} .note-overlay {{ align-items:flex-end; padding:0; }} .note-popover {{ max-height:92vh; padding:20px 16px calc(18px + env(safe-area-inset-bottom)); border-radius:22px 22px 0 0; }} }}
    """


@with_source_labels
def markdown_output(data: dict, modules: list[tuple[str, str, str]]) -> str:
    hero = data['hero']
    depth_label = 'Quick overview' if data['meta']['learningDepth'] == 'quick' else 'Systematic study'
    lines = [f"# {hero['title']}", '', f"**Learning depth:** {depth_label}", '', hero['lede'], '', f"**Central thesis:** {hero['thesis']}", '']
    if data['meta']['mode'] == 'overview':
        lines.extend(['## Core frameworks', ''])
        for item in ordered_frameworks(data['frameworks']):
            lines.extend([f"### {item['name']}", '', item['oneLine'], '', framework_condition(item['when']), f"Source: {display_source(item['source'])}", ''])
        lines.extend(['## Guided content', ''])
        for item in data['contentUnits']:
            lines.extend([f"### {item['label']} {item['title']}", '', item['core'], '', 'Key frameworks: ' + ', '.join(item.get('frameworks', [])), '', *[f'- {x}' for x in item.get('takeaways', [])], f"Source: {display_source(item['source'])}", ''])
            for conclusion in item.get('conclusions', []):
                lines.extend([f"#### {conclusion['title']}", '', conclusion['summary'], '', *[f'- {point}' for point in conclusion.get('points', [])], f"Source: {display_source(conclusion['source'])}", ''])
        lines.extend(['## Glossary', ''])
        glossary_unit_labels = {item['id']: f"{item['label']}·{item['title']}" for item in data['contentUnits']}
        for item in ordered_glossary(data['glossary']):
            full_name = f" · {item['fullName']}" if item.get('fullName') else ''
            unit_text = ', '.join((glossary_unit_labels.get(unit_id, unit_id) for unit_id in item.get('units', [])))
            lines.extend([f"### {item['term']}{full_name}", '', f"Category: {english_enum(item['category'])}", f"Definition: {item['definition']}", f"In the material: {item['context']}", f"Related terms: {', '.join(item.get('related', []))}", f"Related units: {unit_text}", f"Source: {display_source(item['source'])}", ''])
        lines.extend(['## Action rules', ''])
        for item in data['decisionRules']:
            lines.append(f"- {rule_condition_title(item['when'])} → {item['do']}; because {item['because']}. ({display_source(item['source'])})")
        lines.extend(['', '## Self-check', '', 'Choose a quiz scope in the HTML page and paste the prompt into your material conversation. AI asks one question at a time based on the knowledge base. Import the standard mistake record into the page after the quiz.', '', '### Assessment topics', ''])
        unit_labels = {item['id']: f"{item['label']}·{item['title']}" for item in data['contentUnits']}
        for item in data['assessment']['focusAreas']:
            lines.extend([f"- **{item['title']}** · {unit_labels.get(item['unitId'], item['unitId'])}| Abilities: {', '.join((english_enum(x) for x in item['abilities']))}| Source: {display_source(item['source'])}"])
        lines.extend(['', 'Mistakes are saved only in this browser. Export JSON backups regularly.', ''])
    else:
        for section in ordered_sections(data['sections']):
            lines.extend([f"## {section['title']}", '', section['lead'], ''])
            for item in section.get('notes', []):
                lines.extend([f"### {item.get('title', 'Key point')}", '', item.get('body', ''), f"Source: {display_source(item.get('source', ''))}", ''])
            lines.extend(markdown_signature(section))
    lines.extend(['## My notes', '', 'Personal notes stay in browser storage and are not written into this static Markdown file. Export them from the page as Markdown or JSON.', ''])
    footer = data.get('footer')
    if footer:
        lines.extend(['## Page notes', '', footer, ''])
    if data.get('sourceLabels'):
        lines.extend(['## Original source labels', '', 'Display translations are navigation aids; these are the original citation strings.', ''])
        for raw, label in data['sourceLabels'].items():
            lines.extend([label, '', '> ' + raw.replace('\n', '\n> '), ''])
    return '\n'.join(lines).rstrip() + '\n' + relations_markdown(data)


@with_source_labels
def render(data: dict, output: Path, markdown: Path | None) -> None:
    validate(data)
    skill_root = Path(__file__).resolve().parent.parent
    base = (skill_root / 'templates' / 'base.html').read_text(encoding='utf-8')
    base = base.replace('<script id="pageData"', '{{extensions_markup}}\n<script id="pageData"')
    themes = '\n\n'.join(((skill_root / 'templates' / 'themes' / f'{name}.css').read_text(encoding='utf-8') for name in THEMES))
    visual_style = (skill_root / 'templates' / 'visual-finish.css').read_text(encoding='utf-8')
    visual_style += '\n' + (skill_root / 'templates' / 'liquid-finish.css').read_text(encoding='utf-8')
    visual_style += '\n' + (skill_root / 'templates' / 'reader-layout.css').read_text(encoding='utf-8')
    for token, filename in (('__INK_BRUSH__', 'ink-brush.png'), ('__PAPER_GRAIN__', 'paper-grain.png')):
        asset = skill_root / 'assets' / 'visual' / filename
        visual_style = visual_style.replace(token, 'data:image/png;base64,' + base64.b64encode(asset.read_bytes()).decode('ascii'))
    mode = data['meta']['mode']
    if mode in {'topic', 'unit'}:
        data = {**data, 'sections': ordered_sections(data['sections'])}
    elif mode == 'overview':
        data = {**data, 'frameworks': ordered_frameworks(data['frameworks']), 'glossary': ordered_glossary(data['glossary'])}
    modules = overview_modules(data) if mode == 'overview' else render_sections(data['sections'])
    modules.append(('notes', 'My notes', render_personal_notes()))
    tabs = ''.join((f'''<button class="tab" id="tab-{esc(module_id)}" type="button" role="tab" data-panel="{esc(module_id)}" aria-controls="{esc(module_id)}" aria-selected="{('true' if index == 0 else 'false')}" tabindex="{(0 if index == 0 else -1)}">{esc(label)}</button>''' for index, (module_id, label, _) in enumerate(modules)))
    panels = ''.join((f'''<section class="panel{(' active' if index == 0 else '')}" id="{esc(module_id)}" role="tabpanel" aria-labelledby="tab-{esc(module_id)}" tabindex="0">{body}</section>''' for index, (module_id, _, body) in enumerate(modules)))
    page_json = json.dumps(data, ensure_ascii=False, separators=(',', ':'), sort_keys=True).replace('<', '\\u003c')
    meta = data['meta']
    mode_title = {'overview': 'Material overview', 'topic': meta.get('topic', 'Topic study'), 'unit': meta.get('unit', 'Unit study')}[mode]
    replacements = {'{{title}}': esc(f"{meta['title']} · {mode_title}"), '{{theme_style}}': themes, '{{visual_style}}': visual_style, '{{theme_name}}': meta.get('initialTheme', 'warm-paper'), '{{body_mode}}': mode, '{{hero}}': render_hero(data['hero']), '{{learning_depth_banner}}': render_learning_depth_banner(meta), '{{tabs}}': tabs, '{{panels}}': panels, '{{footer_note}}': esc(data.get('footer', f"Based on {meta['title']}; original material and paraphrased content retain source citations.")), '{{component_styles}}': component_styles(len(modules)) + (skill_root / 'templates/extensions.css').read_text(encoding='utf-8'), '{{component_scripts}}': (skill_root / 'templates/extensions.js').read_text(encoding='utf-8'), '{{page_data}}': page_json}
    replacements['{{extensions_markup}}'] = extension_markup(data)
    replacements['{{presentation_script}}'] = (skill_root / 'templates/source-presentation.js').read_text(encoding='utf-8')
    replacements['{{component_scripts}}'] = (skill_root / 'templates/hover-bridge.js').read_text(encoding='utf-8') + '\n' + (skill_root / 'templates/scroll-chain.js').read_text(encoding='utf-8') + '\n' + (skill_root / 'templates/graph-motion.js').read_text(encoding='utf-8') + '\n' + (skill_root / 'templates/graph-studio.js').read_text(encoding='utf-8') + '\n' + replacements['{{component_scripts}}']
    from methodology_ui import overview_markup, content_sources
    if mode == 'overview':
        source_markup = content_sources(data['contentUnits'][0])
        replacements['{{panels}}'] = replacements['{{panels}}'].replace('<button class="ch-send"', source_markup + '<button class="ch-send"', 1)
        replacements['{{extensions_markup}}'] += overview_markup(data)
        replacements['{{component_styles}}'] += (skill_root / 'templates/methodology.css').read_text(encoding='utf-8')
        replacements['{{component_scripts}}'] += '\n' + (skill_root / 'templates/methodology.js').read_text(encoding='utf-8')
        replacements['{{component_scripts}}'] += '\n' + (skill_root / 'templates/framework-routing.js').read_text(encoding='utf-8')
        replacements['{{component_scripts}}'] += '\n' + (skill_root / 'templates/relationship-mindmap.js').read_text(encoding='utf-8')
    replacements['{{component_styles}}'] += (skill_root / 'templates/graph-studio.css').read_text(encoding='utf-8')
    if mode == 'overview':
        replacements['{{component_styles}}'] += (skill_root / 'templates/relationship-mindmap.css').read_text(encoding='utf-8')
    replacements['{{component_scripts}}'] += '\n' + (skill_root / 'templates/visual-interactions.js').read_text(encoding='utf-8')
    leftovers = sorted(set(re.findall('\\{\\{[^{}]+\\}\\}', base)))
    unknown = set(leftovers) - set(replacements)
    if unknown:
        raise ValueError('Unknown template placeholders: ' + ', '.join(sorted(unknown)))
    # Only substitute the original template. Material may legitimately contain {{...}}.
    base = re.sub(r'\{\{[^{}]+\}\}', lambda match: replacements[match.group()], base)
    output.parent.mkdir(parents=True, exist_ok=True)
    if data.get('sourceLabels'):
        source_index = '<details class="source-original source-label-index"><summary>Original source labels</summary>'
        for raw, label in data['sourceLabels'].items():
            source_index += '<p>' + esc(label) + '</p><p class="source-original-text">' + esc(raw) + '</p>'
        source_index += '</details>'
        base = base.replace('</main>', source_index + '</main>', 1)
    output.write_text(base, encoding='utf-8')
    if markdown:
        markdown.parent.mkdir(parents=True, exist_ok=True)
        markdown.write_text(markdown_output(data, modules), encoding='utf-8')


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a deterministic knowledge learning page")
    parser.add_argument("content_json", type=Path)
    parser.add_argument("--output", "-o", type=Path, required=True)
    parser.add_argument("--markdown", "-m", type=Path)
    parser.add_argument("--knowledge-base", "-k", type=Path)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--legacy", action="store_true", help="Explicitly re-render an old page without current delivery requirements; never use for new overviews")
    args = parser.parse_args()
    try:
        content_json = args.content_json.resolve()
        data = json.loads(content_json.read_text(encoding="utf-8"))
        validate(data)
        label_errors = []
        validate_labels(data, label_errors, require_complete=not args.legacy)
        if label_errors:
            raise ValueError("Source presentation validation failed: " + "; ".join(label_errors))
        exports = {}
        if data['meta']['mode'] == 'overview' and not args.legacy:
            from verify_coverage import resolve_kb_dir
            from delivery import check_canonical
            kb = resolve_kb_dir(content_json, data, args.knowledge_base)
            exports = check_canonical(data, kb)
        if 'methodology' in data:
            from verify_coverage import resolve_kb_dir
            from methodology import validate as validate_methodology
            kb = resolve_kb_dir(content_json, data, args.knowledge_base)
            validate_methodology(data['methodology'], data, kb)
            if json.loads((kb / 'methodology.json').read_text(encoding='utf-8')) != data['methodology']:
                raise ValueError('Embedded methodology differs from methodology.json; bind again')
        if 'methodLibrary' in data:
            from verify_coverage import resolve_kb_dir
            kb = resolve_kb_dir(content_json, data, args.knowledge_base)
            validate_library(data['methodLibrary'], kb)
            if read_methods(kb / 'methods.json') != data['methodLibrary']:
                raise ValueError('Embedded methods differ from knowledge-base methods.json; bind again')
        coverage_errors = verify_coverage(content_json, args.knowledge_base)
        if coverage_errors:
            raise ValueError("Coverage and citation validation failed:\n- " + "\n- ".join(coverage_errors))
        if not args.check_only:
            if exports:
                from delivery import export_readable, verify_readable
                export_readable(kb, exports)
                verify_readable(kb, exports)
            render(data, args.output, args.markdown)
            if args.markdown and 'methodology' in data:
                from methodology import markdown as methodology_markdown
                with args.markdown.open('a', encoding='utf-8') as stream:
                    stream.write('\n' + methodology_markdown(data['methodology'], source_labels=data.get('sourceLabels')))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
    if args.check_only:
        print("Content validation passed")
    else:
        print(f"✅ HTML -> {args.output}")
        if args.markdown:
            print(f"✅ Markdown -> {args.markdown}")


if __name__ == '__main__':
    from cli_output import configure_output
    configure_output()
    main()
