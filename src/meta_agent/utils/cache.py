"""Disk-based HTTP cache using SQLite via diskcache."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Optional

import diskcache


class APICache:
    """Persistent cache for API responses with TTL."""

    DEFAULT_TTL = 7 * 24 * 3600          # 7 days
    DEFAULT_DIR = "_cache"

    def __init__(self, cache_dir: str = DEFAULT_DIR, ttl: int = DEFAULT_TTL):
        home = Path(os.environ.get("META_AGENT_CACHE", Path.home() / ".meta_agent"))
        self._dir = str(home / cache_dir)
        self._cache = diskcache.Cache(self._dir)
        self._ttl = ttl

    def _key(self, url: str, params: dict | None = None) -> str:
        payload = url + json.dumps(params or {}, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def get(self, url: str, params: dict | None = None) -> Optional[str]:
        return self._cache.get(self._key(url, params))

    def set(self, url: str, content: str, params: dict | None = None) -> None:
        self._cache.set(self._key(url, params), content, expire=self._ttl)

    def invalidate(self, url: str, params: dict | None = None) -> None:
        self._cache.delete(self._key(url, params))

    def clear(self) -> None:
        self._cache.clear()

    @property
    def size(self) -> int:
        return len(self._cache)
