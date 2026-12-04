"""크기 조절·형식 변환 테스트."""

import pytest
from PIL import Image

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.image_resize import convert_image, new_size, resize_image


def test_new_size():
    assert new_size((800, 600), {"mode": "%", "percent": 50}) == (400, 300)
    assert new_size((800, 600), {"mode": "px", "width": 400, "height": 0}) == (400, 300)
    assert new_size((800, 600), {"mode": "px", "width": 0, "height": 300}) == (400, 300)
    assert new_size((800, 600), {"mode": "px", "width": 400, "height": 400, "keep_ratio": True}) == (400, 300)
    assert new_size((800, 600), {"mode": "px", "width": 400, "height": 400, "keep_ratio": False}) == (400, 400)
    with pytest.raises(ToolkitError):
        new_size((800, 600), {"mode": "px", "width": 0, "height": 0})


def test_resize_keeps_format_and_exif(photo_jpg):
    out = resize_image(photo_jpg, {"mode": "%", "percent": 50})
    assert out.name == "현장 사진_크기조절.jpg"
    with Image.open(out) as o:
        assert o.size == (300, 400)  # 바로 세운 뒤 줄임
        assert o.getexif()[0x010F] == "TestCam"


@pytest.mark.parametrize("fmt,ext", [("JPG", ".jpg"), ("PNG", ".png"), ("WEBP", ".webp"), ("BMP", ".bmp"), ("TIFF", ".tif")])
def test_convert_all(photo_png, fmt, ext):
    out = convert_image(photo_png, fmt)
    assert out.name == f"로고_변환{ext}"
    with Image.open(out) as o:
        assert o.size == (400, 300)
        if fmt in ("JPG", "BMP"):
            assert o.mode == "RGB"  # 투명 → 흰 배경


def test_convert_heic(photo_heic):
    out = convert_image(photo_heic, "PNG")
    with Image.open(out) as o:
        assert o.size == (300, 200)
