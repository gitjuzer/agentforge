"""
Debugger tool for AgentForge.

Analyzes error messages and stack traces to suggest root causes and fixes.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import anthropic

logger = logging.getLogger(__name__)


@dataclass
class DebugAnalysis:
    """Result of analyzing an error."""

    root_cause: str
    suggested_fix: str
    confidence: float
    related_files: list[str] = field(default_factory=list)


class Debugger:
    """Analyze errors and suggest fixes using Claude."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        """
        Initialize the debugger with an Anthropic client.

        Parameters
        ----------
        api_key:
            Optional API key. If not provided, uses ANTHROPIC_API_KEY env var.
        """
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def analyze_error(
        self,
        error_message: str,
        stack_trace: str,
        code_context: str,
    ) -> DebugAnalysis:
        """
        Analyze an error and suggest a root cause and fix.

        Parameters
        ----------
        error_message:
            The error message or exception type.
        stack_trace:
            The full stack trace from the error.
        code_context:
            Surrounding code for context (may include the failing function).

        Returns
        -------
        DebugAnalysis
            Structured analysis with root cause, suggested fix, and confidence.
        """
        system_prompt = (
            "You are an expert debugger. Analyze the provided error information "
            "and code context. Identify the root cause and suggest a fix. "
            "Provide your response in the following JSON format:\n"
            "{\n"
            '  "root_cause": "...",\n'
            '  "suggested_fix": "...",\n'
            '  "confidence": 0.85,\n'
            '  "related_files": ["file1.py", "file2.py"]\n'
            "}"
        )

        user_message = (
            f"Error Message:\n{error_message}\n\n"
            f"Stack Trace:\n{stack_trace}\n\n"
            f"Code Context:\n{code_context}"
        )

        try:
            message = await self._client.messages.create(
                model="claude-opus-4-6",
                max_tokens=1024,
                system=system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": user_message,
                    }
                ],
            )

            response_text = message.content[0].text

            # Parse the JSON response
            analysis = self._parse_analysis(response_text)

            logger.debug(
                "Error analysis complete: confidence=%.2f, "
                "related_files=%s",
                analysis.confidence,
                analysis.related_files,
            )

            return analysis

        except anthropic.APIError as e:
            logger.error("Error analysis API error: %s", e)
            # Return a default analysis on error
            return DebugAnalysis(
                root_cause="Unable to analyze error",
                suggested_fix="Please check the error message manually",
                confidence=0.0,
                related_files=[],
            )

    @staticmethod
    def _parse_analysis(response_text: str) -> DebugAnalysis:
        """
        Parse the LLM response into a DebugAnalysis object.

        Parameters
        ----------
        response_text:
            The LLM's JSON response.

        Returns
        -------
        DebugAnalysis
            Parsed analysis result.
        """
        import json
        import re

        # Extract JSON from the response (may be wrapped in markdown code fences)
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if not json_match:
            # Fallback if no JSON found
            return DebugAnalysis(
                root_cause="Unable to parse analysis",
                suggested_fix=response_text[:500],
                confidence=0.0,
            )

        try:
            data = json.loads(json_match.group())

            return DebugAnalysis(
                root_cause=data.get("root_cause", "Unknown"),
                suggested_fix=data.get("suggested_fix", "No fix available"),
                confidence=float(data.get("confidence", 0.0)),
                related_files=data.get("related_files", []),
            )

        except (json.JSONDecodeError, ValueError) as e:
            logger.warning("Failed to parse analysis JSON: %s", e)
            return DebugAnalysis(
                root_cause="Parse error",
                suggested_fix=response_text[:500],
                confidence=0.0,
            )
