from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel
import httpx

from local_agent.admin.api import router as admin_router
from local_agent.app_factory import build_langgraph_agent, build_pipeline
from local_agent.config import Settings
from local_agent.models.chat import AgentReply, ChatRequest
from local_agent.persona import PersonaManager
from local_agent.storage.redis_cache import RedisCacheProvider
from local_agent.storage.qdrant_memory import QdrantMemoryProvider

# Global HTTP client for Ollama - prevents resource leaks
ollama_http_client: httpx.AsyncClient | None = None

def get_ollama_client() -> httpx.AsyncClient:
    """Get or create global Ollama HTTP client"""
    global ollama_http_client
    if ollama_http_client is None:
        ollama_http_client = httpx.AsyncClient(
            base_url="http://localhost:11434",
            timeout=httpx.Timeout(300.0, connect=10.0),
            limits=httpx.Limits(max_keepalive_connections=5, max_connections=10)
        )
    return ollama_http_client

app = FastAPI(title="Local Agent MVP", version="0.1.0")

@app.on_event("shutdown")
async def shutdown_event():
    """Close global HTTP client on shutdown"""
    global ollama_http_client
    if ollama_http_client:
        await ollama_http_client.aclose()
        ollama_http_client = None
    # Save chat history before shutdown
    save_chat_history()

settings = Settings.from_env()

app.include_router(admin_router)

# Initialize both agents
pipeline = build_pipeline(settings)
langgraph_agent = build_langgraph_agent(settings)

# Initialize persona manager
persona_manager = PersonaManager()

UI_PATH = Path(__file__).parent / "ui" / "index.html"

# Persistent chat history storage
CHAT_HISTORY_FILE = Path(".chat_history.json")
chat_history_store = {}

def load_chat_history():
    """Load chat history from file"""
    global chat_history_store
    if CHAT_HISTORY_FILE.exists():
        try:
            with open(CHAT_HISTORY_FILE, "r", encoding="utf-8") as f:
                chat_history_store = json.load(f)
        except Exception as e:
            print(f"Failed to load chat history: {e}")
            chat_history_store = {}

def save_chat_history():
    """Save chat history to file"""
    try:
        with open(CHAT_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(chat_history_store, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Failed to save chat history: {e}")

# Load chat history on startup
load_chat_history()


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return UI_PATH.read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/runtime/status")
async def runtime_status() -> dict[str, object]:
    payload: dict[str, object] = {
        "llm_backend": settings.llm_backend,
        "embedding_backend": settings.embedding_backend,
        "model": settings.model,
        "embedding_model": settings.embedding_model,
        "ollama_base_url": settings.ollama_base_url,
        "ollama_online": False,
        "ollama_models": [],
        "qdrant_online": False,
        "redis_online": False,
        "agent_mode": "langgraph",
    }

    # Check Ollama
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            response.raise_for_status()
            tags = response.json()
    except Exception as exc:
        payload["ollama_error"] = str(exc)
    else:
        payload["ollama_online"] = True
        payload["ollama_models"] = [model.get("name") for model in tags.get("models", [])]

    # Check Qdrant
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.qdrant_url.rstrip('/')}/collections")
            response.raise_for_status()
        payload["qdrant_online"] = True
    except Exception as exc:
        payload["qdrant_error"] = str(exc)

    # Check Redis
    try:
        cache = RedisCacheProvider(url=settings.redis_url)
        payload["redis_online"] = cache.ping()
    except Exception as exc:
        payload["redis_error"] = str(exc)

    return payload


@app.post("/chat", response_model=AgentReply)
async def chat(request: ChatRequest) -> AgentReply:
    """Chat using LangGraph-based Agent - 优化：10分钟超时"""
    try:
        result = await langgraph_agent.run(request.message, session_id=request.session_id, timeout=600)
        
        if request.session_id not in chat_history_store:
            chat_history_store[request.session_id] = {
                "id": request.session_id,
                "title": request.message[:50],
                "date": "Today",
                "messages": []
            }
        chat_history_store[request.session_id]["messages"].append({
            "role": "user",
            "content": request.message
        })
        chat_history_store[request.session_id]["messages"].append({
            "role": "assistant",
            "content": result["reply"]
        })
        
        return AgentReply(
            reply=result["reply"],
            session_id=result["session_id"],
            recalled_memory_ids=result.get("recalled_memory_ids", []),
            stored_memory_ids=result.get("stored_memory_ids", []),
        )
    except asyncio.TimeoutError:
        logger.error("Chat timeout")
        raise HTTPException(status_code=504, detail="Model inference is slow on RTX4060. Consider using smaller model or increasing timeout.")
    except Exception as e:
        logger.error(f"Chat error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest, debug: bool = False) -> StreamingResponse:
    """Chat with streaming response - 实时显示思考过程和内容
    
    Args:
        request: ChatRequest containing message and session_id
        debug: Enable debug mode to record detailed execution logs
    """
    assistant_message = ""
    
    async def generate() -> AsyncGenerator[str, None]:
        nonlocal assistant_message
        
        try:
            # 使用新的流式方法，支持调试模式
            async for chunk in langgraph_agent.run_stream(
                request.message, 
                session_id=request.session_id, 
                timeout=600,
                debug=debug
            ):
                try:
                    chunk_type = chunk.get("type", "")
                    content = chunk.get("content", "")
                    stage = chunk.get("stage", "")
                    details = chunk.get("details", {})
                    
                    response_data = {
                        "type": chunk_type,
                        "content": content,
                    }
                    
                    if stage:
                        response_data["stage"] = stage
                    if debug and details:
                        response_data["details"] = details
                    
                    if chunk_type == "thinking":
                        yield f"data: {json.dumps(response_data)}\n\n"
                    elif chunk_type == "content":
                        assistant_message += content
                        yield f"data: {json.dumps(response_data)}\n\n"
                    elif chunk_type == "tool_call":
                        yield f"data: {json.dumps(response_data)}\n\n"
                    elif chunk_type == "skill":
                        yield f"data: {json.dumps(response_data)}\n\n"
                    elif chunk_type == "done":
                        yield f"data: {json.dumps({'type': 'done'})}\n\n"
                        break
                    elif chunk_type == "error":
                        yield f"data: {json.dumps(response_data)}\n\n"
                        break
                except Exception as e:
                    yield f"data: {json.dumps({'type': 'error', 'content': f'Chunk error: {str(e)}'})}\n\n"
                    break
            
            # 保存聊天历史
            if request.session_id not in chat_history_store:
                chat_history_store[request.session_id] = {
                    "id": request.session_id,
                    "title": request.message[:50],
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "messages": []
                }
            chat_history_store[request.session_id]["messages"].append({
                "role": "user",
                "content": request.message
            })
            chat_history_store[request.session_id]["messages"].append({
                "role": "assistant",
                "content": assistant_message
            })
            # 持久化到文件
            save_chat_history()
            
        except asyncio.CancelledError:
            try:
                yield f"data: {json.dumps({'type': 'error', 'content': 'Generation stopped by user'})}\n\n"
            except:
                pass
        except Exception as e:
            try:
                yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
            except:
                pass
    
    # 添加 SSE 必要的响应头
    headers = {
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }
    
    return StreamingResponse(generate(), headers=headers, media_type="text/event-stream")


@app.get("/debug/logs")
async def get_execution_logs(session_id: str = None):
    """获取执行日志
    
    Args:
        session_id: 可选的会话ID，不指定则返回所有会话日志
    """
    if session_id:
        log = langgraph_agent.get_execution_log(session_id)
        if not log:
            raise HTTPException(status_code=404, detail="Log not found for session")
        return log
    return langgraph_agent.get_all_execution_logs()


@app.delete("/debug/logs")
async def clear_execution_logs():
    """清空所有执行日志"""
    langgraph_agent.clear_execution_logs()
    return {"status": "ok", "message": "Logs cleared"}


@app.get("/debug/flow")
async def get_agent_flow():
    """获取 Agent 执行流程的可视化信息"""
    return {
        "flow": [
            {
                "step": "recall",
                "name": "回忆记忆",
                "description": "从向量数据库召回相关记忆",
                "inputs": ["user_input", "session_id"],
                "outputs": ["memories", "session_context"]
            },
            {
                "step": "skill_select",
                "name": "技能选择",
                "description": "根据用户输入匹配最佳技能",
                "inputs": ["user_input", "enabled_skills"],
                "outputs": ["skill_name"]
            },
            {
                "step": "skill_execute",
                "name": "技能执行",
                "description": "执行匹配到的技能",
                "inputs": ["skill_name"],
                "outputs": ["skill_result", "llm_response"]
            },
            {
                "step": "generate",
                "name": "生成回复",
                "description": "调用 LLM 生成回复",
                "inputs": ["user_input", "memories", "persona", "tool_info"],
                "outputs": ["llm_response", "tool_call"]
            },
            {
                "step": "tool_call",
                "name": "工具调用",
                "description": "执行工具调用",
                "inputs": ["tool_call"],
                "outputs": ["tool_result"]
            },
            {
                "step": "persona_check",
                "name": "人格检查",
                "description": "检查回复是否符合人格设定",
                "inputs": ["llm_response", "persona"],
                "outputs": ["persona_ok"]
            },
            {
                "step": "reflect",
                "name": "反思优化",
                "description": "对对话进行反思和学习",
                "inputs": ["conversation_history", "llm_response"],
                "outputs": ["reflections"]
            },
            {
                "step": "memory_store",
                "name": "存储记忆",
                "description": "提取并存储新记忆",
                "inputs": ["user_input", "llm_response"],
                "outputs": ["stored_memories"]
            }
        ],
        "current_time": str(datetime.datetime.now())
    }


@app.post("/chat/v1", response_model=AgentReply)
async def chat_v1(request: ChatRequest) -> AgentReply:
    """Chat using legacy Pipeline-based Agent."""
    return await pipeline.run(request.message, session_id=request.session_id)


@app.get("/chat/history")
async def get_chat_history() -> list[dict]:
    """Get list of all chat histories."""
    return list(chat_history_store.values())


@app.post("/chat/history")
async def create_chat_history(data: dict) -> dict:
    """Create a new chat history entry."""
    import uuid
    chat_id = str(uuid.uuid4())[:8]
    chat_history_store[chat_id] = {
        "id": chat_id,
        "title": data.get("title", "New Chat"),
        "date": "Today",
        "messages": []
    }
    return {"id": chat_id}


@app.get("/chat/history/{chat_id}")
async def get_chat_by_id(chat_id: str) -> dict:
    """Get chat history by ID."""
    if chat_id not in chat_history_store:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat_history_store[chat_id]


@app.delete("/chat/history/{chat_id}")
async def delete_chat_history(chat_id: str) -> dict:
    """Delete chat history by ID."""
    if chat_id not in chat_history_store:
        raise HTTPException(status_code=404, detail="Chat not found")
    del chat_history_store[chat_id]
    return {"status": "ok"}


# Skills API endpoints
from typing import List, Optional

class SkillInfo(BaseModel):
    name: str
    description: Optional[str] = ""
    enabled: bool = True

@app.get("/skills/list")
async def list_skills() -> List[dict]:
    """List all skills with their enabled status."""
    try:
        from local_agent.skills.manager import SkillManager
        
        skill_manager = SkillManager()
        
        # Get all skills from the manager's internal dict
        all_skills = skill_manager.skills
        enabled_names = {s.name for s in skill_manager.get_enabled_skills()}
        
        result = []
        for skill in all_skills.values():
            result.append({
                "name": skill.name,
                "description": skill.description or "",
                "enabled": skill.name in enabled_names
            })
        
        return result
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/skills/toggle")
async def toggle_skill(data: dict) -> dict:
    """Toggle skill enabled status."""
    name = data.get("name")
    enabled = data.get("enabled", True)
    
    if not name:
        raise HTTPException(status_code=400, detail="Skill name is required")
    
    try:
        from local_agent.skills.manager import SkillManager
        skill_manager = SkillManager()
        
        if enabled:
            skill_manager.enable_skill(name)
        else:
            skill_manager.disable_skill(name)
        
        return {"status": "ok", "skill": name, "enabled": enabled}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Persona API endpoints
class PersonaRequest(BaseModel):
    content: str

@app.get("/persona")
async def get_persona() -> dict:
    """Get current persona content."""
    try:
        persona_path = Path("SOUL.md")
        if persona_path.exists():
            content = persona_path.read_text(encoding="utf-8")
        else:
            content = ""
        return {"content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/persona")
async def update_persona(data: PersonaRequest) -> dict:
    """Update persona content."""
    try:
        persona_path = Path("SOUL.md")
        persona_path.write_text(data.content, encoding="utf-8")
        return {"status": "ok", "message": "Persona updated"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/model/chat")
async def direct_model_chat(request: ChatRequest) -> dict:
    """Direct chat with LLM model - bypasses all processing (for testing)."""
    try:
        # Use global client for better resource management
        client = get_ollama_client()
        
        response = await client.post(
            "/api/generate",
            json={
                "model": "qwen3.5:4b",
                "prompt": request.message,
                "stream": False,
                "options": {
                    "num_ctx": 2048,
                    "num_thread": 8,
                    "num_gpu": 1,
                    "temperature": 0.7,
                    "max_tokens": 1024,
                }
            },
        )
        response.raise_for_status()
        payload = response.json()
        return {
            "reply": payload.get("response", "").strip(),
            "model": "qwen3.5:4b",
            "thinking": payload.get("thinking", ""),
        }
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Model inference timeout")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


@app.post("/api/model/chat/stream")
async def direct_model_chat_stream(request: ChatRequest) -> StreamingResponse:
    """Direct streaming chat with LLM model - bypasses all processing."""
    
    async def generate() -> AsyncGenerator[str, None]:
        try:
            # Use global client for better resource management
            client = get_ollama_client()
            
            async with client.stream("POST", "/api/generate",
                json={
                    "model": "qwen3.5:4b",
                    "prompt": request.message,
                    "stream": True,
                    "options": {
                        "num_ctx": 2048,
                        "num_thread": 8,
                        "num_gpu": 1,
                        "temperature": 0.7,
                        "max_tokens": 1024,
                    }
                }) as response:
                    response.raise_for_status()
                    async for chunk in response.aiter_lines():
                        if chunk:
                            try:
                                payload = json.loads(chunk)
                                if "response" in payload:
                                    yield f"data: {json.dumps({'type': 'content', 'content': payload['response']})}\n\n"
                                if payload.get("done"):
                                    yield f"data: {json.dumps({'type': 'done'})}\n\n"
                                    break
                            except json.JSONDecodeError:
                                continue
        except asyncio.CancelledError:
            yield f"data: {json.dumps({'type': 'error', 'content': 'Generation stopped by user'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/persona")
async def get_persona() -> dict:
    """Get current persona settings."""
    persona = persona_manager.persona
    return {
        "name": persona.name,
        "role": persona.role,
        "description": persona.description,
        "traits": [{"name": t.name, "value": t.value} for t in persona.traits],
        "goals": persona.goals,
        "rules": persona.rules,
        "voice_style": persona.voice_style,
        "language": persona.language,
        "interests": persona.interests,
        "avoid_topics": persona.avoid_topics,
        "memories": [{"key": m.key, "value": m.value} for m in persona.memories]
    }


@app.put("/persona")
async def update_persona(data: dict) -> dict:
    """Update persona settings."""
    persona = persona_manager.persona
    
    if "name" in data:
        persona.name = data["name"]
    if "role" in data:
        persona.role = data["role"]
    if "description" in data:
        persona.description = data["description"]
    if "traits" in data:
        from local_agent.persona import PersonalityTrait
        persona.traits = [PersonalityTrait(name=t["name"], value=t["value"]) for t in data["traits"]]
    if "goals" in data:
        persona.goals = data["goals"]
    if "rules" in data:
        persona.rules = data["rules"]
    if "voice_style" in data:
        persona.voice_style = data["voice_style"]
    if "language" in data:
        persona.language = data["language"]
    if "interests" in data:
        persona.interests = data["interests"]
    if "avoid_topics" in data:
        persona.avoid_topics = data["avoid_topics"]
    
    persona_manager.save_soul()
    return {"status": "ok"}


@app.get("/session/{session_id}/context")
async def get_session_context(session_id: str) -> dict[str, object]:
    """Get conversation history for a session."""
    context = langgraph_agent.recall_service.get_session_context(session_id)
    return {"session_id": session_id, "messages": context}


@app.delete("/session/{session_id}")
async def clear_session(session_id: str) -> dict[str, str]:
    """Clear session data from cache."""
    if langgraph_agent.cache:
        langgraph_agent.cache.clear_session(session_id)
    return {"status": "ok", "session_id": session_id}


@app.post("/ollama/generate/stop")
async def stop_ollama_generation() -> dict:
    """停止 Ollama 当前正在进行的生成任务（通过发送取消请求）"""
    try:
        client = get_ollama_client()
        # Ollama API 目前没有官方的取消端点，但我们可以通过关闭连接来中断
        # 这里返回一个提示
        return {
            "status": "info",
            "message": "Ollama 不支持 API 层面的取消。当前会话可通过刷新页面或发起新请求来中断。"
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/ollama/models/cleanup")
async def cleanup_ollama_models() -> dict:
    """清理 Ollama 未使用的模型加载，释放显存"""
    try:
        import subprocess
        result = subprocess.run(
            ["ollama", "ps"],
            capture_output=True,
            text=True
        )
        
        # 获取当前加载的模型列表
        lines = result.stdout.strip().split("\n")
        cleaned = []
        
        # 跳过表头，找到正在运行的模型
        for line in lines[1:]:
            if line.strip():
                parts = line.split()
                if parts:
                    model_name = parts[0]
                    try:
                        subprocess.run(["ollama", "stop", model_name], check=True)
                        cleaned.append(model_name)
                    except:
                        pass
        
        return {
            "status": "ok",
            "cleaned_models": cleaned,
            "message": f"已清理 {len(cleaned)} 个模型"
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}