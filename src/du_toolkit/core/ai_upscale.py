"""해상도 올리기: Real-ESRGAN(general x4v3)으로 4배, 2배는 4배 결과를 줄여서. 큰 그림은 조각으로."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from du_toolkit.core.ai_common import session
from du_toolkit.core.common import Progress, ToolkitError, check_cancel
from du_toolkit.core.image_common import open_image, save_like

TILE = 256  # 조각 크기(메모리·진행률용)
PAD = 16  # 조각 경계가 티 나지 않게 겹치는 폭
MAX_PIXELS = 64_000_000  # 결과 화소 수 한도(메모리)
FACTORS = (2, 4)


def check_size(size: tuple[int, int], factor: int) -> None:
    """결과가 너무 크면 사용자용 오류."""
    w, h = size[0] * factor, size[1] * factor
    if w * h > MAX_PIXELS:
        raise ToolkitError(f"결과가 {w}×{h}px로 너무 큽니다. 배율을 낮추거나 '크기 조절'로 먼저 줄이세요.")


def upscale(im: Image.Image, factor: int, progress: Progress | None = None, cancel: threading.Event | None = None) -> Image.Image:
    """factor(2·4)배로 키운 새 그림. 투명 채널은 보통 방식으로 키운다."""
    check_size(im.size, factor)
    sess = session("upscale", None, cancel)
    rgb = np.asarray(im.convert("RGB"), np.float32) / 255
    h, w = rgb.shape[:2]
    out = np.zeros((h * 4, w * 4, 3), np.float32)
    tiles = [(y, x) for y in range(0, h, TILE) for x in range(0, w, TILE)]
    name = sess.get_inputs()[0].name
    for n, (y, x) in enumerate(tiles):
        check_cancel(cancel)
        y0, x0 = max(0, y - PAD), max(0, x - PAD)
        y1, x1 = min(h, y + TILE + PAD), min(w, x + TILE + PAD)
        res = sess.run(None, {name: rgb[y0:y1, x0:x1].transpose(2, 0, 1)[None]})[0][0].transpose(1, 2, 0)
        ty1, tx1 = min(h, y + TILE), min(w, x + TILE)
        out[y * 4 : ty1 * 4, x * 4 : tx1 * 4] = res[(y - y0) * 4 : (ty1 - y0) * 4, (x - x0) * 4 : (tx1 - x0) * 4]
        if progress:
            progress(n + 1, len(tiles))
    big = Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))
    if factor != 4:
        big = big.resize((w * factor, h * factor), Image.Resampling.LANCZOS)
    if im.mode == "L":
        big = big.convert("L")
    if "A" in im.getbands():
        big = big.convert("RGBA")
        big.putalpha(im.getchannel("A").resize(big.size, Image.Resampling.LANCZOS))
    return big


def upscale_image(
    src: Path,
    opts: dict[str, Any],
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """factor배로 키워 '원본_N배'로 저장한다."""
    check_cancel(cancel)
    im = open_image(src)
    factor = opts["factor"]
    return save_like(upscale(im, factor, progress, cancel), im, src, f"{factor}배", out_dir)
