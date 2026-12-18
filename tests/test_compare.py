"""PDF 두 개 비교."""

from __future__ import annotations

import pymupdf
import pytest

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.compare import compare_pdfs


def _pdf(path, pages: list[str]) -> None:
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_text((72, 72), text, fontname="korea", fontsize=14)
    doc.save(path)
    doc.close()


def _color_near(page: pymupdf.Page, word: str, rgb: tuple) -> bool:
    """낱말 자리 가운데 색이 그 색 쪽으로 물들었는지."""
    rect = page.search_for(word)[0]
    pix = page.get_pixmap(dpi=72, clip=rect)
    r, g, b = pix.pixel(pix.width // 2, pix.height - 2)[:3]
    return (r > g + 40) if rgb == "red" else (g > r + 40)


def test_marks_changes_side_by_side(tmp_path):
    old, new = tmp_path / "계약서 v1.pdf", tmp_path / "계약서 v2.pdf"
    _pdf(old, ["금액은 100만원 이다", "둘째 쪽 그대로"])
    _pdf(new, ["금액은 120만원 이다", "둘째 쪽 그대로", "추가 조항"])
    out, n = compare_pdfs([old, new])
    assert out == tmp_path / "계약서 v2_비교.pdf" and n == 2
    with pymupdf.open(out) as doc:
        assert doc.page_count == 3
        page = doc[0]
        assert page.rect.width == pytest.approx(2 * 595, abs=1)
        assert "옛 판: 계약서 v1.pdf" in page.get_text() and "새 판: 계약서 v2.pdf" in page.get_text()
        assert _color_near(page, "100만원", "red") and _color_near(page, "120만원", "green")
        assert not _color_near(page, "금액은", "red")
        assert "이 판에는 없는 쪽" in doc[2].get_text()


def test_same_text(tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    _pdf(a, ["같은 글"])
    _pdf(b, ["같은 글"])
    assert compare_pdfs([a, b])[1] == 0


def test_needs_two_and_text(tmp_path, plain_pdf):
    with pytest.raises(ToolkitError, match="딱 2개"):
        compare_pdfs([plain_pdf])
    scan = tmp_path / "scan.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(scan)
    with pytest.raises(ToolkitError, match="OCR"):
        compare_pdfs([plain_pdf, scan])
