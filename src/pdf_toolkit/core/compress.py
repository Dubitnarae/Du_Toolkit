"""압축: 이미지 해상도와 JPEG 품질을 낮추고 안 쓰는 객체를 정리해 저장한다."""

from __future__ import annotations

import os
import threading
from pathlib import Path

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_doc, output_path

# 강도: (목표 해상도 dpi, JPEG 품질)
PRESETS: dict[str, tuple[int, int]] = {"강": (100, 50), "중": (150, 70), "약": (200, 85)}


class NotSmallerError(ToolkitError):
    """압축해도 줄어들지 않아 저장하지 않음."""


def size_text(n: int) -> str:
    """바이트 수를 '1.2MB'처럼 읽기 쉽게."""
    return f"{n / 1024 / 1024:.1f}MB" if n >= 1024 * 1024 else f"{n / 1024:.0f}KB"


def compress_pdf(
    src: Path,
    preset: str = "중",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """'원본이름_압축.pdf'로 저장한다. 원본보다 작지 않으면 저장하지 않고 NotSmallerError를 올린다."""
    dpi, quality = PRESETS[preset]
    check_cancel(cancel)
    out = output_path(src, "압축", out_dir)
    tmp = out.with_name(out.name + ".tmp")
    doc = open_doc(src)
    try:
        doc.rewrite_images(dpi_threshold=int(dpi * 1.3), dpi_target=dpi, quality=quality)
        check_cancel(cancel)
        try:
            doc.save(tmp, garbage=4, deflate=True, clean=True)
        except PermissionError:
            raise FileLockedError() from None
    finally:
        doc.close()
    try:
        before, after = src.stat().st_size, tmp.stat().st_size
        if after >= before:
            raise NotSmallerError(f"줄어들지 않아 저장하지 않았습니다 ({size_text(before)} → {size_text(after)}).")
        check_cancel(cancel)
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)
    if progress:
        progress(1, 1)
    return out
