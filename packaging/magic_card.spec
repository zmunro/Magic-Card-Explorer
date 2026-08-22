# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec shared by the macOS and Windows release builds.

Produces a self-contained app: the user needs no Python, no uv and no
dependencies installed. Build with:

    uv run --with pyinstaller pyinstaller packaging/magic_card.spec --noconfirm
"""

import os
import sys
from pathlib import Path

REPO = Path(SPECPATH).parent
ICONS = REPO / "packaging" / "icons"

APP_NAME = "Magic Card Explorer"
BUNDLE_ID = "com.zmunro.magiccardexplorer"
VERSION = os.environ.get("APP_VERSION") or (REPO / "VERSION").read_text().strip()

# The app only ever imports QtCore/QtGui/QtWidgets. Everything below is dead
# weight that would otherwise land in the download, so drop it — this is the
# difference between a ~200 MB and a ~80 MB download for people on slow links.
EXCLUDES = [
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuick3D",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtWebSockets",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.Qt3DCore",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtSerialPort",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtUiTools",
    # Scientific/dev stacks that sometimes get pulled in transitively.
    "tkinter",
    "numpy",
    "matplotlib",
    "PIL",
    "pytest",
    "setuptools",
]

a = Analysis(
    [str(REPO / "magic_card.py")],
    pathex=[str(REPO)],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME if sys.platform == "darwin" else "MagicCardExplorer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # a GUI app must never flash a terminal window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICONS / ("icon.icns" if sys.platform == "darwin" else "icon.ico")),
    version=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MagicCardExplorer",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=str(ICONS / "icon.icns"),
        bundle_identifier=BUNDLE_ID,
        version=VERSION,
        info_plist={
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
            "LSApplicationCategoryType": "public.app-category.reference",
            "NSHumanReadableCopyright": "Card data and images from Scryfall.",
            # The window is resizable and the app is not a background agent.
            "LSUIElement": False,
        },
    )
