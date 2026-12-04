"""해상도 올리기 테스트. 실제 모델은 받아 둔 PC에서만."""

import threading

import pytest
from PIL import Image

from du_toolkit.core.ai_upscale import check_size, upscale, upscale_image
from du_toolkit.core.common import CancelledError, ToolkitError
from tests.conftest import need_model


def test_too_big_refused():
    with pytest.raises(ToolkitError, match="너무 큽니다"):
        check_size((4000, 3000), 4)
    check_size((4000, 3000), 2)


def test_tiles_sizes_and_alpha():
    need_model("upscale")
    im = Image.new("RGBA", (300, 70), (200, 30, 30, 120))  # 조각 2개, 가장자리 자투리
    big = upscale(im, 2)
    assert big.size == (600, 140) and big.mode == "RGBA"
    r, g, b, a = big.getpixel((300, 70))
    assert abs(r - 200) < 20 and abs(a - 120) < 5  # 단색은 거의 그대로, 투명도 유지
    assert upscale(im.convert("L"), 4).mode == "L"


def test_cancel_between_tiles():
    need_model("upscale")
    ev = threading.Event()
    seen = []

    def prog(d, t):
        seen.append(d)
        ev.set()  # 첫 조각 뒤 취소

    with pytest.raises(CancelledError):
        upscale(Image.new("RGB", (600, 300)), 2, prog, ev)
    assert seen == [1]


def test_file_keeps_exif(photo_jpg):
    need_model("upscale")
    small = photo_jpg.with_name("작은.jpg")
    with Image.open(photo_jpg) as im:
        im.resize((80, 60)).save(small, exif=im.getexif().tobytes())
    out = upscale_image(small, {"factor": 2})
    assert out.name == "작은_2배.jpg"
    with Image.open(out) as o:
        assert o.size == (120, 160) and o.getexif()[0x010F] == "TestCam"  # 방향 6 → 세운 뒤 2배


def test_panel_shows_size(qtbot, photo_png):
    from du_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("해상도 올리기")
    win.files.add_paths([photo_png])
    win.panel.buttons[4].setChecked(True)
    qtbot.waitUntil(lambda: "1600×1200" in win.panel.info.text(), timeout=3000)
