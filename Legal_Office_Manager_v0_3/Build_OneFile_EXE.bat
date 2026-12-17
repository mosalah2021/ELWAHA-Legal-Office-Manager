@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ELWAHA Legal - Verified OneFile Build

echo ==================================================
echo          ELWAHA LEGAL - ONEFILE BUILDER
echo ==================================================
echo.

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] The project environment is missing.
  echo Run "Run_Application.bat" once to create it and install requirements.
  goto failed
)

set "PY=.venv\Scripts\python.exe"

echo [1/5] Checking Python architecture and version...
%PY% -c "import sys,struct; print('Python:',sys.version); assert struct.calcsize('P')*8==64, '64-bit Python is required'; assert sys.version_info >= (3,8) and sys.version_info < (3,12), 'Use Python 3.8-3.11 with the pinned Qt version'"
if errorlevel 1 goto failed

echo.
echo [2/5] Installing ALL application dependencies into the SAME build environment...
%PY% -m pip install --upgrade pip
if errorlevel 1 goto failed
%PY% -m pip install --upgrade -r requirements.txt
if errorlevel 1 goto failed

echo.
echo [3/5] Verifying PySide6 and speech dependencies...
%PY% -c "import PySide6, shiboken6, sounddevice, speech_recognition, numpy; print('PySide6:',PySide6.__version__); print('SpeechRecognition:',speech_recognition.__version__); print('sounddevice:',sounddevice.__version__); print('NumPy:',numpy.__version__); print('All required imports: OK')"
if errorlevel 1 (
  echo [ERROR] PySide6 or another required package is missing from .venv.
  goto failed
)

echo.
echo [4/5] Installing the pinned PyInstaller version...
%PY% -m pip install --upgrade pyinstaller==6.11.1
if errorlevel 1 goto failed

if not exist "app\assets\elwaha_legal.ico" (
  echo [ERROR] ELWAHA Legal icon is missing.
  goto failed
)

echo.
echo [5/5] Building a clean standalone EXE with the ELWAHA icon and assets...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "ELWAHA Legal.spec" del /q "ELWAHA Legal.spec"

%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "ELWAHA Legal" ^
  --icon "app\assets\elwaha_legal.ico" ^
  --version-file "app\version_info.txt" ^
  --add-data "app\assets;app\assets" ^
  --collect-all PySide6 ^
  --collect-all shiboken6 ^
  --collect-all sounddevice ^
  --collect-all _sounddevice_data ^
  --collect-all speech_recognition ^
  --collect-all numpy ^
  --collect-submodules sounddevice ^
  --collect-submodules speech_recognition ^
  --hidden-import sounddevice ^
  --hidden-import speech_recognition ^
  --hidden-import numpy ^
  --hidden-import _sounddevice_data ^
  --copy-metadata SpeechRecognition ^
  --copy-metadata sounddevice ^
  "app\main.py"
if errorlevel 1 goto failed

if not exist "dist\ELWAHA Legal.exe" (
  echo [ERROR] PyInstaller finished but the EXE was not found.
  goto failed
)

echo.
echo [SUCCESS] dist\ELWAHA Legal.exe
echo IMPORTANT:
echo 1. Test this NEW EXE, not an older desktop copy.
echo 2. Unpin the old taskbar shortcut and pin the new EXE.
echo 3. Database and documents remain in the user's Documents folder.
echo.
goto end

:failed
echo.
echo [FAILED] Build stopped. Do not distribute an unverified EXE.
:end
pause
endlocal
