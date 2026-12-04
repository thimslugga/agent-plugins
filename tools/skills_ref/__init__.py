"""Reference library for Agent Skills."""

from skills_ref.errors import ParseError, SkillError, ValidationError
from skills_ref.models import SkillProperties
from skills_ref.parser import find_skill_md, read_properties
from skills_ref.prompt import to_prompt
from skills_ref.validator import validate

__all__ = [
    "ParseError",
    "SkillError",
    "SkillProperties",
    "ValidationError",
    "find_skill_md",
    "read_properties",
    "to_prompt",
    "validate",
]

__version__ = "0.1.0"
