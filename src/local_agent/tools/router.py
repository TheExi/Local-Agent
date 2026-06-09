from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel

from .mcp import MCPManager, MCPResponse, mcp_manager
from .shell import ShellExecutor, ShellResult


class ToolCallRequest(BaseModel):
    """工具调用请求"""
    tool_type: str  # "mcp", "shell", "python"
    tool_name: str = ""
    arguments: Dict[str, Any] = {}
    command: str = ""


class ToolCallResponse(BaseModel):
    """工具调用响应"""
    success: bool
    result: Any = None
    error: str = ""
    tool_type: str = ""
    tool_name: str = ""


class ToolRouter:
    """工具调用路由器"""

    def __init__(self):
        self.mcp_manager = mcp_manager
        self.shell_executor = ShellExecutor()
        self._registered_tools = {}

    def register_tool(self, name: str, tool_type: str, handler: callable, 
                     description: str = "", parameters: Dict[str, Any] = {}):
        """注册自定义工具"""
        self._registered_tools[name] = {
            "type": tool_type,
            "handler": handler,
            "description": description,
            "parameters": parameters
        }

    def get_tool_info(self, name: str) -> Optional[Dict[str, Any]]:
        """获取工具信息"""
        return self._registered_tools.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        """获取所有可用工具列表"""
        tools = []
        
        # MCP 工具
        for tool in self.mcp_manager.list_tools():
            tools.append({
                "name": tool.name,
                "type": "mcp",
                "description": tool.description,
                "parameters": tool.parameters
            })
        
        # 自定义工具
        for name, info in self._registered_tools.items():
            tools.append({
                "name": name,
                "type": info["type"],
                "description": info["description"],
                "parameters": info["parameters"]
            })
        
        # 内置工具
        tools.append({
            "name": "shell_exec",
            "type": "shell",
            "description": "执行 Shell 命令",
            "parameters": {"command": "string", "cwd": "string"}
        })
        
        tools.append({
            "name": "python_exec",
            "type": "python",
            "description": "执行 Python 代码",
            "parameters": {"code": "string"}
        })
        
        return tools

    async def call(self, request: ToolCallRequest) -> ToolCallResponse:
        """调用工具"""
        try:
            if request.tool_type == "mcp":
                return await self._call_mcp(request)
            elif request.tool_type == "shell":
                return await self._call_shell(request)
            elif request.tool_type == "python":
                return await self._call_python(request)
            elif request.tool_type == "custom":
                return await self._call_custom(request)
            else:
                return ToolCallResponse(
                    success=False,
                    error=f"Unknown tool type: {request.tool_type}",
                    tool_type=request.tool_type
                )
        except Exception as e:
            return ToolCallResponse(
                success=False,
                error=str(e),
                tool_type=request.tool_type,
                tool_name=request.tool_name
            )

    async def _call_mcp(self, request: ToolCallRequest) -> ToolCallResponse:
        """调用 MCP 工具"""
        response = await self.mcp_manager.call_tool(
            tool_name=request.tool_name,
            arguments=request.arguments
        )
        
        return ToolCallResponse(
            success=response.success,
            result=response.result,
            error=response.error,
            tool_type="mcp",
            tool_name=request.tool_name
        )

    async def _call_shell(self, request: ToolCallRequest) -> ToolCallResponse:
        """调用 Shell 工具"""
        command = request.command or request.arguments.get("command", "")
        cwd = request.arguments.get("cwd", ".")
        
        if not command:
            return ToolCallResponse(
                success=False,
                error="Command is required",
                tool_type="shell"
            )
        
        result = await self.shell_executor.execute(command, cwd=cwd)
        
        return ToolCallResponse(
            success=result.success,
            result={
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.return_code
            },
            error=result.error,
            tool_type="shell",
            tool_name="shell_exec"
        )

    async def _call_python(self, request: ToolCallRequest) -> ToolCallResponse:
        """调用 Python 工具"""
        code = request.command or request.arguments.get("code", "")
        cwd = request.arguments.get("cwd", ".")
        
        if not code:
            return ToolCallResponse(
                success=False,
                error="Code is required",
                tool_type="python"
            )
        
        result = await self.shell_executor.run_python(code, cwd=cwd)
        
        return ToolCallResponse(
            success=result.success,
            result={
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.return_code
            },
            error=result.error,
            tool_type="python",
            tool_name="python_exec"
        )

    async def _call_custom(self, request: ToolCallRequest) -> ToolCallResponse:
        """调用自定义工具"""
        tool_info = self._registered_tools.get(request.tool_name)
        if not tool_info:
            return ToolCallResponse(
                success=False,
                error=f"Custom tool '{request.tool_name}' not found",
                tool_type="custom",
                tool_name=request.tool_name
            )
        
        handler = tool_info["handler"]
        try:
            if hasattr(handler, "__asyncio_is_coroutine_function__"):
                result = await handler(**request.arguments)
            else:
                result = handler(**request.arguments)
            
            return ToolCallResponse(
                success=True,
                result=result,
                tool_type="custom",
                tool_name=request.tool_name
            )
        except Exception as e:
            return ToolCallResponse(
                success=False,
                error=str(e),
                tool_type="custom",
                tool_name=request.tool_name
            )

    def generate_tool_prompt(self) -> str:
        """生成工具调用提示词"""
        tools = self.list_tools()
        lines = ["可用工具："]
        
        for tool in tools:
            params = ", ".join([f"{k}: {v}" for k, v in tool["parameters"].items()])
            lines.append(f"- [{tool['type']}] {tool['name']}: {tool['description']} (参数: {params})")
        
        return "\n".join(lines)


# 全局工具路由器实例
tool_router = ToolRouter()