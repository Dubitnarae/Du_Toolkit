"""OCR: 글자가 없는(스캔) 쪽을 인식해 보이지 않는 글자 층을 덮는다. 원본 쪽 모양은 그대로다.

PyMuPDF 안의 Tesseract 엔진을 쓰고, 언어 데이터(tessdata_fast kor·eng, Apache-2.0)는 프로그램에 들어 있다.
"""

from __future__ import annotations

import threading
from pathlib import Path

import pymupdf

from du_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, open_doc, output_path

TESSDATA = Path(__file__).resolve().parents[1] / "tessdata"
LANGUAGE = "kor+eng"
DPI = 300


class NothingToOcrError(ToolkitError):
    """모든 쪽에 이미 글자가 있음."""


def _add_invisible_text(page: pymupdf.Page, words: list, font: pymupdf.Font) -> None:
    """인식한 낱말을 그 자리에 보이지 않게(render_mode=3) 쓴다. 검색·복사·가리기가 되게."""
    tw = pymupdf.TextWriter(page.rect)
    for x0, y0, x1, y1, word, *_ in words:
        r = pymupdf.Rect(x0, y0, x1, y1) * page.rotation_matrix  # OCR 좌표는 회전 전 기준, TextWriter는 보이는 쪽 기준
        unit = font.text_length(word, 1)
        if unit <= 0 or r.is_empty:
            continue
        size = min(r.width / unit, r.height * 1.5)  # 낱말 폭에 맞추되 너무 커지지 않게
        tw.append((r.x0, r.y1 - r.height * 0.15), word, font=font, fontsize=size)
    tw.write_text(page, render_mode=3)


def ocr_pdf(
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> tuple[Path, int]:
    """'원본이름_OCR.pdf'로 저장하고 (결과 경로, 인식한 쪽 수)를 돌려준다. 글자 있는 쪽은 건너뛴다."""
    check_cancel(cancel)
    out = output_path(src, "OCR", out_dir)
    doc = open_doc(src)
    try:
        todo = [p.number for p in doc if not p.get_text().strip()]
        if not todo:
            raise NothingToOcrError("모든 쪽에 이미 글자가 있어 OCR할 쪽이 없습니다.")
        font = pymupdf.Font("korea")
        if progress:
            progress(0, len(todo))  # 첫 쪽이 끝나기 전에도 몇 쪽 할지 보이게
        for i, pno in enumerate(todo):
            check_cancel(cancel)
            page = doc[pno]
            tp = page.get_textpage_ocr(language=LANGUAGE, dpi=DPI, full=True, tessdata=str(TESSDATA))
            _add_invisible_text(page, page.get_text("words", textpage=tp), font)
            if progress:
                progress(i + 1, len(todo))
        check_cancel(cancel)
        doc.subset_fonts()
        try:
            doc.save(out, garbage=3, deflate=True)
        except PermissionError:
            raise FileLockedError() from None
    finally:
        doc.close()
    return out, len(todo)
