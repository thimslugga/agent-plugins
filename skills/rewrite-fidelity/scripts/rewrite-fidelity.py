#!/usr/bin/env python3

"""Compare an original with its rewrite for changes in meaning markers.

Checks exact literals, normalized numbers, modality, conditions, negations,
quantifiers, bounds, comparison direction, and claim strength. The script
uses heuristics; matching markers do not prove matching meaning. Follow
with the claim check in SKILL.md.

Usage:
    rewrite-fidelity.py ORIGINAL REWRITE            # UTF-8 files; "-" reads stdin
    rewrite-fidelity.py --json ORIGINAL REWRITE
    rewrite-fidelity.py --strict ORIGINAL REWRITE   # warnings also fail
    rewrite-fidelity.py --selftest

Text output ends with RESULT: FAIL, PASS WITH WARNINGS, or PASS.
JSON output includes the same verdict in result.

Exit 0 when no error-level findings exist, 1 otherwise, 2 on usage errors.

Requires Python 3.8+ and the standard library.
"""

from __future__ import annotations

import argparse
from collections import Counter
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import sys
from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class Finding(TypedDict):
    """A JSON-compatible finding from a mechanical comparison."""

    severity: str
    check: str
    change: str
    original: int
    rewrite: int
    items: list[str]
    message: str


MIN_OPERAND_LENGTH = 4
OPERAND_SIMILARITY_THRESHOLD = 0.7


# ---------------------------------------------------------------------------
# Literal extraction. Each literal is removed from the text after extraction
# so that later passes (numbers, modals) do not count it a second time.
# ---------------------------------------------------------------------------

FENCE_BLOCK = re.compile(r"^[ \t]*(```|~~~)[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", re.MULTILINE | re.DOTALL)

INLINE_CODE = re.compile(r"`([^`\n]+)`")

URL = re.compile(r"\bhttps?://[^\s)\]>\"']+")

PATH = re.compile(
    r"(?<![\w/])(?:~|\.{1,2})?/(?:[\w.\-]+/)*[\w.\-]*[\w\-]"  # /etc/x, ./a/b, ~/x
    r"|(?<![\w/.])[\w\-]+(?:/[\w.\-]*[\w\-])+"  # src/app/main.py
)

FILENAME = re.compile(
    r"(?<![\w.])[\w\-]+\.(?:py|js|mjs|ts|tsx|jsx|json|ya?ml|md|toml|sh|go|rs|java|"
    r"kt|rb|php|c|h|cpp|txt|log|csv|conf|ini|env|lock|sql|html|css|xml)\b"
)

FLAG = re.compile(r"(?<![\w\-])--?[A-Za-z][\w\-]*(?:=\S+)?")

ERROR_CODE = re.compile(r"\b(?:[A-Z]{1,6}-?\d{2,}|0x[0-9A-Fa-f]{2,})\b")

VERSION = re.compile(r"\bv?\d+(?:\.\d+){2,}(?:[-+][\w.]+)?\b")

CONST = re.compile(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b")  # ENV_VAR, MAX_RETRY

SNAKE = re.compile(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b")

CAMEL = re.compile(r"\b[a-z]+[A-Z][A-Za-z0-9]*\b")

CALL = re.compile(r"\b[A-Za-z_][\w.]*\(\)")

QUOTED = re.compile(r'"([^"\n]{1,80})"|“([^”\n]{1,80})”')


for _name in (
    "URL",
    "PATH",
    "FILENAME",
    "FLAG",
    "ERROR_CODE",
    "VERSION",
    "CONST",
    "SNAKE",
    "CAMEL",
    "CALL",
):
    globals()[_name] = re.compile(globals()[_name].pattern, re.ASCII)

# (kind, pattern, severity-if-missing). Order matters: wider patterns first.
LITERAL_KINDS = [
    ("code-block", FENCE_BLOCK, "error"),
    ("inline-code", INLINE_CODE, "error"),
    ("url", URL, "error"),
    ("version", VERSION, "error"),
    ("path", PATH, "error"),
    ("filename", FILENAME, "error"),
    ("flag", FLAG, "error"),
    ("call", CALL, "error"),
    ("error-code", ERROR_CODE, "error"),
    ("constant", CONST, "error"),
    ("identifier", SNAKE, "error"),
    ("identifier", CAMEL, "error"),
    ("quoted", QUOTED, "warn"),
]


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def extract_literals(text: str) -> tuple[Counter[tuple[str, str]], str]:
    """Return (Counter of (kind, literal), text with literals blanked out)."""
    found: Counter[tuple[str, str]] = Counter()
    for kind, pattern, _sev in LITERAL_KINDS:

        def take(m: re.Match[str], kind: str = kind) -> str:
            if kind == "code-block":
                value = _norm_ws(m.group(2))
            elif kind == "inline-code":
                value = m.group(1).strip()
            elif kind == "quoted":
                value = next(g for g in m.groups() if g is not None).strip()
            else:
                value = m.group(0)
            if kind == "quoted":
                # Quoted prose stays in the text: its words still carry modals,
                # numbers and negation that later passes must count.
                found[kind, value] += 1
                return m.group(0)
            if value:
                found[kind, value] += 1
            return " ⟨…⟩ "  # visible placeholder; no later pass matches it

        text = pattern.sub(take, text)
    return found, text


# ---------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------

EN_WORDS = {
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
    "thousand": 1000,
    "twice": 2,
    "thrice": 3,
}
EN_NUM = re.compile(r"\b(" + "|".join(EN_WORDS) + r")\b", re.IGNORECASE)

EN_ONE = re.compile(
    r"\b(one|once)\b(?=\s+(?:second|minute|hour|day|week|month|year|time|retry|"
    r"attempt|byte|request|more|per)|(?:\s*[.,;]|\s*$))",
    re.IGNORECASE,
)

EN_ONE_LOOSE = re.compile(r"\bonce\b", re.IGNORECASE)

LIST_MARKER = re.compile(
    r"^[ \t]*(?:#{1,6}[ \t]+)?(?:\d+[.)]|[-*+])[ \t]+", re.MULTILINE
)  # list items and numbered headings ("## 2. Setup")

ORDINAL = re.compile(r"\b[Ss]tep\s+\d+\b|\b\d+(?:st|nd|rd|th)\b")

ARABIC = re.compile(
    (
        r"(?<![\w.])\d+(?:\.\d+)?[eE][+-]?\d+(?![\w])|(?<![\w.])\d{1,3}(?:,\d{3}"
        r")+(?:\.\d+)?(?![\w])|(?<![\w.])\d+(?:\.\d+)?"
    ),
    re.ASCII,
)


def _fmt_num(value: float) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


def extract_numbers(text: str) -> tuple[Counter[str], dict[str, str]]:
    """Return Counter of normalized numeric values plus a value->snippet map."""
    text = LIST_MARKER.sub(" ", text)
    text = ORDINAL.sub(" ", text)
    found: Counter[str] = Counter()
    where: dict[str, str] = {}

    def add(value: float, m: re.Match[str], src: str) -> None:
        key = _fmt_num(value)
        found[key] += 1
        where.setdefault(key, _context(src, m.start(), m.end()))

    work = text

    def sub_en(m: re.Match[str]) -> str:
        add(EN_WORDS[m.group(1).lower()], m, work)
        return " "

    work = EN_NUM.sub(sub_en, work)

    def sub_one(m: re.Match[str]) -> str:
        add(1, m, work)
        return " "

    work = EN_ONE.sub(sub_one, work)

    for m in ARABIC.finditer(work):
        add(float(m.group(0).replace(",", "")), m, work)
    return found, where


# ---------------------------------------------------------------------------
# Lexical categories: modality, conditions, negation, scope.
# Match and blank longer phrases first so "must not" is not also counted as "must".
# ---------------------------------------------------------------------------

CATEGORIES = [
    (
        "modal.not-recommend.soft",
        "warn",
        [
            r"\bhad\s+better\s+not\b",
        ],
    ),
    (
        "modal.not-recommend",
        "error",
        [
            r"\bshould\s+not\b",
            r"\bshouldn't\b",
            r"\bnot\s+recommended\b",
        ],
    ),
    (
        "modal.prohibit",
        "error",
        [
            r"(?:^|(?<=[.!?:]\s)|(?<=\n))(?:Do\s+not|Don't|Never)\b",
            r"\b(?:must|shall)\s+not\b",
            r"\b(?:mustn't|shan't)\b",
            r"\bis\s+not\s+allowed\b",
            r"\bmay\s+not\b",
            r"\bis\s+(?:forbidden|prohibited)\b",
        ],
    ),
    (
        "modal.not-required",
        "error",
        [
            r"\b(?:need|needs)\s+not\b",
            r"\bdo(?:es)?\s+not\s+(?:need|have)\s+to\b",
            r"\bnot\s+required\b",
        ],
    ),
    (
        "modal.possibility",
        "error",
        [
            r"\b(?:may|might|could|must)\s+have\b",
            r"\bmight\b",
            r"\bcould\b",
            r"\b(?:possibly|probably|likely|unlikely|perhaps|maybe)\b",
            r"\b(?:appears?|seems?)\s+to\b",
        ],
    ),
    (
        "modal.approx",
        "error",
        [
            r"\b(?:about|approximately|around|roughly|nearly|almost)\b(?=\s*[~\d])",
            r"~\s*(?=\d)",
        ],
    ),
    (
        "modal.require",
        "error",
        [
            r"\bmust\b",
            r"\bshall\b",
            r"\b(?:is|are)\s+required\s+to\b",
            r"\bhave\s+to\b",
            r"\bhas\s+to\b",
            r"\bneeds?\s+to\b",
        ],
    ),
    (
        "modal.recommend",
        "warn",
        [
            r"\bshould\b",
            r"\b(?:is\s+)?recommended\b",
            r"\bought\s+to\b",
        ],
    ),
    (
        "modal.may",
        "warn",
        [
            r"\bmay\b",
        ],
    ),
    (
        "modal.permit",
        "warn",
        [
            r"\b(?:is|are)\s+allowed\s+to\b",
            r"\bcan\b",
            r"\boptional(?:ly)?\b",
        ],
    ),
    (
        "condition",
        "error",
        [
            r"\bonly\s+if\b",
            r"\bif\b",
            r"\bunless\b",
            r"\bwhen(?:ever)?\b",
            r"\buntil\b",
            r"\botherwise\b",
            r"\bexcept\b",
            r"\bprovided\s+that\b",
            r"\bin\s+case\b",
            r"\bbefore\b",
            r"\bafter\b",
        ],
    ),
    (
        "negation",
        "warn",
        [
            r"\bnot\b",
            r"\bn't\b",
            r"\bnever\b",
            r"\bno\b",
            r"\bnone\b",
            r"\bnothing\b",
            r"\bneither\b",
            r"\bnor\b",
            r"\bwithout\b",
            r"\bcannot\b",
        ],
    ),
    (
        "scope.limit",
        "error",
        [
            r"\bat\s+(?:least|most)\b",
            r"\bno\s+(?:more|less|fewer)\s+than\b",
            r"\bup\s+to\b(?=\s*\d)",
            r"\b(?:more|less|fewer)\s+than\b",
            r"\bonly\b",
            r"[≥≤]",
            r">=|<=",
            r"(?<=[\w)%])[ \t]*(?<![-=<>])[<>](?![-=<>])(?=[ \t]*[\w(.\-])",
        ],
    ),
    (
        "scope",
        "warn",
        [
            r"\b(?:all|every|each|any|always|some|both|either)\b",
        ],
    ),
]

GROWTH_IS_ERROR = {"modal.require", "modal.prohibit"}

# Threshold directions. scope.limit counts bounds together, so "p < 0.05" -> "p > 0.05" (same total)
# passed silently.

_THRESHOLDS = [
    (
        "≥",
        re.compile(
            (
                r"\bat\s+least\b|\bno\s+(?:less|fewer)\s+than\b|\b(?:greater|more)\s+tha"
                r"n\s+or\s+equal\s+to\b|>=|≥"
            ),
            re.IGNORECASE,
        ),
    ),
    (
        "≤",
        re.compile(
            r"\bat\s+most\b|\bno\s+more\s+than\b|\bup\s+to\b(?=\s*\d)|<=|≤",
            re.IGNORECASE,
        ),
    ),
    (
        ">",
        re.compile(
            (
                r"\b(?:more|greater|higher|larger)\s+than\b|\bexceed(?:s|ed)?\b|(?<=[\w)"
                r"%])[ \t]*(?<![-=<>])>(?![-=<>])(?=[ \t]*[\w(.\-])"
            ),
            re.IGNORECASE,
        ),
    ),
    (
        "<",
        re.compile(
            (
                r"\b(?:less|fewer|lower|smaller)\s+than\b|(?<=[\w)%])[ \t]*(?<![-=<>])<("
                r"?![-=<>])(?=[ \t]*[\w(.\-])"
            ),
            re.IGNORECASE,
        ),
    ),
]

_PLACEHOLDER = re.compile(r"<[^<>\s]{1,30}>")


def threshold_counts(text: str) -> Counter[str]:
    """Count equivalent threshold words and symbols by direction."""
    text = _PLACEHOLDER.sub(" ", text)
    c: Counter[str] = Counter()
    for sym, pat in _THRESHOLDS:
        text, n = pat.subn(lambda m: " " * len(m.group(0)), text)
        if n:
            c[sym] += n
    return c


# Words that make a claim stronger than a hedge or a plain statement. A rewrite that adds them has
# changed the claim.
# Unambiguous claim-strengtheners: more of them in the rewrite is an error.
STRENGTH = re.compile(
    (
        r"\b(?:proved?|proves|proven|proof|demonstrates?|definitely|certainly|un"
        r"doubtedly|guarantees?|guaranteed)\b"
    ),
    re.IGNORECASE,
)

# More of them is a warning, never an error.
STRENGTH_SOFT = re.compile(
    r"\b(?:clearly|obviously|always|entirely|completely|fully)\b", re.IGNORECASE
)


_COMPILED = [
    (name, sev, re.compile("|".join(f"(?:{p})" for p in pats), re.IGNORECASE))
    for name, sev, pats in CATEGORIES
]


def extract_categories(text: str) -> dict[str, tuple[int, list[str]]]:
    """Return {category: (count, [snippets])}."""
    out: dict[str, tuple[int, list[str]]] = {}
    work = _PLACEHOLDER.sub(lambda m: " " * len(m.group(0)), text)
    for name, _sev, pattern in _COMPILED:
        hits: list[str] = []

        def take(m: re.Match[str], hits: list[str] = hits) -> str:
            hits.append(_context(text, m.start(), m.end()))  # offsets match: blanks keep length
            return "\u2063" * len(m.group(0))  # keep offsets stable for context

        work = pattern.sub(take, work)
        out[name] = (len(hits), hits)
    return out


def _context(text: str, start: int, end: int, *, width: int = 14) -> str:
    left = text[max(0, start - width) : start]
    right = text[end : end + width]
    snippet = left + "[" + text[start:end] + "]" + right
    snippet = snippet.replace("\u2063", "").replace("\n", " ")
    return re.sub(r"\s+", " ", snippet).strip()


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

MESSAGES = {
    "modal.prohibit": "Prohibition count changed. A lost 'must not' turns a ban into silence.",
    "modal.not-recommend": "'should not' count changed. Check whether advice became a "
    "prohibition or was dropped.",
    "modal.not-recommend.soft": "'had better not' count changed. Check the intended default "
    "action.",
    "modal.not-required": "'need not' count changed.",
    "modal.possibility": "Hedge count changed. A dropped 'may have' promotes a possibility to a "
    "fact.",
    "modal.approx": "Approximation marker changed. 'about 5 seconds' -> '5 seconds' claims "
    "precision the source did not have.",
    "modal.require": "Requirement count changed. Check for MUST<->SHOULD drift.",
    "modal.recommend": "Recommendation count changed. Check it was not promoted to a requirement "
    "or dropped.",
    "modal.may": "'may' count changed. English 'may' is permission OR possibility. Check which "
    "one moved.",
    "modal.permit": "Permission count changed.",
    "condition": "Condition/exception/sequence markers changed. A dropped 'unless' widens the "
    "instruction.",
    "negation": "Negation count changed. Re-read every negated clause: polarity flips are the "
    "costliest error.",
    "scope.limit": "Bound or limit changed (at most/only/at least). A lost bound turns a limit "
    "into an exact value or removes it.",
    "scope": "Quantifier changed (all/every/some).",
}

# ---------------------------------------------------------------------------
# Comparison direction: "A is better than B" -> "B is better than A" keeps every count, operator and
# number.
# Each comparison is reduced to a (winner, loser) pair of operand strings and the pairs are
# compared.
# Operand extraction is heuristic (a short span next to the marker), so matching is fuzzy; the check
# flags, a person decides.
# ---------------------------------------------------------------------------

_UP_EN = (
    r"(?:better|greater|higher|larger|bigger|faster|stronger|longer|more\s+"
    r"\w+|superior|safer|cheaper)"
)
_DOWN_EN = r"(?:worse|lower|smaller|slower|weaker|shorter|fewer|less\s+\w+|inferior)"
_EN_THAN = re.compile(
    (
        r"(?P<a>[^.;:\n]{1,80}?)\s+(?:(?:is|are|was|were|be|being)\s+)?(?:much\s"
        r"+|far\s+|slightly\s+|significantly\s+|clearly\s+)?(?P<rel>"
    )
    + _UP_EN
    + "|"
    + _DOWN_EN
    + r")\s+than\s+(?P<b>[^.;:,\n]{1,60})",
    re.IGNORECASE,
)
_EN_VERB = re.compile(
    (
        r"(?P<a>[^.;:\n]{1,60}?)\s+(?P<rel>outperforms?|beats?|surpasses|outperf"
        r"ormed|beat|surpassed|underperforms?|trails?|lags?|underperformed|trail"
        r"ed|lagged)(?:\s+behind)?\s+(?P<b>[^.;:,\n]{1,60})"
    ),
    re.IGNORECASE,
)


_SYM = re.compile(r"(?P<a>[^\s<>=≤≥;,]{1,24})\s*(?P<rel>[<>≤≥]|<=|>=)\s*(?P<b>[^\s<>=≤≥;,]{1,24})")
_UP_WORDS = (
    "better",
    "greater",
    "higher",
    "larger",
    "bigger",
    "faster",
    "stronger",
    "longer",
    "more",
    "superior",
    "safer",
    "cheaper",
    "outperform",
    "beat",
    "surpass",
    ">",
    "≥",
)
_STOP = re.compile(
    r"\b(?:the|a|an|of|in|on|with|that|this|our|its|their)\b"
)  # Uppercase A and B remain labels.   # lowercase only: "A" / "B" are usually labels, not articles


def _op_norm(s: str) -> str:
    raw = s.strip()
    m = re.search(r"(?:^|[\s(])([A-Za-z0-9])[\s)]*$", raw)
    label = m.group(1).lower() if m else ""
    s = _STOP.sub("", s)
    return re.sub(r"[^\w]", "", s.lower()) + (("#" + label) if label else "")


def _goes_up(rel: str) -> bool:
    r = rel.lower().strip()
    return any(r.startswith(w) for w in _UP_WORDS)


def extract_comparisons(text: str) -> list[tuple[str, str, str]]:
    """Return a list of (winner, loser, snippet). Operands are short normalized strings."""
    out: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str, str]] = set()

    def add(a: str, b: str, *, up: bool, snip: str) -> None:
        if re.match(r"\s*[-+]?\d", b):  # numeric right side: a threshold, handled by compare.op
            return
        a, b = _op_norm(a)[-14:], _op_norm(b)[:14]
        if len(a) < 1 or len(b) < 1 or a == b:
            return
        winner, loser = (a, b) if up else (b, a)
        key = (winner, loser, snip[:20])
        if key not in seen:
            seen.add(key)
            out.append((winner, loser, snip))

    for pat in (_EN_THAN, _EN_VERB, _SYM):
        for m in pat.finditer(text):
            rel = m.group("rel")
            if pat is _EN_VERB:
                up = rel.lower().rstrip("s") not in {
                    "underperform",
                    "trail",
                    "lag",
                    "underperformed",
                    "trailed",
                    "lagged",
                }
            elif pat is _SYM:
                up = rel in {">", "≥", ">="}
            else:
                up = _goes_up(rel)
            add(m.group("a"), m.group("b"), up=up, snip=m.group(0).strip())
    return out


def _same(x: str, y: str) -> bool:
    x, lx = ([*x.split("#"), ""])[:2]
    y, ly = ([*y.split("#"), ""])[:2]
    if lx and ly and lx != ly:
        return False  # "method A" vs "method B": different operands
    if x == y:
        return True
    short, long_ = (x, y) if len(x) <= len(y) else (y, x)
    if len(short) >= MIN_OPERAND_LENGTH and short in long_:
        return True
    if len(short) >= MIN_OPERAND_LENGTH:
        m = SequenceMatcher(None, short, long_).find_longest_match(0, len(short), 0, len(long_))
        return (
            m.size / len(short) >= OPERAND_SIMILARITY_THRESHOLD
        )  # long shared run, so light rewording still matches
    return False


def compare_direction(orig_text: str, new_text: str) -> list[Finding]:
    """Report reversed, missing, or added comparisons between two objects."""
    co, cn = extract_comparisons(orig_text), extract_comparisons(new_text)
    findings: list[Finding] = []
    matched_new: set[int] = set()
    for winner, loser, snip in co:
        same = rev = False
        for j, (w2, l2, _s2) in enumerate(cn):
            if _same(winner, w2) and _same(loser, l2):
                same = True
                matched_new.add(j)
            elif _same(winner, l2) and _same(loser, w2):
                rev = True
                matched_new.add(j)
        if rev and not same:
            findings.append(
                {
                    "severity": "error",
                    "check": "compare.dir",
                    "change": "reversed",
                    "original": 1,
                    "rewrite": 1,
                    "items": [
                        "original: " + snip,
                        "rewrite:  "
                        + next(s2 for w2, l2, s2 in cn if _same(winner, l2) and _same(loser, w2)),
                    ],
                    "message": (
                        "Who beats whom is reversed. Counts, operators and numbers can all "
                        "match while the claim flips."
                    ),
                }
            )
        elif not same:
            findings.append(
                {
                    "severity": "warn",
                    "check": "compare.dir",
                    "change": "lost",
                    "original": 1,
                    "rewrite": 0,
                    "items": ["original: " + snip],
                    "message": (
                        "A comparison in the original has no counterpart in the rewrite (it may"
                        " have been rephrased past the heuristic; read it)."
                    ),
                }
            )
    for j, (_w2, _l2, s2) in enumerate(cn):
        if j not in matched_new:
            findings.append(
                {
                    "severity": "warn",
                    "check": "compare.dir",
                    "change": "added",
                    "original": 0,
                    "rewrite": 1,
                    "items": ["rewrite:  " + s2],
                    "message": (
                        "A comparison appears in the rewrite that the original does not state."
                    ),
                }
            )
    return findings


def _compare_literals(original: str, rewrite: str) -> tuple[list[Finding], str, str]:
    findings: list[Finding] = []

    lit_o, rest_o = extract_literals(original)
    lit_r, rest_r = extract_literals(rewrite)
    sev_of = {kind: sev for kind, _p, sev in LITERAL_KINDS}
    rewrite_flat = _norm_ws(rewrite)
    for (kind, value), n in sorted((lit_o - lit_r).items()):
        if kind != "code-block" and value in rewrite_flat:
            if kind == "inline-code":
                findings.append(
                    {
                        "severity": "warn",
                        "check": "literal.inline-code",
                        "change": "unformatted",
                        "original": n,
                        "rewrite": lit_r.get((kind, value), 0),
                        "items": [value],
                        "message": (
                            "Value survived but lost its code formatting. A reader may no "
                            "longer copy it exactly."
                        ),
                    }
                )
            continue
        findings.append(
            {
                "severity": sev_of[kind],
                "check": f"literal.{kind}",
                "change": "missing",
                "original": n,
                "rewrite": lit_r.get((kind, value), 0),
                "items": [value],
                "message": (
                    "Literal missing or altered. Code, paths, flags, identifiers and codes "
                    "must survive verbatim."
                ),
            }
        )
    for (kind, value), n in sorted((lit_r - lit_o).items()):
        if value in _norm_ws(original):
            continue
        findings.append(
            {
                "severity": "warn" if kind == "quoted" else "error",
                "check": f"literal.{kind}",
                "change": "added",
                "original": lit_o.get((kind, value), 0),
                "rewrite": n,
                "items": [value],
                "message": (
                    "Literal not present in the original. A rewrite must not add "
                    "identifiers or values."
                ),
            }
        )

    return findings, rest_o, rest_r


def _compare_numbers(rest_o: str, rest_r: str) -> list[Finding]:
    findings: list[Finding] = []
    num_o, where_o = extract_numbers(rest_o)
    num_r, where_r = extract_numbers(rest_r)
    missing = num_o - num_r
    added = num_r - num_o
    if missing:
        findings.append(
            {
                "severity": "error",
                "check": "number",
                "change": "missing",
                "original": sum(num_o.values()),
                "rewrite": sum(num_r.values()),
                "items": [
                    f"{k} \N{MULTIPLICATION SIGN}{v}  ← {where_o[k]}"
                    for k, v in sorted(missing.items())
                ],
                "message": "Number missing from the rewrite (values are normalized: 3 == three).",
            }
        )
    if added:
        findings.append(
            {
                "severity": "error",
                "check": "number",
                "change": "added",
                "original": sum(num_o.values()),
                "rewrite": sum(num_r.values()),
                "items": [
                    f"{k} \N{MULTIPLICATION SIGN}{v}  ← {where_r[k]}"
                    for k, v in sorted(added.items())
                ],
                "message": "Number not in the original. A rewrite must not add values.",
            }
        )

    return findings


def _compare_categories(rest_o: str, rest_r: str) -> list[Finding]:
    findings: list[Finding] = []
    cat_o = extract_categories(rest_o)
    cat_r = extract_categories(rest_r)
    sev_cat = {name: sev for name, sev, _ in CATEGORIES}
    for name, _sev, _pats in CATEGORIES:
        n_o, hits_o = cat_o[name]
        n_r, hits_r = cat_r[name]
        if n_o == n_r:
            continue
        # Losing a marker widens or hardens the claim, so a decrease carries
        # the category's severity. Splitting one sentence into several often
        # repeats a marker ("if ... or otherwise" -> two "If" sentences), so an
        # increase is a warning, except for obligations: a new MUST or MUST NOT
        # is a new instruction.
        decreased = n_r < n_o
        severity = sev_cat[name] if decreased or name in GROWTH_IS_ERROR else "warn"
        findings.append(
            {
                "severity": severity,
                "check": name,
                "change": "decreased" if decreased else "increased",
                "original": n_o,
                "rewrite": n_r,
                "items": (
                    ["original: " + h for h in hits_o[:6]] + ["rewrite:  " + h for h in hits_r[:6]]
                ),
                "message": MESSAGES[name],
            }
        )

    return findings


def _compare_thresholds(rest_o: str, rest_r: str) -> list[Finding]:
    th_o, th_r = threshold_counts(rest_o), threshold_counts(rest_r)
    n_o, n_r = sum(th_o.values()), sum(th_r.values())
    if th_o == th_r or n_r > n_o:
        return []
    flipped = n_o == n_r
    message = (
        "Threshold directions moved between buckets while the total stayed the same: "
        "a flipped bound (at least ↔ at most, < ↔ >) reverses the claim. "
        "Words and symbols share a bucket, so at least → ≥ is fine."
        if flipped
        else "A threshold in the original has no counterpart in the rewrite "
        "(words such as at least/exceeds/at most and symbols such as ≥ > count together). "
        "Check that no bound was dropped."
    )
    return [
        {
            "severity": "error" if flipped else "warn",
            "check": "compare.op",
            "change": "flipped" if flipped else "lost",
            "original": n_o,
            "rewrite": n_r,
            "items": [
                f"{k}: {th_o.get(k, 0)} → {th_r.get(k, 0)}"
                for k in ("≥", "≤", ">", "<")
                if th_o.get(k, 0) != th_r.get(k, 0)
            ],
            "message": message,
        }
    ]


def _compare_strength(rest_o: str, rest_r: str) -> list[Finding]:
    findings: list[Finding] = []
    st_o, st_r = len(STRENGTH.findall(rest_o)), len(STRENGTH.findall(rest_r))
    so_o, so_r = len(STRENGTH_SOFT.findall(rest_o)), len(STRENGTH_SOFT.findall(rest_r))
    if st_o != st_r or so_o != so_r:
        strong_up = st_r > st_o
        findings.append(
            {
                "severity": "error" if strong_up else "warn",
                "check": "strength",
                "change": "increased" if (st_r + so_r) > (st_o + so_o) else "decreased",
                "original": st_o + so_o,
                "rewrite": st_r + so_r,
                "items": [
                    "original: " + _context(rest_o, m.start(), m.end())
                    for m in list(STRENGTH.finditer(rest_o)) + list(STRENGTH_SOFT.finditer(rest_o))
                ][:6]
                + [
                    "rewrite:  " + _context(rest_r, m.start(), m.end())
                    for m in list(STRENGTH.finditer(rest_r)) + list(STRENGTH_SOFT.finditer(rest_r))
                ][:6],
                "message": (
                    (
                        "A claim-strengthening word (proved, definitely, guarantees ...) was "
                        "added. The rewrite claims more than the source."
                    )
                    if strong_up
                    else (
                        "Claim-strength words changed (always, entirely, completely ...). These"
                        " often strengthen a claim but have harmless readings: "
                        "read the context."
                    )
                ),
            }
        )

    return findings


def compare(original: str, rewrite: str) -> list[Finding]:
    """Return sorted findings for meaning markers lost, added, or changed."""
    findings, rest_o, rest_r = _compare_literals(original, rewrite)
    findings.extend(_compare_numbers(rest_o, rest_r))
    findings.extend(_compare_categories(rest_o, rest_r))
    findings.extend(compare_direction(rest_o, rest_r))
    findings.extend(_compare_thresholds(rest_o, rest_r))
    findings.extend(_compare_strength(rest_o, rest_r))
    order = {"error": 0, "warn": 1}
    findings.sort(key=lambda finding: (order[finding["severity"]], finding["check"]))
    return findings


def result_of(findings: Sequence[Mapping[str, object]], strict: bool = False) -> str:
    """Return the verdict for findings under the selected warning policy."""
    if any(f["severity"] == "error" for f in findings):
        return "FAIL"
    if findings:
        return "FAIL" if strict else "PASS WITH WARNINGS"
    return "PASS"


def render(findings: Sequence[Finding], *, strict: bool = False) -> str:
    """Format findings as text with a verdict consistent with strict mode."""
    errors = sum(f["severity"] == "error" for f in findings)
    warns = len(findings) - errors
    lines = [f"fidelity: {errors} error(s), {warns} warning(s)"]
    for f in findings:
        lines.append(
            f"\n{f['severity'].upper():5} {f['check']}  {f['change']}  "
            f"(original {f['original']} → rewrite {f['rewrite']})"
        )
        lines.append(f"      {f['message']}")
        lines.extend(f"      · {item}" for item in f["items"])
    if not findings:
        lines.append(
            "No mechanical differences found. This does not prove the meaning is unchanged."
        )
    lines.append(f"\nRESULT: {result_of(findings, strict=strict)}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

SELFTEST = [
    (
        "identical text is clean",
        "If the job fails, retry 3 times. Do not use `--force`.",
        "If the job fails, retry 3 times. Do not use `--force`.",
        set(),
        {"*"},
    ),
    (
        "dropped hedge is an error (en)",
        "The request may have failed.",
        "The request failed.",
        {"modal.possibility"},
        set(),
    ),
    (
        "splitting a sentence may repeat 'if' without an error",
        "If the job fails or otherwise stalls, page the owner.",
        "If the job fails, page the owner. If the job stalls, page the owner.",
        set(),
        {"condition"},
    ),
    (
        "dropped 'Do not' is an error",
        "Do not run the migration twice.",
        "Run the migration twice.",
        {"modal.prohibit"},
        set(),
    ),
    (
        "'does not match' is not a prohibition",
        "The format does not match.",
        "The format is different.",
        set(),
        {"modal.prohibit"},
    ),
    (
        "lost upper bound is an error",
        "Retry at most 3 times.",
        "Retry 3 times.",
        {"scope.limit"},
        {"number"},
    ),
    (
        "'while processing' is not a condition",
        "An error occurred while processing the request.",
        "The request failed.",
        set(),
        {"condition"},
    ),
    (
        "dropped unless is an error",
        "Delete the cache unless the job is running.",
        "Delete the cache.",
        {"condition"},
        set(),
    ),
    (
        "missing flag is an error",
        "Run `deploy --dry-run` first.",
        "Run deploy first.",
        {"literal.inline-code"},
        set(),
    ),
    (
        "added number is an error",
        "Wait for the sync to finish.",
        "Wait 30 seconds for the sync to finish.",
        {"number"},
        set(),
    ),
    (
        "added list numbering is not a number change",
        "Open the file, then read line 3.",
        "1. Open the file.\n2. Read line 3.",
        set(),
        {"number"},
    ),
    (
        "English number word equals digit",
        "Retry twice, then wait ten seconds.",
        "Retry 2 times. Then wait 10 seconds.",
        set(),
        {"number"},
    ),
    (
        "path survives as plain text",
        "Edit `config/app.yaml`.",
        "Edit config/app.yaml.",
        set(),
        {"literal.path"},
    ),
    (
        "flipped comparison keeps the count but is an error",
        "The effect is significant when p < 0.05.",
        "The effect is significant when p > 0.05.",
        {"compare.op"},
        set(),
    ),
    (
        "<= and ≤ are the same operator",
        "Use at most 3 retries when n <= 3.",
        "Use at most 3 retries when n ≤ 3.",
        set(),
        {"compare.op"},
    ),
    ("arrows are not comparisons", "A -> B => C", "A to B to C", set(), {"compare.op"}),
    (
        "added strong word is an error (en)",
        "The result suggests the method helps.",
        "The result proves the method always helps.",
        {"strength"},
        set(),
    ),
    (
        "a lost strong word is only a warning",
        "The method always helps.",
        "The method helps.",
        set(),
        {"strength"},
    ),
    (
        "scientific notation equals decimal",
        "The learning rate is 1e-3.",
        "The learning rate is 0.001.",
        set(),
        {"number"},
    ),
    (
        "heading numbering is not a number change",
        "## Setup\n\nThe run took 30 seconds.",
        "## 2. Setup\n\nThe run took 30 seconds.",
        set(),
        {"number"},
    ),
    (
        "reversed comparison is an error (en)",
        "Method A is better than method B.",
        "Method B is better than method A.",
        {"compare.dir"},
        set(),
    ),
    (
        "same comparison, different words (en)",
        "Method A is better than method B.",
        "Method A outperforms method B.",
        set(),
        {"compare.dir"},
    ),
    (
        "symbolic comparison flipped keeps the operator count",
        "Accuracy: A > B on all sets.",
        "Accuracy: B > A on all sets.",
        {"compare.dir"},
        set(),
    ),
    (
        "at most and no more than are one bucket",
        "Use at most 3 retries.",
        "Use no more than 3 retries.",
        set(),
        {"compare.op"},
    ),
    (
        "at least -> at most is a flipped bound",
        "Retry at least 3 times.",
        "Retry at most 3 times.",
        {"compare.op"},
        set(),
    ),
    (
        "a < between operands is still a bound",
        "The effect holds when p < 0.05.",
        "The effect holds.",
        {"scope.limit"},
        set(),
    ),
    (
        "trailing period is not part of a path",
        "Edit config/app.yaml.",
        "Open and edit config/app.yaml.",
        set(),
        {"literal.filename", "literal.path"},
    ),
    (
        "dropped condition is an error",
        "If the job times out, retry 3 times.",
        "Retry 3 times.",
        {"condition"},
        {"number"},
    ),
    (
        "MUST to SHOULD drift is an error",
        "Callers must obtain a token first.",
        "Callers should obtain a token first.",
        {"modal.require"},
        set(),
    ),
    (
        "approximation removed is an error",
        "The timeout is about 5 seconds.",
        "The timeout is 5 seconds.",
        {"modal.approx"},
        {"number"},
    ),
    (
        "prohibitions can be rephrased",
        "Do not overwrite the file.",
        "You must not overwrite the file.",
        set(),
        {"modal.prohibit"},
    ),
    (
        "a worse comparison can be reversed without changing meaning",
        "Method A is worse than method B.",
        "Method B is better than method A.",
        set(),
        {"compare.dir"},
    ),
    (
        "at least and >= share a threshold bucket",
        "Clean when usage is at least 90%.",
        "Clean when usage >= 90%.",
        set(),
        {"compare.op"},
    ),
    (
        "exceeds and > share a threshold bucket",
        "The count exceeds 1000.",
        "The count > 1000.",
        set(),
        {"compare.op"},
    ),
    (
        "a Markdown blockquote is not a bound",
        "> Back up first.\nDelete old files.",
        "Back up first.\nDelete old files.",
        set(),
        {"scope.limit", "compare.op"},
    ),
    (
        "a placeholder is not a bound",
        "Pass <domain> to the script.",
        "Pass <domain> to the script.",
        set(),
        {"scope.limit", "compare.op"},
    ),
    (
        "an ambiguous strengthener only warns",
        "This setting works.",
        "This setting always works.",
        set(),
        {"strength"},
    ),
]


def selftest() -> int:
    """Run built-in regression cases and return a process exit code."""
    failed = 0
    for name, original, rewrite, must_have, must_not in SELFTEST:
        got = {f["check"] for f in compare(original, rewrite) if f["severity"] == "error"}
        got_all = {f["check"] for f in compare(original, rewrite)}
        ok = must_have <= got and not (got_all if "*" in must_not else must_not & got)
        if not ok:
            failed += 1
            print(
                f"FAIL  {name}\n      expected errors {sorted(must_have)}, "
                f"forbidden {sorted(must_not)}\n      got {sorted(got_all)}"
            )
            print("      " + render(compare(original, rewrite)).replace("\n", "\n      "))
        else:
            print(f"ok    {name}")

    swap = {
        (f["severity"], f["check"])
        for f in compare(
            "You had better not overwrite the file.",
            "You should not overwrite the file.",
        )
    }
    total = len(SELFTEST) + 1
    # RESULT line and severity mapping
    rr = result_of(compare("The result suggests it helps.", "The result proves it helps."))
    if rr != "FAIL":
        failed += 1
        print("FAIL  strengthened claim must give RESULT: FAIL, got", rr)
    total += 1
    if ("warn", "modal.not-recommend.soft") in swap:
        print("ok    had better not -> should not produces a warning")
    else:
        failed += 1
        print(
            "FAIL  had better not -> should not produced no soft-recommend warning:",
            sorted(swap),
        )
    print(f"\n{total - failed}/{total} passed")
    return 1 if failed else 0


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line checker and return its process exit code."""
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("original", nargs="?")
    ap.add_argument("rewrite", nargs="?")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true", help="warnings also fail the run")
    ap.add_argument(
        "--ignore",
        default="",
        help="comma-separated check names to skip (prefix match)",
    )
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.original or not args.rewrite:
        ap.print_usage(sys.stderr)
        return 2
    if args.original == "-" and args.rewrite == "-":
        print("Only one of ORIGINAL/REWRITE can be stdin.", file=sys.stderr)
        return 2

    findings = compare(_read(args.original), _read(args.rewrite))
    ignore = [s.strip() for s in args.ignore.split(",") if s.strip()]
    findings = [f for f in findings if not any(f["check"].startswith(i) for i in ignore)]

    if args.json:
        print(
            json.dumps(
                {"result": result_of(findings, args.strict), "findings": findings},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(render(findings, strict=args.strict))
    failing = [f for f in findings if f["severity"] == "error" or args.strict]
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
