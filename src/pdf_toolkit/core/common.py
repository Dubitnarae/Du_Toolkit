"""여러 도구가 같이 쓰는 것: 공통 예외, 출력 파일명, 진행률·취소 형식."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

# 진행률 콜백: (끝낸 단위 수, 전체 단위 수)
Progress = Callable[[int, int], None]


class ToolkitError(Exception):
    """사용자에게 그대로 보여 줄 한국어 메시지를 담는 예외."""


class WrongPasswordError(ToolkitError):
    """비밀번호가 틀림."""

    def __init__(self, msg: str = "비밀번호가 틀렸습니다.") -> None:
        super().__init__(msg)


class NotPdfError(ToolkitError):
    """PDF 형식이 아닌 파일."""

    def __init__(self, msg: str = "PDF 형식이 아닙니다(DRM 문서일 수 있음).") -> None:
        super().__init__(msg)


class EncryptedInputError(ToolkitError):
    """암호가 걸린 입력이라 처리할 수 없음."""

    def __init__(self, msg: str = "암호가 걸린 파일입니다. 먼저 '암호 해제'를 하세요.") -> None:
        super().__init__(msg)


class FileLockedError(ToolkitError):
    """결과 파일이 다른 프로그램에서 열려 있어 저장할 수 없음."""

    def __init__(self, msg: str = "결과 파일이 다른 프로그램에서 열려 있어 저장할 수 없습니다.") -> None:
        super().__init__(msg)


class CancelledError(ToolkitError):
    """사용자가 취소함."""

    def __init__(self, msg: str = "취소했습니다.") -> None:
        super().__init__(msg)


def output_path(src: Path, task: str, out_dir: Path | None = None, suffix: str = ".pdf") -> Path:
    """'원본이름_작업명.pdf' 경로를 만든다. 같은 이름이 있으면 _1, _2를 붙인다."""
    folder = out_dir if out_dir is not None else src.parent
    base = f"{src.stem}_{task}"
    path = folder / f"{base}{suffix}"
    n = 1
    while path.exists():
        path = folder / f"{base}_{n}{suffix}"
        n += 1
    return path


def check_cancel(cancel: threading.Event | None) -> None:
    """취소가 요청됐으면 CancelledError를 올린다."""
    if cancel is not None and cancel.is_set():
        raise CancelledError()
