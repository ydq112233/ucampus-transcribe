@echo off
rem =====================================================================
rem  Whisper transcribe launcher (Windows: drag-and-drop or command line)
rem  1) Drag an audio/video file onto this .bat to transcribe it.
rem  2) Or run:  this .bat "<file-or-url>" --language en --model small
rem  Uses the venv and transcribe.py in THIS folder. No absolute paths,
rem  so it works after moving to another drive / user / machine.
rem  NOTE: kept ASCII-only on purpose; mixing UTF-8 Chinese text with the
rem        default OEM code page corrupts batch-file line parsing.
rem =====================================================================
setlocal
set "HERE=%~dp0"
set "PY=%HERE%venv\Scripts\python.exe"

if not exist "%PY%" (
    echo [ERROR] venv not found: %PY%
    echo         Create it first:  python -m venv venv
    echo         Install deps:     venv\Scripts\python.exe -m pip install faster-whisper
    echo         See whisper\README.md for details.
    pause
    exit /b 2
)

if "%~1"=="" (
    echo Usage: %~nx0 ^<file-or-url^> [--language en] [--model small] [--out DIR]
    pause
    exit /b 2
)

"%PY%" "%HERE%transcribe.py" %*
echo.
echo Exit code: %ERRORLEVEL%
pause
