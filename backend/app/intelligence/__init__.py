"""Intelligence layer for skill normalization, matching, and readiness scoring."""

from app.intelligence.skill_matcher import (
    SKILL_ALIASES,
    NormalizedSkill,
    SkillMatchResult,
    SkillMatchSummary,
    canonical_skill_key,
    deduplicate_skills,
    match_profile_to_market,
    match_skills,
    normalize_skill,
)

__all__ = [
    "SKILL_ALIASES",
    "NormalizedSkill",
    "SkillMatchResult",
    "SkillMatchSummary",
    "canonical_skill_key",
    "deduplicate_skills",
    "match_profile_to_market",
    "match_skills",
    "normalize_skill",
]

