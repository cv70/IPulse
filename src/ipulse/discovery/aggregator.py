"""Topic aggregator - combines and ranks topics from multiple sources."""
from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from ipulse.discovery.base import BaseSource, DiscoveredTopic
from ipulse.pipeline.context import ScoredTopic
from ipulse.utils.logging import get_logger

if TYPE_CHECKING:
    from ipulse.state.repository import Repository

logger = get_logger("discovery.aggregator")


class TopicAggregator:
    """Aggregates topics from multiple sources, deduplicates, and ranks them.

    The ranking formula:
        score = (heat_score * 0.4) + (recency_bonus * 0.2) + (keyword_match * 0.3) + (novelty * 0.1)
    """

    def __init__(
        self,
        sources: list[BaseSource],
        repository: Repository | None = None,
        dedup_window_hours: int = 48,
    ):
        self.sources = sources
        self.repository = repository
        self.dedup_window_hours = dedup_window_hours

    async def fetch_all(self, limit_per_source: int = 30) -> list[ScoredTopic]:
        """Fetch topics from all sources, deduplicate, and rank.

        Returns:
            List of ScoredTopic objects sorted by relevance score (descending)
        """
        all_topics: list[DiscoveredTopic] = []

        # Fetch from each source
        for source in self.sources:
            try:
                topics = await source.fetch(limit=limit_per_source)
                all_topics.extend(topics)
                logger.info(f"Fetched {len(topics)} topics from {source.name}")
            except Exception as e:
                logger.error(f"Failed to fetch from {source.name}: {e}")
                continue

        # Deduplicate by title hash
        seen_hashes: set[str] = set()
        unique_topics: list[DiscoveredTopic] = []

        for topic in all_topics:
            title_hash = hashlib.sha256(topic.title.encode()).hexdigest()

            # Skip if we've seen this exact title recently
            if self.repository and self.repository.is_duplicate_topic(
                title_hash, self.dedup_window_hours
            ):
                logger.debug(f"Skipping duplicate topic: {topic.title[:50]}...")
                continue

            if title_hash not in seen_hashes:
                seen_hashes.add(title_hash)
                unique_topics.append(topic)

        # Convert to ScoredTopic with heat-based scoring (LLM ranking happens later)
        scored = [
            ScoredTopic(
                source=t.source,
                source_id=t.source_id,
                title=t.title,
                url=t.url,
                summary=t.summary,
                heat_score=t.heat_score,
                relevance_score=t.heat_score,  # Initial score based on heat
                raw_metadata=t.raw_metadata,
            )
            for t in unique_topics
        ]

        # Sort by heat score (initial ranking)
        scored.sort(key=lambda x: x.relevance_score, reverse=True)

        logger.info(f"Aggregated {len(scored)} unique topics from {len(self.sources)} sources")
        return scored

    async def fetch_and_store(self, limit_per_source: int = 30) -> list[ScoredTopic]:
        """Fetch topics, store them in the repository, and return scored topics."""
        topics = await self.fetch_all(limit_per_source)

        if self.repository:
            for topic in topics:
                topic_id = self.repository.insert_topic(
                    source=topic.source,
                    source_id=topic.source_id,
                    title=topic.title,
                    url=topic.url,
                    summary=topic.summary,
                    heat_score=topic.heat_score,
                    raw_metadata=topic.raw_metadata,
                )
                topic.topic_id = topic_id

        return topics
