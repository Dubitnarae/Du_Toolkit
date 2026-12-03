"""OCR: 스캔 쪽만 인식, 회전 쪽 위치, 글자 있는 쪽 건너뛰기."""

import pymupdf
import pytest

from pdf_toolkit.core.ocr import NothingToOcrError, ocr_pdf


def _scan(path, rotation=0):
    """글자를 그림으로만 가진 '스캔' PDF 한 쪽 + 글자가 있는 쪽 하나."""
    src = pymupdf.open()
    p = src.new_page()
    p.insert_text((72, 100), "견적서 합계 금액", fontname="korea", fontsize=20)
    p.insert_text((72, 300), "Invoice No. 2026-117", fontsize=16)
    pix = p.get_pixmap(dpi=150)
    doc = pymupdf.open()
    if rotation:  # 옆으로 누운 스캔을 쪽 회전으로 바로 세운 경우
        sp = doc.new_page(width=p.rect.height, height=p.rect.width)
        sp.insert_image(sp.rect, pixmap=pix, rotate=rotation)
        sp.set_rotation(rotation)
    else:
        sp = doc.new_page()
        sp.insert_image(sp.rect, pixmap=pix)
    doc.new_page().insert_text((72, 72), "Already text")
    doc.save(path)
    return path


@pytest.mark.parametrize("rotation", [0, 90])
def test_ocr_scanned_page(tmp_path, rotation):
    src = _scan(tmp_path / "스캔 문서.pdf", rotation)
    out, pages = ocr_pdf(src)
    assert out.name == "스캔 문서_OCR.pdf" and pages == 1
    with pymupdf.open(out) as d:
        text = d[0].get_text()
        assert "견적서" in text and "Invoice" in text
        hit = d[0].search_for("Invoice")[0]  # 보이는 자리(왼쪽 위 72, 288 부근)에 있어야 한다
        assert abs(hit.x0 - 72) < 10 and abs(hit.y1 - 300) < 15
        assert d[1].get_text().strip() == "Already text"  # 글자 있는 쪽은 그대로


def test_ocr_nothing_to_do(plain_pdf):
    with pytest.raises(NothingToOcrError):
        ocr_pdf(plain_pdf)
