# -*- mode: python ; coding: utf-8 -*-
r"""
SYREX SIMULATE - PyInstaller spec

Build:      pyinstaller SYREX.spec --noconfirm --clean
Output:     dist\SYREX SIMULATE\SYREX SIMULATE.exe           (normal, fast start)
            dist\SYREX SIMULATE.exe                          (one file, see below)

ONE FILE?   Set the environment variable SYREX_ONEFILE=1 (or double-click
            build_onefile.bat). The result is a single .exe with everything inside:
            one thing to send to a friend, and no loose .pyc files lying next to it.

WHY ONEDIR IS THE DEFAULT
  * starts ~5-10x faster (no unpacking to %TEMP% on every launch)
  * far fewer antivirus / SmartScreen false positives
  * Qt + pygame + SDL2 dlls behave better when they are real files

PROTECTION NOTES (honest ones)
  * The build is BYTECODE ONLY: no .py source file ever ends up in dist\ - the code
    lives in the compiled archive, so it can only be opened with a PyInstaller tool,
    not with Notepad.
  * optimize=2 (below) drops docstrings and assert statements from that bytecode,
    which makes a dump noticeably less readable.
  * There is no licence key / activation inside the app (it is free), so there is no
    secret to leak - what is left to protect is the code itself. Nobody can make
    Python bytecode literally uncopyable, but the steps above plus an optional
    PyArmor pass (see the release notes) raise the bar a lot.
"""

import importlib.util
import os
import struct
import sys

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(SPECPATH)          # folder that holds this .spec
APP_NAME = "SYREX SIMULATE"
ONEFILE = os.environ.get("SYREX_ONEFILE", "0").strip() in ("1", "true", "yes", "on")

# ---------------------------------------------------------------- imports that
# PyInstaller cannot see on its own (lazy `import ...` inside functions, or
# submodules loaded by name).
hiddenimports = [
    "pygame",                                   # pad reading
    "vgamepad", "vgamepad.win",                 # virtual Xbox 360 pads
]
hiddenimports += collect_submodules("vgamepad")   # vgamepad.* (win, commons, ...)


# ---------------------------------------------------------------- vgamepad's
# ViGEmClient.dll. vgamepad loads it with ctypes from a path it builds itself
# (vgamepad/win/vigem/client/<x64|x86>/ViGEmClient.dll), so PyInstaller cannot see
# it and leaves it out. Without it the finished exe reports "ViGEmBus driver not
# found" - even when the driver IS installed - and never creates a virtual pad
# (running app.py from source is not affected, which is why it is easy to miss).
# It is collected here by hand, into exactly the folder vgamepad looks in.
def _vigem_client_dll():
    spec = importlib.util.find_spec("vgamepad")   # only locates the package: importing
    if spec is None or not spec.submodule_search_locations:   # it needs the driver
        raise SystemExit("\n[SYREX] vgamepad is not installed in the build environment"
                         " (.venv). Run build.bat again.\n")
    arch = "x64" if struct.calcsize("P") == 8 else "x86"     # same rule as vgamepad
    rel = os.path.join("win", "vigem", "client", arch)
    for base in spec.submodule_search_locations:
        dll = os.path.join(base, rel, "ViGEmClient.dll")
        if os.path.isfile(dll):
            return [(dll, os.path.join("vgamepad", rel))]
    raise SystemExit("\n[SYREX] ViGEmClient.dll (%s) was not found inside the vgamepad package.\n"
                     "        Reinstall it:  .venv\\Scripts\\python.exe -m pip install"
                     " --force-reinstall vgamepad\n" % arch)


binaries = _vigem_client_dll()

# ---------------------------------------------------------------- keep the exe
# small: drop Qt modules the app never imports (QtWebEngine alone is ~120 MB).
excludes = [
    "tkinter", "pydoc_data", "lib2to3", "test",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets",
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQuick3D",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput", "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation", "PySide6.Qt3DExtras",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtGraphs",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtUiTools",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtPositioning", "PySide6.QtSerialPort",
    "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtSensors",
    "PySide6.QtSpatialAudio", "PySide6.QtTextToSpeech",
]

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    binaries=binaries,        # ViGEmClient.dll (see above)
    datas=[],                 # app.py embeds its images/fonts as base64 modules
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=2,               # no docstrings / asserts in the shipped bytecode
)

pyz = PYZ(a.pure)

if ONEFILE:
    # ---- one single .exe: everything is packed inside it
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        exclude_binaries=False,
        name=APP_NAME,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,                       # UPX + Qt = crashes / AV flags: keep off
        upx_exclude=[],
        runtime_tmpdir=None,
        console=False,                   # no black console window
        disable_windowed_traceback=False,  # show a dialog with the traceback on crash
        icon=os.path.join(ROOT, "syrex.ico"),
        version=os.path.join(ROOT, "version_info.txt"),
    )
else:
    # ---- normal build: a folder with the exe plus its dlls (fastest start)
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=APP_NAME,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        icon=os.path.join(ROOT, "syrex.ico"),
        version=os.path.join(ROOT, "version_info.txt"),
    )

    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name=APP_NAME,
    )
