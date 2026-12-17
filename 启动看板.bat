@echo off
title Deadline Board - keep this window open
cd /d "%~dp0"

set "PY="
if exist "D:\miniconda\python.exe" set "PY=D:\miniconda\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY for %%I in (python.exe) do set "PY=%%~$PATH:I"
if not defined PY if exist "%SystemRoot%\py.exe" set "PY=%SystemRoot%\py.exe"

if not defined PY (
  echo Python 3 not found.
  echo Install Python 3, or edit this file and set PY to your python.exe path.
  pause
  exit /b 1
)

echo.
echo Using Python: %PY%
echo Starting Deadline Board server...
echo KEEP THIS WINDOW OPEN. Closing it stops the server.
echo If Huorong / 360 asks about Python, choose Allow.
echo.
"%PY%" sync_server.py %*
echo.
echo Server stopped.
pause
