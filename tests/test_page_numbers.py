"""쪽 번호 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, NotPdfError, PageRangeError
from pdf_toolkit.core.page_numbers import add_page_numbers, target_pages
from .conftest import make_pdf

OPTS = {"position": "아래 가운데", "format": "1", "start": 1, "size": 10, "margin": 10, "pages": ""}


def _texts(path):
    with pymupdf.open(path) as doc:
        return [p.get_text() for p in doc]


def test_numbers_all(plain_pdf):
    before = plain_pdf.read_bytes()
    out = add_page_numbers(plain_pdf, {**OPTS, "format": "1 / 10"})
    assert out.name == "plain_쪽번호.pdf"
    texts = _texts(out)
    for i, t in enumerate(texts):
        assert f"{i + 1} / 3" in t and f"Page {i + 1}" in t
    assert plain_pdf.read_bytes() == before


def test_skip_cover(tmp_path):
    src = make_pdf(tmp_path / "보고서.pdf", 4)
    out = add_page_numbers(src, {**OPTS, "format": "- 1 -", "pages": "2-"})
    texts = _texts(out)
    assert "- " not in texts[0]
    assert "- 1 -" in texts[1] and "- 3 -" in texts[3]


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("position", ["아래 가운데", "위 오른쪽"])
def test_rotated_page_position(tmp_path, rotation, position):
    """회전된 쪽에서도 보이는 화면 기준 자리에, 바로 선 글자로 들어간다."""
    src = tmp_path / "rot.pdf"
    doc = pymupdf.open()
    doc.new_page(width=595, height=842).set_rotation(rotation)
    doc.save(src)
    doc.close()
    out = add_page_numbers(src, {**OPTS, "position": position, "start": 7})
    with pymupdf.open(out) as doc:
        page = doc[0]
        line = page.get_text("dict")["blocks"][0]["lines"][0]
        box = pymupdf.Rect(line["bbox"]) * page.rotation_matrix  # 보이는 화면 좌표로
        visible_dir = pymupdf.Point(line["dir"]) * pymupdf.Matrix(rotation)
        r = page.rect
    assert visible_dir.x == pytest.approx(1) and visible_dir.y == pytest.approx(0, abs=1e-6)
    if position == "아래 가운데":
        assert box.y0 > r.height * 0.9 and abs((box.x0 + box.x1) / 2 - r.width / 2) < 5
    else:
        assert box.y1 < r.height * 0.1 and box.x1 > r.width * 0.9


def test_target_pages():
    assert target_pages(5, "") == [0, 1, 2, 3, 4]
    assert target_pages(5, "4-,1,2") == [0, 1, 3, 4]
    with pytest.raises(PageRangeError):
        target_pages(5, "9")


def test_errors(aes_pdf, fake_pdf):
    with pytest.raises(EncryptedInputError):
        add_page_numbers(aes_pdf, OPTS)
    with pytest.raises(NotPdfError):
        add_page_numbers(fake_pdf, OPTS)


def test_window_preview(qtbot, plain_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("쪽 번호")
    win.files.add_paths([plain_pdf])
    preview = win.panel.preview
    qtbot.waitUntil(lambda: preview.pixmap() is not None and not preview.pixmap().isNull(), timeout=5000)
    win.panel.pages.setText("9")  # 없는 쪽이면 미리보기 자리에 이유를 보여 준다
    qtbot.waitUntil(lambda: "9쪽은 없습니다" in preview.text(), timeout=5000)
    win.panel.pages.setText("2-")
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
    assert "1" in _texts(plain_pdf.with_name("plain_쪽번호.pdf"))[1]
