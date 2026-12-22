# -*- mode: python ; coding: utf-8 -*-
# PyInstaller onedir 빌드: uv run pyinstaller packaging/du_toolkit.spec --noconfirm
# 버전은 pyproject.toml 한 곳에서 읽어 Windows 파일 속성(자세히)에 넣는다.
import tomllib
from pathlib import Path

import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
NUMS = tuple(([int(n) for n in VERSION.split(".")] + [0, 0, 0, 0])[:4])
ICON = str(ROOT / "src" / "du_toolkit" / "icon.ico")
# 문서 → Markdown 용 node.exe + kordoc: scripts/prepare_kordoc.ps1 이 동기화 폴더 밖에 준비한다(build.ps1 이 먼저 부름)
KORDOC = Path(os.environ["LOCALAPPDATA"]) / "Du_Toolkit_build" / "kordoc"
if not (KORDOC / "node.exe").is_file():
    raise SystemExit("kordoc 이 준비되지 않았습니다 — .\\scripts\\prepare_kordoc.ps1 먼저")

version_file = ROOT / "build" / "version_info.txt"
version_file.parent.mkdir(exist_ok=True)
version_file.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={NUMS}, prodvers={NUMS}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('041204B0', [
      StringStruct('CompanyName', 'KIM YEONGDO'),
      StringStruct('FileDescription', 'Du_Toolkit — PC 안에서 처리하는 PDF 도구'),
      StringStruct('FileVersion', '{VERSION}'),
      StringStruct('InternalName', 'Du_Toolkit'),
      StringStruct('LegalCopyright', '개발자: KIM YEONGDO (AGPL-3.0)'),
      StringStruct('OriginalFilename', 'Du_Toolkit.exe'),
      StringStruct('ProductName', 'Du_Toolkit'),
      StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [0x0412, 1200])])
  ]
)
""", encoding="utf-8")

# 쓰지 않는 Qt 모듈은 빼서 용량을 줄인다
QT_EXCLUDES = [
    f"PySide6.{m}" for m in (
        "QtWebEngineCore", "QtWebEngineWidgets", "QtWebEngineQuick", "QtWebChannel", "QtWebSockets",
        "Qt3DCore", "Qt3DRender", "Qt3DInput", "Qt3DLogic", "Qt3DAnimation", "Qt3DExtras",
        "QtMultimedia", "QtMultimediaWidgets", "QtSpatialAudio",
        "QtQml", "QtQuick", "QtQuick3D", "QtQuickWidgets", "QtQuickControls2",
        "QtCharts", "QtDataVisualization", "QtGraphs", "QtPdf", "QtPdfWidgets",
        "QtBluetooth", "QtNfc", "QtPositioning", "QtLocation", "QtSensors", "QtSerialPort",
        "QtSql", "QtTest", "QtDesigner", "QtHelp", "QtOpenGL", "QtOpenGLWidgets",
        "QtRemoteObjects", "QtScxml", "QtTextToSpeech", "QtVirtualKeyboard",
    )
]

a = Analysis(
    [str(ROOT / "src" / "du_toolkit" / "__main__.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=copy_metadata("du-toolkit") + [(ICON, "du_toolkit"), (str(ROOT / "src" / "du_toolkit" / "tessdata"), "du_toolkit/tessdata"), (str(KORDOC), "du_toolkit/kordoc")]
    + collect_data_files("magika") + collect_data_files("markitdown") + collect_data_files("pptx"),  # 메타데이터 없으면 버전이 0.0.0
    hiddenimports=collect_submodules("du_toolkit.gui.tools"),  # 도구는 실행 중에 폴더를 읽어 불러서 PyInstaller가 못 찾는다
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "pytestqt", "PyInstaller", "pymupdf.layout"] + QT_EXCLUDES,  # numpy는 AI 도구(onnxruntime)가 씀
    noarchive=False,
    optimize=0,
)
# 딸려 들어오지만 쓰지 않는 파일(약 100MB): pymupdf 레이아웃 분석 모델·개발용 파일, 소프트웨어 OpenGL,
# 가상 키보드·PDF 이미지 플러그인과 그것이 끌고 오는 Qt Quick/Qml/Pdf. 빠지면 안 되는 것은 --selftest가 잡는다.
DROP = ("pymupdf/layout/", "pymupdf/mupdf-devel/", "opengl32sw", "qtvirtualkeyboard", "imageformats/qpdf",
        "qt6pdf", "qt6quick", "qt6qml", "qt6virtualkeyboard",
        "opencv_videoio_ffmpeg")  # OpenCV 동영상용 FFmpeg(41MB) — 문서 사진 펴기는 안 씀


def keep(entries):
    return [e for e in entries if not any(k in e[0].replace("\\", "/").lower() for k in DROP)]


a.binaries = keep(a.binaries)
a.datas = keep(a.datas)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Du_Toolkit",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=str(version_file),
    icon=[ICON],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Du_Toolkit",
)
