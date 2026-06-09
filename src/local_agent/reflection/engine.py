from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


@dataclass
class ReflectionInsight:
    """反思洞察"""
    id: str
    type: str  # improvement, pattern, error, success
    description: str
    action: str
    confidence: float = 0.8
    timestamp: str = ""


@dataclass
class Experience:
    """提炼的经验"""
    id: str
    situation: str
    action: str
    result: str
    lesson: str
    skill_suggestion: str = ""


class ReflectionResult(BaseModel):
    """反思结果"""
    insights: List[ReflectionInsight] = []
    experiences: List[Experience] = []
    skill_candidates: List[str] = []


class ReflectionEngine:
    """反思引擎 - 执行后自动反思、提炼经验、生成技能"""

    def __init__(self, llm):
        self.llm = llm
        self.insights_file = Path("data/reflection/insights.json")
        self.experiences_file = Path("data/reflection/experiences.json")
        self._ensure_dirs()

    def _ensure_dirs(self):
        """确保目录存在"""
        self.insights_file.parent.mkdir(parents=True, exist_ok=True)
        if not self.insights_file.exists():
            self.insights_file.write_text("[]", encoding="utf-8")
        if not self.experiences_file.exists():
            self.experiences_file.write_text("[]", encoding="utf-8")

    async def reflect(self, conversation_history: List[Dict[str, str]], 
                     user_input: str, response: str, 
                     tool_used: Optional[str] = None,
                     skill_used: Optional[str] = None) -> ReflectionResult:
        """执行反思"""
        result = ReflectionResult()
        
        # 分析对话，生成洞察
        result.insights = await self._analyze_conversation(
            conversation_history, user_input, response, tool_used, skill_used
        )
        
        # 提炼经验
        result.experiences = await self._extract_experiences(
            conversation_history, user_input, response
        )
        
        # 生成技能候选
        result.skill_candidates = await self._generate_skill_candidates(
            conversation_history, user_input, response
        )
        
        # 保存洞察和经验
        self._save_insights(result.insights)
        self._save_experiences(result.experiences)
        
        return result

    async def _analyze_conversation(self, history: List[Dict[str, str]], 
                                   user_input: str, response: str,
                                   tool_used: str = None, 
                                   skill_used: str = None) -> List[ReflectionInsight]:
        """分析对话生成洞察"""
        insights = []
        
        # 构建分析提示词
        history_str = "\n".join([f"{m['role']}: {m['content']}" for m in history[-5:]])
        
        prompt = f"""
分析以下对话，生成改进洞察：

历史对话：
{history_str}

用户输入：{user_input}
我的回复：{response}
使用的工具：{tool_used or '无'}
使用的技能：{skill_used or '无'}

请从以下角度分析：
1. 回复是否符合人格设定？
2. 是否准确引用了记忆？
3. 回答是否完整和有帮助？
4. 是否可以改进？
5. 是否发现了模式或规律？

输出格式：JSON数组，每个对象包含：
- type: 'improvement' | 'pattern' | 'error' | 'success'
- description: 洞察描述
- action: 建议的改进动作

输出示例：
[
  {{
    "type": "improvement",
    "description": "回复过于简短，需要更详细的解释",
    "action": "下次遇到类似问题时，提供更详细的说明"
  }}
]
"""
        
        try:
            result = await self.llm.generate(prompt)
            insights_data = json.loads(result)
            
            for i, insight in enumerate(insights_data):
                insights.append(ReflectionInsight(
                    id=f"insight_{i}",
                    type=insight.get("type", "improvement"),
                    description=insight.get("description", ""),
                    action=insight.get("action", "")
                ))
        except Exception:
            pass
        
        return insights

    async def _extract_experiences(self, history: List[Dict[str, str]], 
                                  user_input: str, response: str) -> List[Experience]:
        """提炼经验"""
        experiences = []
        
        prompt = f"""
从以下对话中提炼可复用的经验：

用户输入：{user_input}
我的回复：{response}

请提炼成结构化经验，包含：
1. 情境（situation）：遇到什么问题
2. 行动（action）：采取了什么行动
3. 结果（result）：得到什么结果
4. 教训（lesson）：学到什么

输出格式：JSON数组
"""
        
        try:
            result = await self.llm.generate(prompt)
            exp_data = json.loads(result)
            
            for i, exp in enumerate(exp_data):
                experiences.append(Experience(
                    id=f"exp_{i}",
                    situation=exp.get("situation", ""),
                    action=exp.get("action", ""),
                    result=exp.get("result", ""),
                    lesson=exp.get("lesson", "")
                ))
        except Exception:
            pass
        
        return experiences

    async def _generate_skill_candidates(self, history: List[Dict[str, str]], 
                                        user_input: str, response: str) -> List[str]:
        """生成技能候选名称"""
        candidates = []
        
        prompt = f"""
分析以下对话，判断是否可以创建一个可复用的技能：

用户输入：{user_input}
我的回复：{response}

如果可以创建技能，请输出技能名称列表（JSON数组格式）。技能名称应该简洁描述功能。

示例输出：["天气查询", "数学计算"]
如果不适合创建技能，请输出空数组[]
"""
        
        try:
            result = await self.llm.generate(prompt)
            candidates = json.loads(result)
        except Exception:
            pass
        
        return candidates

    def _save_insights(self, insights: List[ReflectionInsight]):
        """保存洞察"""
        existing = json.loads(self.insights_file.read_text(encoding="utf-8"))
        for insight in insights:
            existing.append({
                "id": insight.id,
                "type": insight.type,
                "description": insight.description,
                "action": insight.action,
                "confidence": insight.confidence,
                "timestamp": insight.timestamp
            })
        self.insights_file.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")

    def _save_experiences(self, experiences: List[Experience]):
        """保存经验"""
        existing = json.loads(self.experiences_file.read_text(encoding="utf-8"))
        for exp in experiences:
            existing.append({
                "id": exp.id,
                "situation": exp.situation,
                "action": exp.action,
                "result": exp.result,
                "lesson": exp.lesson,
                "skill_suggestion": exp.skill_suggestion
            })
        self.experiences_file.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_insights(self, limit: int = 10) -> List[ReflectionInsight]:
        """获取最近的洞察"""
        data = json.loads(self.insights_file.read_text(encoding="utf-8"))
        return [ReflectionInsight(**item) for item in data[-limit:]]

    def get_experiences(self, limit: int = 10) -> List[Experience]:
        """获取最近的经验"""
        data = json.loads(self.experiences_file.read_text(encoding="utf-8"))
        return [Experience(**item) for item in data[-limit:]]