"""
Code generation tool for AgentForge.

Generates source code in various programming languages using the Anthropic API.
Handles code formatting, validation, and quality checks.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

import anthropic

logger = logging.getLogger(__name__)


class CodeGenerator:
    """Generate code snippets and modules using Claude."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        """
        Initialize the code generator with an Anthropic client.

        Parameters
        ----------
        api_key:
            Optional API key. If not provided, uses ANTHROPIC_API_KEY env var.
        """
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def generate(
        self,
        prompt: str,
        language: str = "python",
        max_tokens: int = 4096,
    ) -> str:
        """
        Generate code for the given prompt in the specified language.

        Parameters
        ----------
        prompt:
            Description of the code to generate.
        language:
            Programming language (default: "python").
        max_tokens:
            Maximum tokens in the response.

        Returns
        -------
        str
            Generated code with markdown code fences removed.
        """
        system_prompt = (
            f"You are an expert {language} programmer. Generate clean, "
            f"well-commented, production-ready {language} code that solves "
            f"the given problem. Include proper error handling and type hints "
            f"where applicable. Return only the code, wrapped in a single "
            f"markdown code block."
        )

        try:
            message = await self._client.messages.create(
                model="claude-opus-4-6",
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
            )

            response_text = message.content[0].text

            # Strip markdown code fences
            code = self._strip_code_fences(response_text, language)

            logger.debug(
                "Generated %s code, %d chars",
                language,
                len(code),
            )
            return code

        except anthropic.APIError as e:
            logger.error("Code generation API error: %s", e)
            raise

    def quality_check(self, code: str) -> bool:
        """
        Perform basic validation on generated code.

        Parameters
        ----------
        code:
            The code string to validate.

        Returns
        -------
        bool
            True if code passes basic quality checks, False otherwise.
        """
        if not code or not code.strip():
            logger.warning("Code quality check: empty code")
            return False

        # Check for common syntax issues
        if code.count('{') != code.count('}'):
            logger.warning("Code quality check: mismatched braces")
            return False

        if code.count('[') != code.count(']'):
            logger.warning("Code quality check: mismatched brackets")
            return False

        if code.count('(') != code.count(')'):
            logger.warning("Code quality check: mismatched parentheses")
            return False

        # Code should have some reasonable length
        if len(code.split('\n')) < 2:
            logger.warning("Code quality check: code too short")
            return False

        logger.debug("Code quality check: passed")
        return True

    @staticmethod
    def _strip_code_fences(text: str, language: str) -> str:
        """
        Remove markdown code fence markers from text.

        Parameters
        ----------
        text:
            Text potentially containing code fences.
        language:
            Programming language identifier for the code fence.

        Returns
        -------
        str
            Text with code fences removed.
        """
        # Pattern: ```language ... ``` or ``` ... ```
        patterns = [
            rf"```{language}\n(.*?)\n```",
            r"```\n(.*?)\n```",
            rf"```{language}(.*?)```",
            r"```(.*?)```",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                return match.group(1).strip()

        # No code fences found, return as-is
        return text.strip()
