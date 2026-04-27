"""Tweet content adapter."""
from __future__ import annotations

from ipulse.content.adapters.base import BaseContentAdapter


class TweetAdapter(BaseContentAdapter):
    """Adapter for Twitter/X tweets.

    Transforms draft content into a tweet (280 chars or less),
    with optional hashtags and topic link.
    """

    MAX_TWEET_LENGTH = 280
    LINK_PLACEHOLDER_LENGTH = 23  # Twitter counts links as 23 chars

    def __init__(self, max_length: int = MAX_TWEET_LENGTH):
        self._max_length = max_length

    @property
    def name(self) -> str:
        return "tweet"

    @property
    def platform(self) -> str:
        return "twitter"

    def adapt(
        self,
        draft_content: str,
        topic_title: str,
        topic_url: str | None = None,
        **kwargs: str,
    ) -> str:
        """Adapt draft content to a tweet.

        Strategy:
        1. If content fits within max_length, return as-is
        2. Otherwise, truncate to fit, preferring sentence boundaries
        3. Add topic link if provided
        """
        content = draft_content.strip()

        # Reserve space for link and spacing
        reserved = self.LINK_PLACEHOLDER_LENGTH + 1 if topic_url else 0
        available = self._max_length - reserved

        if len(content) <= available:
            if topic_url:
                content = f"{content}\n\n{topic_url}"
            return content

        # Truncate at word boundary near available space
        truncated = content[: available - 3].rsplit(" ", 1)[0]
        result = f"{truncated}..."

        if topic_url:
            result = f"{result}\n\n{topic_url}"

        return result

    def validate(self, content: str) -> tuple[bool, str]:
        """Validate tweet length."""
        if not content or not content.strip():
            return False, "Tweet content is empty"

        if len(content) > self._max_length:
            return False, f"Tweet exceeds {self._max_length} characters ({len(content)})"

        return True, ""
