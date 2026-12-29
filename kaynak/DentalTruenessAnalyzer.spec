# -*- mode: python ; coding: utf-8 -*-
# Bağımsız (Python gerektirmeyen) uygulama derlemesi.
# macOS:   pyinstaller DentalTruenessAnalyzer.spec   → dist/Dental Trueness Analyzer.app
# Windows: pyinstaller DentalTruenessAnalyzer.spec   → dist/DentalTruenessAnalyzer/DentalTruenessAnalyzer.exe
import sys
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

hidden = (
    collect_submodules("vtkmodules")
    + collect_submodules("pyvistaqt")
    + ["qtpy", "scipy.spatial",
       "matplotlib.backends.backend_agg"]
)
datas = [("assets", "assets")] + collect_data_files("pyvista") + collect_data_files("pyvistaqt")

if sys.platform == "darwin":
    icon = "assets/icon.icns"
elif sys.platform == "win32":
    icon = "assets/icon.ico"
else:
    icon = None

a = Analysis(
    ["app.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide2", "IPython", "jupyter", "notebook", "trame",
              "cv2", "imageio_ffmpeg", "torch", "tensorflow", "pandas",
              "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.QtDataVisualization", "PySide6.QtPdf", "PySide6.QtMultimedia", "PySide6.Qt3DCore",
              "PySide6.QtCharts", "PySide6.QtBluetooth", "PySide6.QtPositioning", "PySide6.QtSql"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DentalTruenessAnalyzer",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="DentalTruenessAnalyzer")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Dental Trueness Analyzer.app",
        icon=icon,
        bundle_identifier="com.dentaltruenessanalyzer.app",
        info_plist={
            "CFBundleName": "Dental Trueness Analyzer",
            "CFBundleDisplayName": "Dental Trueness Analyzer",
            "CFBundleShortVersionString": "1.9",
            "CFBundleVersion": "1.9",
            "LSApplicationCategoryType": "public.app-category.medical",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
        },
    )
