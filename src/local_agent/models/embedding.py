from __future__ import annotations

from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float] | None:
        """Return an embedding vector for text, or None when disabled/unavailable."""

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Return embedding vectors for multiple texts. Default implementation loops."""
        return [self.embed(t) or [0.0] * 1024 for t in texts]


class NullEmbeddingProvider(EmbeddingProvider):
    def embed(self, text: str) -> list[float] | None:
        del text
        return None

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        del texts
        return []
