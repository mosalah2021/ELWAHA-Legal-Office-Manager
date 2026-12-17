ELWAHA Legal v0.8

This package updates the UI and adds a unified client profile while preserving the existing local database location:
Documents\\إدارة مكتب المحاماة\\law_office.db

Run:
1. Install the Python requirements listed in requirements.txt.
2. Run Run_Application.bat.

Build a one-file Windows EXE:
Run Build_OneFile_EXE.bat on a compatible Windows/Python environment.

Offline Arabic dictation:
The existing field-level dictation requires vosk, sounddevice, a working microphone and the model folder:
app/models/vosk-model-ar-0.22 (source run)
or models/vosk-model-ar-0.22 beside the EXE (frozen run).
The model is not bundled in this ZIP.

Data safety:
The database schema and current DB path are unchanged. Back up the Documents\\إدارة مكتب المحاماة folder before replacing an older project build.

See CHANGELOG_v0_8.txt for changes and validation limits.
