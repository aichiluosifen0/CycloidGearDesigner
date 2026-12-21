@echo off
setlocal
cd /d "%~dp0"

powershell.exe -NoProfile -Command "try { $c = New-Object Net.Sockets.TcpClient; $c.Connect('127.0.0.1', 8501); $c.Dispose(); exit 0 } catch { exit 1 }"
if not errorlevel 1 (
    start "" "http://localhost:8501"
    goto :eof
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating local Python environment...
    python -m venv .venv
    if errorlevel 1 goto :error
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    if errorlevel 1 goto :error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto :error
)

".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto :error
goto :eof

:error
echo.
echo Failed to start CycloidGear Designer.
pause
exit /b 1