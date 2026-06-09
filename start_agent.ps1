<#
Local Agent Quick Start Script
#>

param(
    [string]$Action = "start"
)

$ErrorActionPreference = "Stop"

$basePath = $PWD.Path
$binPath = Join-Path $basePath ".bin"
$dataPath = Join-Path $basePath ".data"
$qdrantPath = Join-Path $dataPath "qdrant"
$redisConfPath = Join-Path $binPath "redis\redis.windows.conf"
$redisExePath = Join-Path $binPath "redis\redis-server.exe"
$qdrantExePath = Join-Path $binPath "qdrant\qdrant.exe"
$venvPath = Join-Path $basePath ".venv"
$pythonPath = Join-Path $venvPath "Scripts\python.exe"

$redisPort = 6379
$qdrantPort = 6333
$apiPort = 8000

function Test-PortListening {
    param([int]$Port)
    try {
        $tcp = New-Object System.Net.Sockets.TCPClient
        $conn = $tcp.BeginConnect("localhost", $Port, $null, $null)
        $wait = $conn.AsyncWaitHandle.WaitOne(1000)
        $tcp.Close()
        return $wait
    }
    catch {
        return $false
    }
}

function Start-Redis {
    Write-Host "`n[1/4] Starting Redis..." -ForegroundColor Cyan
    
    if (Test-PortListening -Port $redisPort) {
        Write-Host "Redis is running on port $redisPort" -ForegroundColor Green
        return $true
    }

    if (Test-Path $redisExePath) {
        Write-Host "Starting local Redis..."
        New-Item -ItemType Directory -Path $dataPath -Force | Out-Null
        Start-Process -FilePath $redisExePath -ArgumentList $redisConfPath -NoNewWindow
        Start-Sleep -Seconds 2
        if (Test-PortListening -Port $redisPort) {
            Write-Host "Redis started successfully" -ForegroundColor Green
            return $true
        }
    }

    Write-Host "Redis not found, trying system redis-server..." -ForegroundColor Yellow
    try {
        Start-Process -FilePath "redis-server" -ArgumentList "--daemonize yes" -NoNewWindow
        Start-Sleep -Seconds 2
        if (Test-PortListening -Port $redisPort) {
            Write-Host "Redis started successfully" -ForegroundColor Green
            return $true
        }
    }
    catch {
        Write-Host "Redis start failed" -ForegroundColor Red
        return $false
    }
    return $false
}

function Start-Qdrant {
    Write-Host "`n[2/4] Starting Qdrant..." -ForegroundColor Cyan
    
    if (Test-PortListening -Port $qdrantPort) {
        Write-Host "Qdrant is running on port $qdrantPort" -ForegroundColor Green
        return $true
    }

    if (Test-Path $qdrantExePath) {
        Write-Host "Starting local Qdrant..."
        New-Item -ItemType Directory -Path $qdrantPath -Force | Out-Null
        $env:QDRANT_STORAGE_PATH = $qdrantPath
        Start-Process -FilePath $qdrantExePath -NoNewWindow
        Start-Sleep -Seconds 3
        if (Test-PortListening -Port $qdrantPort) {
            Write-Host "Qdrant started successfully" -ForegroundColor Green
            return $true
        }
    }

    Write-Host "Qdrant not found, trying system qdrant..." -ForegroundColor Yellow
    try {
        New-Item -ItemType Directory -Path $qdrantPath -Force | Out-Null
        $env:QDRANT_STORAGE_PATH = $qdrantPath
        Start-Process -FilePath "qdrant" -NoNewWindow
        Start-Sleep -Seconds 3
        if (Test-PortListening -Port $qdrantPort) {
            Write-Host "Qdrant started successfully" -ForegroundColor Green
            return $true
        }
    }
    catch {
        Write-Host "Qdrant start failed" -ForegroundColor Red
        return $false
    }
    return $false
}

function Start-Ollama {
    Write-Host "`n[3/4] Checking Ollama..." -ForegroundColor Cyan
    
    $ollama = Get-Command "ollama" -ErrorAction SilentlyContinue
    if (-not $ollama) {
        Write-Host "Ollama not installed" -ForegroundColor Red
        return $false
    }

    try {
        $result = ollama list 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "Ollama is running" -ForegroundColor Green
            return $true
        }
    }
    catch {}

    Write-Host "Starting Ollama service..."
    Start-Process -FilePath "ollama" -ArgumentList "serve" -NoNewWindow
    Start-Sleep -Seconds 3
    
    try {
        $result = ollama list 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "Ollama started successfully" -ForegroundColor Green
            return $true
        }
    }
    catch {
        Write-Host "Ollama start failed" -ForegroundColor Red
        return $false
    }
    return $false
}

function Start-Api {
    Write-Host "`n[4/4] Starting Local Agent API..." -ForegroundColor Cyan

    if (Test-PortListening -Port $apiPort) {
        Write-Host "API is running on port $apiPort" -ForegroundColor Green
        return $true
    }

    if (-not (Test-Path $pythonPath)) {
        Write-Host "Virtual environment not found" -ForegroundColor Red
        return $false
    }

    Write-Host "Starting FastAPI service..."
    Start-Process -FilePath $pythonPath -ArgumentList "-m", "local_agent.main", "serve" -WorkingDirectory $basePath

    $timeout = 10
    $count = 0
    while (-not (Test-PortListening -Port $apiPort) -and $count -lt $timeout) {
        Start-Sleep -Seconds 1
        $count++
    }

    if (Test-PortListening -Port $apiPort) {
        Write-Host "API started successfully" -ForegroundColor Green
        return $true
    }
    else {
        Write-Host "API start timeout" -ForegroundColor Red
        return $false
    }
}

function Open-WebUI {
    Write-Host "`nOpening WebUI..." -ForegroundColor Cyan
    $url = "http://localhost:$apiPort"
    Write-Host "Opening browser: $url" -ForegroundColor Green
    Start-Process $url
}

function Stop-Services {
    Write-Host "Stopping services..." -ForegroundColor Cyan

    try {
        $process = Get-NetTCPConnection -LocalPort $apiPort -ErrorAction SilentlyContinue
        if ($process) {
            Stop-Process -Id $process.OwningProcess -Force -ErrorAction SilentlyContinue
            Write-Host "API stopped" -ForegroundColor Green
        }
    }
    catch {
        Write-Host "API not running" -ForegroundColor Yellow
    }

    try {
        $process = Get-Process -Name "qdrant" -ErrorAction SilentlyContinue
        if ($process) {
            $process | Stop-Process -Force
            Write-Host "Qdrant stopped" -ForegroundColor Green
        }
    }
    catch {
        Write-Host "Qdrant not running" -ForegroundColor Yellow
    }

    try {
        $process = Get-Process -Name "redis-server" -ErrorAction SilentlyContinue
        if ($process) {
            $process | Stop-Process -Force
            Write-Host "Redis stopped" -ForegroundColor Green
        }
    }
    catch {
        Write-Host "Redis not running" -ForegroundColor Yellow
    }
}

function Show-Status {
    Write-Host "`n=== Service Status ===" -ForegroundColor Cyan

    Write-Host "`nRedis (Port $redisPort): " -NoNewline
    if (Test-PortListening -Port $redisPort) {
        Write-Host "Running" -ForegroundColor Green
    }
    else {
        Write-Host "Not running" -ForegroundColor Red
    }

    Write-Host "Qdrant (Port $qdrantPort): " -NoNewline
    if (Test-PortListening -Port $qdrantPort) {
        Write-Host "Running" -ForegroundColor Green
    }
    else {
        Write-Host "Not running" -ForegroundColor Red
    }

    Write-Host "API (Port $apiPort): " -NoNewline
    if (Test-PortListening -Port $apiPort) {
        Write-Host "Running" -ForegroundColor Green
        Write-Host "  WebUI: http://localhost:$apiPort" -ForegroundColor Cyan
    }
    else {
        Write-Host "Not running" -ForegroundColor Red
    }

    Write-Host "Ollama: " -NoNewline
    $ollama = Get-Command "ollama" -ErrorAction SilentlyContinue
    if ($ollama) {
        try {
            $result = ollama list 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Host "Running" -ForegroundColor Green
            }
            else {
                Write-Host "Not started" -ForegroundColor Yellow
            }
        }
        catch {
            Write-Host "Check failed" -ForegroundColor Yellow
        }
    }
    else {
        Write-Host "Not installed" -ForegroundColor Red
    }
}

if ($Action -eq "start") {
    Write-Host "==============================================" -ForegroundColor Cyan
    Write-Host "        Local Agent Quick Start" -ForegroundColor Cyan
    Write-Host "==============================================" -ForegroundColor Cyan

    $success = $true
    
    $success = $success -and (Start-Redis)
    $success = $success -and (Start-Qdrant)
    $success = $success -and (Start-Ollama)
    $success = $success -and (Start-Api)

    if ($success) {
        Write-Host "`n==============================================" -ForegroundColor Green
        Write-Host "           All services started!" -ForegroundColor Green
        Write-Host "==============================================" -ForegroundColor Green
        Open-WebUI
    }
    else {
        Write-Host "`n==============================================" -ForegroundColor Red
        Write-Host "           Some services failed to start" -ForegroundColor Red
        Write-Host "==============================================" -ForegroundColor Red
        Show-Status
    }
}
elseif ($Action -eq "stop") {
    Stop-Services
    Write-Host "`nAll services stopped" -ForegroundColor Cyan
}
elseif ($Action -eq "status") {
    Show-Status
}
else {
    Write-Host "Usage: .\start_agent.ps1 [start|stop|status]"
    Write-Host ""
    Write-Host "Options:"
    Write-Host "  start   - Start all services and open WebUI"
    Write-Host "  stop    - Stop all services"
    Write-Host "  status  - Show service status"
}