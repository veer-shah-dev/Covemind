# PyInstaller spec for the Covemind backend. Build with:  python scripts\build_installer.py
# (or: pyinstaller packaging\jarvis_backend.spec --noconfirm --distpath packaging\dist --workpath packaging\build)
import json
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
                                                 VarStruct, VSVersionInfo)

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

hiddenimports = (
    collect_submodules("api")
    + collect_submodules("core")
    + collect_submodules("tools")
    + collect_submodules("chromadb")
    + collect_submodules("uvicorn")
    + ["onnxruntime", "tokenizers", "win32cred", "win32crypt", "pywintypes", "pyttsx3.drivers", "pyttsx3.drivers.sapi5"]
)

datas = (
    collect_data_files("chromadb")
    + collect_data_files("google.genai")
    + collect_data_files("certifi")
    + [(os.path.join(ROOT, "desktop", "dist"), "ui")]
)

# Heavy optional features are installed separately (voice add-on, browser automation).
excludes = ["torch", "torchaudio", "faster_whisper", "ctranslate2", "tensorflow", "matplotlib",
            "IPython", "notebook", "tkinter", "playwright", "pytest",
            "pvporcupine"]  # always-on listening: not offered in the app, and its engine is closed source

a = Analysis(
    [os.path.join(ROOT, "packaging", "backend_entry.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

# Windows shows this under Properties > Details; signing services need it on every program.
with open(os.path.join(ROOT, "desktop", "package.json"), encoding="utf-8") as f:
    VERSION = json.load(f)["version"]
NUMBERS = tuple(int(n) for n in VERSION.split("-")[0].split(".")) + (0,)
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=NUMBERS, prodvers=NUMBERS),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("ProductName", "Covemind"), StringStruct("ProductVersion", VERSION),
            StringStruct("FileDescription", "Covemind background service"), StringStruct("FileVersion", VERSION),
            StringStruct("LegalCopyright", "MIT License, veer-shah-dev"),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ],
)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="covemind-backend", console=True,  # Electron spawns it hidden (windowsHide)
          version=version_info, icon=os.path.join(ROOT, "desktop", "assets", "icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="covemind-backend")
