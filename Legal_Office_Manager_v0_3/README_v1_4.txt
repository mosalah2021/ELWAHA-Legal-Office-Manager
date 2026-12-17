ELWAHA Legal v1.4 – Audio Runtime Packaging Fix

- Improved audio dependency diagnostics: sounddevice/PortAudio, SpeechRecognition, and NumPy failures are now reported separately.
- Strengthened PyInstaller collection for sounddevice, _sounddevice_data (PortAudio runtime files), SpeechRecognition, and NumPy.
- Added explicit submodule and package metadata collection.
- Existing database path, documents path, and database schema remain unchanged.

Build: run Run_Application.bat, then Build_OneFile_EXE.bat. Test the newly generated dist\ELWAHA Legal.exe, not an older shortcut.

Important: This source package improves packaging but cannot certify microphone capture or Google Arabic recognition without testing on the target Windows PC. Internet is required for Google speech recognition.
