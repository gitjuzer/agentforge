"""
Adaptive model router for AgentForge.

Analyzes incoming tasks, scores their complexity, and selects the optimal
Claude model (opus / sonnet / haiku) based on a multi-signal decision
function that accounts for complexity, skill confidence, cost budget,
latency requirements, and historical success rates.

Key components
--------------
- **TaskComplexityScorer** -- heuristic complexity analysis (1-10 scale)
- **ModelSelector** -- multi-signal model selection with skill-matrix lookup
- **FallbackEscalator** -- automatic escalation chain on failure
- **CostOptimizer** -- budget enforcement and cost-aware routing
- **route_task()** -- single async entry-point that returns (model, reasoning)
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import ExecutionLog, ModelProfile, SkillScore

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------

class ModelTier(str, Enum):
    """Available Claude model tiers ordered from cheapest to most capable."""

    HAIKU = "haiku"
    SONNET = "sonnet"
    OPUS = "opus"


# Escalation chain (lowest -> highest capability).
ESCALATION_CHAIN: List[ModelTier] = [ModelTier.HAIKU, ModelTier.SONNET, ModelTier.OPUS]

# Approximate cost-per-1K-token multipliers (relative to haiku = 1.0).
RELATIVE_COST: Dict[ModelTier, float] = {
    ModelTier.HAIKU: 1.0,
    ModelTier.SONNET: 4.0,
    ModelTier.OPUS: 15.0,
}


@dataclass(frozen=True)
class RoutingConstraints:
    """User- or system-supplied constraints for a single routing decision."""

    max_latency_ms: Optional[float] = None
    max_cost_usd: Optional[float] = None
    preferred_model: Optional[ModelTier] = None
    require_model: Optional[ModelTier] = None


@dataclass(frozen=True)
class RoutingDecision:
    """Immutable result of a routing decision."""

    selected_model: ModelTier
    complexity_score: float
    reasoning: str
    estimated_cost: float
    fallback_chain: List[ModelTier]
    is_swarm: bool = False
    swarm_personas: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Keyword banks for complexity heuristics
# ---------------------------------------------------------------------------

_HIGH_COMPLEXITY_KEYWORDS: frozenset[str] = frozenset({
    "architect", "architecture", "design", "distributed", "scalable",
    "migration", "refactor", "optimize", "performance", "security",
    "concurrency", "async", "microservice", "orchestrat", "pipeline",
    "infrastructure", "deploy", "ci/cd", "kubernetes", "terraform",
    "database schema", "data model", "event-driven", "saga", "cqrs",
    "machine learning", "ml pipeline", "training", "fine-tun",
})

_MEDIUM_COMPLEXITY_KEYWORDS: frozenset[str] = frozenset({
    "implement", "integrate", "api", "endpoint", "service",
    "authentication", "authorization", "middleware", "validation",
    "query", "mutation", "websocket", "stream", "cache", "index",
    "test suite", "integration test", "e2e", "error handling",
})

_LOW_COMPLEXITY_KEYWORDS: frozenset[str] = frozenset({
    "fix typo", "rename", "update readme", "add comment", "bump version",
    "simple", "trivial", "small change", "formatting", "lint",
    "todo", "stub", "placeholder", "boilerplate", "template",
})


# ---------------------------------------------------------------------------
# TaskComplexityScorer
# ---------------------------------------------------------------------------

class TaskComplexityScorer:
    """Score task complexity on a 1-10 scale using lightweight heuristics.

    Signals used
    ------------
    1. Token / word count of the description.
    2. Keyword analysis (high / medium / low complexity vocabulary).
    3. Code-vs-prose ratio (presence of code fences, file paths, etc.).
    4. Explicit or inferred dependency count.
    """

    # Thresholds ----------------------------------------------------------

    SHORT_DESCRIPTION_WORDS: int = 20
    LONG_DESCRIPTION_WORDS: int = 200

    def score(self, description: str, *, dependencies: Optional[List[str]] = None) -> float:
        """Return a complexity score in [1.0, 10.0]."""
        if not description or not description.strip():
            return 1.0

        text = description.lower()
        signals: List[float] = []

        # --- 1. Length signal (0-10) ---
        word_count = len(text.split())
        length_score = min(10.0, max(1.0, (word_count / self.LONG_DESCRIPTION_WORDS) * 10.0))
        signals.append(length_score)

        # --- 2. Keyword signal (0-10) ---
        high_hits = sum(1 for kw in _HIGH_COMPLEXITY_KEYWORDS if kw in text)
        med_hits = sum(1 for kw in _MEDIUM_COMPLEXITY_KEYWORDS if kw in text)
        low_hits = sum(1 for kw in _LOW_COMPLEXITY_KEYWORDS if kw in text)

        keyword_score = min(10.0, (high_hits * 2.5) + (med_hits * 1.2) - (low_hits * 1.5))
        keyword_score = max(1.0, keyword_score)
        signals.append(keyword_score)

        # --- 3. Code-vs-prose signal (0-10) ---
        code_fence_count = text.count("```")
        file_path_count = len(re.findall(r"[\w/\\]+\.\w{1,5}", text))
        code_ratio_score = min(10.0, 1.0 + code_fence_count * 1.5 + file_path_count * 0.5)
        signals.append(code_ratio_score)

        # --- 4. Dependency signal (0-10) ---
        dep_count = len(dependencies) if dependencies else 0
        # Also try to detect implicit dependencies in the text.
        implicit_deps = len(re.findall(
            r"\b(?:depends on|requires|after|blocked by|prerequisite)\b", text
        ))
        dep_score = min(10.0, 1.0 + (dep_count + implicit_deps) * 1.5)
        signals.append(dep_score)

        # --- Weighted combination ---
        weights = [0.15, 0.40, 0.20, 0.25]
        raw = sum(s * w for s, w in zip(signals, weights))
        return round(min(10.0, max(1.0, raw)), 2)


# ---------------------------------------------------------------------------
# ModelSelector
# ---------------------------------------------------------------------------

class ModelSelector:
    """Select the optimal model for a task using multiple signals.

    Decision pipeline
    -----------------
    1. Hard constraint check (``require_model``, latency ceiling).
    2. Skill-matrix lookup: model x task_type -> confidence.
    3. Complexity-based tier mapping.
    4. Cost optimization pass.
    5. Historical success rate adjustment.
    """

    # Complexity-to-tier defaults when no skill data exists.
    _COMPLEXITY_TIER_MAP: List[Tuple[float, ModelTier]] = [
        (3.5, ModelTier.HAIKU),
        (6.5, ModelTier.SONNET),
        (10.0, ModelTier.OPUS),
    ]

    # Minimum acceptable confidence from the skill matrix.
    CONFIDENCE_THRESHOLD: float = 0.60

    # Minimum acceptable historical success rate.
    SUCCESS_RATE_FLOOR: float = 0.70

    def __init__(self, db_session: AsyncSession) -> None:
        self._db = db_session

    # -- public ------------------------------------------------------------

    async def select(
        self,
        task_type: str,
        complexity: float,
        constraints: RoutingConstraints,
    ) -> Tuple[ModelTier, str]:
        """Return ``(model_tier, human-readable reasoning)``."""

        # Hard override
        if constraints.require_model is not None:
            return (
                constraints.require_model,
                f"Hard constraint: model forced to {constraints.require_model.value}",
            )

        # Gather signals concurrently-ish (all go through the same session).
        skill_scores = await self._get_skill_scores(task_type)
        profiles = await self._get_model_profiles(task_type)

        reasoning_parts: List[str] = []

        # Step 1: complexity-based default tier
        tier = self._tier_from_complexity(complexity)
        reasoning_parts.append(
            f"Complexity {complexity:.1f} maps to default tier '{tier.value}'"
        )

        # Step 2: skill matrix override
        if skill_scores:
            best_skill_model = self._best_by_skill(skill_scores)
            if best_skill_model and best_skill_model != tier:
                reasoning_parts.append(
                    f"Skill matrix prefers '{best_skill_model.value}' for task type "
                    f"'{task_type}' (score={skill_scores.get(best_skill_model, 0)})"
                )
                tier = best_skill_model

        # Step 3: latency guard -- demote if model is too slow
        if constraints.max_latency_ms is not None and profiles:
            tier = self._apply_latency_guard(tier, profiles, constraints.max_latency_ms, reasoning_parts)

        # Step 4: success-rate guard
        if profiles:
            tier = self._apply_success_guard(tier, profiles, reasoning_parts)

        # Step 5: preference hint (soft)
        if constraints.preferred_model is not None and constraints.preferred_model != tier:
            # Only honour if the preferred model has acceptable quality.
            pref = constraints.preferred_model
            pref_ok = True
            if pref in profiles and profiles[pref].get("success_rate", 1.0) < self.SUCCESS_RATE_FLOOR:
                pref_ok = False
            if pref_ok:
                reasoning_parts.append(
                    f"Honouring soft preference for '{pref.value}'"
                )
                tier = pref

        reasoning = "; ".join(reasoning_parts)
        return tier, reasoning

    # -- private helpers ---------------------------------------------------

    def _tier_from_complexity(self, complexity: float) -> ModelTier:
        for threshold, tier in self._COMPLEXITY_TIER_MAP:
            if complexity <= threshold:
                return tier
        return ModelTier.OPUS

    def _best_by_skill(self, scores: Dict[ModelTier, float]) -> Optional[ModelTier]:
        """Return the model with highest skill score above threshold."""
        candidates = {m: s for m, s in scores.items() if s >= self.CONFIDENCE_THRESHOLD * 100}
        if not candidates:
            return None
        return max(candidates, key=candidates.get)  # type: ignore[arg-type]

    def _apply_latency_guard(
        self,
        tier: ModelTier,
        profiles: Dict[ModelTier, Dict[str, Any]],
        max_latency: float,
        reasoning: List[str],
    ) -> ModelTier:
        """Demote to a faster model if the current tier is too slow."""
        if tier in profiles:
            avg_lat = profiles[tier].get("avg_latency_ms", 0.0)
            if avg_lat > max_latency:
                # Walk down the escalation chain.
                idx = ESCALATION_CHAIN.index(tier)
                while idx > 0:
                    idx -= 1
                    candidate = ESCALATION_CHAIN[idx]
                    cand_lat = profiles.get(candidate, {}).get("avg_latency_ms", 0.0)
                    if cand_lat <= max_latency or cand_lat == 0.0:
                        reasoning.append(
                            f"Demoted from '{tier.value}' to '{candidate.value}' "
                            f"due to latency constraint ({avg_lat:.0f}ms > {max_latency:.0f}ms)"
                        )
                        return candidate
        return tier

    def _apply_success_guard(
        self,
        tier: ModelTier,
        profiles: Dict[ModelTier, Dict[str, Any]],
        reasoning: List[str],
    ) -> ModelTier:
        """Promote if the current tier has unacceptable success rate."""
        if tier in profiles:
            sr = profiles[tier].get("success_rate", 1.0)
            if sr < self.SUCCESS_RATE_FLOOR:
                idx = ESCALATION_CHAIN.index(tier)
                if idx < len(ESCALATION_CHAIN) - 1:
                    promoted = ESCALATION_CHAIN[idx + 1]
                    reasoning.append(
                        f"Promoted from '{tier.value}' to '{promoted.value}' "
                        f"because success rate {sr:.0%} < {self.SUCCESS_RATE_FLOOR:.0%}"
                    )
                    return promoted
        return tier

    # -- DB helpers --------------------------------------------------------

    async def _get_skill_scores(self, task_type: str) -> Dict[ModelTier, float]:
        """Load the latest SkillScore rows for *task_type* keyed by model."""
        stmt = select(SkillScore).where(SkillScore.skill_name == task_type)
        result = await self._db.execute(stmt)
        rows = result.scalars().all()
        mapping: Dict[ModelTier, float] = {}
        for row in rows:
            try:
                tier = ModelTier(row.model_name)
            except ValueError:
                continue
            mapping[tier] = float(row.score)
        return mapping

    async def _get_model_profiles(self, task_type: str) -> Dict[ModelTier, Dict[str, Any]]:
        """Load ModelProfile rows for *task_type*."""
        stmt = select(ModelProfile).where(ModelProfile.task_type == task_type)
        result = await self._db.execute(stmt)
        rows = result.scalars().all()
        mapping: Dict[ModelTier, Dict[str, Any]] = {}
        for row in rows:
            try:
                tier = ModelTier(row.model_name)
            except ValueError:
                continue
            mapping[tier] = {
                "success_rate": row.success_rate,
                "avg_latency_ms": row.avg_latency_ms,
                "avg_cost": row.avg_cost,
                "total_tasks": row.total_tasks,
            }
        return mapping


# ---------------------------------------------------------------------------
# FallbackEscalator
# ---------------------------------------------------------------------------

class FallbackEscalator:
    """Manage automatic escalation when a model fails or returns low quality.

    Escalation order: haiku -> sonnet -> opus.
    Once opus fails the task is marked as requiring human intervention.
    """

    MAX_RETRIES_PER_TIER: int = 1

    def __init__(self) -> None:
        # Track retry counts per (task_id, model) to avoid infinite loops.
        self._retry_ledger: Dict[Tuple[str, ModelTier], int] = {}

    def next_model(
        self,
        current: ModelTier,
        task_id: str,
        error: Optional[str] = None,
        quality_score: Optional[float] = None,
    ) -> Optional[ModelTier]:
        """Return the next tier to try, or ``None`` if escalation is exhausted.

        Parameters
        ----------
        current:
            The model tier that just failed or produced low quality.
        task_id:
            Unique task identifier for retry tracking.
        error:
            Optional error message from the failed attempt.
        quality_score:
            Optional quality rating (0-1). Triggers escalation if < 0.5.
        """
        key = (task_id, current)
        retries = self._retry_ledger.get(key, 0)

        if retries < self.MAX_RETRIES_PER_TIER:
            # Allow one retry at the same tier before escalating.
            self._retry_ledger[key] = retries + 1
            logger.info(
                "Retrying task %s on %s (attempt %d). error=%s quality=%s",
                task_id, current.value, retries + 1, error, quality_score,
            )
            return current

        # Escalate to next tier.
        try:
            idx = ESCALATION_CHAIN.index(current)
        except ValueError:
            return None

        if idx >= len(ESCALATION_CHAIN) - 1:
            logger.warning(
                "Escalation exhausted for task %s. Already at %s.",
                task_id, current.value,
            )
            return None

        next_tier = ESCALATION_CHAIN[idx + 1]
        logger.info(
            "Escalating task %s from %s to %s. error=%s quality=%s",
            task_id, current.value, next_tier.value, error, quality_score,
        )
        return next_tier

    def reset(self, task_id: str) -> None:
        """Clear retry state for a task (e.g. after success)."""
        keys_to_remove = [k for k in self._retry_ledger if k[0] == task_id]
        for k in keys_to_remove:
            del self._retry_ledger[k]


# ---------------------------------------------------------------------------
# CostOptimizer
# ---------------------------------------------------------------------------

@dataclass
class BudgetWindow:
    """Rolling cost-tracking window."""

    window_start: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    window_hours: int = 24
    budget_usd: float = 50.0
    spent_usd: float = 0.0

    @property
    def remaining_usd(self) -> float:
        return max(0.0, self.budget_usd - self.spent_usd)

    @property
    def utilization_pct(self) -> float:
        if self.budget_usd == 0:
            return 100.0
        return (self.spent_usd / self.budget_usd) * 100.0

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.window_start + timedelta(hours=self.window_hours)


class CostOptimizer:
    """Track spending and enforce budget constraints.

    Strategy: prefer the cheapest model whose expected quality exceeds the
    quality threshold for the task. Automatically downgrade when budget is
    tight, and block requests when the budget is exhausted.
    """

    # When budget utilization exceeds this %, start preferring cheaper models.
    SOFT_BUDGET_THRESHOLD_PCT: float = 75.0

    # Quality score (0-1) below which we refuse to downgrade further.
    MINIMUM_QUALITY_THRESHOLD: float = 0.50

    def __init__(self, budget: Optional[BudgetWindow] = None) -> None:
        self._budget = budget or BudgetWindow()

    @property
    def budget(self) -> BudgetWindow:
        return self._budget

    def record_spend(self, amount_usd: float) -> None:
        """Record a completed spend against the current window."""
        if self._budget.is_expired():
            self._reset_window()
        self._budget.spent_usd += amount_usd
        logger.debug(
            "Recorded spend $%.4f. Budget: $%.2f / $%.2f (%.1f%%)",
            amount_usd, self._budget.spent_usd, self._budget.budget_usd,
            self._budget.utilization_pct,
        )

    def estimate_cost(self, model: ModelTier, estimated_tokens: int) -> float:
        """Rough cost estimate based on relative cost multipliers.

        Uses a base rate of $0.00025 per 1K tokens (haiku-scale) as a reference.
        """
        base_rate_per_1k = 0.00025
        return (estimated_tokens / 1000.0) * base_rate_per_1k * RELATIVE_COST[model]

    def can_afford(self, model: ModelTier, estimated_tokens: int) -> bool:
        """Check whether the budget can cover a request to *model*."""
        if self._budget.is_expired():
            self._reset_window()
        cost = self.estimate_cost(model, estimated_tokens)
        return cost <= self._budget.remaining_usd

    def maybe_downgrade(
        self,
        selected: ModelTier,
        skill_scores: Dict[ModelTier, float],
    ) -> Tuple[ModelTier, Optional[str]]:
        """Attempt to downgrade to a cheaper model if the budget is under pressure.

        Returns ``(model, reason_or_None)``.
        """
        if self._budget.utilization_pct < self.SOFT_BUDGET_THRESHOLD_PCT:
            return selected, None

        idx = ESCALATION_CHAIN.index(selected)
        for candidate_idx in range(idx - 1, -1, -1):
            candidate = ESCALATION_CHAIN[candidate_idx]
            quality = skill_scores.get(candidate, 0.0) / 100.0
            if quality >= self.MINIMUM_QUALITY_THRESHOLD:
                reason = (
                    f"Budget pressure ({self._budget.utilization_pct:.0f}% used). "
                    f"Downgraded from '{selected.value}' to '{candidate.value}' "
                    f"(quality={quality:.0%} >= {self.MINIMUM_QUALITY_THRESHOLD:.0%})"
                )
                logger.info(reason)
                return candidate, reason

        return selected, None

    def set_budget(self, budget_usd: float, window_hours: int = 24) -> None:
        """Reconfigure the budget window."""
        self._budget = BudgetWindow(
            window_start=datetime.now(timezone.utc),
            window_hours=window_hours,
            budget_usd=budget_usd,
        )

    def _reset_window(self) -> None:
        self._budget = BudgetWindow(
            window_hours=self._budget.window_hours,
            budget_usd=self._budget.budget_usd,
        )


# ---------------------------------------------------------------------------
# Top-level routing function
# ---------------------------------------------------------------------------

_scorer = TaskComplexityScorer()
_escalator = FallbackEscalator()
_optimizer = CostOptimizer()


async def route_task(
    description: str,
    task_type: str,
    db_session: AsyncSession,
    *,
    constraints: Optional[RoutingConstraints] = None,
    dependencies: Optional[List[str]] = None,
    estimated_tokens: int = 2000,
) -> RoutingDecision:
    """Primary entry-point: analyse a task and return a routing decision.

    Parameters
    ----------
    description:
        Natural-language description of the task.
    task_type:
        Skill / category label (e.g. ``"code_generation"``, ``"debugging"``).
    db_session:
        Active async SQLAlchemy session for profile / skill lookups.
    constraints:
        Optional hard and soft routing constraints.
    dependencies:
        Optional list of dependency identifiers for complexity scoring.
    estimated_tokens:
        Expected token consumption (used for cost estimation).

    Returns
    -------
    RoutingDecision
        Contains the selected model, complexity score, reasoning string,
        estimated cost, and the remaining fallback chain.
    """
    constraints = constraints or RoutingConstraints()

    # 1. Score complexity
    complexity = _scorer.score(description, dependencies=dependencies)

    is_swarm = False
    swarm_personas = []
    if complexity >= 8.0 or task_type.lower() in ("architecture", "design", "planning"):
        is_swarm = True
        swarm_personas = ["feature_developer", "qa_tester", "security_auditor"]
        swarm_reasoning = "High complexity/Architecture task -> Swarm dispatched. "
    else:
        swarm_reasoning = ""

    # 2. Select model
    selector = ModelSelector(db_session)
    model, reasoning = await selector.select(task_type, complexity, constraints)

    # 3. Cost optimization pass
    skill_scores = await selector._get_skill_scores(task_type)
    downgraded_model, cost_reason = _optimizer.maybe_downgrade(model, skill_scores)
    if cost_reason:
        model = downgraded_model
        reasoning = f"{reasoning}; {cost_reason}"

    # 4. Budget affordability check
    if not _optimizer.can_afford(model, estimated_tokens):
        # Try to find any affordable model.
        for candidate in reversed(ESCALATION_CHAIN):
            if _optimizer.can_afford(candidate, estimated_tokens):
                reasoning += (
                    f"; Budget override: cannot afford '{model.value}', "
                    f"falling back to '{candidate.value}'"
                )
                model = candidate
                break
        else:
            reasoning += "; WARNING: budget exhausted for all models"

    # 5. Build fallback chain (models above the selected one).
    idx = ESCALATION_CHAIN.index(model)
    fallback_chain = ESCALATION_CHAIN[idx + 1:]

    estimated_cost = _optimizer.estimate_cost(model, estimated_tokens)

    logger.info(
        "Routed task (type=%s, complexity=%.1f) -> %s. %s",
        task_type, complexity, model.value, reasoning,
    )

    return RoutingDecision(
        selected_model=model,
        complexity_score=complexity,
        reasoning=swarm_reasoning + reasoning,
        estimated_cost=estimated_cost,
        fallback_chain=fallback_chain,
        is_swarm=is_swarm,
        swarm_personas=swarm_personas,
    )


def get_escalator() -> FallbackEscalator:
    """Return the module-level FallbackEscalator singleton."""
    return _escalator


def get_cost_optimizer() -> CostOptimizer:
    """Return the module-level CostOptimizer singleton."""
    return _optimizer
