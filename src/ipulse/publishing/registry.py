"""Platform plugin registry."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ipulse.publishing.base import BasePlatform


class PlatformRegistry:
    """Registry for platform publisher plugins.

    Platforms register themselves using the @PlatformRegistry.register decorator.
    This enables a plugin architecture where new platforms can be added
    by simply creating a new file with the decorator - no central registration needed.

    Usage:
        @PlatformRegistry.register("twitter")
        class TwitterPlatform(BasePlatform):
            ...
    """

    _platforms: dict[str, type[BasePlatform]] = {}

    @classmethod
    def register(cls, name: str) -> callable:
        """Decorator to register a platform class.

        Args:
            name: The platform identifier (e.g., 'twitter', 'weibo')

        Usage:
            @PlatformRegistry.register("twitter")
            class TwitterPlatform(BasePlatform):
                ...
        """
        def decorator(platform_cls: type[BasePlatform]) -> type[BasePlatform]:
            cls._platforms[name] = platform_cls
            return platform_cls
        return decorator

    @classmethod
    def get(cls, name: str) -> type[BasePlatform]:
        """Get a platform class by name.

        Args:
            name: The platform identifier

        Returns:
            The platform class

        Raises:
            ValueError: If the platform is not registered
        """
        if name not in cls._platforms:
            available = list(cls._platforms.keys())
            raise ValueError(
                f"Unknown platform: '{name}'. Available platforms: {available}"
            )
        return cls._platforms[name]

    @classmethod
    def list_available(cls) -> list[str]:
        """List all registered platform names."""
        return list(cls._platforms.keys())

    @classmethod
    def is_registered(cls, name: str) -> bool:
        """Check if a platform is registered."""
        return name in cls._platforms
