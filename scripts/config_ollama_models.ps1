# Ollama 模型存储配置脚本
# 运行此脚本设置 Ollama 模型存储目录到项目目录

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$OllamaModelsDir = Join-Path $ProjectRoot "ollama-models"

# 创建目录
if (!(Test-Path $OllamaModelsDir)) {
    New-Item -ItemType Directory -Path $OllamaModelsDir -Force | Out-Null
    Write-Host "Created Ollama models directory: $OllamaModelsDir" -ForegroundColor Green
}

# 设置环境变量（仅当前会话）
$env:OLLAMA_MODELS = $OllamaModelsDir

Write-Host ""
Write-Host "Ollama models will be stored in:" -ForegroundColor Cyan
Write-Host "  $OllamaModelsDir" -ForegroundColor White
Write-Host ""
Write-Host "To make this permanent, add to System Environment Variables:" -ForegroundColor Yellow
Write-Host "  OLLAMA_MODELS = $OllamaModelsDir" -ForegroundColor White
Write-Host ""
Write-Host "Press any key to continue..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
