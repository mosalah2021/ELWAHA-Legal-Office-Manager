ELWAHA Legal v1.1 - Build Repair & Main Interface Refresh

IMPORTANT BUILD FIX
- The previous build script could run PyInstaller from an existing .venv without first ensuring PySide6 was installed there.
- The new Build_OneFile_EXE.bat installs requirements.txt into that exact .venv, verifies PySide6/shiboken6/sounddevice/SpeechRecognition imports, and stops if any import is missing.
- The build explicitly bundles the app/assets folder, collects PySide6 and shiboken6 resources, applies the ELWAHA Legal ICO to the executable, and creates a clean one-file build.
- Use Python 3.8-3.11 64-bit with the pinned PySide6 6.5.3 package.

MAIN INTERFACE REFRESH
- Updated global typography to Segoe UI with stronger Arabic-friendly hierarchy and improved text contrast.
- Refined navigation, buttons, input fields, table surfaces, and dashboard metric cards with a cleaner enterprise palette.
- Runtime icon lookup now supports PyInstaller one-file extraction through sys._MEIPASS, so the application window and taskbar use the bundled ELWAHA Legal icon.

DATA SAFETY
- Database path remains Documents\إدارة مكتب المحاماة\law_office.db.
- Documents remain under Documents\إدارة مكتب المحاماة\المستندات.
- No database schema or existing records are changed.

BUILD STEPS
1. Extract the ZIP to a normal writable folder (not inside the ZIP).
2. Run Run_Application.bat once. It creates .venv and installs requirements.
3. Run Build_OneFile_EXE.bat.
4. Test dist\ELWAHA Legal.exe.
5. If the old icon remains on the taskbar, unpin the old shortcut and pin the newly built EXE.

VALIDATION
Source syntax and ZIP integrity are checked when the package is prepared. The EXE still must be built and tested on the target Windows PC.
