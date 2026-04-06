@echo off
set PYTHONPATH=%~dp0
echo Launching KORTEX Interactive Assistant...
py -m kortex.cli %*
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Kortex CLI exited with code %errorlevel%
    pause
)
