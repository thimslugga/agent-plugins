#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx"]
# ///

"""decide.py — constrained decision via local llama-server.

Run: uv run decide.py
"""

import json
from typing import TypedDict

import httpx

# Decisions reported with less confidence than this are escalated instead.
MIN_CONFIDENCE = 0.7

SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["approve", "deny", "escalate"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "reason": {"type": "string", "maxLength": 200},
    },
    "required": ["decision", "confidence", "reason"],
    "additionalProperties": False,
}


class Decision(TypedDict):
    """Decision object returned by the model, as described by ``SCHEMA``."""

    decision: str
    confidence: float
    reason: str


def decide(context: str, base: str = "http://127.0.0.1:8080") -> Decision:
    """Ask the local llama-server for a schema-constrained decision.

    Args:
        context: Description of the situation to decide on.
        base: Base URL of the llama-server instance.

    Returns:
        The decision object matching ``SCHEMA``; low-confidence decisions are
        replaced with "escalate".
    """
    r = httpx.post(
        f"{base}/v1/chat/completions",
        json={
            "messages": [
                {
                    "role": "system",
                    "content": "You are a decision engine. Output only JSON matching the schema.",
                },
                {"role": "user", "content": context},
            ],
            # llama-server compiles the schema to a GBNF grammar, so invalid output can't be sampled
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "decision", "schema": SCHEMA},
            },
            "temperature": 0,
            "seed": 42,
        },
        timeout=120,
    )
    r.raise_for_status()
    out: Decision = json.loads(r.json()["choices"][0]["message"]["content"])
    if out["confidence"] < MIN_CONFIDENCE:
        out["decision"] = "escalate"  # don't trust low-confidence calls
    return out


if __name__ == "__main__":
    print(decide("Garage door open 45 min, nobody home, 11pm. Close it?"))
