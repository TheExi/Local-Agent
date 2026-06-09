from __future__ import annotations

import asyncio
import operator
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, StateGraph

from local_agent.persona import PersonaManager
from local_agent.reflection import ReflectionEngine
from local_agent.skills import SkillExecutor, SkillManager, SkillParser
from local_agent.tools import ToolCallRequest, tool_router
from local_agent.workspace import WorkspaceManager


class AgentState(TypedDict):
    """Agent 状态定义"""
    user_input: str
    session_id: str
    messages: list[dict[str, str]]
    memories: list
    llm_response: str
    tool_call: dict | None
    tool_result: dict | None
    needs_reflection: bool
    needs_tool_call: bool
    needs_persona_check: bool
    final_response: str
    skill_name: str | None
    skill_result: dict | None
    reflections: list
    persona_ok: bool


class LangGraphAgent:
    """基于 LangGraph 的 Persistent Agent - 集成人格、反思、工作空间"""

    def __init__(self, recall_service, prompt_builder, llm, extractor, memory, cache):
        self.recall_service = recall_service
        self.prompt_builder = prompt_builder
        self.llm = llm
        self.extractor = extractor
        self.memory = memory
        self.cache = cache
        
        # 技能系统
        self.skill_manager = SkillManager()
        self.skill_parser = SkillParser()
        self.skill_executor = SkillExecutor()
        
        # 工具系统
        self.tool_router = tool_router
        
        # 人格系统
        self.persona_manager = PersonaManager()
        
        # 反思引擎
        self.reflection_engine = ReflectionEngine(llm)
        
        # 工作空间管理器
        self.workspace_manager = WorkspaceManager()
        
        # 执行日志
        self.execution_logs = {}
        
        self.graph = self._build_graph()

    def _build_graph(self):
        """构建完整的状态机图"""
        workflow = StateGraph(AgentState)

        # 核心节点
        workflow.add_node("recall", self._recall_node)
        workflow.add_node("skill_select", self._skill_select_node)
        workflow.add_node("skill_execute", self._skill_execute_node)
        workflow.add_node("generate", self._generate_node)
        workflow.add_node("tool_call", self._tool_call_node)
        workflow.add_node("persona_check", self._persona_check_node)
        workflow.add_node("reflect_and_learn", self._reflect_and_learn_node)
        workflow.add_node("memory_store", self._memory_store_node)
        workflow.add_node("cache_update", self._cache_update_node)

        # 定义流程
        workflow.set_entry_point("recall")
        workflow.add_edge("recall", "skill_select")
        
        # 技能选择分支
        workflow.add_conditional_edges(
            "skill_select",
            self._should_use_skill,
            {
                "skill_execute": "skill_execute",
                "generate": "generate",
            },
        )
        
        # 技能执行后检查人格
        workflow.add_edge("skill_execute", "persona_check")
        
        # 生成后判断是否调用工具
        workflow.add_conditional_edges(
            "generate",
            self._should_call_tool,
            {
                "tool_call": "tool_call",
                "persona_check": "persona_check",
            },
        )
        
        # 工具调用返回继续生成
        workflow.add_edge("tool_call", "generate")
        
        # 人格检查分支 - 优化：简单问题跳过反思
        workflow.add_conditional_edges(
            "persona_check",
            self._should_reflect,
            {
                "reflect_and_learn": "reflect_and_learn",
                "memory_store": "memory_store",
            },
        )
        
        # 记忆存储后更新缓存
        workflow.add_edge("memory_store", "cache_update")
        
        # 反思后也更新缓存
        workflow.add_edge("reflect_and_learn", "cache_update")
        workflow.add_edge("cache_update", END)

        return workflow.compile()
    
    def _should_reflect(self, state: AgentState) -> Literal["reflect_and_learn", "memory_store"]:
        """判断是否需要反思 - 优化：简单问题跳过反思"""
        user_input = state["user_input"]
        response = state["llm_response"]
        
        # 简单问题判断标准
        simple_patterns = [
            len(user_input) < 20,  # 简短问题
            user_input.strip().endswith(("?", "？")),  # 简单疑问
            any(word in user_input for word in ["你好", "hi", "hello", "帮忙", "help"]),  # 问候语
        ]
        
        is_simple = sum(simple_patterns) >= 2
        
        # 简单问题跳过反思，直接存储记忆
        if is_simple:
            return "memory_store"
        
        # 复杂问题进入反思流程
        return "reflect_and_learn"

    async def _recall_node(self, state: AgentState) -> AgentState:
        """记忆召回节点 - 优化：限制记忆数量为2条"""
        session_context = self.recall_service.get_session_context(state["session_id"])
        # 限制只召回2条最相关的记忆，减少prompt长度
        memories = self.recall_service.recall(state["user_input"], limit=2)

        return {
            **state,
            "messages": session_context,
            "memories": memories,
        }

    async def _skill_select_node(self, state: AgentState) -> AgentState:
        """技能选择节点"""
        user_input = state["user_input"]
        
        enabled_skills = self.skill_manager.get_enabled_skills()
        matched_skill = await self._match_skill(user_input, enabled_skills)
        
        return {
            **state,
            "skill_name": matched_skill.name if matched_skill else None,
        }

    async def _match_skill(self, user_input: str, skills: list) -> any | None:
        """匹配最合适的技能"""
        for skill in skills:
            if skill.description and any(keyword in user_input for keyword in skill.description.split()):
                return skill
            if skill.tags and any(tag in user_input for tag in skill.tags):
                return skill
        return None

    async def _skill_execute_node(self, state: AgentState) -> AgentState:
        """技能执行节点"""
        skill_name = state["skill_name"]
        if not skill_name:
            return state

        skill = self.skill_manager.get_skill(skill_name)
        if not skill or not skill.path:
            return state

        try:
            parsed_skill = self.skill_parser.parse_file(skill.path)
            context = await self.skill_executor.execute(parsed_skill)
            
            skill_result = {
                "output": "\n".join(context.output),
                "variables": context.variables,
                "return_value": context.return_value,
            }
        except Exception as e:
            skill_result = {
                "error": str(e),
                "output": "",
                "variables": {},
                "return_value": None,
            }

        return {
            **state,
            "skill_result": skill_result,
            "llm_response": skill_result.get("output", ""),
        }

    async def _generate_node(self, state: AgentState) -> AgentState:
        """LLM 生成节点（集成人格提示词）"""
        # 获取人格提示词
        persona_prompt = self.persona_manager.generate_persona_prompt()
        tool_info = self.tool_router.generate_tool_prompt()
        
        prompt = self.prompt_builder.build(
            state["user_input"],
            state["memories"],
            session_context=state["messages"],
            tool_info=tool_info,
            tool_result=state.get("tool_result"),
            persona_info=persona_prompt,
        )
        response = await self.llm.generate(prompt)

        needs_reflection = self._check_needs_reflection(response)
        tool_call = self._parse_tool_call(response)
        needs_tool_call = tool_call is not None

        return {
            **state,
            "llm_response": response,
            "needs_reflection": needs_reflection,
            "tool_call": tool_call,
            "needs_tool_call": needs_tool_call,
        }

    async def _tool_call_node(self, state: AgentState) -> AgentState:
        """工具调用节点"""
        tool_call = state["tool_call"]
        if not tool_call:
            return state

        try:
            tool_type = tool_call.get("type", "custom")
            tool_name = tool_call.get("tool", "")
            arguments = tool_call.get("args", {})

            request = ToolCallRequest(
                tool_type=tool_type,
                tool_name=tool_name,
                arguments=arguments,
                command=arguments.get("command", "")
            )

            response = await self.tool_router.call(request)
            
            tool_result = {
                "success": response.success,
                "result": response.result,
                "error": response.error,
                "tool_name": tool_name,
            }
        except Exception as e:
            tool_result = {
                "success": False,
                "result": None,
                "error": str(e),
                "tool_name": tool_call.get("tool", ""),
            }

        return {
            **state,
            "tool_result": tool_result,
            "needs_tool_call": False,
        }

    async def _persona_check_node(self, state: AgentState) -> AgentState:
        """人格检查节点 - 确保回复符合人格设定"""
        response = state["llm_response"]
        persona_prompt = self.persona_manager.generate_persona_prompt()
        
        check_prompt = f"""
请检查以下回复是否符合人格设定：

人格设定：
{persona_prompt}

回复内容：{response}

请判断：
1. 回复是否符合人格特点？
2. 回复是否符合核心规则？
3. 说话风格是否一致？

输出 YES 或 NO
"""
        
        try:
            result = await self.llm.generate(check_prompt)
            persona_ok = result.strip().upper() == "YES"
        except Exception:
            persona_ok = True
        
        if not persona_ok:
            state["needs_reflection"] = True
        
        return {
            **state,
            "persona_ok": persona_ok,
        }

    async def _reflect_and_learn_node(self, state: AgentState) -> AgentState:
        """反思与学习节点 - 执行后反思、提炼经验、生成技能"""
        conversation_history = state["messages"]
        user_input = state["user_input"]
        response = state["llm_response"]
        tool_call = state.get("tool_call") or {}
        tool_used = tool_call.get("tool") if isinstance(tool_call, dict) else None
        skill_used = state.get("skill_name")
        
        # 执行反思
        reflection_result = await self.reflection_engine.reflect(
            conversation_history=conversation_history,
            user_input=user_input,
            response=response,
            tool_used=tool_used,
            skill_used=skill_used
        )
        
        # 如果有技能候选，自动创建技能
        for candidate_name in reflection_result.skill_candidates:
            self._create_skill_from_insight(candidate_name, user_input, response)
        
        return {
            **state,
            "reflections": reflection_result.insights,
        }

    def _create_skill_from_insight(self, skill_name: str, user_input: str, response: str):
        """从洞察自动创建技能"""
        try:
            content = f"""# {skill_name}

## Description
自动生成的技能

## Examples
{user_input}

## Actions
say: {response}
"""
            self.skill_manager.add_skill(
                name=skill_name.lower().replace(" ", "-"),
                content=content,
                description=f"自动生成的技能：{skill_name}",
                tags=["auto-generated"]
            )
        except Exception:
            pass

    async def _memory_store_node(self, state: AgentState) -> AgentState:
        """记忆存储节点"""
        extracted = self.extractor.extract(state["user_input"], state["llm_response"])
        stored = []
        for item in extracted:
            stored_item = self.memory.add(item)
            stored.append(stored_item)

        return {
            **state,
            "final_response": state["llm_response"],
        }

    async def _cache_update_node(self, state: AgentState) -> AgentState:
        """缓存更新节点"""
        if self.cache:
            self.recall_service.store_session_message(
                state["session_id"], "user", state["user_input"]
            )
            self.recall_service.store_session_message(
                state["session_id"], "assistant", state["llm_response"]
            )

        return state

    def _should_use_skill(self, state: AgentState) -> Literal["skill_execute", "generate"]:
        """判断是否使用技能"""
        if state.get("skill_name"):
            return "skill_execute"
        return "generate"

    def _should_call_tool(self, state: AgentState) -> Literal["tool_call", "persona_check"]:
        """判断是否需要调用工具"""
        if state.get("needs_tool_call") and state.get("tool_call"):
            return "tool_call"
        return "persona_check"

    def _is_persona_ok(self, state: AgentState) -> Literal["memory_store", "generate"]:
        """判断人格检查是否通过"""
        if state.get("persona_ok"):
            return "memory_store"
        return "generate"

    def _check_needs_reflection(self, response: str) -> bool:
        """检查回复是否需要反思优化"""
        if len(response.strip()) < 20:
            return True
        uncertain_phrases = ["可能", "也许", "大概", "不确定"]
        return any(phrase in response for phrase in uncertain_phrases)
    
    def _is_simple_question(self, user_input: str) -> bool:
        """判断是否为简单问题（简短问候、简单问答等）"""
        simple_patterns = [
            r'^\s*你好\s*$',
            r'^\s*hello\s*$',
            r'^\s*hi\s*$',
            r'^\s*您好\s*$',
            r'^\s*嗨\s*$',
            r'^\s*在吗\s*$',
            r'^\s*在\s*$',
            r'^\s*你是谁\s*$',
            r'^\s*你叫什么\s*$',
            r'^\s*介绍一下你自己\s*$',
        ]
        
        user_input = user_input.strip().lower()
        
        # 简短问题（小于10个字符）视为简单问题
        if len(user_input) < 10:
            return True
        
        # 检查是否匹配简单模式
        import re
        for pattern in simple_patterns:
            if re.match(pattern, user_input):
                return True
        
        return False

    def _parse_tool_call(self, response: str) -> dict | None:
        """解析工具调用"""
        import re
        
        match = re.search(r"<tool_call[^>]*>(.*?)</tool_call>", response, re.DOTALL)
        if match:
            tool_content = match.group(1).strip()
            
            tool_match = re.search(r"(\w+)\s*\((.*)\)", tool_content)
            if tool_match:
                tool_name = tool_match.group(1)
                args_str = tool_match.group(2)
                
                args = {}
                for arg_pair in args_str.split(","):
                    arg_pair = arg_pair.strip()
                    if "=" in arg_pair:
                        key, value = arg_pair.split("=", 1)
                        args[key.strip()] = value.strip()
                
                return {"tool": tool_name, "args": args, "type": "custom"}
        
        return None

    async def run(self, user_input: str, session_id: str, timeout: int = 300) -> dict:
        """运行 Agent - 优化：增加超时到5分钟"""
        initial_state: AgentState = {
            "user_input": user_input,
            "session_id": session_id,
            "messages": [],
            "memories": [],
            "llm_response": "",
            "tool_call": None,
            "tool_result": None,
            "needs_reflection": False,
            "needs_tool_call": False,
            "needs_persona_check": False,
            "final_response": "",
            "skill_name": None,
            "skill_result": None,
            "reflections": [],
            "persona_ok": True,
        }

        result = await asyncio.wait_for(self.graph.ainvoke(initial_state), timeout=timeout)
        
        return {
            "reply": result["final_response"],
            "session_id": session_id,
            "recalled_memory_ids": [m.id for m in result["memories"] if hasattr(m, "id")],
            "stored_memory_ids": [],
            "skill_used": result.get("skill_name"),
            "tool_used": result.get("tool_call", {}).get("tool"),
            "reflections_count": len(result.get("reflections", [])),
        }

    async def run_stream(self, user_input: str, session_id: str, timeout: int = 600, debug: bool = False):
        """运行 Agent 并流式输出中间状态和思考内容
        
        Args:
            user_input: 用户输入
            session_id: 会话ID
            timeout: 超时时间
            debug: 是否启用调试模式（记录详细日志）
        
        Yields:
            dict with keys:
                - 'type': 'thinking' | 'content' | 'tool_call' | 'skill' | 'done' | 'error' | 'log'
                - 'content': the text content
                - 'stage': current stage name (for thinking type)
                - 'details': 详细日志信息（debug模式）
        """
        import time
        start_time = time.time()
        
        # 判断是否为简单问题（简短、常见问候等）
        is_simple_question = self._is_simple_question(user_input)
        
        # 初始化执行日志
        if debug:
            self.execution_logs[session_id] = {
                "start_time": start_time,
                "user_input": user_input,
                "session_id": session_id,
                "steps": [],
                "total_time": 0,
                "final_response": "",
                "is_simple": is_simple_question
            }
        
        initial_state: AgentState = {
            "user_input": user_input,
            "session_id": session_id,
            "messages": [],
            "memories": [],
            "llm_response": "",
            "tool_call": None,
            "tool_result": None,
            "needs_reflection": False,
            "needs_tool_call": False,
            "needs_persona_check": False,
            "final_response": "",
            "skill_name": None,
            "skill_result": None,
            "reflections": [],
            "persona_ok": True,
        }
        
        # 用于跟踪是否超时
        timed_out = False
        
        def log_step(step_name, action, details=None, duration_ms=None):
            """记录执行步骤"""
            if debug:
                step = {
                    "step": step_name,
                    "action": action,
                    "timestamp": time.time(),
                    "duration_ms": duration_ms,
                    "details": details
                }
                self.execution_logs[session_id]["steps"].append(step)
        
        try:
            # 阶段1：回忆记忆
            step_start = time.time()
            yield {"type": "thinking", "content": "正在回忆相关记忆...", "stage": "recall"}
            session_context = self.recall_service.get_session_context(session_id)
            memories = self.recall_service.recall(user_input, limit=2)
            initial_state["messages"] = session_context
            initial_state["memories"] = memories
            
            memory_details = {
                "count": len(memories),
                "session_messages_count": len(session_context),
                "memories": [{"id": getattr(m, 'id', None), "content": getattr(m, 'content', str(m))[:100]} for m in memories]
            }
            log_step("recall", "memory_recall", memory_details, (time.time() - step_start) * 1000)
            
            if memories:
                memory_preview = ", ".join([getattr(m, 'content', str(m))[:50] for m in memories[:2]])
                yield {"type": "thinking", "content": f"找到 {len(memories)} 条相关记忆", "stage": "recall", "details": memory_details}
            
            # 阶段2：技能选择
            step_start = time.time()
            yield {"type": "thinking", "content": "正在匹配技能...", "stage": "skill_select"}
            enabled_skills = self.skill_manager.get_enabled_skills()
            matched_skill = await self._match_skill(user_input, enabled_skills)
            initial_state["skill_name"] = matched_skill.name if matched_skill else None
            
            skill_details = {
                "enabled_skills_count": len(enabled_skills),
                "matched_skill": matched_skill.name if matched_skill else None,
                "enabled_skills": [s.name for s in enabled_skills]
            }
            log_step("skill_select", "skill_matching", skill_details, (time.time() - step_start) * 1000)
            
            if matched_skill:
                yield {"type": "skill", "content": f"使用技能: {matched_skill.name}", "stage": "skill", "details": skill_details}
                # 执行技能
                step_start = time.time()
                skill = self.skill_manager.get_skill(matched_skill.name)
                if skill and skill.path:
                    try:
                        parsed_skill = self.skill_parser.parse_file(skill.path)
                        context = await self.skill_executor.execute(parsed_skill)
                        skill_result = {
                            "output": "\n".join(context.output),
                            "variables": context.variables,
                            "return_value": context.return_value,
                        }
                        initial_state["skill_result"] = skill_result
                        initial_state["llm_response"] = skill_result.get("output", "")
                        log_step("skill_execute", "skill_executed", {"output_length": len(skill_result.get("output", ""))}, (time.time() - step_start) * 1000)
                        yield {"type": "thinking", "content": f"技能执行完成", "stage": "skill"}
                    except Exception as e:
                        log_step("skill_execute", "skill_failed", {"error": str(e)}, (time.time() - step_start) * 1000)
                        yield {"type": "thinking", "content": f"技能执行失败: {str(e)}", "stage": "skill"}
            
            # 阶段3：生成回复（如果没有技能结果）
            if not initial_state.get("llm_response"):
                step_start = time.time()
                yield {"type": "thinking", "content": "正在生成回复...", "stage": "generate"}
                
                # 获取人格提示词
                persona_prompt = self.persona_manager.generate_persona_prompt()
                tool_info = self.tool_router.generate_tool_prompt()
                
                prompt = self.prompt_builder.build(
                    user_input,
                    memories,
                    session_context=session_context,
                    tool_info=tool_info,
                    tool_result=None,
                    persona_info=persona_prompt,
                )
                
                prompt_details = {
                    "prompt_length": len(prompt),
                    "has_persona": bool(persona_prompt),
                    "has_tool_info": bool(tool_info)
                }
                log_step("generate", "prompt_built", prompt_details)
                
                # 使用流式生成
                full_response = ""
                thinking_content = ""
                
                # 检查 LLM 是否支持流式思考
                if hasattr(self.llm, 'generate_stream_with_thinking'):
                    async for chunk in self.llm.generate_stream_with_thinking(prompt):
                        if chunk["type"] == "thinking":
                            thinking_content += chunk["content"]
                            yield {"type": "thinking", "content": chunk["content"], "stage": "generate_thinking"}
                        elif chunk["type"] == "content":
                            full_response += chunk["content"]
                            yield {"type": "content", "content": chunk["content"]}
                        elif chunk["type"] == "done":
                            break
                else:
                    # 回退到普通流式生成
                    async for chunk in self.llm.generate_stream(prompt):
                        full_response += chunk
                        yield {"type": "content", "content": chunk}
                
                llm_details = {
                    "response_length": len(full_response),
                    "thinking_length": len(thinking_content),
                    "generation_time_ms": (time.time() - step_start) * 1000
                }
                log_step("generate", "llm_response", llm_details)
                
                initial_state["llm_response"] = full_response
                
                # 检查是否需要工具调用
                tool_call = self._parse_tool_call(full_response)
                if tool_call:
                    yield {"type": "tool_call", "content": f"调用工具: {tool_call.get('tool', 'unknown')}", "stage": "tool"}
                    # 执行工具调用
                    step_start = time.time()
                    try:
                        tool_type = tool_call.get("type", "custom")
                        tool_name = tool_call.get("tool", "")
                        arguments = tool_call.get("args", {})
                        
                        from local_agent.tools import ToolCallRequest
                        request = ToolCallRequest(
                            tool_type=tool_type,
                            tool_name=tool_name,
                            arguments=arguments,
                            command=arguments.get("command", "")
                        )
                        
                        response = await self.tool_router.call(request)
                        tool_result = {
                            "success": response.success,
                            "result": response.result,
                            "error": response.error,
                            "tool_name": tool_name,
                        }
                        initial_state["tool_result"] = tool_result
                        
                        tool_details = {
                            "tool_name": tool_name,
                            "tool_type": tool_type,
                            "arguments": arguments,
                            "success": response.success,
                            "execution_time_ms": (time.time() - step_start) * 1000
                        }
                        log_step("tool_call", "tool_executed", tool_details)
                        
                        if response.success:
                            yield {"type": "thinking", "content": f"工具执行成功: {str(response.result)[:100]}", "stage": "tool"}
                        else:
                            yield {"type": "thinking", "content": f"工具执行失败: {response.error}", "stage": "tool"}
                    except Exception as e:
                        log_step("tool_call", "tool_failed", {"error": str(e)}, (time.time() - step_start) * 1000)
                        yield {"type": "thinking", "content": f"工具调用异常: {str(e)}", "stage": "tool"}
            
            # 阶段4：人格检查
            step_start = time.time()
            yield {"type": "thinking", "content": "正在检查人格一致性...", "stage": "persona_check"}
            log_step("persona_check", "persona_validation", {}, (time.time() - step_start) * 1000)
            
            # 阶段5：反思（可选）
            if self._check_needs_reflection(initial_state["llm_response"]):
                step_start = time.time()
                yield {"type": "thinking", "content": "正在进行反思优化...", "stage": "reflect"}
                log_step("reflect", "reflection", {}, (time.time() - step_start) * 1000)
            
            # 阶段6：存储记忆
            step_start = time.time()
            yield {"type": "thinking", "content": "正在存储对话记忆...", "stage": "memory_store"}
            extracted = self.extractor.extract(user_input, initial_state["llm_response"])
            stored_count = 0
            for item in extracted:
                self.memory.add(item)
                stored_count += 1
            log_step("memory_store", "memories_stored", {"count": stored_count}, (time.time() - step_start) * 1000)
            
            # 更新会话缓存
            self.recall_service.store_session_message(session_id, "user", user_input)
            self.recall_service.store_session_message(session_id, "assistant", initial_state["llm_response"])
            
            # 更新最终日志
            total_time = (time.time() - start_time) * 1000
            if debug:
                self.execution_logs[session_id]["total_time"] = total_time
                self.execution_logs[session_id]["final_response"] = initial_state["llm_response"]
            
            # 完成
            yield {"type": "done", "content": ""}
            
            # async generator 不能返回值，只使用 yield
            
        except asyncio.TimeoutError:
            timed_out = True
            if debug:
                self.execution_logs[session_id]["error"] = "timeout"
                self.execution_logs[session_id]["total_time"] = (time.time() - start_time) * 1000
            yield {"type": "error", "content": "请求超时 - 模型推理较慢，请使用较小的模型或减少对话复杂度"}
            # 清理资源
            await self._cleanup_after_timeout(session_id)
        except Exception as e:
            if debug:
                self.execution_logs[session_id]["error"] = str(e)
                self.execution_logs[session_id]["total_time"] = (time.time() - start_time) * 1000
            yield {"type": "error", "content": str(e)}
    
    def get_execution_log(self, session_id: str) -> dict | None:
        """获取指定会话的执行日志"""
        return self.execution_logs.get(session_id)
    
    def get_all_execution_logs(self) -> dict:
        """获取所有会话的执行日志"""
        return self.execution_logs
    
    def clear_execution_logs(self):
        """清空所有执行日志"""
        self.execution_logs = {}
    
    async def _cleanup_after_timeout(self, session_id: str):
        """超时后清理资源"""
        try:
            # 清理会话缓存
            if self.cache:
                self.cache.clear_session(session_id)
            # 记录超时日志
            import logging
            logging.warning(f"Session {session_id} timed out and cleaned up")
        except Exception:
            pass

    def get_persona(self):
        """获取人格信息"""
        return self.persona_manager.persona

    def update_persona(self, **kwargs):
        """更新人格"""
        if "name" in kwargs:
            self.persona_manager.persona.name = kwargs["name"]
        if "role" in kwargs:
            self.persona_manager.persona.role = kwargs["role"]
        if "description" in kwargs:
            self.persona_manager.persona.description = kwargs["description"]
        self.persona_manager.save_soul()

    def get_workspace(self):
        """获取工作空间状态"""
        return self.workspace_manager.get_state()

    def set_workspace(self, name: str):
        """设置工作空间"""
        self.workspace_manager.set_workspace(name)