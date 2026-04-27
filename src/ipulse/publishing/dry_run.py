"""Dry-run platform publisher for testing."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ipulse.publishing.base import BasePlatform, PublishResult
from ipulse.utils.logging import get_logger

logger = get_logger("publishing.dry_run")


class DryRunPlatform(BasePlatform):
    """Writes content to output/ directory instead of publishing.

    This is used for testing without actually posting to social media.
    """

    def __init__(self, config: dict | None = None):
        self._config = config or {}
        self._output_dir = Path("output/dry_run")
        self._output_dir.mkdir(parents=True, exist_ok=True)

    @property
    def name(self) -> str:
        return self._config.get("name", "dry_run")

    async def authenticate(self) -> None:
        """No authentication needed for dry run."""
        pass

    async def publish(
        self,
        content: str,
        media_paths: list[str] | None = None,
        **kwargs,
    ) -> PublishResult:
        """Write content to a file instead of publishing."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"{timestamp}_{self.name}.txt"
        filepath = self._output_dir / filename

        filepath.write_text(content)

        logger.info(f"Dry run: wrote content to {filepath}")

        return PublishResult(
            platform=self.name,
            post_id=f"dry_run_{timestamp}",
            url=str(filepath.absolute()),
            published_at=datetime.now(timezone.utc),
            status="dry_run",
            metadata={"filepath": str(filepath)},
        )

    async def get_metrics(self, post_id: str) -> dict:
        """Return dummy metrics."""
        return {
            "likes": 0,
            "retweets": 0,
            "replies": 0,
            "impressions": 0,
        }

    async def delete(self, post_id: str) -> bool:
        """No-op for dry run."""
        return True

    def validate_content(self, content: str) -> tuple[bool, str]:
        """Always valid for dry run."""
        if not content or not content.strip():
            return False, "Content is empty"
        return True, ""
