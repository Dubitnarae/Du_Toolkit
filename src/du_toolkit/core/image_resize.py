"""이미지 크기 조절, 형식 변환."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from PIL import Image

from du_toolkit.core.common import Progress, ToolkitError, check_cancel
from du_toolkit.core.image_common import FORMATS, open_image, save_image, source_format


def new_size(size: tuple[int, int], opts: dict[str, Any]) -> tuple[int, int]:
    """옵션대로 새 크기를 정한다. mode '%'면 percent, 'px'면 width·height(0은 비율대로), keep_ratio면 그 안에 맞춤."""
    w, h = size
    if opts["mode"] == "%":
        p = opts["percent"] / 100
        return max(1, round(w * p)), max(1, round(h * p))
    tw, th = opts["width"], opts["height"]
    if not tw and not th:
        raise ToolkitError("가로나 세로 중 하나는 0보다 크게 넣으세요.")
    if opts.get("keep_ratio", True) or not (tw and th):
        s = min(tw / w if tw else float("inf"), th / h if th else float("inf"))
        return max(1, round(w * s)), max(1, round(h * s))
    return tw, th


def resize_image(
    src: Path,
    opts: dict[str, Any],
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """크기를 바꿔 '원본_크기조절'로 저장한다."""
    check_cancel(cancel)
    im = open_image(src)
    size = new_size(im.size, opts)
    out = im.resize(size, Image.Resampling.LANCZOS)
    out.info = im.info
    out.getexif().update(im.getexif())
    path = save_image(out, src, "크기조절", out_dir, source_format(src, im))  # resize 결과는 원본 형식을 잃어 원본에서
    if progress:
        progress(1, 1)
    return path


def convert_image(
    src: Path,
    fmt: str,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """다른 형식(JPG·PNG·WEBP·BMP·TIFF)으로 저장한다. 투명한 부분은 JPG·BMP에서 흰 배경."""
    check_cancel(cancel)
    if fmt not in FORMATS:
        raise ToolkitError(f"모르는 형식입니다: {fmt}")
    path = save_image(open_image(src), src, "변환", out_dir, fmt)
    if progress:
        progress(1, 1)
    return path
