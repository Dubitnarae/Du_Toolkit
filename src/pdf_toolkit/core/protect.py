"""암호 설정: 열기 암호(필수)와 권한 암호(선택)를 AES-256으로 건다."""

from __future__ import annotations

import threading
from pathlib import Path

import pikepdf

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_pdf, output_path


def protect_pdf(
    src: Path,
    open_password: str,
    owner_password: str = "",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """AES-256 암호를 건 사본을 '원본이름_암호설정.pdf'로 저장한다. 권한 암호가 비면 열기 암호를 쓴다."""
    if not open_password:
        raise ToolkitError("열기 암호를 입력하세요.")
    check_cancel(cancel)
    with open_pdf(src) as pdf:  # 열기 암호가 걸린 입력은 여기서 안내하고 멈춘다
        out = output_path(src, "암호설정", out_dir)
        enc = pikepdf.Encryption(user=open_password, owner=owner_password or open_password, R=6)
        try:
            pdf.save(out, encryption=enc)
        except PermissionError:
            raise FileLockedError() from None
    if progress:
        progress(1, 1)
    return out
