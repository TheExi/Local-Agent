from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List

import httpx
from pydantic import BaseModel


class ModelInfo(BaseModel):
    name: str
    size: str | None = None
    digest: str | None = None
    modified_at: str | None = None
    expires_at: str | None = None
    details: Dict[str, Any] = {}


class ModelManager:
    """管理 Ollama 模型 - 使用 HTTP API"""

    def __init__(self):
        self._models: List[ModelInfo] = []
        self._default_model = "qwen3.5:4b"
        self._current_model = self._default_model
        self._ollama_url = "http://localhost:11434"
        self._http_client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client"""
        if self._http_client is None:
            self._http_client = httpx.AsyncClient(
                base_url=self._ollama_url,
                timeout=30.0
            )
        return self._http_client

    async def list_models(self, refresh: bool = False) -> List[ModelInfo]:
        """列出所有本地模型 - 使用 HTTP API"""
        if not refresh and self._models:
            return self._models

        try:
            client = await self._get_client()
            response = await client.get("/api/tags")
            response.raise_for_status()
            data = response.json()
            
            self._models = []
            for model in data.get("models", []):
                size = model.get("size", 0)
                # Convert bytes to GB
                size_gb = f"{size / (1024**3):.2f} GB"
                
                self._models.append(ModelInfo(
                    name=model.get("name", ""),
                    size=size_gb,
                    digest=model.get("digest"),
                    modified_at=model.get("modified_at"),
                    details=model.get("details", {})
                ))
            return self._models
        except Exception as e:
            # Return cached models on error
            return self._models

    async def pull_model(self, name: str) -> str:
        """拉取模型"""
        try:
            process = await asyncio.create_subprocess_exec(
                "ollama", "pull", name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()

            if process.returncode == 0:
                await self.list_models(refresh=True)
                return f"Model '{name}' pulled successfully"
            else:
                error = stderr.decode("utf-8") if stderr else stdout.decode("utf-8")
                raise ValueError(f"Failed to pull model: {error}")
        except Exception as e:
            raise ValueError(f"Failed to pull model: {str(e)}")

    async def delete_model(self, name: str) -> bool:
        """删除模型"""
        if name == self._default_model:
            raise ValueError("Cannot delete default model")

        try:
            result = await asyncio.create_subprocess_exec(
                "ollama", "rm", name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await result.communicate()

            if result.returncode == 0:
                await self.list_models(refresh=True)
                return True
            else:
                return False
        except Exception:
            return False

    async def copy_model(self, source: str, destination: str) -> bool:
        """复制模型"""
        try:
            result = await asyncio.create_subprocess_exec(
                "ollama", "cp", source, destination,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await result.communicate()

            if result.returncode == 0:
                await self.list_models(refresh=True)
                return True
            else:
                return False
        except Exception:
            return False

    async def show_model(self, name: str) -> ModelInfo | None:
        """显示模型详情"""
        try:
            result = await asyncio.create_subprocess_exec(
                "ollama", "show", name, "--format", "json",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await result.communicate()

            if result.returncode == 0:
                data = json.loads(stdout.decode("utf-8"))
                return ModelInfo(
                    name=name,
                    details=data
                )
            else:
                return None
        except Exception:
            return None

    def set_current_model(self, name: str) -> bool:
        """设置当前使用的模型并清理之前的模型资源"""
        import asyncio
        
        # 如果切换到不同的模型，清理之前的模型
        if self._current_model and self._current_model != name:
            try:
                # 获取全局 HTTP 客户端并调用 Ollama API 清理模型
                from local_agent.api import get_ollama_client
                client = get_ollama_client()
                if client:
                    # 调用 Ollama API 清理之前加载的模型
                    asyncio.create_task(self._cleanup_model(client, self._current_model))
            except Exception as e:
                print(f"Warning: Failed to cleanup model {self._current_model}: {e}")
        
        self._current_model = name
        return True
    
    async def _cleanup_model(self, client, model_name: str):
        """清理指定模型的资源"""
        try:
            # 调用 Ollama API 生成一个空请求来释放模型（实际上 Ollama 会自动管理模型加载）
            # 这里使用 cancel 选项来尝试停止模型
            import httpx
            response = await client.post(
                "/api/generate",
                json={
                    "model": model_name,
                    "prompt": "",
                    "options": {"num_predict": 0},  # 请求0个token来快速返回
                },
                timeout=5.0
            )
            print(f"Cleanup request sent for model {model_name}")
        except Exception as e:
            # 忽略清理错误
            print(f"Model cleanup for {model_name}: {e}")

    def get_current_model(self) -> str:
        """获取当前使用的模型"""
        return self._current_model

    def get_default_model(self) -> str:
        """获取默认模型"""
        return self._default_model