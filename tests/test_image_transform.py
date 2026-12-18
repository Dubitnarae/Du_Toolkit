"""회전·뒤집기, 이미지 자르기 테스트."""

import pytest
from PIL import Image

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.image_transform import crop_box, crop_image, rotate_image


def _corner(path, xy):
    with Image.open(path) as o:
        return o.size, o.convert("RGB").getpixel(xy)


@pytest.fixture
def marked_png(tmp_path):
    """200×100 흰 PNG, 왼쪽 위 10×10만 빨강."""
    im = Image.new("RGB", (200, 100), "white")
    im.paste((255, 0, 0), (0, 0, 10, 10))
    path = tmp_path / "표시.png"
    im.save(path)
    return path


def test_rotate_and_flip(marked_png):
    assert _corner(rotate_image(marked_png, "오른쪽으로 90°"), (95, 5)) == ((100, 200), (255, 0, 0))
    assert _corner(rotate_image(marked_png, "왼쪽으로 90°"), (5, 195)) == ((100, 200), (255, 0, 0))
    assert _corner(rotate_image(marked_png, "180°"), (195, 95)) == ((200, 100), (255, 0, 0))
    assert _corner(rotate_image(marked_png, "좌우 뒤집기"), (195, 5)) == ((200, 100), (255, 0, 0))
    assert _corner(rotate_image(marked_png, "상하 뒤집기"), (5, 95)) == ((200, 100), (255, 0, 0))


def test_upright_only_fixes_exif(photo_jpg):
    out = rotate_image(photo_jpg, "바로 세우기만(EXIF 방향)")
    with Image.open(out) as o:
        assert o.size == (600, 800) and o.getexif().get(0x0112, 1) == 1
        assert o.getexif()[0x010F] == "TestCam"


def test_crop_box_modes():
    size = (800, 600)
    assert crop_box(size, {"mode": "margin", "top": 10, "bottom": 20, "left": 30, "right": 40}) == (30, 10, 760, 580)
    assert crop_box(size, {"mode": "ratio", "ratio": "1:1"}) == (100, 0, 700, 600)
    assert crop_box(size, {"mode": "ratio", "ratio": "16:9"}) == (0, 75, 800, 525)
    assert crop_box(size, {"mode": "box", "box": (0.25, 0.5, 0.75, 1.0)}) == (200, 300, 600, 600)
    with pytest.raises(ToolkitError, match="보다 큽니다"):
        crop_box(size, {"mode": "margin", "top": 300, "bottom": 300, "left": 0, "right": 0})


def test_crop_image(marked_png):
    out = crop_image(marked_png, {"mode": "margin", "top": 0, "bottom": 90, "left": 0, "right": 190})
    assert out.name == "표시_자르기.png"
    assert _corner(out, (5, 5)) == ((10, 10), (255, 0, 0))


def test_crop_panel_preview_and_drag(qtbot, marked_png):
    from du_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("이미지 자르기")
    win.files.add_paths([marked_png])
    panel = win.panel
    qtbot.waitUntil(lambda: panel.preview.pixmap() is not None and not panel.preview.pixmap().isNull(), timeout=5000)
    panel.preview.boxed.emit((0.0, 0.0, 0.5, 0.5))  # 끌어 그린 것과 같은 신호
    o = panel.options()
    assert o["mode"] == "box" and o["box"] == (0.0, 0.0, 0.5, 0.5)
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert win._results[0][1] is True
    assert _corner(marked_png.with_name("표시_자르기.png"), (0, 0)) == ((100, 50), (255, 0, 0))


def test_rotate_panel_preview(qtbot, marked_png):
    from du_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("회전·뒤집기")
    win.files.add_paths([marked_png])
    win.panel.buttons["오른쪽으로 90°"].setChecked(True)
    qtbot.waitUntil(lambda: win.panel.preview.pixmap() is not None and not win.panel.preview.pixmap().isNull(), timeout=5000)
    pm = win.panel.preview.pixmap()
    assert pm.height() > pm.width()  # 세로로 돌아간 미리보기


@pytest.fixture
def anim_gif(tmp_path):
    """3장짜리 움직이는 GIF(빨강·초록·파랑, 장마다 시간 다름)."""
    from PIL import Image

    frames = [Image.new("RGB", (60, 40), c) for c in ((255, 0, 0), (0, 255, 0), (0, 0, 255))]
    path = tmp_path / "움짤.gif"
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[100, 200, 300], loop=0)
    return path


def _frames(path):
    from PIL import Image, ImageSequence

    with Image.open(path) as im:
        return [(f.size, f.convert("RGB").getpixel((5, 5)), f.info.get("duration")) for f in ImageSequence.Iterator(im)]


def test_gif_keeps_animation(anim_gif):
    from du_toolkit.core.image_resize import resize_image
    from du_toolkit.core.image_watermark import meme_image

    out = rotate_image(anim_gif, "오른쪽으로 90°")
    assert [f[0] for f in _frames(out)] == [(40, 60)] * 3
    assert [f[1] for f in _frames(out)] == [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    assert [f[2] for f in _frames(out)] == [100, 200, 300]
    assert [f[0] for f in _frames(crop_image(anim_gif, {"mode": "ratio", "ratio": "1:1"}))] == [(40, 40)] * 3
    assert len(_frames(resize_image(anim_gif, {"mode": "%", "percent": 50}))) == 3
    assert len(_frames(meme_image(anim_gif, {"top": "위", "bottom": "", "size": 20}))) == 3


def test_gif_compress_keeps_frames_or_refuses(anim_gif):
    from du_toolkit.core.image_compress import NotSmallerError, compress_image

    try:
        out = compress_image(anim_gif)
    except NotSmallerError:
        return  # 이미 작은 GIF면 저장 안 함(원래 규칙)
    assert len(_frames(out)) == 3
