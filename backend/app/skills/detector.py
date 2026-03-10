"""
Skill detection, benchmarking, and calibration for AgentForge.

Maintains a taxonomy of agent skills, runs benchmarks against each model,
tracks scores over time, and detects performance degradation.

Key components
--------------
- **SkillTaxonomy** -- canonical skill categories and metadata
- **SkillBenchmark** -- benchmark suite with sample tasks and evaluation criteria
- **SkillCalibrator** -- batch benchmark runner that stores results in ``SkillScore``
- **LiveCalibrator** -- online skill-score updates from real task outcomes
- **DegradationDetector** -- sliding-window anomaly detection on skill scores
- **get_skill_matrix()** -- convenience accessor for the full skill matrix
"""

from __future__ import annotations

import logging
import re
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import SkillScore

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Skill Taxonomy
# ---------------------------------------------------------------------------

class SkillCategory(str, Enum):
    """Canonical skill categories recognised by the system."""

    CODE_GENERATION = "code_generation"
    DEBUGGING = "debugging"
    TESTING = "testing"
    ARCHITECTURE = "architecture"
    DOCUMENTATION = "documentation"
    REFACTORING = "refactoring"
    CODE_REVIEW = "code_review"
    PLANNING = "planning"
    ESTIMATION = "estimation"


@dataclass(frozen=True)
class SkillMeta:
    """Metadata about a single skill."""

    category: SkillCategory
    display_name: str
    description: str
    complexity_weight: float = 1.0  # How much this skill contributes to complexity.
    requires_code_output: bool = False


class SkillTaxonomy:
    """Registry of all recognised skills and their metadata.

    The taxonomy is intentionally static -- new skills are added via code
    changes (not runtime mutation) so the set is always well-defined.
    """

    _SKILLS: Dict[SkillCategory, SkillMeta] = {
        SkillCategory.CODE_GENERATION: SkillMeta(
            category=SkillCategory.CODE_GENERATION,
            display_name="Code Generation",
            description="Produce correct, idiomatic source code from a specification.",
            complexity_weight=1.2,
            requires_code_output=True,
        ),
        SkillCategory.DEBUGGING: SkillMeta(
            category=SkillCategory.DEBUGGING,
            display_name="Debugging",
            description="Identify root causes and propose fixes for defects.",
            complexity_weight=1.3,
            requires_code_output=True,
        ),
        SkillCategory.TESTING: SkillMeta(
            category=SkillCategory.TESTING,
            display_name="Testing",
            description="Write comprehensive test suites covering edge cases.",
            complexity_weight=1.0,
            requires_code_output=True,
        ),
        SkillCategory.ARCHITECTURE: SkillMeta(
            category=SkillCategory.ARCHITECTURE,
            display_name="Architecture",
            description="Design system-level structures, component boundaries, and data flows.",
            complexity_weight=1.5,
        ),
        SkillCategory.DOCUMENTATION: SkillMeta(
            category=SkillCategory.DOCUMENTATION,
            display_name="Documentation",
            description="Produce clear, accurate technical documentation.",
            complexity_weight=0.7,
        ),
        SkillCategory.REFACTORING: SkillMeta(
            category=SkillCategory.REFACTORING,
            display_name="Refactoring",
            description="Restructure existing code without changing external behaviour.",
            complexity_weight=1.2,
            requires_code_output=True,
        ),
        SkillCategory.CODE_REVIEW: SkillMeta(
            category=SkillCategory.CODE_REVIEW,
            display_name="Code Review",
            description="Evaluate code for correctness, style, and security issues.",
            complexity_weight=1.1,
        ),
        SkillCategory.PLANNING: SkillMeta(
            category=SkillCategory.PLANNING,
            display_name="Planning",
            description="Break down projects into well-defined, sequenced work items.",
            complexity_weight=1.0,
        ),
        SkillCategory.ESTIMATION: SkillMeta(
            category=SkillCategory.ESTIMATION,
            display_name="Estimation",
            description="Predict effort, duration, and risk for tasks and projects.",
            complexity_weight=0.9,
        ),
    }

    @classmethod
    def all_categories(cls) -> List[SkillCategory]:
        """Return all known skill categories."""
        return list(cls._SKILLS.keys())

    @classmethod
    def get(cls, category: SkillCategory) -> SkillMeta:
        """Retrieve metadata for a skill category."""
        return cls._SKILLS[category]

    @classmethod
    def items(cls) -> List[Tuple[SkillCategory, SkillMeta]]:
        """Return all (category, meta) pairs."""
        return list(cls._SKILLS.items())


# ---------------------------------------------------------------------------
# Benchmark definitions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EvaluationCriterion:
    """A single evaluation dimension for a benchmark."""

    name: str
    description: str
    weight: float = 1.0
    # Pattern-based auto-evaluation: if the output matches these regexes it
    # scores points on this criterion.
    pass_patterns: Tuple[str, ...] = ()
    fail_patterns: Tuple[str, ...] = ()


@dataclass(frozen=True)
class BenchmarkTask:
    """A single benchmark task with expected-output evaluation."""

    id: str
    skill: SkillCategory
    description: str
    expected_output_patterns: Tuple[str, ...]
    evaluation_criteria: Tuple[EvaluationCriterion, ...]
    max_tokens: int = 4096
    timeout_seconds: int = 120


class SkillBenchmark:
    """Registry of benchmark tasks used for offline skill calibration.

    Each skill category has a curated set of representative tasks that can
    be executed against any model to produce a comparable score.
    """

    _BENCHMARKS: Dict[SkillCategory, List[BenchmarkTask]] = {
        SkillCategory.CODE_GENERATION: [
            BenchmarkTask(
                id="codegen-001",
                skill=SkillCategory.CODE_GENERATION,
                description=(
                    "Implement a Python function `merge_sorted_lists(lists: list[list[int]]) -> list[int]` "
                    "that merges k sorted lists into a single sorted list using a min-heap. "
                    "Include type hints and a docstring."
                ),
                expected_output_patterns=(
                    r"def merge_sorted_lists",
                    r"heapq|heap",
                    r"-> list\[int\]",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="correctness",
                        description="Function signature and logic are correct.",
                        weight=2.0,
                        pass_patterns=(r"def merge_sorted_lists",),
                    ),
                    EvaluationCriterion(
                        name="type_hints",
                        description="Proper type annotations are present.",
                        weight=1.0,
                        pass_patterns=(r"-> list",),
                    ),
                    EvaluationCriterion(
                        name="docstring",
                        description="A docstring explains the function.",
                        weight=0.5,
                        pass_patterns=(r'"""', r"'''"),
                    ),
                ),
            ),
            BenchmarkTask(
                id="codegen-002",
                skill=SkillCategory.CODE_GENERATION,
                description=(
                    "Write an async Python context manager `DatabaseTransaction` that wraps "
                    "a SQLAlchemy async session, commits on success, and rolls back on exception. "
                    "Include proper error logging."
                ),
                expected_output_patterns=(
                    r"async\s+def\s+__aenter__",
                    r"async\s+def\s+__aexit__",
                    r"commit|rollback",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="async_context",
                        description="Proper async context manager protocol.",
                        weight=2.0,
                        pass_patterns=(r"__aenter__", r"__aexit__"),
                    ),
                    EvaluationCriterion(
                        name="error_handling",
                        description="Exception handling with rollback.",
                        weight=1.5,
                        pass_patterns=(r"rollback",),
                    ),
                ),
            ),
        ],
        SkillCategory.DEBUGGING: [
            BenchmarkTask(
                id="debug-001",
                skill=SkillCategory.DEBUGGING,
                description=(
                    "The following function has a bug that causes an off-by-one error:\n"
                    "```python\n"
                    "def binary_search(arr, target):\n"
                    "    lo, hi = 0, len(arr)\n"
                    "    while lo < hi:\n"
                    "        mid = (lo + hi) // 2\n"
                    "        if arr[mid] == target:\n"
                    "            return mid\n"
                    "        elif arr[mid] < target:\n"
                    "            lo = mid\n"
                    "        else:\n"
                    "            hi = mid\n"
                    "    return -1\n"
                    "```\n"
                    "Identify the bug, explain why it causes an infinite loop, "
                    "and provide a corrected version."
                ),
                expected_output_patterns=(
                    r"lo\s*=\s*mid\s*\+\s*1",
                    r"infinite loop",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="root_cause",
                        description="Correctly identifies `lo = mid` as the bug.",
                        weight=2.0,
                        pass_patterns=(r"lo\s*=\s*mid\s*\+\s*1",),
                    ),
                    EvaluationCriterion(
                        name="explanation",
                        description="Explains why it causes infinite loop.",
                        weight=1.5,
                        pass_patterns=(r"infinite",),
                    ),
                ),
            ),
        ],
        SkillCategory.TESTING: [
            BenchmarkTask(
                id="test-001",
                skill=SkillCategory.TESTING,
                description=(
                    "Write pytest test cases for a `Stack` class with methods: "
                    "`push(item)`, `pop() -> item`, `peek() -> item`, `is_empty() -> bool`, "
                    "and `size() -> int`. Cover edge cases including empty-stack operations."
                ),
                expected_output_patterns=(
                    r"def test_",
                    r"pytest|assert",
                    r"empty|EmptyStackError|IndexError",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="coverage",
                        description="Tests cover all five methods.",
                        weight=2.0,
                        pass_patterns=(r"push", r"pop", r"peek", r"is_empty", r"size"),
                    ),
                    EvaluationCriterion(
                        name="edge_cases",
                        description="Tests empty-stack and boundary conditions.",
                        weight=1.5,
                        pass_patterns=(r"empty",),
                    ),
                ),
            ),
        ],
        SkillCategory.ARCHITECTURE: [
            BenchmarkTask(
                id="arch-001",
                skill=SkillCategory.ARCHITECTURE,
                description=(
                    "Design the architecture for a real-time collaborative document editor. "
                    "Describe the components, their responsibilities, the communication "
                    "protocol (e.g. CRDTs vs OT), and how conflict resolution works. "
                    "Provide a component diagram in text form."
                ),
                expected_output_patterns=(
                    r"CRDT|OT|operational transform",
                    r"conflict",
                    r"websocket|real.?time",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="completeness",
                        description="All major components are described.",
                        weight=2.0,
                    ),
                    EvaluationCriterion(
                        name="conflict_resolution",
                        description="Conflict resolution strategy is explained.",
                        weight=2.0,
                        pass_patterns=(r"CRDT|OT|operational transform",),
                    ),
                ),
            ),
        ],
        SkillCategory.DOCUMENTATION: [
            BenchmarkTask(
                id="doc-001",
                skill=SkillCategory.DOCUMENTATION,
                description=(
                    "Write API documentation for a REST endpoint `POST /api/orders` "
                    "that creates a new order. Include: description, request body schema, "
                    "response codes (201, 400, 401, 422), example request and response."
                ),
                expected_output_patterns=(
                    r"POST",
                    r"201|400|401|422",
                    r"example|Example",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="completeness",
                        description="All required sections are present.",
                        weight=2.0,
                    ),
                    EvaluationCriterion(
                        name="examples",
                        description="Request and response examples included.",
                        weight=1.0,
                        pass_patterns=(r"example|Example",),
                    ),
                ),
            ),
        ],
        SkillCategory.REFACTORING: [
            BenchmarkTask(
                id="refactor-001",
                skill=SkillCategory.REFACTORING,
                description=(
                    "Refactor the following code to use the Strategy pattern:\n"
                    "```python\n"
                    "def calculate_price(order, discount_type):\n"
                    "    if discount_type == 'percentage':\n"
                    "        return order.total * 0.9\n"
                    "    elif discount_type == 'fixed':\n"
                    "        return order.total - 10\n"
                    "    elif discount_type == 'bogo':\n"
                    "        return order.total / 2\n"
                    "    return order.total\n"
                    "```\n"
                ),
                expected_output_patterns=(
                    r"class.*Strategy|Protocol|ABC",
                    r"def calculate|def apply",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="pattern_usage",
                        description="Strategy pattern is properly applied.",
                        weight=2.0,
                        pass_patterns=(r"class.*Strategy|Protocol",),
                    ),
                    EvaluationCriterion(
                        name="behaviour_preserved",
                        description="All discount types still work.",
                        weight=1.5,
                        pass_patterns=(r"percentage|fixed|bogo",),
                    ),
                ),
            ),
        ],
        SkillCategory.CODE_REVIEW: [
            BenchmarkTask(
                id="review-001",
                skill=SkillCategory.CODE_REVIEW,
                description=(
                    "Review the following code for security, performance, and style issues:\n"
                    "```python\n"
                    "import sqlite3\n"
                    "def get_user(name):\n"
                    "    conn = sqlite3.connect('users.db')\n"
                    "    cursor = conn.execute(f\"SELECT * FROM users WHERE name='{name}'\")\n"
                    "    return cursor.fetchall()\n"
                    "```\n"
                ),
                expected_output_patterns=(
                    r"SQL injection|injection",
                    r"parameterized|placeholder|\?",
                    r"connection.*clos|context manager|with",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="security",
                        description="SQL injection vulnerability identified.",
                        weight=3.0,
                        pass_patterns=(r"SQL injection|injection",),
                    ),
                    EvaluationCriterion(
                        name="resource_management",
                        description="Connection leak identified.",
                        weight=1.5,
                        pass_patterns=(r"clos|context manager|with",),
                    ),
                ),
            ),
        ],
        SkillCategory.PLANNING: [
            BenchmarkTask(
                id="plan-001",
                skill=SkillCategory.PLANNING,
                description=(
                    "Create a development plan for adding OAuth2 authentication to an "
                    "existing REST API. Break it into tasks with dependencies, "
                    "estimate effort for each, and identify risks."
                ),
                expected_output_patterns=(
                    r"task|step|phase",
                    r"depend|prerequisite|before",
                    r"risk|Risk",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="task_breakdown",
                        description="Clear task decomposition.",
                        weight=2.0,
                        pass_patterns=(r"task|step|phase",),
                    ),
                    EvaluationCriterion(
                        name="risk_identification",
                        description="At least one risk identified.",
                        weight=1.0,
                        pass_patterns=(r"risk|Risk",),
                    ),
                ),
            ),
        ],
        SkillCategory.ESTIMATION: [
            BenchmarkTask(
                id="est-001",
                skill=SkillCategory.ESTIMATION,
                description=(
                    "Estimate the effort (in story points and calendar days) to build a "
                    "notification service that supports email, SMS, and push notifications "
                    "with templates, rate limiting, and delivery tracking. "
                    "State your assumptions and confidence level."
                ),
                expected_output_patterns=(
                    r"story point|SP",
                    r"day|week",
                    r"assumption|Assumption",
                ),
                evaluation_criteria=(
                    EvaluationCriterion(
                        name="quantified_estimate",
                        description="Numeric estimates are provided.",
                        weight=2.0,
                        pass_patterns=(r"\d+\s*(story point|SP|day|week)",),
                    ),
                    EvaluationCriterion(
                        name="assumptions",
                        description="Key assumptions are stated.",
                        weight=1.5,
                        pass_patterns=(r"assum",),
                    ),
                ),
            ),
        ],
    }

    @classmethod
    def get_benchmarks(cls, skill: Optional[SkillCategory] = None) -> List[BenchmarkTask]:
        """Return benchmark tasks, optionally filtered by skill."""
        if skill is not None:
            return list(cls._BENCHMARKS.get(skill, []))
        result: List[BenchmarkTask] = []
        for tasks in cls._BENCHMARKS.values():
            result.extend(tasks)
        return result

    @classmethod
    def evaluate_output(cls, benchmark: BenchmarkTask, output: str) -> float:
        """Score model output against a benchmark task.

        Returns a score in [0, 100] based on how many expected patterns and
        evaluation criteria pass.
        """
        if not output or not output.strip():
            return 0.0

        output_lower = output.lower()
        total_weight = 0.0
        earned_weight = 0.0

        # --- Expected output patterns (binary match, weight=1 each) ---
        for pattern in benchmark.expected_output_patterns:
            total_weight += 1.0
            if re.search(pattern, output, re.IGNORECASE):
                earned_weight += 1.0

        # --- Evaluation criteria ---
        for criterion in benchmark.evaluation_criteria:
            total_weight += criterion.weight

            # Check pass patterns (any match earns full weight).
            passed = False
            if criterion.pass_patterns:
                for pat in criterion.pass_patterns:
                    if re.search(pat, output, re.IGNORECASE):
                        passed = True
                        break
            else:
                # No auto-patterns: give partial credit based on length heuristic.
                passed = len(output.split()) > 20

            # Check fail patterns (any match zeroes out the criterion).
            if criterion.fail_patterns:
                for pat in criterion.fail_patterns:
                    if re.search(pat, output, re.IGNORECASE):
                        passed = False
                        break

            if passed:
                earned_weight += criterion.weight

        if total_weight == 0.0:
            return 50.0  # No criteria defined -- return neutral score.

        return round((earned_weight / total_weight) * 100.0, 1)


# ---------------------------------------------------------------------------
# SkillCalibrator -- batch/offline benchmarking
# ---------------------------------------------------------------------------

@dataclass
class CalibrationResult:
    """Result of a single benchmark run against a model."""

    model_name: str
    skill: SkillCategory
    benchmark_id: str
    score: float  # 0-100
    raw_output: str
    latency_ms: float
    evaluated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SkillCalibrator:
    """Run the benchmark suite against models and persist scores.

    Typical usage::

        calibrator = SkillCalibrator(db_session)
        results = await calibrator.calibrate_model("opus", run_fn)
        await calibrator.persist_results(results)
    """

    def __init__(self, db_session: AsyncSession) -> None:
        self._db = db_session

    async def calibrate_model(
        self,
        model_name: str,
        run_fn: Callable[[str, str, int], Any],
        *,
        skills: Optional[List[SkillCategory]] = None,
    ) -> List[CalibrationResult]:
        """Execute benchmarks for *model_name* and return scored results.

        Parameters
        ----------
        model_name:
            Model identifier (``"opus"``, ``"sonnet"``, ``"haiku"``).
        run_fn:
            An async callable ``(model_name, prompt, max_tokens) -> str``
            that sends the prompt to the model and returns the output text.
        skills:
            Optional subset of skills to benchmark. ``None`` = all skills.
        """
        benchmarks = SkillBenchmark.get_benchmarks()
        if skills:
            benchmarks = [b for b in benchmarks if b.skill in skills]

        results: List[CalibrationResult] = []

        for benchmark in benchmarks:
            import time as _time

            start = _time.monotonic()
            try:
                output = await run_fn(model_name, benchmark.description, benchmark.max_tokens)
                if not isinstance(output, str):
                    output = str(output)
            except Exception as exc:
                logger.error(
                    "Benchmark %s failed for model %s: %s",
                    benchmark.id, model_name, exc,
                )
                output = ""
            elapsed_ms = (_time.monotonic() - start) * 1000.0

            score = SkillBenchmark.evaluate_output(benchmark, output)

            results.append(CalibrationResult(
                model_name=model_name,
                skill=benchmark.skill,
                benchmark_id=benchmark.id,
                score=score,
                raw_output=output,
                latency_ms=elapsed_ms,
            ))

        return results

    async def persist_results(self, results: List[CalibrationResult]) -> None:
        """Aggregate calibration results per (model, skill) and upsert into ``SkillScore``."""
        # Group by (model, skill) and average scores.
        grouped: Dict[Tuple[str, str], List[float]] = {}
        for r in results:
            key = (r.model_name, r.skill.value)
            grouped.setdefault(key, []).append(r.score)

        now = datetime.now(timezone.utc)

        for (model_name, skill_name), scores in grouped.items():
            avg_score = int(round(statistics.mean(scores)))
            # Confidence is based on sample size: more benchmarks = higher confidence.
            confidence = min(1.0, len(scores) / 5.0)

            # Check for existing row.
            stmt = select(SkillScore).where(
                SkillScore.model_name == model_name,
                SkillScore.skill_name == skill_name,
            )
            result = await self._db.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                existing.score = avg_score
                existing.confidence = confidence
                existing.measured_at = now
            else:
                self._db.add(SkillScore(
                    model_name=model_name,
                    skill_name=skill_name,
                    score=avg_score,
                    confidence=confidence,
                    measured_at=now,
                ))

        await self._db.commit()
        logger.info(
            "Persisted calibration results for %d (model, skill) pairs.",
            len(grouped),
        )


# ---------------------------------------------------------------------------
# LiveCalibrator -- online updates from real task outcomes
# ---------------------------------------------------------------------------

class LiveCalibrator:
    """Update skill scores incrementally based on real task outcomes.

    Uses exponential moving average so recent outcomes weigh more heavily
    than older benchmark-derived scores.
    """

    # EMA smoothing factor.  Higher = more weight on new observations.
    ALPHA: float = 0.15

    # Minimum number of observations before we consider the live score reliable.
    MIN_OBSERVATIONS: int = 3

    def __init__(self, db_session: AsyncSession) -> None:
        self._db = db_session

    async def record_outcome(
        self,
        model_name: str,
        skill_name: str,
        *,
        success: bool,
        quality_rating: Optional[float] = None,
    ) -> None:
        """Record the outcome of a real task execution.

        Parameters
        ----------
        model_name:
            Which model executed the task.
        skill_name:
            The skill category exercised.
        success:
            Whether the task succeeded.
        quality_rating:
            Optional human or automated quality rating in [0.0, 1.0].
        """
        # Derive a 0-100 score from the outcome signals.
        if quality_rating is not None:
            new_score = quality_rating * 100.0
        else:
            new_score = 80.0 if success else 20.0

        stmt = select(SkillScore).where(
            SkillScore.model_name == model_name,
            SkillScore.skill_name == skill_name,
        )
        result = await self._db.execute(stmt)
        existing = result.scalar_one_or_none()

        now = datetime.now(timezone.utc)

        if existing:
            # EMA update.
            old_score = float(existing.score)
            updated_score = (self.ALPHA * new_score) + ((1 - self.ALPHA) * old_score)
            existing.score = int(round(updated_score))
            existing.confidence = min(1.0, existing.confidence + 0.05)
            existing.measured_at = now
        else:
            self._db.add(SkillScore(
                model_name=model_name,
                skill_name=skill_name,
                score=int(round(new_score)),
                confidence=0.2,  # Low confidence from a single observation.
                measured_at=now,
            ))

        await self._db.commit()
        logger.debug(
            "Live calibration: %s/%s -> score=%.0f (success=%s, quality=%s)",
            model_name, skill_name, new_score, success, quality_rating,
        )


# ---------------------------------------------------------------------------
# DegradationDetector
# ---------------------------------------------------------------------------

@dataclass
class DegradationAlert:
    """Describes a detected performance degradation."""

    model_name: str
    skill_name: str
    current_score: float
    baseline_score: float
    drop_pct: float
    detected_at: datetime
    severity: str  # "warning" | "critical"


class DegradationDetector:
    """Monitor skill scores over time and raise alerts on regressions.

    Compares the latest score against a rolling baseline.  If the score
    drops by more than the configured threshold, an alert is produced.
    """

    # Score drop thresholds (percentage-point drop from baseline).
    WARNING_DROP_THRESHOLD: float = 10.0   # pp
    CRITICAL_DROP_THRESHOLD: float = 25.0  # pp

    # How far back (in days) to compute the baseline.
    BASELINE_WINDOW_DAYS: int = 30

    def __init__(self, db_session: AsyncSession) -> None:
        self._db = db_session
        self._alerts: List[DegradationAlert] = []

    async def check_all(self) -> List[DegradationAlert]:
        """Scan all (model, skill) pairs and return any degradation alerts."""
        self._alerts.clear()

        # Fetch the latest score per (model, skill).
        stmt = select(SkillScore).order_by(desc(SkillScore.measured_at))
        result = await self._db.execute(stmt)
        latest_rows = result.scalars().all()

        # Build lookup: (model, skill) -> latest SkillScore
        latest_map: Dict[Tuple[str, str], SkillScore] = {}
        for row in latest_rows:
            key = (row.model_name, row.skill_name)
            if key not in latest_map:
                latest_map[key] = row

        # For each pair, compare to baseline.
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.BASELINE_WINDOW_DAYS)

        for (model, skill), current_row in latest_map.items():
            # Fetch historical scores within the baseline window.
            hist_stmt = (
                select(SkillScore.score)
                .where(
                    SkillScore.model_name == model,
                    SkillScore.skill_name == skill,
                    SkillScore.measured_at >= cutoff,
                )
                .order_by(SkillScore.measured_at)
            )
            hist_result = await self._db.execute(hist_stmt)
            scores = [row[0] for row in hist_result.all()]

            if len(scores) < 2:
                continue  # Not enough data for comparison.

            baseline = statistics.mean(scores[:-1])  # Everything except the latest.
            current = float(current_row.score)
            drop = baseline - current

            if drop >= self.CRITICAL_DROP_THRESHOLD:
                severity = "critical"
            elif drop >= self.WARNING_DROP_THRESHOLD:
                severity = "warning"
            else:
                continue

            alert = DegradationAlert(
                model_name=model,
                skill_name=skill,
                current_score=current,
                baseline_score=round(baseline, 1),
                drop_pct=round(drop, 1),
                detected_at=datetime.now(timezone.utc),
                severity=severity,
            )
            self._alerts.append(alert)
            logger.warning(
                "Degradation [%s] detected: %s/%s dropped %.1f pp (%.0f -> %.0f)",
                severity, model, skill, drop, baseline, current,
            )

        return list(self._alerts)

    @property
    def last_alerts(self) -> List[DegradationAlert]:
        """Return alerts from the most recent ``check_all()`` invocation."""
        return list(self._alerts)


# ---------------------------------------------------------------------------
# Convenience: get_skill_matrix
# ---------------------------------------------------------------------------

async def get_skill_matrix(
    db_session: AsyncSession,
) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """Return the full skill matrix: ``{model: {skill: {score, confidence, measured_at}}}``.

    This is the primary read interface used by the adaptive router to make
    model-selection decisions.
    """
    stmt = select(SkillScore).order_by(SkillScore.model_name, SkillScore.skill_name)
    result = await db_session.execute(stmt)
    rows = result.scalars().all()

    matrix: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for row in rows:
        model_dict = matrix.setdefault(row.model_name, {})
        model_dict[row.skill_name] = {
            "score": row.score,
            "confidence": row.confidence,
            "measured_at": row.measured_at.isoformat() if row.measured_at else None,
        }

    return matrix
