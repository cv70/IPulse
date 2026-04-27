"""Zhihu topic source adapter."""
from __future__ import annotations

import httpx
from typing import Any

from ipulse.discovery.base import BaseSource, DiscoveredTopic
from ipulse.utils.logging import get_logger

logger = get_logger("discovery.zhihu")


class ZhihuSource(BaseSource):
    """Fetches trending topics from Zhihu (Chinese Q&A platform)."""

    HOT_LIST_URL = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/total"

    def __init__(
        self,
        limit: int = 50,
        min_heat: int = 1000,
        exclude_categories: list[str] | None = None,
    ):
        self.limit = limit
        self.min_heat = min_heat
        self.exclude_categories = exclude_categories or []

    @property
    def name(self) -> str:
        return "zhihu"

    async def fetch(self, limit: int = 50) -> list[DiscoveredTopic]:
        """Fetch hot topics from Zhihu."""
        topics: list[DiscoveredTopic] = []

        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; IPulse/0.1)",
            "Accept": "application/json",
        }

        async with httpx.AsyncClient(timeout=10.0, headers=headers) as client:
            try:
                response = await client.get(self.HOT_LIST_URL, params={"limit": limit})
                response.raise_for_status()
                data: dict[str, Any] = response.json()

                items: list[dict[str, Any]] = data.get("data", [])
                for item in items[:limit]:
                    metric = item.get("metric", {})
                    heat = metric.get("heat", 0)

                    if heat < self.min_heat:
                        continue

                    # Extract info from Zhihu's response format
                    target: dict[str, Any] = item.get("target", {})

                    title = target.get("title", item.get("title", ""))
                    if not title:
                        continue

                    # Build URL
                    question_id = target.get("id", "")
                    url = f"https://www.zhihu.com/question/{question_id}" if question_id else ""

                    topic = DiscoveredTopic(
                        source=self.name,
                        source_id=str(target.get("id", "")),
                        title=title,
                        url=url,
                        summary=target.get("excerpt", ""),
                        heat_score=heat / 10000.0,  # Normalize to 0-1
                        comment_count=metric.get("comment_count", 0),
                        raw_metadata={
                            "heat": heat,
                            "category": item.get("category", {}).get("name", ""),
                            "type": target.get("type", ""),
                        },
                    )
                    topics.append(topic)

            except httpx.HTTPStatusError as e:
                logger.error(f"Zhihu API returned status {e.response.status_code}: {e}")
            except Exception as e:
                logger.error(f"Failed to fetch from Zhihu: {e}")

        logger.info(f"Fetched {len(topics)} topics from Zhihu")
        return topics
