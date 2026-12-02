"""쪽 정리: 원본 쪽을 지정한 순서·회전으로 골라 새 파일로 저장한다(뺀 쪽은 삭제, 일부만 고르면 추출)."""

from __future__ import annotations

import threading
from pathlib import Path

import pikepdf

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_pdf, output_path


def organize_pages(
    src: Path,
    pages: list[tuple[int, int]],
    task: str = "쪽정리",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """pages = [(0부터 센 원래 쪽 번호, 더할 회전 각도)] 순서대로 '원본이름_<task>.pdf'를 만든다."""
    if not pages:
        raise ToolkitError("저장할 쪽이 없습니다. 쪽을 하나 이상 남기세요.")
    if len({i for i, _ in pages}) != len(pages):  # 같은 쪽을 두 번 넣으면 한 객체를 같이 써서 회전이 겹친다
        raise ToolkitError("같은 쪽이 두 번 들어 있습니다.")
    with open_pdf(src) as pdf:
        count = len(pdf.pages)
        new = pikepdf.new()
        for i, (idx, rot) in enumerate(pages):
            check_cancel(cancel)
            if not 0 <= idx < count or rot % 90:
                raise ToolkitError(f"잘못된 쪽 정보입니다: {idx + 1}쪽, {rot}도 (전체 {count}쪽).")
            new.pages.append(pdf.pages[idx])
            if rot % 360:
                new.pages[-1].rotate(rot % 360, relative=True)
            if progress:
                progress(i + 1, len(pages) + 1)
        check_cancel(cancel)
        out = output_path(src, task, out_dir)
        try:
            new.save(out)
        except PermissionError:
            raise FileLockedError() from None
    if progress:
        progress(1, 1)
    return out
