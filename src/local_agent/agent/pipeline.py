from __future__ import annotations

from local_agent.extractor.base import MemoryExtractor
from local_agent.memory.base import MemoryProvider
from local_agent.models.chat import AgentReply
from local_agent.models.llm import LLMProvider
from local_agent.prompt.builder import PromptBuilder
from local_agent.recall.service import RecallService


class AgentPipeline:
    def __init__(
        self,
        recall: RecallService,
        prompt_builder: PromptBuilder,
        llm: LLMProvider,
        extractor: MemoryExtractor,
        memory: MemoryProvider,
    ):
        self.recall = recall
        self.prompt_builder = prompt_builder
        self.llm = llm
        self.extractor = extractor
        self.memory = memory

    async def run(self, user_input: str) -> AgentReply:
        memories = self.recall.recall(user_input)
        prompt = self.prompt_builder.build(user_input, memories)
        reply = await self.llm.generate(prompt)
        extracted = self.extractor.extract(user_input, reply)
        stored = [self.memory.add(item) for item in extracted]
        return AgentReply(
            reply=reply,
            recalled_memory_ids=[item.id for item in memories if item.id is not None],
            stored_memory_ids=[item.id for item in stored if item.id is not None],
        )

