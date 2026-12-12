@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where uv >nul 2>&1
    if errorlevel 1 (
        py -3.11 -m venv .venv || goto fail
    ) else (
        uv venv --seed --python 3.11 .venv || goto fail
    )
)
set "PY=.venv\Scripts\python.exe"
if not exist .venv\voicecut-1.0.0.ready (
    "%PY%" -m pip install -r requirements.txt || goto fail
    echo ready>.venv\voicecut-1.0.0.ready
)
"%PY%" prepare.py || goto fail
start "" ".venv\Scripts\pythonw.exe" VoiceCut.py
exit /b 0
:fail
echo VoiceCut setup failed. Install Python 3.11 x64 with py launcher or uv, then check your connection.
pause
exit /b 1
