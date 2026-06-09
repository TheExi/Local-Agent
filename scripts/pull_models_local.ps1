$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ModelRoot = Join-Path $ProjectRoot ".data\ollama\models"
$LocalOllama = Join-Path $ProjectRoot ".bin\ollama\ollama.exe"

New-Item -ItemType Directory -Force -Path $ModelRoot | Out-Null
$env:OLLAMA_MODELS = $ModelRoot
$env:OLLAMA_HOST = "127.0.0.1:11434"

if (Test-Path $LocalOllama) {
    $Ollama = $LocalOllama
} else {
    $SystemOllama = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $SystemOllama) {
        Write-Error "Ollama executable not found. Install Ollama or place ollama.exe at .bin\ollama\ollama.exe."
    }
    $Ollama = $SystemOllama.Source
}

& $Ollama pull bge-m3
& $Ollama pull qwen3:14b

