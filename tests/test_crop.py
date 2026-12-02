"""자르기 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, ToolkitError
from pdf_toolkit.core.crop import crop_pdf
from pdf_toolkit.core.page_numbers import MM

ZERO = {"top": 0, "bottom": 0, "left": 0, "right": 0, "pages": ""}


def _marked_pdf(path, rotation=0, precrop=None):
    """왼쪽 위에 'KEEP', 왼쪽 가장자리에 'EDGE'(보이는 화면 기준)가 있는 A4 한 쪽."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    if precrop:
        page.set_cropbox(precrop)
    page.set_rotation(rotation)
    for text, at in (("EDGE", (5 * MM, 400)), ("KEEP", (100, 100))):
        page.insert_text(pymupdf.Point(at) * page.derotation_matrix, text, rotate=page.rotation)
    doc.save(path)
    doc.close()
    return path


def _visible_words(page):
    """잘린 쪽에서 보이는 단어(쪽 상자 안에 있는 것)."""
    return {w[4] for w in page.get_text("words")}  # 기본값이 쪽 상자 안만 뽑는다(단어 좌표는 회전 전 기준)


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_crop_left(tmp_path, rotation):
    src = _marked_pdf(tmp_path / f"회전{rotation}.pdf", rotation)
    with pymupdf.open(src) as doc:
        w, h = doc[0].rect.width, doc[0].rect.height
    out = crop_pdf(src, {**ZERO, "left": 20, "top": 5})
    with pymupdf.open(out) as doc:
        page = doc[0]
        assert page.rect.width == pytest.approx(w - 20 * MM, abs=0.5)
        assert page.rect.height == pytest.approx(h - 5 * MM, abs=0.5)
        assert page.rotation == rotation
        assert _visible_words(page) == {"KEEP"}  # 왼쪽 가장자리 글자만 잘려 나감


def test_already_cropped(tmp_path):
    src = _marked_pdf(tmp_path / "잘린.pdf", 90, precrop=pymupdf.Rect(20, 10, 580, 830))
    with pymupdf.open(src) as doc:
        before = doc[0].rect
    out = crop_pdf(src, {**ZERO, "right": 10})
    with pymupdf.open(out) as doc:
        assert doc[0].rect.width == pytest.approx(before.width - 10 * MM, abs=0.5)
        assert doc[0].rect.height == pytest.approx(before.height, abs=0.5)
        assert "KEEP" in _visible_words(doc[0])


def test_page_range(plain_pdf):
    before = plain_pdf.read_bytes()
    out = crop_pdf(plain_pdf, {**ZERO, "bottom": 50, "pages": "2-"})
    assert out.name == "plain_자르기.pdf"
    with pymupdf.open(out) as doc:
        heights = [round(p.rect.height) for p in doc]
    assert heights[0] == 842 and heights[1] == heights[2] == round(842 - 50 * MM)
    assert plain_pdf.read_bytes() == before


def test_errors(plain_pdf, aes_pdf):
    with pytest.raises(ToolkitError, match="여백을 입력"):
        crop_pdf(plain_pdf, ZERO)
    with pytest.raises(ToolkitError, match="1쪽: 잘라 낼 여백이 너무 큽니다"):
        crop_pdf(plain_pdf, {**ZERO, "left": 150, "right": 150})
    with pytest.raises(EncryptedInputError):
        crop_pdf(aes_pdf, {**ZERO, "top": 10})


def test_window_preview(qtbot, plain_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("자르기")
    for w in win.panel.margins.values():
        w.setValue(10)
    win.files.add_paths([plain_pdf])
    preview = win.panel.preview
    qtbot.waitUntil(lambda: preview.pixmap() is not None and not preview.pixmap().isNull(), timeout=5000)
    win.panel.margins["left"].setValue(300)
    qtbot.waitUntil(lambda: "너무 큽니다" in preview.text(), timeout=5000)
    win.panel.margins["left"].setValue(10)
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
