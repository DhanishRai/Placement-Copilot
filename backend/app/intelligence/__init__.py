"""Intelligence layer for skill normalization, matching, and readiness scoring."""

from app.intelligence.readiness_score import (
    ReadinessScoreResult,
    ReadinessScoringConfig,
    calculate_readiness_score,
)
from app.intelligence.skill_matcher import (
    DISTINCT_TECHNOLOGY_PAIRS,
    SKILL_ALIASES,
    EvaluationMetrics,
    NormalizedSkill,
    SemanticModelUnavailableError,
    SemanticSkillMatcher,
    SemanticSkillMatchSummary,
    SkillMatchResult,
    SkillMatchSummary,
    canonical_skill_key,
    cosine_similarity,
    deduplicate_skills,
    evaluate_skill_pair_matcher,
    match_profile_to_market,
    match_profile_to_market_semantic,
    match_skills,
    match_skills_semantic,
    normalize_skill,
)

__all__ = [
    "DISTINCT_TECHNOLOGY_PAIRS",
    "ReadinessScoreResult",
    "ReadinessScoringConfig",
    "SKILL_ALIASES",
    "calculate_readiness_score",
    "EvaluationMetrics",
    "NormalizedSkill",
    "SemanticModelUnavailableError",
    "SemanticSkillMatcher",
    "SemanticSkillMatchSummary",
    "SkillMatchResult",
    "SkillMatchSummary",
    "canonical_skill_key",
    "cosine_similarity",
    "deduplicate_skills",
    "evaluate_skill_pair_matcher",
    "match_profile_to_market",
    "match_profile_to_market_semantic",
    "match_skills",
    "match_skills_semantic",
    "normalize_skill",
]

