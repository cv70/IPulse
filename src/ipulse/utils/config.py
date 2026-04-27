"""Configuration loader for IPulse.

Loads YAML configuration files with environment variable interpolation.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml


ENV_PATTERN = re.compile(r"\$\{([^}]+)\}")
ENV_FALLBACK_PATTERN = re.compile(r"\$\{([^:]+):([^}]+)\}")


def _interpolate_env(value: str) -> str:
    """Replace ${VAR} and ${VAR:default} patterns with environment variable values."""
    # Handle ${VAR:default} pattern
    def replace_fallback(m: re.Match) -> str:
        var_name = m.group(1)
        default = m.group(2)
        return os.environ.get(var_name, default)

    value = ENV_FALLBACK_PATTERN.sub(replace_fallback, value)

    # Handle ${VAR} pattern
    def replace_env(m: re.Match) -> str:
        var_name = m.group(1)
        return os.environ.get(var_name, "")

    value = ENV_PATTERN.sub(replace_env, value)
    return value


def _process_value(val: Any) -> Any:
    """Recursively process a value, interpolating env vars in strings."""
    if isinstance(val, str):
        return _interpolate_env(val)
    elif isinstance(val, dict):
        return {k: _process_value(v) for k, v in val.items()}
    elif isinstance(val, list):
        return [_process_value(item) for item in val]
    return val


def load_yaml(path: str | Path) -> dict[str, Any]:
    """Load a YAML file and interpolate environment variables."""
    with open(path) as f:
        data = yaml.safe_load(f)
    return _process_value(data)


def load_config(config_dir: str | Path = "config") -> dict[str, Any]:
    """Load all configuration files from the config directory."""
    config_dir = Path(config_dir)
    config: dict[str, Any] = {}

    # Load main configs
    for yaml_file in config_dir.glob("*.yaml"):
        key = yaml_file.stem
        config[key] = load_yaml(yaml_file)

    # Load subdirectory configs
    for subdir in config_dir.iterdir():
        if subdir.is_dir() and not subdir.name.startswith("_"):
            config[subdir.name] = {}
            for yaml_file in subdir.glob("*.yaml"):
                key = yaml_file.stem
                config[subdir.name][key] = load_yaml(yaml_file)

    return config


class Config:
    """Configuration singleton that provides easy access to all config values."""

    _instance: Config | None = None
    _config: dict[str, Any] = {}

    def __init__(self, config_dir: str | Path = "config"):
        self._config = load_config(config_dir)

    @classmethod
    def get(cls, config_dir: str | Path = "config") -> Config:
        if cls._instance is None:
            cls._instance = cls(config_dir)
        return cls._instance

    @classmethod
    def reload(cls, config_dir: str | Path = "config") -> Config:
        cls._instance = cls(config_dir)
        return cls._instance

    def get(self, *keys: str, default: Any = None) -> Any:
        """Get a nested config value by key path.

        Example: config.get("models", "tasks", "content_generation", "model")
        """
        value = self._config
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
                if value is None:
                    return default
            else:
                return default
        return value

    def personas(self) -> dict[str, Any]:
        return self._config.get("personas", {})

    def get_persona(self, name: str) -> dict[str, Any]:
        return self.personas().get(name, {})

    def platforms(self) -> dict[str, Any]:
        return self._config.get("platforms", {})

    def get_platform(self, name: str) -> dict[str, Any]:
        return self.platforms().get(name, {})

    def sources(self) -> dict[str, Any]:
        return self._config.get("sources", {})

    def get_source(self, name: str) -> dict[str, Any]:
        return self.sources().get(name, {})

    def models(self) -> dict[str, Any]:
        return self._config.get("models", {})

    def app(self) -> dict[str, Any]:
        return self._config.get("app", {})

    def schedule(self) -> dict[str, Any]:
        return self._config.get("schedule", {})

    def pipeline(self) -> dict[str, Any]:
        return self._config.get("app", {}).get("pipeline", {})

    def state(self) -> dict[str, Any]:
        return self._config.get("app", {}).get("state", {})
