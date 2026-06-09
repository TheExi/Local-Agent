# Local Agent Services Startup Script
# Run this script to start all required services

$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Starting Local Agent Services..." -ForegroundColor Cyan
Write-Host ""

# 设置 Ollama 模型存储目录到项目目录
$OllamaModelsDir = Join-Path $ProjectRoot "ollama-models"
if (!(Test-Path $OllamaModelsDir)) {
    New-Item -ItemType Directory -Path $OllamaModelsDir -Force | Out-Null
}
$env:OLLAMA_MODELS = $OllamaModelsDir
Write-Host "Ollama models directory: $OllamaModelsDir" -ForegroundColor Gray

# Start Redis
Write-Host "[1/4] Starting Redis..." -ForegroundColor Yellow
$RedisPath = Join-Path $ProjectRoot ".bin\redis\redis-server.exe"
$RedisConf = Join-Path $ProjectRoot ".bin\redis\redis.windows.conf"
Start-Process -FilePath $RedisPath -ArgumentList $RedisConf -WindowStyle Minimized
Start-Sleep -Seconds 2

# Start Qdrant
Write-Host "[2/4] Starting Qdrant..." -ForegroundColor Yellow
$QdrantPath = Join-Path $ProjectRoot ".bin\qdrant\qdrant.exe"
$QdrantStorage = Join-Path $ProjectRoot ".data\qdrant"
$env:QDRANT_STORAGE_PATH = $QdrantStorage
Start-Process -FilePath $QdrantPath -WindowStyle Minimized
Start-Sleep -Seconds 3

# Start Ollama (确保它在运行)
Write-Host "[3/4] Checking Ollama..." -ForegroundColor Yellow
$OllamaRunning = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
if (!$OllamaRunning) {
    Write-Host "  Starting Ollama service..." -ForegroundColor Gray
    Start-Process -FilePath "ollama" -WindowStyle Hidden
    Start-Sleep -Seconds 3
} else {
    Write-Host "  Ollama already running" -ForegroundColor Gray
}

# Start Local Agent API
Write-Host "[4/4] Starting Local Agent API..." -ForegroundColor Yellow
$VenvActivate = Join-Path $ProjectRoot ".venv\Scripts\Activate.ps1"
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
Start-Process -FilePath $VenvPython -ArgumentList "-m uvicorn local_agent.api:app --host 0.0.0.0 --port 8000" -WorkingDirectory $ProjectRoot -WindowStyle Normal

# 等待服务启动
Start-Sleep -Seconds 3

# 打开浏览器
Write-Host ""
Write-Host "Opening browser..." -ForegroundColor Cyan
Start-Process "http://localhost:8000"

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "All services started!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host "  - Redis:     localhost:6379" -ForegroundColor White
Write-Host "  - Qdrant:    localhost:6333" -ForegroundColor White
Write-Host "  - Ollama:    localhost:11434" -ForegroundColor White
Write-Host "  - Agent API: localhost:8000" -ForegroundColor White
Write-Host "  - Models:    $OllamaModelsDir" -ForegroundColor White
Write-Host ""
