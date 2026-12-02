"""분할: 범위 지정, N쪽마다, 한 쪽씩 나눠 '원본이름_분할' 폴더에 저장한다."""

from __future__ import annotations

import threading
from pathlib import Path

import pikepdf

from pdf_toolkit.core.common import (
    FileLockedError,
    PageRangeError,
    Progress,
    check_cancel,
    open_pdf,
    output_path,
    parse_page_ranges,
)

MODES = ("range", "every", "single")


def _groups(mode: str, value: str, page_count: int) -> list[list[int]]:
    """방식에 따라 0부터 센 쪽 번호 묶음을 만든다."""
    if mode == "range":
        return parse_page_ranges(value, page_count)
    if mode == "every":
        try:
            n = int(str(value).strip())
        except ValueError:
            raise PageRangeError("몇 쪽마다 나눌지 숫자로 넣으세요.") from None
        if n < 1:
            raise PageRangeError("1쪽 이상으로 넣으세요.")
        return [list(range(i, min(i + n, page_count))) for i in range(0, page_count, n)]
    return [[i] for i in range(page_count)]


def split_pdf(
    src: Path,
    mode: str = "single",
    value: str = "",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """나눈 파일을 '원본이름_분할' 폴더에 '원본이름_1-3쪽.pdf'처럼 저장하고 그 폴더를 돌려준다."""
    check_cancel(cancel)
    with open_pdf(src) as pdf:
        groups = _groups(mode, value, len(pdf.pages))
        folder = output_path(src, "분할", out_dir, suffix="")
        folder.mkdir(parents=True)
        for i, pages in enumerate(groups):
            check_cancel(cancel)
            first, last = pages[0] + 1, pages[-1] + 1
            label = f"{first}쪽" if first == last else f"{first}-{last}쪽"
            with pikepdf.new() as part:
                part.pages.extend(pdf.pages[p] for p in pages)
                try:
                    part.save(output_path(folder / src.name, label, folder))
                except PermissionError:
                    raise FileLockedError() from None
            if progress:
                progress(i + 1, len(groups))
    return folder
