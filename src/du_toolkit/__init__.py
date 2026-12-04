"""Du_Toolkit: 회사 문서를 PC 안에서만 처리하는 PDF·이미지 도구."""

from importlib.metadata import PackageNotFoundError, version as _version

APP_NAME = "Du_Toolkit"
AUTHOR = "KIM YEONGDO"
GITHUB_REPO = "Dubitnarae/Du_Toolkit"
LEGACY_NAME = "PDF_Toolkit"  # v1.x 때 이름. 옛 설치 폴더·설정·탐색기 메뉴를 옮길 때 쓴다

try:
    __version__ = _version("du-toolkit")  # 버전은 pyproject.toml 한 곳에서만 관리
except PackageNotFoundError:  # exe 빌드에 메타데이터가 빠진 경우 (spec에서 copy_metadata 필요)
    __version__ = "0.0.0"
