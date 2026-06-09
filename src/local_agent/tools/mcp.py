from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class MCPTool(BaseModel):
    """MCP 工具定义"""
    name: str
    description: str
    parameters: Dict[str, Any] = {}
    return_type: str = "string"


class MCPRequest(BaseModel):
    """MCP 请求"""
    action: str
    tool_name: str
    arguments: Dict[str, Any] = {}


class MCPResponse(BaseModel):
    """MCP 响应"""
    success: bool
    result: Any = None
    error: str = ""


class MCPError(Exception):
    """MCP 错误"""
    pass


class MCPManager:
    """MCP (Model Context Protocol) 管理器"""

    def __init__(self):
        self.tools: Dict[str, MCPTool] = {}
        self._registered_callbacks: Dict[str, callable] = {}

    def register_tool(self, name: str, description: str, callback: callable, 
                     parameters: Dict[str, Any] = {}, return_type: str = "string"):
        """注册 MCP 工具"""
        self.tools[name] = MCPTool(
            name=name,
            description=description,
            parameters=parameters,
            return_type=return_type
        )
        self._registered_callbacks[name] = callback

    def get_tool(self, name: str) -> Optional[MCPTool]:
        """获取工具定义"""
        return self.tools.get(name)

    def list_tools(self) -> List[MCPTool]:
        """获取所有工具列表"""
        return list(self.tools.values())

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> MCPResponse:
        """调用工具"""
        if tool_name not in self._registered_callbacks:
            return MCPResponse(
                success=False,
                error=f"Tool '{tool_name}' not found"
            )

        try:
            callback = self._registered_callbacks[tool_name]
            
            if asyncio.iscoroutinefunction(callback):
                result = await callback(**arguments)
            else:
                result = callback(**arguments)
            
            return MCPResponse(
                success=True,
                result=result
            )
        except Exception as e:
            return MCPResponse(
                success=False,
                error=str(e)
            )

    def generate_tool_list_prompt(self) -> str:
        """生成工具列表提示词"""
        tools_info = []
        for tool in self.tools.values():
            params_info = ", ".join([f"{k}: {v}" for k, v in tool.parameters.items()])
            tools_info.append(f"- {tool.name}: {tool.description} (参数: {params_info})")
        
        return "\n".join(tools_info)

    def serialize_tools(self) -> str:
        """序列化为 MCP 格式的工具列表"""
        tools_data = []
        for tool in self.tools.values():
            tools_data.append({
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
                "return_type": tool.return_type
            })
        return json.dumps(tools_data, ensure_ascii=False)


# 全局 MCP 管理器实例
mcp_manager = MCPManager()