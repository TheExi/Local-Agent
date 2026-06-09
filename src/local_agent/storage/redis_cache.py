from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

import redis


class RedisCacheProvider:
    """Redis-based cache for short-term context and session data."""

    def __init__(
        self,
        url: str = "redis://localhost:6379",
        default_ttl: int = 3600,
        prefix: str = "local_agent:",
    ):
        self.url = url
        self.default_ttl = default_ttl
        self.prefix = prefix
        self._client = None

    @property
    def client(self):
        """Get Redis client with automatic reconnection."""
        if self._client is None:
            self._connect()
        else:
            try:
                self._client.ping()
            except redis.ConnectionError:
                self._connect()
        return self._client

    def _connect(self):
        """Establish Redis connection."""
        self._client = redis.from_url(self.url, decode_responses=True)

    def get(self, key: str) -> Any | None:
        """Get value from cache."""
        full_key = f"{self.prefix}{key}"
        value = self.client.get(full_key)
        if value is None:
            return None
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value

    def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        """Set value in cache with optional TTL."""
        full_key = f"{self.prefix}{key}"
        ttl = ttl or self.default_ttl

        if isinstance(value, str):
            serialized = value
        else:
            serialized = json.dumps(value, ensure_ascii=False)

        return self.client.setex(full_key, timedelta(seconds=ttl), serialized)

    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        full_key = f"{self.prefix}{key}"
        return bool(self.client.delete(full_key))

    def exists(self, key: str) -> bool:
        """Check if key exists."""
        full_key = f"{self.prefix}{key}"
        return bool(self.client.exists(full_key))

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Get full session context."""
        return self.get(f"session:{session_id}")

    def set_session(self, session_id: str, context: dict[str, Any], ttl: int | None = None) -> bool:
        """Set session context."""
        return self.set(f"session:{session_id}", context, ttl)

    def update_session(self, session_id: str, updates: dict[str, Any]) -> bool:
        """Update specific fields in session context."""
        session = self.get_session(session_id) or {}
        session.update(updates)
        return self.set_session(session_id, session)

    def push_conversation(self, session_id: str, role: str, content: str) -> int:
        """Push message to conversation history."""
        key = f"{self.prefix}conversation:{session_id}"
        message = json.dumps({"role": role, "content": content})
        return self.client.rpush(key, message)

    def get_conversation(self, session_id: str, limit: int = 20) -> list[dict[str, str]]:
        """Get recent conversation history."""
        key = f"{self.prefix}conversation:{session_id}"
        messages = self.client.lrange(key, -limit, -1)
        return [json.loads(m) for m in messages]

    def clear_session(self, session_id: str) -> bool:
        """Clear all session data."""
        keys = [
            f"{self.prefix}session:{session_id}",
            f"{self.prefix}conversation:{session_id}",
        ]
        return bool(self.client.delete(*keys))

    def ping(self) -> bool:
        """Check Redis connection."""
        try:
            return self.client.ping()
        except Exception:
            return False
