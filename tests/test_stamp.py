"""서명·도장 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, ToolkitError
from pdf_toolkit.core.page_numbers import MM
from pdf_toolkit.core.stamp import add_stamp, stamp_pages

from .conftest import make_pdf


@pytest.fixture
def seal_png(tmp_path):
    """가운데만 빨간 원, 나머지는 투명한 도장 그림(100×100)."""
    path = tmp_path / "도장.png"
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 100, 100), 1)
    pix.set_alpha(bytes(100 * 100))  # 완전 투명(clear_with는 알파를 255로 채워서 쓰지 않음)
    for y in range(100):
        for x in range(100):
            if (x - 50) ** 2 + (y - 50) ** 2 < 30**2:
                pix.set_pixel(x, y, (220, 0, 0, 255))
    pix.save(path)
    return path


def _opts(image, **kw):
    return {"image": str(image), "position": "오른쪽 아래", "width": 30, "margin": 15, "which": "첫 쪽", "pages": "", **kw}


def _ink(page, dpi=36):
    """빨간 점이 찍힌 영역(보이는 화면 좌표, pt)."""
    pix = page.get_pixmap(dpi=dpi)
    pts = [(x, y) for y in range(pix.height) for x in range(pix.width) if pix.pixel(x, y)[0] > 150 and pix.pixel(x, y)[1] < 100]
    if not pts:
        return None
    s = 72 / dpi
    return pymupdf.Rect(min(p[0] for p in pts) * s, min(p[1] for p in pts) * s, max(p[0] for p in pts) * s, max(p[1] for p in pts) * s)


def test_stamp_first_page(plain_pdf, seal_png):
    before = plain_pdf.read_bytes()
    out = add_stamp(plain_pdf, _opts(seal_png))
    assert out.name == "plain_서명.pdf"
    with pymupdf.open(out) as doc:
        ink = _ink(doc[0])
        r = doc[0].rect
        assert _ink(doc[1]) is None and _ink(doc[2]) is None
        assert "Page 1" in doc[0].get_text()  # 본문을 가리지 않고 위에 얹음
        # 원 지름 = 너비 30mm의 60%, 원의 중심 = 그림 상자의 가운데
        assert ink.width == pytest.approx(18 * MM, abs=3)
        assert (ink.x0 + ink.x1) / 2 == pytest.approx(r.width - 15 * MM - 15 * MM, abs=3)
        assert (ink.y0 + ink.y1) / 2 == pytest.approx(r.height - 15 * MM - 15 * MM, abs=3)
        # 투명한 부분은 그대로: 그림 상자 모서리 쪽은 하얗다
        pix = doc[0].get_pixmap(dpi=72)
        assert pix.pixel(int(r.width - 15 * MM - 29 * MM), int(r.height - 15 * MM - 29 * MM)) == (255, 255, 255)
    assert plain_pdf.read_bytes() == before


@pytest.mark.parametrize("rotation", [90, 270])
def test_rotated_page(tmp_path, seal_png, rotation):
    src = tmp_path / "rot.pdf"
    doc = pymupdf.open()
    doc.new_page(width=595, height=842).set_rotation(rotation)
    doc.save(src)
    doc.close()
    out = add_stamp(src, _opts(seal_png, position="왼쪽 위", margin=10))
    with pymupdf.open(out) as doc:
        ink = _ink(doc[0])
    center = 10 * MM + 15 * MM
    assert (ink.x0 + ink.x1) / 2 == pytest.approx(center, abs=3)
    assert (ink.y0 + ink.y1) / 2 == pytest.approx(center, abs=3)


def test_which_pages(tmp_path, seal_png):
    src = make_pdf(tmp_path / "계약서.pdf", 4)
    for which, pages, expect in (
        ("끝 쪽", "", [3]),
        ("전체", "", [0, 1, 2, 3]),
        ("범위 지정", "2,4", [1, 3]),
    ):
        out = add_stamp(src, _opts(seal_png, which=which, pages=pages))
        with pymupdf.open(out) as doc:
            assert [i for i, p in enumerate(doc) if _ink(p, dpi=20)] == expect
        out.unlink()


def test_stamp_pages_errors():
    assert stamp_pages(5, "끝 쪽") == [4]
    with pytest.raises(ToolkitError, match="범위를 입력"):
        stamp_pages(5, "범위 지정", " ")


def test_errors(plain_pdf, aes_pdf, seal_png):
    with pytest.raises(ToolkitError, match="이미지를 고르세요"):
        add_stamp(plain_pdf, _opts(""))
    with pytest.raises(EncryptedInputError):
        add_stamp(aes_pdf, _opts(seal_png))


def test_window(qtbot, plain_pdf, seal_png):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("서명·도장")
    win.panel.image.setText(str(seal_png))
    win.panel.which.setCurrentText("첫 쪽")
    assert not win.panel.pages.isEnabled()
    win.files.add_paths([plain_pdf])
    preview = win.panel.preview
    qtbot.waitUntil(lambda: preview.pixmap() is not None and not preview.pixmap().isNull(), timeout=5000)
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
