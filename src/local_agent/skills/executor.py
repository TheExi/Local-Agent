from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

from .parser import ParsedSkill, SkillAction, SkillParameter


class SkillExecutionContext:
    """技能执行上下文"""

    def __init__(self):
        self.variables: Dict[str, Any] = {}
        self.output: List[str] = []
        self.should_continue: bool = True
        self.return_value: Any = None

    def set_variable(self, name: str, value: Any):
        """设置变量"""
        self.variables[name] = value

    def get_variable(self, name: str, default: Any = None) -> Any:
        """获取变量"""
        return self.variables.get(name, default)

    def append_output(self, text: str):
        """追加输出"""
        self.output.append(text)

    def stop(self, return_value: Any = None):
        """停止执行"""
        self.should_continue = False
        self.return_value = return_value


class SkillExecutor:
    """技能执行引擎"""

    def __init__(self):
        self.action_handlers = {
            "say": self._handle_say,
            "ask": self._handle_ask,
            "call": self._handle_call,
            "set": self._handle_set,
            "if": self._handle_if,
            "while": self._handle_while,
            "end": self._handle_end,
        }

    async def execute(self, skill: ParsedSkill, **kwargs) -> SkillExecutionContext:
        """执行技能"""
        context = SkillExecutionContext()
        
        # 设置输入参数
        for param in skill.parameters:
            if param.name in kwargs:
                context.set_variable(param.name, kwargs[param.name])
            elif param.default is not None:
                context.set_variable(param.name, param.default)
            elif param.required:
                raise ValueError(f"Missing required parameter: {param.name}")
        
        # 执行动作序列
        action_index = 0
        while action_index < len(skill.actions) and context.should_continue:
            action = skill.actions[action_index]
            action_index = await self._execute_action(action, context, action_index, skill.actions)
        
        return context

    async def _execute_action(self, action: SkillAction, context: SkillExecutionContext, 
                              index: int, all_actions: List[SkillAction]) -> int:
        """执行单个动作"""
        handler = self.action_handlers.get(action.type)
        if handler:
            return await handler(action, context, index, all_actions)
        else:
            # 默认处理为 say
            await self._handle_say(action, context, index, all_actions)
            return index + 1

    async def _handle_say(self, action: SkillAction, context: SkillExecutionContext,
                          index: int, all_actions: List[SkillAction]) -> int:
        """输出文本"""
        text = self._interpolate_variables(action.content, context)
        context.append_output(text)
        return index + 1

    async def _handle_ask(self, action: SkillAction, context: SkillExecutionContext,
                          index: int, all_actions: List[SkillAction]) -> int:
        """提问并等待回答"""
        question = self._interpolate_variables(action.content, context)
        context.append_output(question)
        
        # 标记需要用户输入
        context.stop(return_value={"type": "ask", "question": question})
        return index + 1

    async def _handle_call(self, action: SkillAction, context: SkillExecutionContext,
                           index: int, all_actions: List[SkillAction]) -> int:
        """调用工具或子技能"""
        # 提取工具名称和参数
        content = self._interpolate_variables(action.content, context)
        parts = content.split()
        if not parts:
            return index + 1
        
        tool_name = parts[0]
        tool_args = {}
        
        for part in parts[1:]:
            if "=" in part:
                key, value = part.split("=", 1)
                tool_args[key.strip()] = value.strip()
        
        # 合并动作参数
        if action.parameters:
            tool_args.update(action.parameters)
        
        context.append_output(f"[Tool Call] {tool_name}({tool_args})")
        context.stop(return_value={"type": "tool_call", "tool": tool_name, "args": tool_args})
        return index + 1

    async def _handle_set(self, action: SkillAction, context: SkillExecutionContext,
                          index: int, all_actions: List[SkillAction]) -> int:
        """设置变量"""
        # 格式: variable = value
        content = self._interpolate_variables(action.content, context)
        if "=" in content:
            var_name, var_value = content.split("=", 1)
            var_name = var_name.strip()
            var_value = var_value.strip()
            
            # 尝试解析值
            try:
                var_value = eval(var_value, {}, context.variables)
            except:
                pass
            
            context.set_variable(var_name, var_value)
        
        return index + 1

    async def _handle_if(self, action: SkillAction, context: SkillExecutionContext,
                         index: int, all_actions: List[SkillAction]) -> int:
        """条件分支"""
        condition = self._interpolate_variables(action.content, context)
        
        # 评估条件
        try:
            result = eval(condition, {}, context.variables)
        except Exception:
            result = False
        
        if result:
            return index + 1
        else:
            # 跳过到对应的 end
            depth = 1
            i = index + 1
            while i < len(all_actions) and depth > 0:
                if all_actions[i].type == "if":
                    depth += 1
                elif all_actions[i].type == "end":
                    depth -= 1
                i += 1
            return i

    async def _handle_while(self, action: SkillAction, context: SkillExecutionContext,
                            index: int, all_actions: List[SkillAction]) -> int:
        """循环"""
        condition = self._interpolate_variables(action.content, context)
        
        # 找到循环体结束位置
        depth = 1
        end_index = index + 1
        while end_index < len(all_actions) and depth > 0:
            if all_actions[end_index].type == "while":
                depth += 1
            elif all_actions[end_index].type == "end":
                depth -= 1
            end_index += 1
        
        # 执行循环
        try:
            while eval(condition, {}, context.variables) and context.should_continue:
                i = index + 1
                while i < end_index - 1 and context.should_continue:
                    i = await self._execute_action(all_actions[i], context, i, all_actions)
        except Exception:
            pass
        
        return end_index

    async def _handle_end(self, action: SkillAction, context: SkillExecutionContext,
                          index: int, all_actions: List[SkillAction]) -> int:
        """结束块"""
        return index + 1

    def _interpolate_variables(self, text: str, context: SkillExecutionContext) -> str:
        """替换变量引用"""
        # 替换 {{variable}} 格式的变量
        result = text
        for var_name, var_value in context.variables.items():
            result = result.replace(f"{{{{{var_name}}}}}", str(var_value))
        return result