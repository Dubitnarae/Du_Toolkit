"""이미지 워터마크·밈 테스트."""

import pytest
from PIL import Image

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.image_watermark import apply_meme, apply_watermark, font_path, meme_image, watermark_image

BASE = {"kind": "텍스트", "text": "대외비", "image": "", "color": "빨강", "size": 30, "opacity": 100, "angle": 0}


def _changed(a, b, box):
    """box 안에서 바뀐 픽셀이 있는지."""
    return a.crop(box).tobytes() != b.crop(box).tobytes()


@pytest.fixture
def white():
    return Image.new("RGB", (400, 300), "white")


def test_font_found():
    assert font_path() is not None


@pytest.mark.parametrize("pos,inside,outside", [
    ("오른쪽 아래", (200, 150, 400, 300), (0, 0, 200, 150)),
    ("왼쪽 위", (0, 0, 200, 150), (200, 150, 400, 300)),
    ("가운데", (100, 100, 300, 200), (0, 0, 60, 60)),
])
def test_text_positions(white, pos, inside, outside):
    out = apply_watermark(white, {**BASE, "position": pos})
    assert out.mode == "RGB" and out.size == white.size
    assert _changed(out, white, inside) and not _changed(out, white, outside)


def test_tile_and_angle_cover_corners(white):
    out = apply_watermark(white, {**BASE, "position": "바둑판", "size": 20, "angle": 30})
    assert _changed(out, white, (0, 0, 200, 150)) and _changed(out, white, (200, 150, 400, 300))


def test_logo_and_opacity(white, photo_png, tmp_path):
    out = apply_watermark(white, {**BASE, "kind": "이미지", "image": str(photo_png), "position": "가운데", "opacity": 50})
    r, g, b = out.getpixel((200, 150))
    assert (r, g, b) != (255, 255, 255)
    with pytest.raises(ToolkitError, match="로고"):
        apply_watermark(white, {**BASE, "kind": "이미지", "position": "가운데"})


def test_watermark_file_keeps_exif(photo_jpg):
    out = watermark_image(photo_jpg, {**BASE, "position": "가운데"})
    assert out.name == "현장 사진_워터마크.jpg"
    with Image.open(out) as o:
        assert o.size == (600, 800) and o.getexif()[0x010F] == "TestCam"


def test_meme(white):
    out = apply_meme(white, {"top": "위 글씨", "bottom": "아주 아주 아주 아주 긴 아래 글씨 한 줄로 줄여서", "size": 15})
    assert _changed(out, white, (0, 0, 400, 60)) and _changed(out, white, (0, 240, 400, 300))
    assert not _changed(out, white, (0, 120, 400, 180))
    colors = {out.getpixel((x, y)) for x in range(400) for y in range(60)}
    assert (0, 0, 0) in colors or min(c[0] for c in colors) < 50  # 검은 테두리
    with pytest.raises(ToolkitError):
        apply_meme(white, {"top": " ", "bottom": "", "size": 10})


def test_meme_file_and_panels(qtbot, photo_png):
    from du_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("밈 만들기")
    win.files.add_paths([photo_png])
    win.panel.top.setText("시험")
    qtbot.waitUntil(lambda: win.panel.preview.pixmap() is not None and not win.panel.preview.pixmap().isNull(), timeout=5000)
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
    with Image.open(photo_png.with_name("로고_밈.png")) as o:
        assert o.mode == "RGBA"  # 투명 유지
    win.select_tool("이미지 워터마크")
    qtbot.waitUntil(lambda: win.panel.preview.pixmap() is not None and not win.panel.preview.pixmap().isNull(), timeout=5000)


def test_preview_decodes_off_ui_thread(qtbot, photo_png):
    from du_toolkit.gui.image_preview import ImagePreview

    preview = ImagePreview()
    qtbot.addWidget(preview)
    preview.set_source(photo_png)
    qtbot.waitUntil(lambda: preview.text() == "이미지를 여는 중…", timeout=3000)  # 화면은 먼저 안내만
    qtbot.waitUntil(lambda: preview.image is not None, timeout=5000)
