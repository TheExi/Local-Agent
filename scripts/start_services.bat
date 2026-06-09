@echo off
echo Starting Local Agent Services...
echo.

echo [1/3] Starting Redis...
start "Redis" /min ".bin\redis\redis-server.exe" ".bin\redis\redis.windows.conf"
timeout /t 2 /nobreak > nul

echo [2/3] Starting Qdrant...
start "Qdrant" /min ".bin\qdrant\qdrant.exe"
timeout /t 3 /nobreak > nul

echo [3/3] Starting OpenWebUI...
start "OpenWebUI" /min cmd /c ".venv\Scripts\activate.bat && start-webui"
timeout /t 2 /nobreak > nul

echo.
echo All services started!
echo - Redis: localhost:6379
echo - Qdrant: localhost:6333
echo - OpenWebUI: localhost:8080
echo - Ollama: localhost:11434
echo.
pause
