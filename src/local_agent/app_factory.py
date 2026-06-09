from __future__ import annotations

from local_agent.agent.pipeline import AgentPipeline
from local_agent.config import Settings
from local_agent.extractor.simple import SimpleMemoryExtractor
from local_agent.models.embedding import NullEmbeddingProvider
from local_agent.models.ollama import OllamaEmbeddingProvider
from local_agent.models.ollama import OllamaLLMProvider
from local_agent.models.stub import StubLLMProvider
from local_agent.prompt.builder import PromptBuilder
from local_agent.recall.service import RecallService
from local_agent.storage.sqlite_memory import SQLiteMemoryProvider


def build_pipeline(settings: Settings | None = None) -> AgentPipeline:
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
        recall=RecallService(memory, limit=settings.recall_limit),
        prompt_builder=PromptBuilder(settings.soul_path),
        llm=llm,
        extractor=SimpleMemoryExtractor(),
        memory=memory,
    )
