"""Core constants, exceptions, and shared helper models for skill-bunker."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

SCHEMA_VERSION = 1

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_SECURITY_GATE = 2
EXIT_DUPLICATE = 3

VALID_STATUSES = (
    "inbox",
    "analyzed",
    "trialing",
    "adopted",
    "customized",
    "rejected",
    "archived",
)

VALID_EVAL_LEVELS = ("L0", "L1", "L2", "L3")

VALID_STAGES = (
    "planning",
    "design",
    "coding",
    "testing",
    "review",
    "debugging",
    "optimization",
    "deploy",
    "docs",
    "research",
    "writing",
    "analysis",
    "automation",
    "life",
)

VALID_SKILL_TYPES = (
    "guidelines",
    "workflow",
    "tool-wrapper",
    "template",
    "audit",
)

BUILTIN_META_SKILLS = (
    "bunker-intake",
    "bunker-craft",
    "bunker-dispatch",
)

RISK_ORDER = {"unknown": 0, "low": 1, "medium": 2, "high": 3}


class SkillBunkerError(Exception):
    """Base error with structured CLI exit code and optional details payload."""

    exit_code: int = EXIT_ERROR

    def __init__(self, message: str, *, details: dict[str, Any] | None = None, exit_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}
        if exit_code is not None:
            self.exit_code = exit_code


class WorkspaceNotFoundError(SkillBunkerError):
    exit_code = EXIT_ERROR


class SkillNotFoundError(SkillBunkerError):
    exit_code = EXIT_ERROR


class SecurityGateError(SkillBunkerError):
    exit_code = EXIT_SECURITY_GATE


class DuplicateSkillError(SkillBunkerError):
    exit_code = EXIT_DUPLICATE


def now_iso() -> str:
    """Return current local timestamp in ISO-8601 format with timezone offset."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slugify(text: str) -> str:
    """Normalize a skill name or slug into lowercase hyphenated ASCII/word chars."""
    value = text.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    return value or "unnamed-skill"


def category_matches(skill_category: str, pattern: str) -> bool:
    """Support exact match or hierarchical prefix match (e.g. 'work' or 'work/*')."""
    cat = (skill_category or "").strip().lower()
    pat = (pattern or "").strip().lower()
    if not pat:
        return True
    if pat.endswith("/*"):
        prefix = pat[:-2].rstrip("/")
        return cat == prefix or cat.startswith(prefix + "/")
    if pat.endswith("/"):
        prefix = pat.rstrip("/")
        return cat == prefix or cat.startswith(prefix + "/")
    return cat == pat or cat.startswith(pat + "/")


def active_variant_section(meta: dict[str, Any], section: str) -> dict[str, Any]:
    """Return the active variant block (falling back to upstream/custom) for security/metrics/environment."""
    block = meta.get(section) or {}
    v = meta.get("active_variant", "upstream")
    return block.get(v) or block.get("upstream") or block.get("custom") or {}
