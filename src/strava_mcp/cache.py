"""XDG-compliant cache management for Strava MCP."""

import json
import os
from pathlib import Path
from typing import Any
from datetime import datetime, timedelta


def get_data_dir() -> Path:
    """Get XDG-compliant data directory for strava-mcp."""
    xdg_data = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    data_dir = Path(xdg_data) / "strava-mcp"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


class Cache:
    """Simple file-based cache with TTL support."""

    def __init__(self, cache_name: str):
        self.cache_file = get_data_dir() / f"{cache_name}.json"

    def get(self, max_age: timedelta | None = None) -> dict[str, Any] | None:
        """
        Get cached data if it exists and is fresh.

        Args:
            max_age: Maximum age of cache. If None, always return cached data.

        Returns:
            Cached data or None if cache is stale/missing.
        """
        if not self.cache_file.exists():
            return None

        try:
            with open(self.cache_file, "r") as f:
                data = json.load(f)

            if max_age is not None and "cached_at" in data:
                cached_at = datetime.fromisoformat(data["cached_at"])
                if datetime.now() - cached_at > max_age:
                    return None

            return data
        except (json.JSONDecodeError, KeyError, ValueError):
            return None

    def set(self, data: dict[str, Any]) -> None:
        """
        Store data in cache with timestamp.

        Args:
            data: Data to cache.
        """
        data["cached_at"] = datetime.now().isoformat()
        with open(self.cache_file, "w") as f:
            json.dump(data, f, indent=2)

    def clear(self) -> None:
        """Remove cached data."""
        if self.cache_file.exists():
            self.cache_file.unlink()
