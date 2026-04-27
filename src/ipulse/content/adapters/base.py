"""Base class for content adapters."""
from __future__ import annotations

from abc import ABC, abstractmethod


class BaseContentAdapter(ABC):
    """Abstract base class for platform-specific content adapters.

    Adapters transform long-form draft content into platform-appropriate formats.
    For example, a Tweet adapter might truncate to 280 chars and add hashtags,
    while a thread adapter splits content into multiple tweets.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Adapter identifier (e.g., 'tweet', 'thread', 'article')."""
        ...

    @property
    @abstractmethod
    def platform(self) -> str:
        """The target platform for this adapter."""
        ...

    @abstractmethod
    def adapt(
        self,
        draft_content: str,
        topic_title: str,
        topic_url: str | None = None,
        **kwargs: str,
    ) -> str:
        """Transform draft content into platform-specific format.

        Args:
            draft_content: The long-form draft content
            topic_title: The original topic title
            topic_url: Optional URL to include
            **kwargs: Additional platform-specific parameters

        Returns:
            The adapted content ready for publishing
        """
        ...

    @abstractmethod
    def validate(self, content: str) -> tuple[bool, str]:
        """Validate that adapted content meets platform constraints.

        Returns:
            Tuple of (is_valid, error_message)
        """
        ...
