# Local Agent MVP

本项目是一个本地运行的数字分身 Agent 第一阶段骨架，包含稳定人格层、长期记忆、召回、Prompt 构建、Ollama LLM 调用和记忆抽取。

## MVP Flow

1. 用户输入来自 CLI、FastAPI，未来可接 Telegram / QQ / OpenWebUI。
2. Memory Recall 从 SQLite 长期记忆中检索相关语义/情景记忆。
3. Prompt Builder 组合 `SOUL.md`、召回记忆和当前输入。
4. LLM Generate 调用 Ollama + Qwen3 生成回复。
5. Memory Extract 从本轮对话提取值得保存的信息。
6. Memory Store 写入 SQLite，后续可叠加 Qdrant / Redis。

## Quick Start

```powershell
uv venv .venv --python 3.12
.\.venv\Scripts\Activate.ps1
uv pip install -e .[dev]
.\scripts\start_ollama_local.ps1
.\scripts\pull_models_local.ps1
python -m local_agent.main chat
```

启动 API：

```powershell
uvicorn local_agent.api:app --reload
```

打开浏览器访问：

```text
http://127.0.0.1:8000
```

默认配置可通过环境变量覆盖：

```powershell
$env:LOCAL_AGENT_LLM_BACKEND = "ollama"
$env:LOCAL_AGENT_EMBEDDING_BACKEND = "ollama"
$env:LOCAL_AGENT_MODEL = "qwen3:14b"
$env:LOCAL_AGENT_EMBEDDING_MODEL = "bge-m3"
$env:LOCAL_AGENT_DB = ".data/memory.sqlite3"
$env:OLLAMA_BASE_URL = "http://localhost:11434"
$env:OLLAMA_MODELS = ".data/ollama/models"
```

也可以复制 `.env.example` 为 `.env`，项目启动时会自动读取。

在真实 Qwen 模型接入前，默认使用 `stub` LLM 后端，方便先测试 UI、记忆抽取和接口链路。切换到真实 Ollama：

```powershell
$env:LOCAL_AGENT_LLM_BACKEND = "ollama"
$env:LOCAL_AGENT_EMBEDDING_BACKEND = "ollama"
```

Ollama 模型：

```powershell
.\scripts\start_ollama_local.ps1
.\scripts\pull_models_local.ps1
```

默认脚本会把模型保存到当前项目的 `.data/ollama/models`，避免写到用户目录的默认模型路径。如果你使用系统安装版 Ollama，脚本会复用系统的 `ollama.exe`，但模型仍按 `OLLAMA_MODELS` 落在当前项目目录。

OpenWebUI 建议作为单独服务接入本项目的 FastAPI。项目里已保留可选依赖组：

```powershell
uv pip install -e .[openwebui]
```

它的依赖体积较大，适合在核心 Agent API 和本地模型跑通后再独立安装或用 Docker 部署。

## Project Shape

```text
SOUL.md
src/local_agent/
  api.py
  main.py
  agent/
  extractor/
  memory/
  models/
  prompt/
  recall/
  skills/
  storage/
  tools/
tests/
```

## Later Extensions

- Qdrant: 向量检索与 bge-m3 embedding。
- Redis: 短期会话缓存。
- LangGraph: 将当前顺序 pipeline 替换为状态图节点。
- MCP / Playwright / subprocess: 工具调用层。
- Markdown Skills: reflection + extraction 后沉淀任务经验。
