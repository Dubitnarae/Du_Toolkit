"""얼굴 흐림 테스트. 해석·가리기는 가짜 출력으로, 실제 모델은 받아 둔 PC에서만."""

import numpy as np
from PIL import Image

from du_toolkit.core.ai_face import SIZE, blur_boxes, blur_faces_image, chosen_boxes, decode
from tests.conftest import need_model


def _fake_out(hits):
    """stride 8 칸(행, 열)에 점수 1인 얼굴(크기 exp(2)*8≈59px)을 넣은 YuNet 출력."""
    out = {}
    for st in (8, 16, 32):
        n = (SIZE // st) ** 2
        out[f"cls_{st}"] = np.zeros((1, n, 1), np.float32)
        out[f"obj_{st}"] = np.zeros((1, n, 1), np.float32)
        out[f"bbox_{st}"] = np.zeros((1, n, 4), np.float32)
        out[f"kps_{st}"] = np.zeros((1, n, 10), np.float32)
    for r, c in hits:
        i = r * (SIZE // 8) + c
        out["cls_8"][0, i, 0] = out["obj_8"][0, i, 0] = 1
        out["bbox_8"][0, i] = (0.5, 0.5, 2, 2)
    return out


def test_decode_positions():
    boxes, scores = decode(_fake_out([(10, 20)]))
    assert boxes.shape == (1, 4) and scores[0] == 1
    cx, cy = (boxes[0, 0] + boxes[0, 2]) / 2, (boxes[0, 1] + boxes[0, 3]) / 2
    assert (round(cx), round(cy)) == (164, 84)  # (20+0.5)*8, (10+0.5)*8
    assert round(boxes[0, 2] - boxes[0, 0]) == round(np.exp(2) * 8)


def test_chosen_boxes_skip_and_add():
    found = [(0, 0, 10, 10), (20, 20, 30, 30)]
    out = chosen_boxes(found, (100, 50), {"skip": [0], "add": [(0.5, 0.5, 1.0, 1.0)]})
    assert out == [(20, 20, 30, 30), (50.0, 25.0, 100.0, 50.0)]


def test_blur_and_mosaic_only_inside():
    rng = np.random.default_rng(0)
    im = Image.fromarray(rng.integers(0, 255, (200, 300, 3), dtype=np.uint8))
    for style in ("흐림", "모자이크"):
        out = blur_boxes(im, [(100, 50, 200, 150)], style)
        assert out.crop((140, 90, 160, 110)).tobytes() != im.crop((140, 90, 160, 110)).tobytes()
        assert out.crop((0, 0, 60, 40)).tobytes() == im.crop((0, 0, 60, 40)).tobytes()


def test_real_model_runs_and_keeps_exif(photo_jpg):
    need_model("face")
    out, n = blur_faces_image(photo_jpg, {"style": "흐림", "edits": {str(photo_jpg): {"add": [(0.1, 0.1, 0.3, 0.3)]}}})
    assert n >= 1 and out.name == "현장 사진_얼굴흐림.jpg"  # 잡음 사진엔 얼굴이 없어도 더한 상자 1개
    with Image.open(out) as o:
        assert o.size == (600, 800) and o.getexif()[0x010F] == "TestCam"


def test_panel_click_toggles(qtbot, photo_png):
    from du_toolkit.gui.main_window import MainWindow

    win = MainWindow()
    qtbot.addWidget(win)
    win.select_tool("얼굴 흐림")
    win.files.add_paths([photo_png])
    p = win.panel
    qtbot.waitUntil(lambda: p.first == photo_png and (p._job is None or p._job.isFinished()), timeout=10000)
    qtbot.wait(50)  # 찾기 결과 신호까지
    p.found, p.size = [(10, 10, 100, 100)], (400, 300)
    p.preview.clicked.emit((50 / 400, 50 / 300))
    assert p.skip == {0}
    p.preview.boxed.emit((0.5, 0.5, 0.9, 0.9))
    p.preview.clicked.emit((0.7, 0.7))  # 더한 상자를 누르면 지움
    assert p.add == []
    p.preview.clicked.emit((50 / 400, 50 / 300))
    assert p.skip == set()
    assert p.options()["edits"] == {str(photo_png): {"skip": [], "add": []}}
