from __future__ import annotations

from local_agent.agent.langgraph_agent import LangGraphAgent
from local_agent.agent.pipeline import AgentPipeline
from local_agent.config import Settings
from local_agent.extractor.simple import SimpleMemoryExtractor
from local_agent.models.embedding import NullEmbeddingProvider
from local_agent.models.ollama import OllamaEmbeddingProvider
from local_agent.models.ollama import OllamaLLMProvider
from local_agent.models.stub import StubLLMProvider
from local_agent.prompt.builder import PromptBuilder
from local_agent.recall.service import RecallService
from local_agent.storage.qdrant_memory import QdrantMemoryProvider
from local_agent.storage.redis_cache import RedisCacheProvider
from local_agent.storage.sqlite_memory import SQLiteMemoryProvider


def build_pipeline(settings: Settings | None = None) -> AgentPipeline:
    settings = settings or Settings.from_env()

    # Embedding provider (for vector search)
    embedding = (
        OllamaEmbeddingProvider(settings.embedding_model, settings.ollama_base_url)
        if settings.embedding_backend == "ollama"
        else NullEmbeddingProvider()
    )

    # Long-term memory (Qdrant for vectors + SQLite for structured data)
    vector_memory = QdrantMemoryProvider(
        url=settings.qdrant_url,
        embedding=embedding,
    )
    sql_memory = SQLiteMemoryProvider(settings.database_path, embedding=embedding)

    # Short-term cache (Redis)
    cache = RedisCacheProvider(url=settings.redis_url)

    # LLM provider
    llm = (
        OllamaLLMProvider(settings.model, settings.ollama_base_url)
        if settings.llm_backend == "ollama"
        else StubLLMProvider()
    )

    # Recall service with both memories
    recall = RecallService(
        vector_memory=vector_memory,
        sql_memory=sql_memory,
        cache=cache,
        limit=settings.recall_limit,
    )

    return AgentPipeline(
        recall=recall,
        prompt_builder=PromptBuilder(settings.soul_path),
        llm=llm,
        extractor=SimpleMemoryExtractor(),
        memory=vector_memory,  # Primary memory interface
        cache=cache,  # Short-term cache
    )


def build_langgraph_agent(settings: Settings | None = None) -> LangGraphAgent:
    """Build LangGraph-based Agent with full memory and cache integration."""
    settings = settings or Settings.from_env()

    # Embedding provider (for vector search)
    embedding = (
        OllamaEmbeddingProvider(settings.embedding_model, settings.ollama_base_url)
        if settings.embedding_backend == "ollama"
        else NullEmbeddingProvider()
    )

    # Long-term memory (Qdrant for vectors + SQLite for structured data)
    vector_memory = QdrantMemoryProvider(
        url=settings.qdrant_url,
        embedding=embedding,
    )
    sql_memory = SQLiteMemoryProvider(settings.database_path, embedding=embedding)

    # Short-term cache (Redis)
    cache = RedisCacheProvider(url=settings.redis_url)

    # LLM provider
    llm = (
        OllamaLLMProvider(settings.model, settings.ollama_base_url)
        if settings.llm_backend == "ollama"
        else StubLLMProvider()
    )

    # Recall service with both memories
    recall = RecallService(
        vector_memory=vector_memory,
        sql_memory=sql_memory,
        cache=cache,
        limit=settings.recall_limit,
    )

    return LangGraphAgent(
        recall_service=recall,
        prompt_builder=PromptBuilder(settings.soul_path),
        llm=llm,
        extractor=SimpleMemoryExtractor(),
        memory=vector_memory,
        cache=cache,
    )


def build_simple_pipeline(settings: Settings | None = None) -> AgentPipeline:
    """Build pipeline with SQLite only (no Qdrant/Redis required)."""
    settings = settings or Settings.from_env()
    embedding = (
        OllamaEmbeddingProvider(settings.embedding_model, settings.ollama_base_url)
        if settings.embedding_backend == "ollama"
        else NullEmbeddingProvider()
    )
    memory = SQLiteMemoryProvider(settings.database_path, embedding=embedding)
    llm = (
        OllamaLLMProvider(settings.model, settings.ollama_base_url)
        if settings.llm_backend == "ollama"
        else StubLLMProvider()
    )
    return AgentPipeline(
        recall=RecallService(sql_memory=memory, limit=settings.recall_limit),
        prompt_builder=PromptBuilder(settings.soul_path),
        llm=llm,
        extractor=SimpleMemoryExtractor(),
        memory=memory,
        cache=None,
    )
