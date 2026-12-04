"""배경 제거: ISNet으로 사람·물건 영역(마스크)을 찾아 배경을 투명하게 하거나 단색으로."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from du_toolkit.core.ai_common import session
from du_toolkit.core.common import Progress, check_cancel
from du_toolkit.core.image_common import flatten, open_image, save_image, source_format

SIZE = 1024  # ISNet 입력 크기
BACKGROUNDS = {"투명 (PNG)": None, "흰색": (255, 255, 255), "검정": (0, 0, 0)}


def find_mask(im: Image.Image, progress: Progress | None = None, cancel: threading.Event | None = None) -> Image.Image:
    """남길 영역 마스크(L, 원본 크기, 255 = 남김). rembg의 ISNet 전처리와 같게."""
    sess = session("background", progress, cancel)
    check_cancel(cancel)
    x = np.asarray(im.convert("RGB").resize((SIZE, SIZE), Image.Resampling.LANCZOS), np.float32)
    x = x / max(float(x.max()), 1e-6) - 0.5
    pred = sess.run(None, {sess.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0]
    pred = (pred - pred.min()) / max(float(pred.max() - pred.min()), 1e-6)
    return Image.fromarray((pred * 255).astype(np.uint8)).resize(im.size, Image.Resampling.LANCZOS)


def apply_mask(im: Image.Image, mask: Image.Image, bg: str) -> Image.Image:
    """마스크로 배경을 투명하게(RGBA) 또는 단색으로(RGB)."""
    out = im.convert("RGBA")
    alpha = mask if "A" not in im.getbands() else Image.fromarray(
        np.minimum(np.asarray(mask), np.asarray(out.getchannel("A"))))  # 원래 투명한 곳은 그대로 투명
    out.putalpha(alpha)
    color = BACKGROUNDS[bg]
    return out if color is None else flatten(out, color)


def remove_background(
    src: Path,
    opts: dict[str, Any],
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """배경을 지워 '원본_배경제거'로 저장한다. 투명이면 PNG, 단색이면 원본 형식."""
    check_cancel(cancel)
    im = open_image(src)
    out = apply_mask(im, find_mask(im, progress, cancel), opts["background"])
    out.info = im.info
    out.getexif().update(im.getexif())
    fmt = "PNG" if BACKGROUNDS[opts["background"]] is None else source_format(src, im)
    return save_image(out, src, "배경제거", out_dir, fmt)
