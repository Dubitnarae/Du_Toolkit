"""병합: 여러 PDF를 목록 순서대로 한 파일로 합친다."""

from __future__ import annotations

import threading
from pathlib import Path

import pikepdf

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_pdf, output_path


def merge_pdfs(
    srcs: list[Path],
    name: str = "",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """목록 순서대로 합쳐 저장하고 경로를 돌려준다. 이름을 비우면 '첫파일이름_병합.pdf'."""
    if len(srcs) < 2:
        raise ToolkitError("병합할 PDF를 2개 이상 넣으세요.")
    name = name.strip().removesuffix(".pdf").removesuffix(".PDF")
    if any(c in name for c in r'\/:*?"<>|'):
        raise ToolkitError(r'파일 이름에 \ / : * ? " < > | 는 쓸 수 없습니다.')
    folder = out_dir if out_dir is not None else srcs[0].parent
    out = output_path(folder / name, "", folder) if name else output_path(srcs[0], "병합", out_dir)

    merged = pikepdf.new()
    opened: list[pikepdf.Pdf] = []  # 저장이 끝날 때까지 원본을 열어 둬야 한다
    try:
        for i, src in enumerate(srcs):
            check_cancel(cancel)
            pdf = open_pdf(src)
            opened.append(pdf)
            merged.pages.extend(pdf.pages)
            if progress:
                progress(i + 1, len(srcs) + 1)
        check_cancel(cancel)
        try:
            merged.save(out)
        except PermissionError:
            raise FileLockedError() from None
    finally:
        merged.close()
        for pdf in opened:
            pdf.close()
    if progress:
        progress(1, 1)
    return out
