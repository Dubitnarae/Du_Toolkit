"""여러 도구가 같이 쓰는 것: 공통 예외, 출력 파일명, 진행률·취소 형식."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from pathlib import Path

import pikepdf
import pymupdf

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


class PageRangeError(ToolkitError):
    """쪽 범위 입력이 잘못됨."""


class CancelledError(ToolkitError):
    """사용자가 취소함."""

    def __init__(self, msg: str = "취소했습니다.") -> None:
        super().__init__(msg)


def output_path(src: Path, task: str, out_dir: Path | None = None, suffix: str = ".pdf") -> Path:
    """'원본이름_작업명.pdf' 경로를 만든다(작업명이 비면 원본이름만). 같은 이름이 있으면 _1, _2를 붙인다."""
    folder = out_dir if out_dir is not None else src.parent
    base = f"{src.stem}_{task}" if task else src.stem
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


def open_pdf(src: Path) -> pikepdf.Pdf:
    """비밀번호 없이 PDF를 연다. 열기 암호가 걸렸거나 PDF가 아니면 사용자용 오류를 올린다."""
    try:
        return pikepdf.open(src)  # 권한 암호만 걸린 파일은 그대로 열린다
    except pikepdf.PasswordError:
        raise EncryptedInputError(f"암호가 걸린 파일입니다: {src.name} — 먼저 '암호 해제'를 하세요.") from None
    except pikepdf.PdfError:
        raise NotPdfError(f"PDF 형식이 아닙니다(DRM 문서일 수 있음): {src.name}") from None


def open_doc(src: Path) -> pymupdf.Document:
    """PyMuPDF로 PDF를 연다. 열기 암호가 걸렸거나 PDF가 아니면 사용자용 오류를 올린다."""
    try:
        doc = pymupdf.open(src, filetype="pdf")
    except Exception:  # FileDataError, FzErrorFormat 등 (RuntimeError가 아닌 것도 있음)
        raise NotPdfError(f"PDF 형식이 아닙니다(DRM 문서일 수 있음): {src.name}") from None
    if doc.needs_pass:
        doc.close()
        raise EncryptedInputError(f"암호가 걸린 파일입니다: {src.name} — 먼저 '암호 해제'를 하세요.")
    return doc


_RANGE_PART = re.compile(r"^(\d+)?\s*(-)?\s*(\d+)?$")


def parse_page_ranges(text: str, page_count: int) -> list[list[int]]:
    """'1-3,5,8-'를 쉼표 조각마다 0부터 센 쪽 번호 목록으로 바꾼다. '8-'는 끝까지, '-3'은 처음부터."""
    if not text.strip():
        raise PageRangeError("쪽 범위를 입력하세요. 예: 1-3,5,8-")
    groups: list[list[int]] = []
    for raw in text.split(","):
        part = raw.strip()
        if not part:
            raise PageRangeError(f"'{text.strip()}'에 빈 칸이 있습니다. 쉼표 사이에 쪽 번호를 넣으세요.")
        m = _RANGE_PART.match(part)
        if not m or (m.group(1) is None and m.group(3) is None) or (m.group(2) is None and m.group(3) is not None):
            raise PageRangeError(f"'{part}'은(는) 알 수 없는 범위입니다. 숫자와 '-'만 쓰세요. 예: 1-3,5,8-")
        a, dash, b = m.groups()
        start = int(a) if a else 1
        end = int(b) if b else (page_count if dash else start)
        for n in (start, end):
            if n < 1:
                raise PageRangeError("0쪽은 없습니다. 쪽은 1부터 셉니다.")
            if n > page_count:
                raise PageRangeError(f"{n}쪽은 없습니다(전체 {page_count}쪽).")
        if start > end:
            raise PageRangeError(f"'{part}'은(는) 앞 번호가 뒤 번호보다 큽니다. '{end}-{start}'처럼 쓰세요.")
        groups.append(list(range(start - 1, end)))
    return groups
