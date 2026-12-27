@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "compose.yaml" if exist "..\deploy\Start-HP.cmd" cd /d ".."
if not exist "deploy\Dockerfile" exit /b 1
if not exist "backend\video.py" exit /b 1
if not exist "compose.yaml" exit /b 1
docker compose -p reelrinse -f compose.yaml --profile online down
pause
