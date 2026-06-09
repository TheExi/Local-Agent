from __future__ import annotations

from local_agent.memory.base import MemoryProvider
from local_agent.models.memory import MemoryItem
from local_agent.storage.redis_cache import RedisCacheProvider


class RecallService:
    """
    Multi-source recall service.
    
    Combines:
    - Vector memory (Qdrant): semantic similarity search
    - SQL memory (SQLite): structured/lexical search
    - Cache (Redis): short-term session context
    """

    def __init__(
        self,
        vector_memory: MemoryProvider | None = None,
        sql_memory: MemoryProvider | None = None,
        cache: RedisCacheProvider | None = None,
        limit: int = 6,
    ):
        self.vector_memory = vector_memory
        self.sql_memory = sql_memory
        self.cache = cache
        self.limit = limit

    def recall(self, user_input: str, limit: int | None = None) -> list[MemoryItem]:
        """
        Recall memories from all available sources.
        
        Priority:
        1. Vector memory (semantic similarity)
        2. SQL memory (structured/lexical)
        3. Cache (session context)
        """
        # Use dynamic limit if provided, otherwise use default
        effective_limit = limit if limit is not None else self.limit
        
        results: list[MemoryItem] = []
        seen_ids: set[int] = set()

        # 1. Vector similarity search (most important)
        if self.vector_memory:
            vector_results = self.vector_memory.recall(user_input, limit=effective_limit)
            for item in vector_results:
                if item.id and item.id not in seen_ids:
                    results.append(item)
                    seen_ids.add(item.id)

        # 2. SQL structured search
        if self.sql_memory:
            sql_results = self.sql_memory.recall(user_input, limit=effective_limit)
            for item in sql_results:
                if item.id and item.id not in seen_ids:
                    results.append(item)
                    seen_ids.add(item.id)

        return results[: effective_limit]

    def get_session_context(self, session_id: str) -> list[dict[str, str]]:
        """Get short-term conversation history from cache."""
        if not self.cache:
            return []
        return self.cache.get_conversation(session_id)

    def store_session_message(self, session_id: str, role: str, content: str) -> None:
        """Store message in session cache."""
        if self.cache:
            self.cache.push_conversation(session_id, role, content)

