@echo off
setlocal
cd /d "%~dp0" || exit /b 1
title FW Market
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONHOME="
set "PYTHONPATH="
set "VIRTUAL_ENV="
set "PY=runtime\python.exe"
if exist "%PY%" goto launch

set "CACHE=%LOCALAPPDATA%\FW-Market\windows-x64"
set "UV_PYTHON_INSTALL_DIR=%CACHE%\python"
set "ENV_DIR=%CACHE%\env-312"
set "PY=%ENV_DIR%\Scripts\python.exe"
set "UV=%CACHE%\uv-0.14.0\uv.exe"
if not exist "%PY%" goto setup
"%PY%" -V >nul 2>&1 || goto setup
fc /b requirements.txt "%ENV_DIR%\installed.txt" >nul 2>&1
if not errorlevel 1 goto launch

:setup
echo Setting up FW Market. The first launch needs an internet connection.
if exist "%UV%" goto environment
if not exist "%CACHE%\uv-0.14.0" mkdir "%CACHE%\uv-0.14.0"
set "ZIP=%CACHE%\uv-0.14.0.zip"
curl.exe -fsSL --retry 3 "https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip" -o "%ZIP%"
if errorlevel 1 goto failed
certutil.exe -hashfile "%ZIP%" SHA256 | findstr.exe /i /x "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f" >nul
if errorlevel 1 (
    echo Download verification failed.
    goto failed
)
"%SystemRoot%\System32\tar.exe" -xf "%ZIP%" -C "%CACHE%\uv-0.14.0" uv.exe
if errorlevel 1 goto failed

:environment
"%PY%" -V >nul 2>&1
if errorlevel 1 (
    "%UV%" venv --no-config --no-project --managed-python --python 3.12.16 --allow-existing "%ENV_DIR%"
    if errorlevel 1 goto failed
)
"%UV%" pip install --no-config --no-cache --only-binary=:all: --python "%PY%" -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt "%ENV_DIR%\installed.txt" >nul

:launch
echo Opening FW Market. Close this window to stop the server.
"%PY%" -m streamlit run app.py
if not errorlevel 1 exit /b 0

:failed
echo See README.md for manual setup.
pause
exit /b 1
