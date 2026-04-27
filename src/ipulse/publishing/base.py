"""Base class for platform publishers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ipulse.pipeline.context import PublishResult


@dataclass
class PublishResult:
    """Result of publishing content to a platform."""

    platform: str
    post_id: str
    url: str
    published_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    status: str = "success"
    metadata: dict[str, Any] = field(default_factory=dict)


class BasePlatform(ABC):
    """Abstract interface for all platform connectors.

    Each platform implementation handles authentication, content validation,
    publishing, metrics retrieval, and deletion.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Platform identifier (e.g., 'twitter', 'weibo')."""
        ...

    @abstractmethod
    async def authenticate(self) -> None:
        """Validate credentials and establish connection.

        Raises:
            AuthError: If credentials are invalid
        """
        ...

    @abstractmethod
    async def publish(
        self,
        content: str,
        media_paths: list[str] | None = None,
        **kwargs: Any,
    ) -> PublishResult:
        """Publish content to the platform.

        Args:
            content: The content to publish
            media_paths: Optional list of media file paths to attach
            **kwargs: Platform-specific additional parameters

        Returns:
            PublishResult with platform-specific post ID and URL

        Raises:
            PublishError: If publishing fails
            RateLimitError: If rate limited
        """
        ...

    @abstractmethod
    async def get_metrics(self, post_id: str) -> dict[str, Any]:
        """Retrieve engagement metrics for a published post.

        Args:
            post_id: The platform-specific post ID

        Returns:
            Dict with keys: likes, retweets, replies, impressions, etc.
        """
        ...

    @abstractmethod
    async def delete(self, post_id: str) -> bool:
        """Remove a published post (for error recovery).

        Args:
            post_id: The platform-specific post ID

        Returns:
            True if deleted successfully, False otherwise
        """
        ...

    @abstractmethod
    def validate_content(self, content: str) -> tuple[bool, str]:
        """Check if content meets platform constraints.

        Args:
            content: The content to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        ...


class AuthError(Exception):
    """Raised when authentication fails."""
    pass


class PublishError(Exception):
    """Raised when publishing fails."""
    pass


class RateLimitError(Exception):
    """Raised when rate limited."""
    pass
