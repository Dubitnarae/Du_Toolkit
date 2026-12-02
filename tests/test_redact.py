"""가리기 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, ToolkitError
from pdf_toolkit.core.redact import redact_pdf

NONE = {"terms": [], "boxes": [], "pages": ""}


def _doc(path, rotation=0, pages=1):
    """보이는 화면 기준 (100,100)에 개인정보 줄, (100,200)에 남길 줄, (300,400)에 'BOXME'."""
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=595, height=842)
        page.set_rotation(rotation)
        for text, at in (("홍길동 010-1234-5678", (100, 100)), ("남길 내용 KEEP", (100, 200)), ("BOXME", (300, 400))):
            page.insert_text(pymupdf.Point(at) * page.derotation_matrix, text, fontname="korea", rotate=rotation)
    doc.save(path)
    doc.close()
    return path


def _text(path):
    with pymupdf.open(path) as doc:
        return [p.get_text() for p in doc]


def test_terms(tmp_path):
    src = _doc(tmp_path / "명단.pdf", pages=2)
    before = src.read_bytes()
    out, total, _ = redact_pdf(src, {**NONE, "terms": ["홍길동", "", " 010-1234-5678 ", "keep"]})
    assert out.name == "명단_가리기.pdf"
    assert total == 6  # 3개 검색어 × 2쪽 (영문은 대소문자 무시)
    for t in _text(out):
        assert "홍길동" not in t and "5678" not in t and "KEEP" not in t
        assert "남길 내용" in t and "BOXME" in t
    assert src.read_bytes() == before


@pytest.mark.parametrize("rotation", [0, 90, 270])
def test_box_rotated(tmp_path, rotation):
    src = _doc(tmp_path / "rot.pdf", rotation)
    with pymupdf.open(src) as doc:
        r = doc[0].rect
    box = (290 / r.width, 385 / r.height, 380 / r.width, 410 / r.height)  # 보이는 화면에서 BOXME 둘레
    out, total, _ = redact_pdf(src, {**NONE, "boxes": [box]})
    assert total == 1
    t = _text(out)[0]
    assert "BOXME" not in t and "KEEP" in t and "홍길동" in t


def test_image_pixels_removed(tmp_path):
    """상자 밑의 그림은 검은 상자 아래 남지 않고 픽셀이 실제로 바뀐다."""
    src = tmp_path / "사진.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=200, height=200)
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 100, 100), 0)
    pix.clear_with(200)
    page.insert_image(page.rect, pixmap=pix)
    doc.save(src)
    doc.close()
    out, _, _ = redact_pdf(src, {**NONE, "boxes": [(0.0, 0.0, 0.5, 0.5)]})
    with pymupdf.open(out) as doc:
        xref = doc[0].get_images()[0][0]
        img = pymupdf.Pixmap(doc, xref)
        assert img.pixel(10, 10) != (200, 200, 200)  # 가린 곳: 원래 픽셀이 없어짐
        assert img.pixel(90, 90) == (200, 200, 200)  # 나머지는 그대로


def test_leftover_warning(tmp_path):
    """쪽 밖(문서 정보·책갈피)에 남은 검색어는 알려 준다."""
    src = _doc(tmp_path / "남음.pdf")
    with pymupdf.open(src) as doc:
        doc.set_metadata({"title": "홍길동 인사기록"})
        doc.set_toc([[1, "KEEP 목차", 1]])
        doc.saveIncr()
    _, _, leftovers = redact_pdf(src, {**NONE, "terms": ["홍길동", "keep"]})
    assert leftovers == ["문서 정보", "책갈피"]
    _, _, leftovers = redact_pdf(src, {**NONE, "terms": ["BOXME"]})
    assert leftovers == []


def test_page_range(tmp_path):
    src = _doc(tmp_path / "범위.pdf", pages=3)
    out, total, _ = redact_pdf(src, {**NONE, "terms": ["홍길동"], "pages": "2"})
    assert total == 1
    assert ["홍길동" in t for t in _text(out)] == [True, False, True]


def test_errors(tmp_path, plain_pdf, aes_pdf):
    with pytest.raises(ToolkitError, match="검색어를 입력하거나"):
        redact_pdf(plain_pdf, {**NONE, "terms": [" ", ""]})
    with pytest.raises(ToolkitError, match="찾지 못했습니다"):
        redact_pdf(plain_pdf, {**NONE, "terms": ["없는말"]})
    assert not plain_pdf.with_name("plain_가리기.pdf").exists()  # 지울 곳이 없으면 저장 안 함
    with pytest.raises(EncryptedInputError):
        redact_pdf(aes_pdf, {**NONE, "terms": ["Page"]})


def test_window_drag_box(qtbot, tmp_path):
    """미리보기에서 끌어 그린 상자(가짜 마우스 이벤트)로 지운다. 검색어는 설정에 저장하지 않는다."""
    from PySide6.QtCore import QPoint, Qt

    from pdf_toolkit.gui.main_window import MainWindow, settings

    src = _doc(tmp_path / "끌기.pdf")
    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("가리기")
    panel = win.panel
    win.files.add_paths([src])
    qtbot.waitUntil(lambda: panel.preview.page_area() is not None, timeout=5000)
    assert panel.count.text() == "지울 곳: 없음"
    area = panel.preview.page_area()
    # 쪽 위 BOXME 둘레(290~380, 385~410pt)를 위젯 좌표로
    to_widget = lambda x, y: QPoint(area.left() + round(x / 595 * area.width()), area.top() + round(y / 842 * area.height()))
    qtbot.mousePress(panel.preview, Qt.MouseButton.LeftButton, pos=to_widget(285, 380))
    qtbot.mouseMove(panel.preview, to_widget(385, 415))
    qtbot.mouseRelease(panel.preview, Qt.MouseButton.LeftButton, pos=to_widget(385, 415))
    assert len(panel.boxes) == 1
    panel.terms.setPlainText("홍길동")
    qtbot.waitUntil(lambda: panel.count.text() == "지울 곳: 2곳 (1쪽)", timeout=5000)
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True and "2곳 지움" in win.log.toPlainText()
    t = _text(src.with_name("끌기_가리기.pdf"))[0]
    assert "BOXME" not in t and "홍길동" not in t and "KEEP" in t
    assert not any(k.startswith("redact") for k in settings().allKeys())
