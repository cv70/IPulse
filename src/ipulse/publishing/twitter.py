"""Twitter/X platform publisher."""
from __future__ import annotations

import os
from typing import Any

import tweepy

from ipulse.publishing.base import (
    AuthError,
    BasePlatform,
    PublishError,
    PublishResult,
    RateLimitError,
)
from ipulse.utils.logging import get_logger

logger = get_logger("publishing.twitter")


@PlatformRegistry.register("twitter")
class TwitterPlatform(BasePlatform):
    """Twitter/X platform publisher using tweepy."""

    def __init__(self, config: dict[str, Any]):
        self.config = config
        self._client: tweepy.Client | None = None

        # Get credentials from environment
        self.consumer_key = os.environ.get(config["auth"]["consumer_key_env"], "")
        self.consumer_secret = os.environ.get(config["auth"]["consumer_secret_env"], "")
        self.access_token = os.environ.get(config["auth"]["access_token_env"], "")
        self.access_token_secret = os.environ.get(config["auth"]["access_token_secret_env"], "")

        self.constraints = config.get("constraints", {})
        self.rate_limits = config.get("rate_limits", {})

    @property
    def name(self) -> str:
        return "twitter"

    async def authenticate(self) -> None:
        """Validate credentials and establish connection."""
        if not all([self.consumer_key, self.consumer_secret, self.access_token, self.access_token_secret]):
            raise AuthError("Missing Twitter API credentials")

        try:
            client = tweepy.Client(
                consumer_key=self.consumer_key,
                consumer_secret=self.consumer_secret,
                access_token=self.access_token,
                access_token_secret=self.access_token_secret,
            )
            # Test the connection
            me = client.get_me()
            if me.data:
                self._client = client
                logger.info(f"Authenticated as Twitter user: {me.data.username}")
        except tweepy.TweepyException as e:
            raise AuthError(f"Twitter authentication failed: {e}")

    async def publish(
        self,
        content: str,
        media_paths: list[str] | None = None,
        **kwargs: Any,
    ) -> PublishResult:
        """Publish a tweet to Twitter."""
        if not self._client:
            await self.authenticate()

        if not self._client:
            raise PublishError("Twitter client not initialized")

        # Validate content length
        valid, error = self.validate_content(content)
        if not valid:
            raise PublishError(f"Content validation failed: {error}")

        try:
            response = self._client.create_tweet(text=content)
            tweet_data = response.data

            post_id = str(tweet_data["id"])
            url = f"https://twitter.com/i/web/status/{post_id}"

            logger.info(f"Published tweet {post_id}: {content[:50]}...")

            return PublishResult(
                platform=self.name,
                post_id=post_id,
                url=url,
                status="success",
                metadata={"tweet_id": post_id},
            )

        except tweepy.TooManyRequests:
            raise RateLimitError("Twitter rate limit exceeded")
        except tweepy.TweepyException as e:
            raise PublishError(f"Failed to publish tweet: {e}")

    async def get_metrics(self, post_id: str) -> dict[str, Any]:
        """Get engagement metrics for a tweet."""
        if not self._client:
            await self.authenticate()

        if not self._client:
            raise PublishError("Twitter client not initialized")

        try:
            tweet = self._client.get_tweet(
                id=post_id,
                tweet_fields=["public_metrics", "created_at"],
            )

            if not tweet.data:
                return {}

            metrics = tweet.data.get("public_metrics", {})
            return {
                "likes": metrics.get("like_count", 0),
                "retweets": metrics.get("retweet_count", 0),
                "replies": metrics.get("reply_count", 0),
                "impressions": metrics.get("impression_count", 0),
            }

        except tweepy.TweepyException as e:
            logger.error(f"Failed to get tweet metrics: {e}")
            return {}

    async def delete(self, post_id: str) -> bool:
        """Delete a tweet."""
        if not self._client:
            await self.authenticate()

        if not self._client:
            raise PublishError("Twitter client not initialized")

        try:
            self._client.delete_tweet(post_id)
            logger.info(f"Deleted tweet {post_id}")
            return True
        except tweepy.TweepyException as e:
            logger.error(f"Failed to delete tweet {post_id}: {e}")
            return False

    def validate_content(self, content: str) -> tuple[bool, str]:
        """Validate tweet content."""
        max_length = self.constraints.get("max_tweet_length", 280)

        if not content or not content.strip():
            return False, "Tweet content is empty"

        if len(content) > max_length:
            return False, f"Tweet exceeds {max_length} characters ({len(content)})"

        return True, ""


# Import at bottom to avoid circular import
from ipulse.publishing.registry import PlatformRegistry
