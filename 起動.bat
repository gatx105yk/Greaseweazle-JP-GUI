@echo off
setlocal
cd /d "%~dp0"

rem --- Python を自動で探す ---
set "PY="
for %%P in (pythonw.exe) do if not defined PY set "PY=%%~$PATH:P"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe"
if not defined PY if exist "%ProgramFiles%\Python313\pythonw.exe" set "PY=%ProgramFiles%\Python313\pythonw.exe"
if not defined PY if exist "%ProgramFiles%\Python312\pythonw.exe" set "PY=%ProgramFiles%\Python312\pythonw.exe"

if not defined PY (
  echo.
  echo  Python が見つかりませんでした。
  echo.
  echo  https://www.python.org/downloads/  からインストールしてください。
  echo  インストール時に「Add python.exe to PATH」にチェックを入れてください。
  echo.
  pause
  exit /b 1
)

start "" "%PY%" "GW_かんたんGUI.py"
