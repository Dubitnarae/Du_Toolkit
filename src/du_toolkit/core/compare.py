"""PDF 두 개 비교: 낱말 단위로 차이를 찾아, 옛 쪽(빠진 글자 빨강)과 새 쪽(새 글자 초록)을 나란히 놓은 PDF를 만든다."""

from __future__ import annotations

import difflib
import threading
from pathlib import Path

import pymupdf

from du_toolkit.core.common import Progress, ToolkitError, check_cancel, open_doc, output_path

RED = (1, 0.25, 0.25)
GREEN = (0.1, 0.8, 0.3)
HEADER = 28  # 위쪽 파일 이름 띠 높이(pt)


def _words(doc: pymupdf.Document) -> list[tuple[int, pymupdf.Rect, str]]:
    """문서 전체 낱말을 읽는 순서대로 (쪽 번호, 자리, 글자) 목록으로."""
    out = []
    for page in doc:
        for x0, y0, x1, y1, word, *_ in page.get_text("words", sort=True):
            out.append((page.number, pymupdf.Rect(x0, y0, x1, y1), word))
    return out


def _mark(doc: pymupdf.Document, words: list, idx: range, color: tuple) -> None:
    """고른 낱말 자리에 반투명 색 상자를 쪽 내용으로 그린다(나란히 붙일 때 주석은 사라지므로)."""
    for i in idx:
        pno, rect, _ = words[i]
        page = doc[pno]
        page.draw_rect(rect * page.derotation_matrix, color=None, fill=color, fill_opacity=0.35, overlay=True)


def compare_pdfs(
    srcs: list[Path],
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> tuple[Path, int]:
    """목록의 첫 파일을 옛 판, 둘째를 새 판으로 비교해 '새파일_비교.pdf'와 바뀐 곳 수를 돌려준다."""
    if len(srcs) != 2:
        raise ToolkitError("비교할 PDF를 딱 2개 넣으세요(위가 옛 판, 아래가 새 판).")
    old_path, new_path = srcs
    check_cancel(cancel)
    old, new = open_doc(old_path), open_doc(new_path)
    try:
        wa, wb = _words(old), _words(new)
        for doc, words, path in ((old, wa, old_path), (new, wb, new_path)):
            if not words:
                raise ToolkitError(f"글자가 없는(스캔) PDF라 비교할 수 없습니다. 먼저 OCR을 하세요: {path.name}")
        if progress:
            progress(1, 3)
        # shortcut: 낱말 수의 제곱만큼 걸릴 수 있음(수백 쪽 문서는 느림), 그런 말이 나오면 쪽별로 나눠 비교
        matcher = difflib.SequenceMatcher(None, [w[2] for w in wa], [w[2] for w in wb], autojunk=False)
        changes = 0
        for tag, a0, a1, b0, b1 in matcher.get_opcodes():
            if tag == "equal":
                continue
            changes += 1
            _mark(old, wa, range(a0, a1), RED)
            _mark(new, wb, range(b0, b1), GREEN)
        check_cancel(cancel)
        if progress:
            progress(2, 3)

        out_doc = pymupdf.open()
        font = pymupdf.Font("korea")
        for i in range(max(old.page_count, new.page_count)):
            check_cancel(cancel)
            left = old[i].rect if i < old.page_count else new[i].rect
            right = new[i].rect if i < new.page_count else old[i].rect
            page = out_doc.new_page(width=left.width + right.width, height=max(left.height, right.height) + HEADER)
            for x, doc, label in ((0, old, f"옛 판: {old_path.name}"), (left.width, new, f"새 판: {new_path.name}")):
                tw = pymupdf.TextWriter(page.rect)
                tw.append((x + 8, HEADER - 9), f"{label}  ({i + 1}쪽)", font=font, fontsize=10)
                tw.write_text(page)
                if i < doc.page_count:
                    r = doc[i].rect
                    page.show_pdf_page(pymupdf.Rect(x, HEADER, x + r.width, HEADER + r.height), doc, i)
                else:
                    page.insert_textbox(pymupdf.Rect(x + 20, HEADER + 20, x + left.width - 20, HEADER + 80),
                                        "(이 판에는 없는 쪽)", fontname="korea", fontsize=12)
            page.draw_line((left.width, 0), (left.width, page.rect.height), color=(0.5, 0.5, 0.5), width=1)
        out_doc.subset_fonts()
        out = output_path(new_path, "비교", out_dir)
        out_doc.save(out, garbage=3, deflate=True)
        out_doc.close()
        if progress:
            progress(3, 3)
        return out, changes
    finally:
        old.close()
        new.close()
