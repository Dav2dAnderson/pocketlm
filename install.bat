@echo off
setlocal
chcp 65001 >nul
title PocketLM Installer
cd /d "%~dp0"

set "OLLAMA_DIR=%LOCALAPPDATA%\Programs\Ollama"
set "PYTHON312_DIR=%LOCALAPPDATA%\Programs\Python\Python312"
if exist "%PYTHON312_DIR%\python.exe" set "PATH=%PYTHON312_DIR%;%PYTHON312_DIR%\Scripts;%PATH%"
if exist "%OLLAMA_DIR%\ollama.exe" set "PATH=%OLLAMA_DIR%;%PATH%"

echo ==========================================
echo          Installing PocketLM
echo ==========================================
echo.

python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if errorlevel 1 goto install_python
goto check_ollama

:install_python
echo Python 3.12+ was not found. Installing Python 3.12 with winget...
where winget >nul 2>&1
if errorlevel 1 goto python_missing
winget install --id Python.Python.3.12 --exact --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto python_missing
if exist "%PYTHON312_DIR%\python.exe" set "PATH=%PYTHON312_DIR%;%PYTHON312_DIR%\Scripts;%PATH%"
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if errorlevel 1 goto python_missing

:check_ollama
where ollama >nul 2>&1
if not errorlevel 1 goto ollama_ready

echo Ollama was not found. Trying winget...
where winget >nul 2>&1
if errorlevel 1 goto download_ollama
winget install --id Ollama.Ollama --exact --accept-package-agreements --accept-source-agreements
if not errorlevel 1 goto refresh_ollama_path

:download_ollama
echo winget could not install Ollama. Downloading the official installer...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $installer=Join-Path $env:TEMP 'OllamaSetup.exe'; Invoke-WebRequest -Uri 'https://ollama.com/download/OllamaSetup.exe' -OutFile $installer; Start-Process -FilePath $installer -Wait"
if errorlevel 1 goto ollama_missing

:refresh_ollama_path
if exist "%OLLAMA_DIR%\ollama.exe" set "PATH=%OLLAMA_DIR%;%PATH%"
where ollama >nul 2>&1
if errorlevel 1 goto ollama_missing

:ollama_ready
echo Python and Ollama are ready.
echo.

:: Create the virtual environment if it does not exist.
if not exist "myenv" (
    echo Creating Python virtual environment...
    python -m venv myenv
    if errorlevel 1 goto install_failed
)

echo Installing Python dependencies...
call myenv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto install_failed
python -m pip install -r requirements.txt
if errorlevel 1 goto install_failed

:: Create .env without overwriting existing local configuration.
if not exist ".env" (
    if exist ".env.example" (
        copy /y .env.example .env >nul
        if errorlevel 1 goto install_failed
    ) else (
        echo [ERROR] .env.example is missing.
        goto install_failed
    )
)

echo Preparing the database...
python manage.py migrate
if errorlevel 1 goto install_failed

echo Downloading the Ollama model qwen2.5:1.5b...
ollama pull qwen2.5:1.5b
if errorlevel 1 goto install_failed

echo.
echo ==========================================
echo   Installation completed successfully.
echo   Double-click PocketLM.bat to run the app.
echo ==========================================
pause
exit /b 0

:python_missing
echo [ERROR] Python 3.12+ could not be installed. Install it from python.org and retry.
pause
exit /b 1

:ollama_missing
echo [ERROR] Ollama could not be installed. Install it from ollama.com and retry.
pause
exit /b 1

:install_failed
echo [ERROR] Installation failed. Read the message above, fix the issue, and retry.
pause
exit /b 1