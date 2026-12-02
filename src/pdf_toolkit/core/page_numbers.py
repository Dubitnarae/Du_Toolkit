"""쪽 번호: 고른 쪽의 위·아래 여백에 '1', '- 1 -', '1 / 10' 형식으로 번호를 넣는다."""

from __future__ import annotations

import threading
from pathlib import Path

import pymupdf

from pdf_toolkit.core.common import (
    FileLockedError,
    Progress,
    ToolkitError,
    check_cancel,
    open_doc,
    output_path,
    parse_page_ranges,
)

POSITIONS = ("아래 가운데", "아래 오른쪽", "아래 왼쪽", "위 가운데", "위 오른쪽", "위 왼쪽")
FORMATS = {"1": "{n}", "- 1 -": "- {n} -", "1 / 10": "{n} / {total}"}
MM = 72 / 25.4
FONT = "helv"  # 숫자와 기호만 넣으므로 PDF 기본 글꼴로 충분


def target_pages(page_count: int, ranges: str) -> list[int]:
    """적용할 쪽(0부터)을 순서대로. 범위가 비면 전체."""
    if not ranges.strip():
        return list(range(page_count))
    return sorted({i for group in parse_page_ranges(ranges, page_count) for i in group})


def place_text(page: pymupdf.Page, text: str, position: str, size: float, margin_mm: float) -> None:
    """보이는 화면 기준 위치에 글자를 넣는다. 회전된 쪽에서도 바로 선 글자로 들어간다."""
    vert, horiz = position.split()
    r = page.rect  # 회전이 반영된 보이는 크기
    width = pymupdf.get_text_length(text, fontname=FONT, fontsize=size)
    m = margin_mm * MM
    x = {"왼쪽": m, "가운데": (r.width - width) / 2, "오른쪽": r.width - m - width}[horiz]
    y = m + size * 0.8 if vert == "위" else r.height - m  # 글자 기준선
    page.insert_text(pymupdf.Point(x, y) * page.derotation_matrix, text, fontname=FONT, fontsize=size, rotate=page.rotation)


def number_page(doc: pymupdf.Document, index: int, nth: int, count: int, opts: dict) -> None:
    """index 쪽에 nth번째(0부터) 번호를 넣는다. count는 번호를 넣는 전체 쪽 수. 미리보기도 이 함수를 쓴다."""
    n = opts["start"] + nth
    text = FORMATS[opts["format"]].format(n=n, total=opts["start"] + count - 1)
    place_text(doc[index], text, opts["position"], opts["size"], opts["margin"])


def add_page_numbers(
    src: Path,
    opts: dict,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """쪽 번호를 넣은 사본을 '원본이름_쪽번호.pdf'로 저장한다.

    opts: position(POSITIONS), format(FORMATS 키), start(첫 번호), size(pt), margin(mm), pages(범위, 비면 전체).
    번호는 고른 쪽에 차례로 매긴다(예: 범위 '2-'에 시작 1이면 2쪽이 1).
    """
    if opts["position"] not in POSITIONS or opts["format"] not in FORMATS:
        raise ToolkitError("쪽 번호 위치나 형식이 잘못됐습니다.")
    with open_doc(src) as doc:
        pages = target_pages(doc.page_count, opts.get("pages", ""))
        for nth, index in enumerate(pages):
            check_cancel(cancel)
            number_page(doc, index, nth, len(pages), opts)
            if progress:
                progress(nth + 1, len(pages))
        out = output_path(src, "쪽번호", out_dir)
        try:
            doc.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    return out
