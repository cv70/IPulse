"""HackerNews topic source adapter."""
from __future__ import annotations

import httpx
from typing import Any

from ipulse.discovery.base import BaseSource, DiscoveredTopic
from ipulse.utils.logging import get_logger

logger = get_logger("discovery.hackernews")


class HackerNewsSource(BaseSource):
    """Fetches trending topics from Hacker News."""

    BASE_URL = "https://hacker-news.firebaseio.com/v0"

    def __init__(
        self,
        max_stories: int = 30,
        min_score: int = 50,
        min_comment_count: int = 10,
        exclude_domains: list[str] | None = None,
    ):
        self.max_stories = max_stories
        self.min_score = min_score
        self.min_comment_count = min_comment_count
        self.exclude_domains = exclude_domains or []

    @property
    def name(self) -> str:
        return "hackernews"

    async def fetch(self, limit: int = 30) -> list[DiscoveredTopic]:
        """Fetch top stories from Hacker News."""
        limit = min(limit, self.max_stories)
        topics: list[DiscoveredTopic] = []

        async with httpx.AsyncClient(timeout=10.0) as client:
            # Get top story IDs
            try:
                response = await client.get(f"{self.BASE_URL}/topstories.json")
                response.raise_for_status()
                story_ids: list[int] = response.json()
            except Exception as e:
                logger.error(f"Failed to fetch HN top stories: {e}")
                return []

            # Fetch individual stories
            fetched = 0
            for story_id in story_ids[:limit * 2]:  # Over-fetch to account for filtering
                if fetched >= limit:
                    break

                try:
                    response = await client.get(f"{self.BASE_URL}/item/{story_id}.json")
                    response.raise_for_status()
                    story: dict[str, Any] = response.json()

                    if not story or story.get("type") != "story" or not story.get("title"):
                        continue

                    # Apply filters
                    if story.get("score", 0) < self.min_score:
                        continue

                    if story.get("descendants", 0) < self.min_comment_count:
                        continue

                    url = story.get("url")
                    if url:
                        domain = url.split("/")[2] if "//" in url else ""
                        if any(excl in domain for excl in self.exclude_domains):
                            continue

                    topic = DiscoveredTopic(
                        source=self.name,
                        source_id=str(story_id),
                        title=story["title"],
                        url=url or f"https://news.ycombinator.com/item?id={story_id}",
                        summary=story.get("text"),  # For Ask HN posts
                        heat_score=story.get("score", 0) / 100.0,  # Normalize to 0-1
                        comment_count=story.get("descendants", 0),
                        raw_metadata={
                            "score": story.get("score"),
                            "by": story.get("by"),
                            "type": story.get("type"),
                        },
                    )
                    topics.append(topic)
                    fetched += 1

                except Exception as e:
                    logger.warning(f"Failed to fetch HN story {story_id}: {e}")
                    continue

        logger.info(f"Fetched {len(topics)} topics from Hacker News")
        return topics
