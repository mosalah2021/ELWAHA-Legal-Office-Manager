@echo off
setlocal
cd /d "%~dp0"
echo [INFO] Checking a compatible 64-bit Python version...
set "PY="
py -3.11 -c "import sys,struct; assert struct.calcsize('P')*8 == 64" >nul 2>nul
if not errorlevel 1 set "PY=py -3.11"
if not defined PY (
  py -3.10 -c "import sys,struct; assert struct.calcsize('P')*8 == 64" >nul 2>nul
  if not errorlevel 1 set "PY=py -3.10"
)
if not defined PY (
  py -3.8 -c "import sys,struct; assert struct.calcsize('P')*8 == 64" >nul 2>nul
  if not errorlevel 1 set "PY=py -3.8"
)
if not defined PY goto no_python
echo [INFO] Using %PY%
if not exist .venv\Scripts\python.exe (
  %PY% -m venv .venv
  if errorlevel 1 goto failed
)
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe app\main.py
if errorlevel 1 goto app_error
goto end
:no_python
echo [ERROR] Install 64-bit Python 3.8, 3.10, or 3.11. Python 3.12+ is not compatible with the pinned Qt package.
goto end
:app_error
echo [ERROR] The application stopped. Review the error above.
goto end
:failed
echo [ERROR] Dependency installation or startup failed.
goto end
:end
echo.
pause
endlocal
