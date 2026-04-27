"""Base class for topic discovery sources."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class DiscoveredTopic:
    """A topic discovered from a source."""

    source: str
    source_id: str
    title: str
    url: str | None = None
    summary: str | None = None
    heat_score: float = 0.0
    comment_count: int = 0
    raw_metadata: dict[str, Any] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "source_id": self.source_id,
            "title": self.title,
            "url": self.url,
            "summary": self.summary,
            "heat_score": self.heat_score,
            "comment_count": self.comment_count,
            "raw_metadata": self.raw_metadata or {},
        }


class BaseSource(ABC):
    """Abstract base class for topic discovery sources.

    Each source adapter fetches topics from a specific platform
    (e.g., Hacker News, Zhihu, etc.) and normalizes them into
    DiscoveredTopic objects.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Source identifier (e.g., 'hackernews', 'zhihu')."""
        ...

    @abstractmethod
    async def fetch(self, limit: int = 30) -> list[DiscoveredTopic]:
        """Fetch trending topics from the source.

        Args:
            limit: Maximum number of topics to fetch

        Returns:
            List of DiscoveredTopic objects
        """
        ...
