"""
Test runner tool for AgentForge.

Executes test suites and collects results. Supports pytest and other
test frameworks.
"""

from __future__ import annotations

import asyncio
import logging
import re
import subprocess
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TestResult:
    """Result from running a test suite."""

    passed: int
    failed: int
    errors: int
    output: str
    duration_ms: float


class TestRunner:
    """Execute tests and collect results."""

    async def run_tests(
        self,
        test_path: str,
        framework: str = "pytest",
        extra_args: Optional[list[str]] = None,
    ) -> TestResult:
        """
        Run tests at the given path using the specified framework.

        Parameters
        ----------
        test_path:
            Path to test file or directory.
        framework:
            Test framework to use (default: "pytest").
        extra_args:
            Additional command-line arguments for the test framework.

        Returns
        -------
        TestResult
            Result object containing pass/fail counts and execution time.
        """
        extra_args = extra_args or []

        if framework == "pytest":
            return await self._run_pytest(test_path, extra_args)
        else:
            raise ValueError(f"Unsupported test framework: {framework}")

    async def _run_pytest(self, test_path: str, extra_args: list[str]) -> TestResult:
        """
        Run pytest and parse the output.

        Parameters
        ----------
        test_path:
            Path to test file or directory.
        extra_args:
            Additional command-line arguments.

        Returns
        -------
        TestResult
            Parsed test results.
        """
        cmd = ["pytest", test_path, "-v", "--tb=short"] + extra_args

        try:
            import time
            start_time = time.monotonic()

            # Run subprocess in executor to avoid blocking
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            stdout, stderr = await process.communicate()
            elapsed_ms = (time.monotonic() - start_time) * 1000.0

            output = stdout.decode("utf-8", errors="replace")
            if stderr:
                output += "\n" + stderr.decode("utf-8", errors="replace")

            # Parse output for test counts
            passed, failed, errors = self._parse_pytest_output(output)

            logger.info(
                "Test run completed: %d passed, %d failed, %d errors in %.0fms",
                passed, failed, errors, elapsed_ms,
            )

            return TestResult(
                passed=passed,
                failed=failed,
                errors=errors,
                output=output,
                duration_ms=elapsed_ms,
            )

        except Exception as e:
            logger.error("Test execution failed: %s", e)
            return TestResult(
                passed=0,
                failed=0,
                errors=1,
                output=f"Error running tests: {str(e)}",
                duration_ms=0.0,
            )

    @staticmethod
    def _parse_pytest_output(output: str) -> tuple[int, int, int]:
        """
        Parse pytest output to extract pass/fail/error counts.

        Parameters
        ----------
        output:
            Complete pytest output text.

        Returns
        -------
        tuple[int, int, int]
            (passed, failed, errors) counts.
        """
        passed = 0
        failed = 0
        errors = 0

        # Pattern: "123 passed" or "123 failed" or "123 error"
        for line in output.split('\n'):
            if ' passed' in line:
                match = re.search(r'(\d+)\s+passed', line)
                if match:
                    passed = int(match.group(1))

            if ' failed' in line:
                match = re.search(r'(\d+)\s+failed', line)
                if match:
                    failed = int(match.group(1))

            if ' error' in line:
                match = re.search(r'(\d+)\s+error', line)
                if match:
                    errors = int(match.group(1))

        return passed, failed, errors
