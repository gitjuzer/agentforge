"""
Tests for the skill detection system.

Covers:
  - Skill taxonomy validation (9 categories expected)
  - Benchmark evaluation with high and low scores
  - Benchmark filtering by skill category
  - Task complexity scoring ordering
"""

from __future__ import annotations

import pytest

from app.skills.detector import SkillTaxonomy, SkillBenchmark, SkillCategory
from app.router.adaptive_router import TaskComplexityScorer

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Skill Taxonomy Tests
# ---------------------------------------------------------------------------

class TestSkillTaxonomy:
    """Tests for the SkillTaxonomy registry."""

    def test_skill_taxonomy_has_all_categories(self):
        """Verify that the taxonomy contains exactly 9 skill categories."""
        categories = SkillTaxonomy.all_categories()
        assert len(categories) == 9, f"Expected 9 categories, got {len(categories)}"

    def test_expected_categories_present(self):
        """Verify all expected skill categories are in the taxonomy."""
        categories = SkillTaxonomy.all_categories()
        expected = {
            SkillCategory.CODE_GENERATION,
            SkillCategory.DEBUGGING,
            SkillCategory.TESTING,
            SkillCategory.ARCHITECTURE,
            SkillCategory.DOCUMENTATION,
            SkillCategory.REFACTORING,
            SkillCategory.CODE_REVIEW,
            SkillCategory.PLANNING,
            SkillCategory.ESTIMATION,
        }
        assert set(categories) == expected

    def test_get_skill_metadata(self):
        """Verify we can retrieve metadata for each skill."""
        for category in SkillTaxonomy.all_categories():
            meta = SkillTaxonomy.get(category)
            assert meta.category == category
            assert meta.display_name
            assert meta.description
            assert meta.complexity_weight > 0.0

    def test_taxonomy_items_returns_tuples(self):
        """Verify taxonomy.items() returns (category, meta) tuples."""
        items = SkillTaxonomy.items()
        assert len(items) == 9
        for cat, meta in items:
            assert isinstance(cat, SkillCategory)
            assert meta.category == cat


# ---------------------------------------------------------------------------
# Benchmark Evaluation Tests
# ---------------------------------------------------------------------------

class TestBenchmarkEvaluation:
    """Tests for benchmark evaluation scoring."""

    def test_benchmark_evaluate_output_high_score(self):
        """Pass a high-quality code review output and expect a good score."""
        benchmarks = SkillBenchmark.get_benchmarks(SkillCategory.CODE_REVIEW)
        assert len(benchmarks) > 0

        # Get the first code review benchmark
        benchmark = benchmarks[0]

        # High-quality code review covering multiple issues
        output = """
        ## Code Review: SQL Security Issues

        ### 1. Critical: SQL Injection Vulnerability
        The code uses f-string formatting to build SQL queries, which is vulnerable
        to SQL injection attacks. For example:
        ```sql
        SELECT * FROM users WHERE name='{name}'
        ```

        This allows an attacker to pass malicious SQL in the name parameter.

        ### 2. Resource Management Issue
        The database connection is opened but never closed. The code should use
        a context manager with the `with` statement to ensure proper cleanup:
        ```python
        with sqlite3.connect('users.db') as conn:
            ...
        ```

        ### Recommended Fix
        Use parameterized queries with placeholders:
        ```python
        cursor = conn.execute("SELECT * FROM users WHERE name=?", (name,))
        ```
        """

        score = SkillBenchmark.evaluate_output(benchmark, output)
        assert score > 50.0, f"Expected score > 50, got {score}"

    def test_benchmark_evaluate_output_low_score(self):
        """Pass empty/minimal output and expect a low score."""
        benchmarks = SkillBenchmark.get_benchmarks(SkillCategory.CODE_REVIEW)
        assert len(benchmarks) > 0

        benchmark = benchmarks[0]

        # Empty output
        score = SkillBenchmark.evaluate_output(benchmark, "")
        assert score == 0.0, f"Expected score 0.0 for empty output, got {score}"

        # Minimal/irrelevant output
        score = SkillBenchmark.evaluate_output(benchmark, "I reviewed the code.")
        assert score < 20.0, f"Expected low score for irrelevant output, got {score}"


# ---------------------------------------------------------------------------
# Benchmark Filtering Tests
# ---------------------------------------------------------------------------

class TestBenchmarkFiltering:
    """Tests for benchmark filtering by skill category."""

    def test_benchmark_get_benchmarks_by_skill(self):
        """Filter benchmarks by DEBUGGING skill category."""
        debug_benchmarks = SkillBenchmark.get_benchmarks(SkillCategory.DEBUGGING)
        assert len(debug_benchmarks) > 0

        # Verify all returned benchmarks are for DEBUGGING
        for benchmark in debug_benchmarks:
            assert benchmark.skill == SkillCategory.DEBUGGING

    def test_get_all_benchmarks_when_no_filter(self):
        """Verify get_benchmarks() returns all benchmarks when no filter."""
        all_benchmarks = SkillBenchmark.get_benchmarks()
        filtered_benchmarks = []
        for category in SkillTaxonomy.all_categories():
            filtered_benchmarks.extend(
                SkillBenchmark.get_benchmarks(category)
            )
        assert len(all_benchmarks) == len(filtered_benchmarks)

    def test_each_category_has_at_least_one_benchmark(self):
        """Verify each skill category has at least one benchmark."""
        for category in SkillTaxonomy.all_categories():
            benchmarks = SkillBenchmark.get_benchmarks(category)
            assert len(benchmarks) > 0, f"No benchmarks for {category.value}"


# ---------------------------------------------------------------------------
# Task Complexity Scorer Tests
# ---------------------------------------------------------------------------

class TestComplexityScorer:
    """Tests for task complexity scoring."""

    def test_complexity_scorer_ordering(self):
        """Verify complexity scoring respects the ordering: simple < medium < complex."""
        scorer = TaskComplexityScorer()

        simple = "Fix a typo in the README file."
        medium = "Implement a REST API endpoint for user authentication."
        complex_desc = (
            "Design and implement a distributed transaction coordinator "
            "that manages multi-node consensus using the Raft algorithm, "
            "with support for automatic failover, consistency checking, "
            "and performance optimization for high-throughput scenarios."
        )

        simple_score = scorer.score(simple)
        medium_score = scorer.score(medium)
        complex_score = scorer.score(complex_desc)

        # Verify ordering: simple < medium < complex
        assert simple_score < medium_score, (
            f"Simple ({simple_score}) should be < medium ({medium_score})"
        )
        assert medium_score < complex_score, (
            f"Medium ({medium_score}) should be < complex ({complex_score})"
        )

    def test_complexity_scorer_empty_description(self):
        """Empty description should score as minimum complexity."""
        scorer = TaskComplexityScorer()
        score = scorer.score("")
        assert score == 1.0, f"Empty description should score 1.0, got {score}"

    def test_complexity_scorer_with_dependencies(self):
        """Tasks with dependencies should have higher complexity."""
        scorer = TaskComplexityScorer()

        description = "Implement the payment module."
        no_deps_score = scorer.score(description)
        with_deps_score = scorer.score(
            description,
            dependencies=["user_module", "database_schema", "api_gateway"]
        )

        assert with_deps_score > no_deps_score, (
            f"With dependencies ({with_deps_score}) should be > "
            f"without ({no_deps_score})"
        )

    def test_complexity_scorer_returns_valid_range(self):
        """Complexity scores should always be between 1.0 and 10.0."""
        scorer = TaskComplexityScorer()

        test_cases = [
            "simple task",
            "moderate complexity task with some details",
            "extremely complex task involving distributed systems, microservices, "
            "kubernetes, terraform, machine learning pipelines, and event-driven "
            "architecture patterns",
            "a" * 1000,  # Very long description
        ]

        for description in test_cases:
            score = scorer.score(description)
            assert 1.0 <= score <= 10.0, (
                f"Score {score} out of range [1.0, 10.0] for: {description[:50]}"
            )
