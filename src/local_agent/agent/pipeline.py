from __future__ import annotations

import uuid

from local_agent.extractor.base import MemoryExtractor
from local_agent.memory.base import MemoryProvider
from local_agent.models.chat import AgentReply
from local_agent.models.llm import LLMProvider
from local_agent.prompt.builder import PromptBuilder
from local_agent.recall.service import RecallService
from local_agent.storage.redis_cache import RedisCacheProvider


class AgentPipeline:
    def __init__(
        self,
        recall: RecallService,
        prompt_builder: PromptBuilder,
        llm: LLMProvider,
        extractor: MemoryExtractor,
        memory: MemoryProvider,
        cache: RedisCacheProvider | None = None,
        session_id: str | None = None,
    ):
        self.recall = recall
        self.prompt_builder = prompt_builder
        self.llm = llm
        self.extractor = extractor
        self.memory = memory
        self.cache = cache
        self.session_id = session_id or str(uuid.uuid4())

    async def run(self, user_input: str, session_id: str | None = None) -> AgentReply:
        """Run one turn of the agent pipeline."""
        # Use provided session_id or default
        session = session_id or self.session_id

        # 1. Recall relevant memories
        memories = self.recall.recall(user_input)

        # 2. Get session context from cache
        session_context = self.recall.get_session_context(session)

        # 3. Build prompt with memories and session context
        prompt = self.prompt_builder.build(
            user_input,
            memories,
            session_context=session_context,
        )

        # 4. Generate response
        reply = await self.llm.generate(prompt)

        # 5. Extract new memories
        extracted = self.extractor.extract(user_input, reply)

        # 6. Store memories in long-term storage
        stored = []
        for item in extracted:
            stored_item = self.memory.add(item)
            stored.append(stored_item)

        # 7. Store conversation in cache
        if self.cache:
            self.recall.store_session_message(session, "user", user_input)
            self.recall.store_session_message(session, "assistant", reply)

        return AgentReply(
            reply=reply,
            recalled_memory_ids=[item.id for item in memories if item.id is not None],
            stored_memory_ids=[item.id for item in stored if item.id is not None],
            session_id=session,
        )

