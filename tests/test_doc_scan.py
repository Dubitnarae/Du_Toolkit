"""문서 사진 펴기: 어두운 바닥 위 비스듬한 흰 종이를 코드로 그려 시험한다."""

from __future__ import annotations

import numpy as np
import pymupdf
import pytest
from PIL import Image, ImageDraw

from du_toolkit.core.doc_scan import NoPaperError, find_corners, flatten_page, scan_photo

CORNERS = [(180, 90), (620, 130), (660, 700), (120, 650)]  # 왼위·오른위·오른아래·왼아래


@pytest.fixture
def photo(tmp_path):
    im = Image.new("RGB", (800, 800), (60, 50, 45))
    d = ImageDraw.Draw(im)
    d.polygon(CORNERS, fill=(235, 232, 225))
    for y in range(200, 600, 40):  # 글 줄 흉내
        d.line([(220, y), (560, y + 10)], fill=(20, 20, 20), width=4)
    path = tmp_path / "휴대폰 사진.jpg"
    im.save(path, quality=95)
    return path


def test_finds_corners(photo):
    found = find_corners(Image.open(photo))
    assert np.abs(found - np.array(CORNERS)).max() < 8


@pytest.mark.parametrize("look, mode", [("컬러", "RGB"), ("회색", "L"), ("흑백(스캔처럼)", "L")])
def test_flatten_looks(photo, look, mode):
    flat = flatten_page(Image.open(photo), look)
    assert flat.mode == mode
    assert abs(flat.width - 538) < 8 and abs(flat.height - 567) < 8  # 두 변 중 긴 쪽 길이로 폄
    corner = np.asarray(flat.convert("L"))[:5, :5].mean()
    assert corner > 150  # 바닥(어두움)이 남지 않음
    if look == "흑백(스캔처럼)":
        assert set(np.unique(np.asarray(flat))) <= {0, 255}


def test_scan_to_pdf_and_image(photo):
    out = scan_photo(photo)
    assert out.name == "휴대폰 사진_스캔.pdf"
    with pymupdf.open(out) as doc:
        assert doc.page_count == 1 and 830 < doc[0].rect.height < 850  # 긴 쪽이 A4(842pt)
    img = scan_photo(photo, "회색", "image")
    assert img.suffix == ".jpg" and Image.open(img).size[0] > 400


def test_no_paper(tmp_path):
    plain = tmp_path / "벽.png"
    Image.new("RGB", (400, 300), (120, 120, 120)).save(plain)
    with pytest.raises(NoPaperError, match="테두리를 찾지 못했습니다"):
        scan_photo(plain)


def test_panel(qtbot):
    from du_toolkit.gui.tools.doc_scan import ScanPanel

    panel = ScanPanel()
    qtbot.addWidget(panel)
    assert panel.options()["fmt"] in ("PDF", "image")
