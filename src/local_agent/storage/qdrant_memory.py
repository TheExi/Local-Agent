from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.models import Distance, VectorParams, PointStruct

from local_agent.memory.base import MemoryProvider
from local_agent.models.embedding import EmbeddingProvider, NullEmbeddingProvider
from local_agent.models.memory import MemoryItem, MemoryKind


class QdrantMemoryProvider(MemoryProvider):
    COLLECTION_NAME = "memories"

    def __init__(
        self,
        url: str = "http://localhost:6333",
        embedding: EmbeddingProvider | None = None,
        collection_name: str = COLLECTION_NAME,
    ):
        self.client = QdrantClient(
            url=url,
            check_compatibility=False,  # Skip version check
            timeout=30,
        )
        self.embedding = embedding or NullEmbeddingProvider()
        self.collection_name = collection_name
        self._init_collection()

    def _init_collection(self) -> None:
        """Initialize collection with vector config."""
        collections = self.client.get_collections().collections
        if self.collection_name not in [c.name for c in collections]:
            # Get vector size from embedding model
            test_vector = self.embedding.embed("init")
            vector_size = len(test_vector) if test_vector else 1024

            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    def add(self, item: MemoryItem) -> MemoryItem:
        """Store a memory item in Qdrant."""
        vector = self.embedding.embed(item.content)
        now = datetime.now(timezone.utc)

        point_id = str(uuid.uuid4())

        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                PointStruct(
                    id=point_id,
                    vector=vector or [0.0] * 1024,
                    payload={
                        "content": item.content,
                        "kind": item.kind.value,
                        "importance": item.importance,
                        "metadata": item.metadata,
                        "created_at": item.created_at.isoformat(),
                        "updated_at": now.isoformat(),
                    },
                )
            ],
        )

        return item.model_copy(
            update={"id": hash(point_id), "updated_at": now}
        )

    def recall(self, query: str, limit: int = 6) -> list[MemoryItem]:
        """Retrieve relevant memories using vector similarity."""
        query_vector = self.embedding.embed(query)
        if not query_vector:
            return []

        results = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=limit,
            with_payload=True,
        )

        # QueryResponse has a 'points' attribute containing list of ScoredPoint
        memories = []
        for result in results.points:
            memories.append(
                MemoryItem(
                    id=hash(str(result.id)),
                    content=result.payload.get("content", ""),
                    kind=MemoryKind(result.payload.get("kind", "semantic")),
                    importance=result.payload.get("importance", 0.5),
                    metadata=result.payload.get("metadata", {}),
                    created_at=datetime.fromisoformat(
                        result.payload.get("created_at", datetime.now(timezone.utc).isoformat())
                    ),
                    updated_at=datetime.fromisoformat(
                        result.payload.get("updated_at", datetime.now(timezone.utc).isoformat())
                    ),
                )
            )

        return memories

    def list_recent(self, limit: int = 20) -> list[MemoryItem]:
        """Return recent memories (by scrolling collection)."""
        results = self.client.scroll(
            collection_name=self.collection_name,
            limit=limit,
            with_payload=True,
            with_vectors=False,
            scroll_filter=None,
        )

        memories = []
        for point in results[0]:
            payload = point.payload
            memories.append(
                MemoryItem(
                    id=hash(point.id),
                    content=payload.get("content", ""),
                    kind=MemoryKind(payload.get("kind", "semantic")),
                    importance=payload.get("importance", 0.5),
                    metadata=payload.get("metadata", {}),
                    created_at=datetime.fromisoformat(
                        payload.get("created_at", datetime.now(timezone.utc).isoformat())
                    ),
                    updated_at=datetime.fromisoformat(
                        payload.get("updated_at", datetime.now(timezone.utc).isoformat())
                    ),
                )
            )

        return sorted(memories, key=lambda m: m.updated_at, reverse=True)[:limit]

    def delete(self, memory_id: int) -> bool:
        """Delete a memory by its ID."""
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        should=[
                            models.FieldCondition(
                                key="id",
                                match=models.MatchValue(value=str(memory_id)),
                            )
                        ]
                    )
                ),
            )
            return True
        except Exception:
            return False

    def count(self) -> int:
        """Return total memory count."""
        info = self.client.get_collection(self.collection_name)
        return info.points_count
