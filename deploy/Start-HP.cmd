@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "compose.yaml" if exist "..\deploy\Start-HP.cmd" cd /d ".."
if not exist "deploy\Dockerfile" exit /b 1
if not exist "backend\video.py" exit /b 1
if not exist "compose.yaml" exit /b 1
where docker >nul 2>&1 || goto docker
docker compose version >nul 2>&1 || goto docker
docker info >nul 2>&1 || goto docker
if not exist ".private\family.secret" goto keys
if not exist ".private\tunnel.token" goto keys
echo Building and testing the local processor on port 3003...
docker compose -p reelrinse -f compose.yaml up --build -d --wait processor || goto fail
echo Local service is ready. The Mac connector MUST be off before switching.
choice /C YN /N /M "Is the Mac connector stopped? Connect the HP now [Y/N]? "
if errorlevel 2 goto wait
if not errorlevel 1 goto wait
docker compose -p reelrinse -f compose.yaml --profile online up -d --wait || goto fail
echo The HP connector started. Wait a few seconds, then test a sample on the site.
setlocal EnableDelayedExpansion
if defined REELRINSE_HOST start "" "https://!REELRINSE_HOST!/"
goto wait
:docker
echo Start Docker Desktop with Linux containers and Docker Compose, then try again.
goto fail
:keys
echo Missing .private files. Follow the migration guide to transfer the two keys.
:fail
echo Setup did not complete. If necessary, use Stop-HP.cmd before switching back.
pause
exit /b 1
:wait
pause
