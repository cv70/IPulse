"""Content quality gate checks."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ipulse.utils.logging import get_logger

if TYPE_CHECKING:
    from ipulse.pipeline.context import PipelineContext

logger = get_logger("quality")


class QualityGate:
    """Quality gate that validates content before publishing.

    Runs a series of checks and returns a quality score (0-1)
    and whether the content passed the gate.
    """

    def __init__(
        self,
        min_length: int = 20,
        max_length: int = 280,
        similarity_threshold: float = 0.85,
    ):
        self.min_length = min_length
        self.max_length = max_length
        self.similarity_threshold = similarity_threshold

    async def check(
        self,
        content: str,
        context: PipelineContext,
    ) -> tuple[bool, float, list[str]]:
        """Run all quality checks on content.

        Args:
            content: The content to check
            context: The pipeline context (for accessing recent content)

        Returns:
            Tuple of (passed, score, issues_list)
        """
        issues: list[str] = []
        score = 1.0

        # 1. Length check
        length_ok, length_issue = self._check_length(content)
        if not length_ok:
            issues.append(length_issue)
            score -= 0.3

        # 2. Content quality (basic checks)
        quality_ok, quality_issue = self._check_quality(content)
        if not quality_ok:
            issues.append(quality_issue)
            score -= 0.2

        # 3. Similarity check (against recent published content)
        # Note: This is called after content is generated, repository is checked externally

        passed = score >= 0.7 and len(issues) == 0

        logger.info(
            f"Quality check complete: score={score:.2f}, passed={passed}, issues={issues}",
            extra={"run_id": context.run_id},
        )

        return passed, score, issues

    def _check_length(self, content: str) -> tuple[bool, str]:
        """Check if content is within acceptable length."""
        if not content or len(content.strip()) < self.min_length:
            return False, f"Content too short (min {self.min_length} chars)"
        if len(content) > self.max_length:
            return False, f"Content too long (max {self.max_length} chars)"
        return True, ""

    def _check_quality(self, content: str) -> tuple[bool, str]:
        """Basic content quality checks."""
        # Check for placeholder text
        placeholders = ["[INSERT", "[TODO", "[PLACEHOLDER", "{{"]
        for placeholder in placeholders:
            if placeholder in content:
                return False, f"Content contains placeholder: {placeholder}"

        # Check for suspicious patterns
        if "..." in content and len(content) < 50:
            return False, "Content appears to be truncated/placeholder"

        return True, ""
