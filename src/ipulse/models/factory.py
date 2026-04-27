"""LLM model factory using LangChain's init_chat_model."""
from __future__ import annotations

from typing import Any

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from ipulse.utils.logging import get_logger

logger = get_logger("models.factory")


class ModelFactory:
    """Creates LLM instances based on task type and configuration.

    Usage in models.yaml:
        tasks:
          content_generation:
            model: claude-sonnet-4-20250514
            provider: anthropic
            temperature: 0.7
            max_tokens: 1024
            fallback:
              model: gpt-4o
              provider: openai
              temperature: 0.7
    """

    def __init__(self, config: dict[str, Any]):
        """
        Args:
            config: The "tasks" section from models.yaml
                {
                    "task_name": {
                        "model": "gpt-4o",
                        "provider": "openai",
                        "temperature": 0.7,
                        "max_tokens": 1024,
                        "fallback": { ... }
                    }
                }
        """
        self._config = config
        self._cache: dict[str, BaseChatModel] = {}

    def get_model(self, task: str) -> BaseChatModel:
        """Get a model instance configured for a specific task."""
        if task in self._cache:
            return self._cache[task]

        if task not in self._config:
            raise ValueError(
                f"Unknown task: {task}. Available tasks: {list(self._config.keys())}"
            )

        task_config = self._config[task]
        model = init_chat_model(
            model=task_config["model"],
            model_provider=task_config["provider"],
            temperature=task_config.get("temperature", 0.7),
            max_tokens=task_config.get("max_tokens"),
        )
        self._cache[task] = model
        logger.info(f"Initialized model for task '{task}': {task_config['model']}")
        return model

    def get_fallback_model(self, task: str) -> BaseChatModel | None:
        """Get a fallback model if the primary fails."""
        task_config = self._config.get(task, {})
        fallback_config = task_config.get("fallback")
        if not fallback_config:
            return None

        return init_chat_model(
            model=fallback_config["model"],
            model_provider=fallback_config["provider"],
            temperature=fallback_config.get("temperature", 0.7),
            max_tokens=fallback_config.get("max_tokens"),
        )

    def clear_cache(self) -> None:
        """Clear the model cache to force re-initialization."""
        self._cache.clear()
