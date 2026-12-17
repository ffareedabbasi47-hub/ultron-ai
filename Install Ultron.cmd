@echo off
setlocal
title Ultron setup
rem One-time setup for Ultron on Windows 10/11. Double-click it once.
rem It follows the README "Quick start": uv + Node.js, the Python and frontend packages,
rem then puts an "Ultron" shortcut on your Desktop. After that, start Ultron from the shortcut.
cd /d "%~dp0"

echo.
echo === Ultron setup ===
echo This downloads about 2-4 GB the first time (Python packages and speech models). Keep the window open.
echo.

where uv >nul 2>nul
if errorlevel 1 (
  echo [1/4] Installing uv ^(Python package manager^)...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
  set "PATH=%USERPROFILE%\.local\bin;%PATH%"
  where uv >nul 2>nul
  if errorlevel 1 goto :fail_uv
) else (
  echo [1/4] uv is already installed.
)

where node >nul 2>nul
if errorlevel 1 (
  echo [2/4] Installing Node.js LTS...
  winget install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements
  set "PATH=%ProgramFiles%\nodejs;%PATH%"
  where node >nul 2>nul
  if errorlevel 1 goto :fail_node
) else (
  echo [2/4] Node.js is already installed.
)

echo [3/4] Installing Ultron's Python packages ^(this is the long step^)...
call uv sync --extra desktop --extra voice --extra ultron-desktop --extra browser
if errorlevel 1 goto :fail

echo [4/4] Installing the HUD packages...
pushd frontend
call npm install
set NPM_RESULT=%errorlevel%
popd
if not "%NPM_RESULT%"=="0" goto :fail

powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Ultron.lnk'); $s.TargetPath='%~dp0Start Ultron.cmd'; $s.WorkingDirectory='%~dp0'; $s.Save()"

echo.
echo === Done ===
echo 1. Start Ultron from the "Ultron" shortcut on your Desktop ^(or Start Ultron.cmd^).
echo 2. In the HUD open Settings, then Brain, paste your Gemini API key and press "Use Gemini".
echo    Get a free key at https://aistudio.google.com
echo.
pause
exit /b 0

:fail_uv
echo.
echo Could not install uv. Install it from https://docs.astral.sh/uv/getting-started/installation/ and run this again.
pause
exit /b 1

:fail_node
echo.
echo Could not install Node.js. Install Node 22 or newer from https://nodejs.org, then run this again.
pause
exit /b 1

:fail
echo.
echo Setup stopped because a step failed. Scroll up for the error, fix it, and run this again.
pause
exit /b 1
