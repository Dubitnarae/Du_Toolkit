"""워터마크 테스트."""

import pymupdf
import pytest

from pdf_toolkit.core.common import EncryptedInputError, ToolkitError
from pdf_toolkit.core.watermark import add_watermark

TEXT = {
    "kind": "텍스트", "text": "대외비", "image": "", "size": 60, "color": "회색", "opacity": 30,
    "angle": 45, "layout": "가운데", "scale": 50, "pages": "",
}


@pytest.fixture
def black_png(tmp_path):
    """가운데에 찍으면 쪽 가운데가 검게 되는 투명 없는 이미지."""
    path = tmp_path / "도장.png"
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40), 0)
    pix.clear_with(0)
    pix.save(path)
    return path


def _center_pixel(path, index=0):
    with pymupdf.open(path) as doc:
        pix = doc[index].get_pixmap(dpi=36)
        return pix.pixel(pix.width // 2, pix.height // 2)


def test_text(plain_pdf):
    before = plain_pdf.read_bytes()
    out = add_watermark(plain_pdf, TEXT)
    assert out.name == "plain_워터마크.pdf"
    with pymupdf.open(out) as doc:
        for p in doc:
            assert "대외비" in p.get_text()  # 한글이 글자로 들어감(깨지지 않음)
    assert plain_pdf.read_bytes() == before


def test_tile(plain_pdf):
    out = add_watermark(plain_pdf, {**TEXT, "layout": "바둑판", "size": 30})
    with pymupdf.open(out) as doc:
        assert doc[0].get_text().count("대외비") >= 6


@pytest.mark.parametrize("rotation", [0, 90])
def test_image_opacity_and_rotated_page(tmp_path, black_png, rotation):
    """이미지는 보이는 화면 가운데에, 진하기만큼 옅게(30%면 검정이 밝은 회색) 들어간다."""
    src = tmp_path / "rot.pdf"
    doc = pymupdf.open()
    doc.new_page(width=595, height=842).set_rotation(rotation)
    doc.save(src)
    doc.close()
    opts = {**TEXT, "kind": "이미지", "image": str(black_png), "angle": 0, "scale": 30}
    r, g, b = _center_pixel(add_watermark(src, opts))
    assert 160 < r < 200 and r == g == b  # 255 × (1 - 0.3) ≈ 178
    r, _, _ = _center_pixel(add_watermark(src, {**opts, "opacity": 100}))
    assert r < 10


def test_page_range(plain_pdf):
    out = add_watermark(plain_pdf, {**TEXT, "pages": "2"})
    with pymupdf.open(out) as doc:
        assert ["대외비" in p.get_text() for p in doc] == [False, True, False]


def test_errors(plain_pdf, aes_pdf, tmp_path):
    with pytest.raises(ToolkitError, match="글자를 입력"):
        add_watermark(plain_pdf, {**TEXT, "text": "  "})
    with pytest.raises(ToolkitError, match="이미지를 고르세요"):
        add_watermark(plain_pdf, {**TEXT, "kind": "이미지"})
    bad = tmp_path / "깨진.png"
    bad.write_bytes(b"not an image")
    with pytest.raises(ToolkitError, match="읽을 수 없습니다: 깨진.png"):
        add_watermark(plain_pdf, {**TEXT, "kind": "이미지", "image": str(bad)})
    with pytest.raises(EncryptedInputError):
        add_watermark(aes_pdf, TEXT)


def test_window_preview(qtbot, plain_pdf):
    from pdf_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("워터마크")
    win.panel.is_text.setChecked(True)
    win.panel.text.setText("대외비")
    win.files.add_paths([plain_pdf])
    preview = win.panel.preview
    qtbot.waitUntil(lambda: preview.pixmap() is not None and not preview.pixmap().isNull(), timeout=5000)
    assert not win.panel.image.isEnabled()
    win.panel.is_image.setChecked(True)
    win.panel.image.setText("")
    qtbot.waitUntil(lambda: "이미지를 고르세요" in preview.text(), timeout=5000)
    win.panel.is_text.setChecked(True)
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
