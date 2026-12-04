"""배경 제거 테스트. 마스크 적용은 가짜 마스크로, 실제 모델은 받아 둔 PC에서만."""

from PIL import Image

from du_toolkit.core.ai_background import apply_mask, remove_background
from tests.conftest import need_model


def _half_mask(size):
    m = Image.new("L", size, 0)
    m.paste(255, (0, 0, size[0] // 2, size[1]))
    return m


def test_apply_mask_kinds():
    im = Image.new("RGB", (100, 50), (10, 120, 200))
    t = apply_mask(im, _half_mask(im.size), "투명 (PNG)")
    assert t.mode == "RGBA" and t.getpixel((10, 10))[3] == 255 and t.getpixel((90, 10))[3] == 0
    w = apply_mask(im, _half_mask(im.size), "흰색")
    assert w.mode == "RGB" and w.getpixel((90, 10)) == (255, 255, 255) and w.getpixel((10, 10)) == (10, 120, 200)


def test_keeps_original_transparency(photo_png):
    im = Image.open(photo_png)  # 알파 200
    out = apply_mask(im, Image.new("L", im.size, 255), "투명 (PNG)")
    assert out.getpixel((5, 5))[3] == 200


def test_real_model_png_output(photo_jpg):
    need_model("background")
    out = remove_background(photo_jpg, {"background": "투명 (PNG)"})
    assert out.name == "현장 사진_배경제거.png"
    with Image.open(out) as o:
        assert o.mode == "RGBA" and o.size == (600, 800)
    out2 = remove_background(photo_jpg, {"background": "흰색"})
    assert out2.suffix == ".jpg"


def test_panel_preview(qtbot, photo_png):
    need_model("background")
    from du_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("배경 제거")
    win.files.add_paths([photo_png])
    qtbot.waitUntil(lambda: win.panel.mask is not None, timeout=30000)
    assert win.panel.mask.size == (400, 300)
