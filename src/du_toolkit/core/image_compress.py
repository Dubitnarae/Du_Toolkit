"""이미지 압축: JPG·WEBP 품질을 낮추고 PNG는 최적화(강은 256색)."""

from __future__ import annotations

import threading
from pathlib import Path

from du_toolkit.core.common import Progress, ToolkitError, check_cancel
from du_toolkit.core.compress import NotSmallerError
from du_toolkit.core.image_common import edit_image, open_image, save_image, source_format

# 강도 → JPG·WEBP 품질
QUALITY = {"강": 60, "중": 75, "약": 85}


def compress_image(
    src: Path,
    preset: str = "중",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """이미지를 같은 형식으로 더 작게 저장한다(HEIC은 JPG로). 줄지 않으면 저장하지 않는다."""
    check_cancel(cancel)
    im = open_image(src)
    fmt = source_format(src, im)
    if fmt == "BMP":
        raise ToolkitError("BMP는 압축이 없는 형식입니다. '형식 변환'으로 JPG·PNG로 바꾸세요.")
    if fmt == "GIF":  # 움직이는 GIF도 프레임을 살려 다시 최적화(색 수는 그대로)
        out = edit_image(src, lambda f: f, "압축", out_dir, optimize=True)
    elif fmt == "PNG" and preset == "강" and im.mode in ("RGB", "RGBA"):
        exif, info = im.getexif(), im.info
        im = im.quantize(256)  # 색 수를 줄인다(사진은 거칠어질 수 있음)
        im.info.update({k: v for k, v in info.items() if k == "icc_profile"})
        im.getexif().update(exif)
    if fmt != "GIF":
        out = save_image(im, src, "압축", out_dir, fmt, quality=QUALITY[preset], optimize=True)
    if out.stat().st_size >= src.stat().st_size:
        out.unlink()
        raise NotSmallerError("압축해도 줄어들지 않아 저장하지 않았습니다(이미 작은 파일).")
    if progress:
        progress(1, 1)
    return out
