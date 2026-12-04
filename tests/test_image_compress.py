"""이미지 공통·압축 테스트."""

import pytest
from PIL import Image

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.compress import NotSmallerError
from du_toolkit.core.image_common import open_image, save_image
from du_toolkit.core.image_compress import compress_image


def test_open_uprights_and_keeps_exif(photo_jpg):
    im = open_image(photo_jpg)
    assert im.size == (600, 800)  # 방향 6 → 세로로 세움
    out = save_image(im, photo_jpg, "시험")
    assert out.name == "현장 사진_시험.jpg"
    with Image.open(out) as o:
        assert o.size == (600, 800)
        assert o.getexif().get(0x0112, 1) == 1 and o.getexif()[0x010F] == "TestCam"


def test_not_image(tmp_path):
    fake = tmp_path / "가짜.jpg"
    fake.write_text("hello")
    with pytest.raises(ToolkitError, match="이미지 형식이 아니"):
        open_image(fake)


def test_compress_jpg_presets(photo_jpg):
    before = photo_jpg.read_bytes()
    sizes = {p: compress_image(photo_jpg, p).stat().st_size for p in ("강", "중", "약")}
    assert sizes["강"] < sizes["중"] < sizes["약"] < len(before)
    assert photo_jpg.read_bytes() == before


def test_compress_png_strong(photo_png):
    out = compress_image(photo_png, "강")
    assert out.suffix == ".png" and out.stat().st_size < photo_png.stat().st_size
    with Image.open(out) as o:
        assert o.size == (400, 300)


def test_compress_heic_to_jpg(photo_heic):
    out = compress_image(photo_heic, "강")
    assert out.name == "아이폰_압축.jpg"
    with Image.open(out) as o:
        assert o.size == (300, 200)


def test_not_smaller_is_not_saved(tmp_path):
    src = tmp_path / "작은.jpg"
    Image.frombytes("RGB", (100, 100), bytes(range(256)) * 117 + bytes(48)).save(src, quality=30)  # 이미 낮은 품질
    with pytest.raises(NotSmallerError):
        compress_image(src, "약")
    assert not list(tmp_path.glob("*_압축*"))


def test_window_shows_sizes(qtbot, photo_jpg):
    from du_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("이미지 압축")
    assert win.current_group() == "이미지"
    win.files.add_paths([photo_jpg])
    win.same_dir.setChecked(True)
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=20000)
    assert win._results[0][1] is True and "% 감소" in win._results[0][2]
