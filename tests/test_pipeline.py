import asyncio

from local_agent.agent.pipeline import AgentPipeline
from local_agent.extractor.simple import SimpleMemoryExtractor
from local_agent.models.llm import LLMProvider
from local_agent.prompt.builder import PromptBuilder
from local_agent.recall.service import RecallService
from local_agent.storage.sqlite_memory import SQLiteMemoryProvider


class FakeLLM(LLMProvider):
    async def generate(self, prompt: str) -> str:
        assert "## Current User Input" in prompt
        return "收到，我记下了。"


def test_pipeline_stores_extracted_memory(tmp_path):
    asyncio.run(_run_pipeline_test(tmp_path))


async def _run_pipeline_test(tmp_path):
    soul_path = tmp_path / "SOUL.md"
    soul_path.write_text("# SOUL\n测试人格", encoding="utf-8")
    memory = SQLiteMemoryProvider(tmp_path / "memory.sqlite3")
    pipeline = AgentPipeline(
        recall=RecallService(memory),
        prompt_builder=PromptBuilder(soul_path),
        llm=FakeLLM(),
        extractor=SimpleMemoryExtractor(),
        memory=memory,
    )

    result = await pipeline.run("记住：我喜欢 Qwen3 14B")

    assert result.reply == "收到，我记下了。"
    assert len(result.stored_memory_ids) == 1
