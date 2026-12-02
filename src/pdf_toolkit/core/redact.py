"""가리기: 검색어와 지정한 상자 영역의 내용을 실제로 지운다(redaction).

검은 상자만 덮지 않고 apply_redactions()로 밑의 글자·그림 픽셀·선까지 지운다.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pymupdf

from pdf_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_doc, output_path
from pdf_toolkit.core.page_numbers import target_pages

# 상자는 보이는 쪽의 비율(0~1)로 받는다: (왼, 위, 오른, 아래). 크기가 다른 쪽에도 같은 자리에 들어간다
Box = tuple[float, float, float, float]


def clean_terms(terms: list[str]) -> list[str]:
    """빈 줄과 앞뒤 공백을 뺀 검색어."""
    return [t.strip() for t in terms if t.strip()]


def mark_page(page: pymupdf.Page, terms: list[str], boxes: list[Box]) -> int:
    """한 쪽에 가리기 표시를 붙이고 그 수를 돌려준다(아직 지우지는 않음). 검색은 영문 대소문자를 가리지 않는다."""
    count = 0
    for term in terms:
        for hit in page.search_for(term):  # 검색 결과는 회전 전 좌표라 그대로 쓴다
            page.add_redact_annot(hit, fill=(0, 0, 0))
            count += 1
    r = page.rect
    for x0, y0, x1, y1 in boxes:
        visible = pymupdf.Rect(x0 * r.width, y0 * r.height, x1 * r.width, y1 * r.height)
        page.add_redact_annot(visible * page.derotation_matrix, fill=(0, 0, 0))  # 상자는 보이는 화면 좌표라 바꾼다
        count += 1
    return count


def apply_page(page: pymupdf.Page) -> None:
    """붙인 표시대로 글자·그림 픽셀·선을 지우고 검게 칠한다."""
    page.apply_redactions(
        images=pymupdf.PDF_REDACT_IMAGE_PIXELS,  # 그림은 겹친 픽셀만 지움
        graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED,
    )


def redact_pdf(
    src: Path,
    opts: dict,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> tuple[Path, int, list[str]]:
    """가린 사본을 '원본이름_가리기.pdf'로 저장하고 (경로, 지운 곳 수, 검색어가 남은 쪽 밖의 자리)를 돌려준다.

    opts: terms(검색어 목록), boxes(Box 목록), pages(범위, 비면 전체). 지울 곳이 없으면 저장하지 않는다.
    """
    terms = clean_terms(opts["terms"])
    if not terms and not opts["boxes"]:
        raise ToolkitError("가릴 검색어를 입력하거나 미리보기에서 상자를 그리세요.")
    total = 0
    with open_doc(src) as doc:
        pages = target_pages(doc.page_count, opts.get("pages", ""))
        for nth, index in enumerate(pages):
            check_cancel(cancel)
            page = doc[index]
            found = mark_page(page, terms, opts["boxes"])
            if found:
                total += found
                apply_page(page)
            if progress:
                progress(nth + 1, len(pages))
        if total == 0:
            raise ToolkitError("가릴 곳을 찾지 못했습니다(검색어가 없음). 스캔 문서는 글자 검색이 안 되니 상자를 그리세요.")
        leftovers = find_leftovers(doc, terms)
        out = output_path(src, "가리기", out_dir)
        try:
            doc.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    return out, total, leftovers


def count_marks(doc: pymupdf.Document, opts: dict) -> tuple[int, int]:
    """미리보기용: (지울 곳 수, 해당 쪽 수). 문서는 고치지 않는다."""
    terms = clean_terms(opts["terms"])
    places = pages_hit = 0
    for index in target_pages(doc.page_count, opts.get("pages", "")):
        n = sum(len(doc[index].search_for(t)) for t in terms) + len(opts["boxes"])
        places += n
        pages_hit += 1 if n else 0
    return places, pages_hit


def find_leftovers(doc: pymupdf.Document, terms: list[str]) -> list[str]:
    """쪽 내용 밖에 검색어가 남은 자리(문서 정보·책갈피·주석·양식 칸). 이곳은 고치지 않고 알리기만 한다."""
    if not terms:
        return []
    places: dict[str, list[str]] = {
        "문서 정보": [str(v) for v in (doc.metadata or {}).values() if v],
        "책갈피": [entry[1] for entry in doc.get_toc()],
        "주석": [],
        "양식 칸": [],
    }
    for page in doc:
        places["주석"] += [a.info.get("content", "") + a.info.get("title", "") for a in page.annots()]
        places["양식 칸"] += [str(w.field_value or "") for w in page.widgets()]
    found = []
    for where, texts in places.items():
        joined = "\n".join(texts).casefold()
        if any(t.casefold() in joined for t in terms):
            found.append(where)
    return found
