"""자르기: 보이는 쪽의 위·아래·왼쪽·오른쪽 여백(mm)을 잘라 낸다(쪽 상자 CropBox를 줄임).

잘린 부분은 화면과 인쇄에서 안 보일 뿐 파일 안에 남는다. 내용을 지우려면 '가리기'를 쓴다.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pymupdf

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_doc, output_path
from pdf_toolkit.core.page_numbers import MM, target_pages

MIN_SIZE = 10 * MM  # 잘라 낸 뒤 남아야 하는 최소 가로·세로


def keep_rect(page: pymupdf.Page, opts: dict) -> pymupdf.Rect:
    """남길 영역(보이는 화면 좌표). 너무 많이 자르면 오류."""
    r = page.rect
    keep = pymupdf.Rect(opts["left"] * MM, opts["top"] * MM, r.width - opts["right"] * MM, r.height - opts["bottom"] * MM)
    if keep.width < MIN_SIZE or keep.height < MIN_SIZE:
        raise ToolkitError(
            f"잘라 낼 여백이 너무 큽니다(쪽 크기 {r.width / MM:.0f}×{r.height / MM:.0f}mm). 남는 부분이 10mm보다 커야 합니다."
        )
    return keep


def crop_page(page: pymupdf.Page, opts: dict) -> None:
    """한 쪽을 자른다. 회전된 쪽·이미 잘린 쪽도 보이는 화면 기준 여백으로 자른다."""
    keep = keep_rect(page, opts) * page.derotation_matrix  # 회전 전 좌표로
    origin = page.cropbox.tl  # page 좌표는 지금 쪽 상자 기준이라 옮겨 준다(실험으로 확인)
    page.set_cropbox((keep + (origin.x, origin.y, origin.x, origin.y)).normalize())


def crop_pdf(
    src: Path,
    opts: dict,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """여백을 잘라 낸 사본을 '원본이름_자르기.pdf'로 저장한다.

    opts: top, bottom, left, right(mm), pages(범위, 비면 전체).
    """
    if not any(opts[k] for k in ("top", "bottom", "left", "right")):
        raise ToolkitError("잘라 낼 여백을 입력하세요.")
    with open_doc(src) as doc:
        pages = target_pages(doc.page_count, opts.get("pages", ""))
        for nth, index in enumerate(pages):
            check_cancel(cancel)
            try:
                crop_page(doc[index], opts)
            except ToolkitError as e:
                raise ToolkitError(f"{index + 1}쪽: {e}") from None
            if progress:
                progress(nth + 1, len(pages))
        out = output_path(src, "자르기", out_dir)
        try:
            doc.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    return out
