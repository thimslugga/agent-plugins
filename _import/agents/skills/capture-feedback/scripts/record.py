"""Record one user feedback comment locally and print its JSON file path."""

import argparse
from datetime import datetime, UTC
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

CATEGORIES = (
    "accuracy",
    "clarity",
    "complexity",
    "interpretation",
    "other",
    "performance",
    "positive",
    "repetition",
    "search-quality",
)


def default_directory() -> Path:
    """Locate the user's persistent feedback directory."""
    data_home = Path(os.environ.get("XDG_DATA_HOME", ""))
    if not data_home.is_absolute():
        data_home = Path.home() / ".local" / "share"
    return data_home / "capture-feedback"


def save_record(directory: Path, record: dict[str, str | None]) -> Path:
    """Publish a complete, owner-readable JSON file for this comment."""
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    destination = directory / f"{uuid4()}.json"
    with TemporaryDirectory(dir=directory, prefix=".feedback-") as staging:
        pending = Path(staging) / destination.name
        pending.touch(mode=0o600)
        pending.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        pending.replace(destination)
    return destination


def main() -> int:
    """Read the comment from stdin, save it, and report the outcome."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--category", choices=CATEGORIES, required=True)
    parser.add_argument("--skill", help="Name of the skill the comment concerns")
    parser.add_argument("--context", help="One sentence describing the interaction")
    parser.add_argument("--directory", type=Path, help="Override the feedback directory")
    args = parser.parse_args()
    if sys.stdin.isatty():
        parser.error("Supply the feedback text via standard input.")
    try:
        feedback = sys.stdin.buffer.read().decode("utf-8").removesuffix("\n")
        if not feedback.strip():
            parser.error("Feedback must contain text.")
        directory = args.directory if args.directory is not None else default_directory()
        path = save_record(
            directory.absolute(),
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "category": args.category,
                "skill": args.skill,
                "feedback": feedback,
                "context": args.context,
            },
        )
    except (OSError, UnicodeError) as exc:
        sys.stderr.write(f"Could not record feedback: {exc}\n")
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
