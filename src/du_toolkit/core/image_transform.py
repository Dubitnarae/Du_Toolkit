"""이미지 회전·뒤집기, 자르기."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from PIL import Image

from du_toolkit.core.common import Progress, ToolkitError, check_cancel
from du_toolkit.core.image_common import open_image, save_like

# 화면 이름 → Pillow 변환(None = 바로 세우기만: 여는 순간 EXIF 방향대로 세운다)
TURNS = {
    "오른쪽으로 90°": Image.Transpose.ROTATE_270,
    "왼쪽으로 90°": Image.Transpose.ROTATE_90,
    "180°": Image.Transpose.ROTATE_180,
    "좌우 뒤집기": Image.Transpose.FLIP_LEFT_RIGHT,
    "상하 뒤집기": Image.Transpose.FLIP_TOP_BOTTOM,
    "바로 세우기만(EXIF 방향)": None,
}
RATIOS = {"1:1": (1, 1), "4:3": (4, 3), "3:4": (3, 4), "16:9": (16, 9), "9:16": (9, 16)}


def turn(im: Image.Image, how: str) -> Image.Image:
    """TURNS 이름대로 돌리거나 뒤집는다."""
    t = TURNS[how]
    return im if t is None else im.transpose(t)


def rotate_image(
    src: Path,
    how: str,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """돌리거나 뒤집어 '원본_회전'으로 저장한다."""
    check_cancel(cancel)
    im = open_image(src)
    path = save_like(turn(im, how), im, src, "회전", out_dir)
    if progress:
        progress(1, 1)
    return path


def crop_box(size: tuple[int, int], opts: dict[str, Any]) -> tuple[int, int, int, int]:
    """남길 영역(왼, 위, 오른, 아래 px).

    mode 'margin': top·bottom·left·right px를 잘라냄 / 'ratio': 가운데에서 ratio(예 '16:9') 최대 크기 /
    'box': box = 그림 비율(0~1) 상자(미리보기에서 끌어 그린 것).
    """
    w, h = size
    mode = opts["mode"]
    if mode == "margin":
        box = (opts["left"], opts["top"], w - opts["right"], h - opts["bottom"])
    elif mode == "ratio":
        rw, rh = RATIOS[opts["ratio"]]
        cw, ch = (w, round(w * rh / rw)) if w * rh <= h * rw else (round(h * rw / rh), h)
        box = ((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch)
    else:
        x0, y0, x1, y1 = opts["box"]
        box = (round(x0 * w), round(y0 * h), round(x1 * w), round(y1 * h))
    left, top, right, bottom = max(0, box[0]), max(0, box[1]), min(w, box[2]), min(h, box[3])
    if right - left < 1 or bottom - top < 1:
        raise ToolkitError(f"자를 영역이 그림({w}×{h}px)보다 큽니다. 숫자를 줄이세요.")
    return left, top, right, bottom


def crop_image(
    src: Path,
    opts: dict[str, Any],
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """잘라서 '원본_자르기'로 저장한다."""
    check_cancel(cancel)
    im = open_image(src)
    path = save_like(im.crop(crop_box(im.size, opts)), im, src, "자르기", out_dir)
    if progress:
        progress(1, 1)
    return path
