"""암호 해제: 열기 암호·권한 암호를 풀어 암호 없는 사본을 저장한다."""

from __future__ import annotations

import threading
from pathlib import Path

import pikepdf

from pdf_toolkit.core.common import (
    NotPdfError,
    Progress,
    ToolkitError,
    WrongPasswordError,
    FileLockedError,
    check_cancel,
    output_path,
)


class NotEncryptedError(ToolkitError):
    """암호가 없는 파일이라 풀 것이 없음."""

    def __init__(self, msg: str = "열기 암호 없음: 암호가 걸리지 않은 파일이라 건너뜁니다.") -> None:
        super().__init__(msg)


def unlock_pdf(
    src: Path,
    password: str,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """비밀번호로 열어 암호 없는 사본을 '원본이름_암호해제.pdf'로 저장하고 그 경로를 돌려준다."""
    check_cancel(cancel)
    try:
        try:
            pdf = pikepdf.open(src)  # 권한 암호만 걸린 파일은 비밀번호 없이 열린다
        except pikepdf.PasswordError:
            try:
                pdf = pikepdf.open(src, password=password)
            except pikepdf.PasswordError:
                raise WrongPasswordError() from None
    except pikepdf.PdfError:
        raise NotPdfError() from None

    with pdf:
        if not pdf.is_encrypted:
            raise NotEncryptedError()
        check_cancel(cancel)
        out = output_path(src, "암호해제", out_dir)
        try:
            pdf.save(out)  # encryption 인자를 주지 않으면 암호 없이 저장된다
        except PermissionError:
            raise FileLockedError() from None
    if progress:
        progress(1, 1)
    return out
