"""서명·도장: 이미지(투명 배경 유지)를 쪽의 9곳 중 한 곳에 정한 너비(mm)로 넣는다."""

from __future__ import annotations

import threading
from pathlib import Path

import pymupdf

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_doc, output_path
from pdf_toolkit.core.page_numbers import MM, target_pages
from pdf_toolkit.core.watermark import make_stamp

POSITIONS = (
    "오른쪽 아래", "가운데 아래", "왼쪽 아래",
    "오른쪽 가운데", "가운데", "왼쪽 가운데",
    "오른쪽 위", "가운데 위", "왼쪽 위",
)  # fmt: skip
WHICH = ("첫 쪽", "끝 쪽", "전체", "범위 지정")


def stamp_pages(page_count: int, which: str, ranges: str = "") -> list[int]:
    """넣을 쪽(0부터)."""
    if which == "첫 쪽":
        return [0]
    if which == "끝 쪽":
        return [page_count - 1]
    if which == "전체":
        return list(range(page_count))
    if not ranges.strip():
        raise ToolkitError("넣을 쪽 범위를 입력하세요. 예: 1,3-")
    return target_pages(page_count, ranges)


def place_image(page: pymupdf.Page, image: pymupdf.Document, opts: dict) -> None:
    """보이는 화면 기준 position 자리에, 가장자리에서 margin(mm) 띄워 width(mm) 너비로 찍는다."""
    r = page.rect
    src = image[0].rect
    w = opts["width"] * MM
    h = w * src.height / src.width
    m = opts["margin"] * MM
    pos = opts["position"]
    x = m if "왼쪽" in pos else r.width - m - w if "오른쪽" in pos else (r.width - w) / 2
    y = m if "위" in pos else r.height - m - h if "아래" in pos else (r.height - h) / 2
    box = pymupdf.Rect(x, y, x + w, y + h)
    # 회전된 쪽: 자리는 회전 전 좌표로, 각도는 쪽 회전만큼(워터마크와 같은 방식)
    page.show_pdf_page(box * page.derotation_matrix, image, 0, rotate=page.rotation)


def add_stamp(
    src: Path,
    opts: dict,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """서명·도장을 넣은 사본을 '원본이름_서명.pdf'로 저장한다.

    opts: image(경로), position(POSITIONS), width(mm), margin(mm), which(WHICH), pages(범위 지정일 때).
    """
    if opts["position"] not in POSITIONS or opts["which"] not in WHICH:
        raise ToolkitError("서명 위치나 넣을 쪽이 잘못됐습니다.")
    with make_stamp({"kind": "이미지", "image": opts["image"], "opacity": 100}) as image, open_doc(src) as doc:
        pages = stamp_pages(doc.page_count, opts["which"], opts.get("pages", ""))
        for nth, index in enumerate(pages):
            check_cancel(cancel)
            place_image(doc[index], image, opts)
            if progress:
                progress(nth + 1, len(pages))
        out = output_path(src, "서명", out_dir)
        try:
            doc.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    return out
