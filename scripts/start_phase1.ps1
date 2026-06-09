# Local Agent - Phase 1 启动脚本
# 启动所有必需服务：Redis、Qdrant、Ollama、API

$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Local Agent - Phase 1 启动脚本" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. 启动 Redis
Write-Host "[1/4] 启动 Redis..." -ForegroundColor Yellow
$RedisPath = Join-Path $ProjectRoot ".bin\redis\redis-server.exe"
$RedisConf = Join-Path $ProjectRoot ".bin\redis\redis.windows.conf"
Start-Process -FilePath $RedisPath -ArgumentList $RedisConf -WindowStyle Minimized
Start-Sleep -Seconds 2
Write-Host "  Redis 已启动 (localhost:6379)" -ForegroundColor Green

# 2. 启动 Qdrant
Write-Host "[2/4] 启动 Qdrant..." -ForegroundColor Yellow
$QdrantPath = Join-Path $ProjectRoot ".bin\qdrant\qdrant.exe"
$QdrantStorage = Join-Path $ProjectRoot ".data\qdrant"
$env:QDRANT_STORAGE_PATH = $QdrantStorage
Start-Process -FilePath $QdrantPath -WindowStyle Minimized
Start-Sleep -Seconds 3
Write-Host "  Qdrant 已启动 (localhost:6333)" -ForegroundColor Green

# 3. 检查 Ollama
Write-Host "[3/4] 检查 Ollama..." -ForegroundColor Yellow
try {
    $OllamaStatus = Invoke-RestMethod -Uri 'http://localhost:11434/api/tags' -UseBasicParsing -ErrorAction Stop
    Write-Host "  Ollama 已运行 (localhost:11434)" -ForegroundColor Green
    Write-Host "  模型: $($OllamaStatus.models.name -join ', ')" -ForegroundColor Gray
} catch {
    Write-Host "  Ollama 未运行，请手动启动 Ollama" -ForegroundColor Red
}

# 4. 启动 API
Write-Host "[4/4] 启动 Local Agent API..." -ForegroundColor Yellow
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
Start-Process -FilePath "powershell" -ArgumentList "-NoExit", "-Command", "Set-Location '$ProjectRoot'; & '$VenvPython' -m uvicorn local_agent.api:app --reload --host 127.0.0.1 --port 8080" -WindowStyle Minimized
Start-Sleep -Seconds 3

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  所有服务已启动!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "服务地址:" -ForegroundColor White
Write-Host "  - API:     http://127.0.0.1:8080" -ForegroundColor White
Write-Host "  - Redis:   localhost:6379" -ForegroundColor White
Write-Host "  - Qdrant:  localhost:6333" -ForegroundColor White
Write-Host "  - Ollama:  localhost:11434" -ForegroundColor White
Write-Host ""
Write-Host "API 端点:" -ForegroundColor White
Write-Host "  - GET  /            - Web UI" -ForegroundColor Gray
Write-Host "  - GET  /health      - 健康检查" -ForegroundColor Gray
Write-Host "  - GET  /runtime/status - 服务状态" -ForegroundColor Gray
Write-Host "  - POST /chat        - 聊天接口" -ForegroundColor Gray
Write-Host "  - GET  /session/{id}/context - 会话上下文" -ForegroundColor Gray
Write-Host ""
