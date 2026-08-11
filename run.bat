@echo off
setlocal EnableExtensions

set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "VENV_DIR=%PROJECT_DIR%\.venv"
set "PYTHON=%VENV_DIR%\Scripts\python.exe"
set "LOG_DIR=%PROJECT_DIR%\logs"
set "REPORT_DIR=%PROJECT_DIR%\reports"
set "LAUNCH_LOG=%LOG_DIR%\launcher.log"

cd /d "%PROJECT_DIR%"
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
if not exist "%REPORT_DIR%" mkdir "%REPORT_DIR%"

echo ===== Material Paper Radar MVP Launcher ===== > "%LAUNCH_LOG%"
echo PROJECT_DIR=%PROJECT_DIR% >> "%LAUNCH_LOG%"
echo DATE=%DATE% TIME=%TIME% >> "%LAUNCH_LOG%"

echo [1/5] Checking local virtual environment...
echo [1/5] Checking local virtual environment... >> "%LAUNCH_LOG%"
if not exist "%PYTHON%" (
    echo Creating .venv... >> "%LAUNCH_LOG%"
    py -3 -m venv "%VENV_DIR%" >> "%LAUNCH_LOG%" 2>&1
    if errorlevel 1 (
        echo py launcher failed, trying python... >> "%LAUNCH_LOG%"
        python -m venv "%VENV_DIR%" >> "%LAUNCH_LOG%" 2>&1
    )
)

if not exist "%PYTHON%" (
    echo [ERROR] Failed to create .venv. Check logs\launcher.log
    echo [ERROR] Failed to create .venv. >> "%LAUNCH_LOG%"
    type "%LAUNCH_LOG%"
    pause
    exit /b 1
)

echo [2/5] Installing dependencies...
echo [2/5] Installing dependencies... >> "%LAUNCH_LOG%"
"%PYTHON%" -m pip install --upgrade pip > "%LOG_DIR%\pip.log" 2>&1
"%PYTHON%" -m pip install -r requirements.txt >> "%LOG_DIR%\pip.log" 2>&1
if errorlevel 1 (
    echo [ERROR] Dependency install failed. Check logs\pip.log
    echo [ERROR] Dependency install failed. >> "%LAUNCH_LOG%"
    type "%LOG_DIR%\pip.log"
    pause
    exit /b 1
)

if not exist ".env" copy ".env.example" ".env" >nul
findstr /R /C:"^DEEPSEEK_API_KEY=..*" ".env" >nul
if errorlevel 1 (
    echo [ERROR] Please fill DEEPSEEK_API_KEY in %PROJECT_DIR%\.env
    echo [ERROR] Missing DEEPSEEK_API_KEY. >> "%LAUNCH_LOG%"
    notepad "%PROJECT_DIR%\.env"
    pause
    exit /b 1
)

echo [3/5] Fetching arXiv papers...
echo [4/5] Calling DeepSeek...
echo [5/5] Writing reports\daily_report.md...
echo Running main.py... >> "%LAUNCH_LOG%"
"%PYTHON%" main.py > "%LOG_DIR%\latest_run.log" 2>&1
if errorlevel 1 (
    echo [ERROR] Runtime failed. Check logs\latest_run.log
    echo [ERROR] Runtime failed. >> "%LAUNCH_LOG%"
    type "%LOG_DIR%\latest_run.log"
    pause
    exit /b 1
)

echo [DONE] Report generated: %PROJECT_DIR%\reports\daily_report.md
echo [DONE] Report generated. >> "%LAUNCH_LOG%"
pause
endlocal
