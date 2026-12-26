@echo off
setlocal
title PocketLM Server
cd /d "%~dp0"

set "OLLAMA_DIR=%LOCALAPPDATA%\Programs\Ollama"
if exist "%OLLAMA_DIR%" set "PATH=%OLLAMA_DIR%;%PATH%"

if not exist "myenv\Scripts\activate.bat" goto no_venv

REM Start Ollama in the background only when its API is not responding.
curl --silent --fail http://127.0.0.1:11434/api/tags >nul 2>&1
if errorlevel 1 goto check_ollama
goto start_django

:check_ollama
where ollama >nul 2>&1
if errorlevel 1 goto no_ollama
echo Starting local AI (Ollama)...
start "" /min ollama serve
timeout /t 3 /nobreak >nul

:start_django
call "myenv\Scripts\activate.bat"

echo Starting PocketLM...
echo Close this window to stop the Django server.
echo.

REM Open the browser after the Django server has started.
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8000"

REM Start the Django development server.
python manage.py runserver 127.0.0.1:8000
pause
exit /b 0

:no_venv
echo [ERROR] PocketLM is not installed yet. Run install.bat first.
pause
exit /b 1

:no_ollama
echo [ERROR] Ollama was not found. Run install.bat first.
pause
exit /b 1