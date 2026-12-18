"""이미지 도구 공통: 열기(HEIC 포함, 바로 세우기), 저장(형식·EXIF·투명→흰 배경)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

from du_toolkit.core.common import FileLockedError, ToolkitError, output_path

# 이미지 탭 도구가 받는 확장자
IMAGE_IN = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif", ".gif")
# 저장 형식 이름 → (Pillow 형식, 확장자)
FORMATS = {"JPG": ("JPEG", ".jpg"), "PNG": ("PNG", ".png"), "WEBP": ("WEBP", ".webp"),
           "BMP": ("BMP", ".bmp"), "TIFF": ("TIFF", ".tif"), "GIF": ("GIF", ".gif")}
JPG_QUALITY = 92  # 품질을 따로 안 정했을 때(편집 도구)

_heif = False


def open_image(src: Path) -> Image.Image:
    """이미지를 열어 EXIF 방향대로 바로 세운다. 이미지가 아니면 사용자용 오류."""
    global _heif
    if not _heif:
        from pillow_heif import register_heif_opener

        register_heif_opener()
        _heif = True
    try:
        with Image.open(src) as im:
            im.load()
            out = ImageOps.exif_transpose(im)  # 방향 태그는 지우고 픽셀을 돌린다
    except (UnidentifiedImageError, OSError, ValueError):
        raise ToolkitError(f"이미지 형식이 아니거나 깨진 파일입니다: {src.name}") from None
    out.format_hint = im.format  # type: ignore[attr-defined]  저장 형식 기본값용
    return out


def source_format(src: Path, im: Image.Image) -> str:
    """원본 형식 이름(FORMATS 키). HEIC·모르는 형식은 JPG로 저장한다."""
    fmt = getattr(im, "format_hint", None) or ""
    for name, (pil, _ext) in FORMATS.items():
        if pil == fmt:
            return name
    return "JPG"


def flatten(im: Image.Image, bg: tuple[int, int, int] = (255, 255, 255)) -> Image.Image:
    """투명한 부분을 흰 배경으로 채워 RGB로."""
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        base = Image.new("RGB", im.size, bg)
        base.paste(im, mask=im.getchannel("A"))
        return base
    return im.convert("RGB") if im.mode not in ("RGB", "L") else im


def save_image(
    im: Image.Image,
    src: Path,
    task: str,
    out_dir: Path | None = None,
    fmt: str | None = None,
    quality: int = JPG_QUALITY,
    optimize: bool = False,
) -> Path:
    """'원본이름_작업명.확장자'로 저장한다(원본은 안 덮음). fmt가 없으면 원본 형식, EXIF·색 프로필은 유지."""
    fmt = fmt or source_format(src, im)
    pil, ext = FORMATS[fmt]
    if pil in ("JPEG", "BMP"):
        im = flatten(im)
    elif pil == "WEBP" and im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
    kw: dict = {}
    exif = im.getexif()
    if len(exif) and pil in ("JPEG", "PNG", "WEBP", "TIFF"):
        kw["exif"] = exif.tobytes()
    if im.info.get("icc_profile") and pil != "BMP":
        kw["icc_profile"] = im.info["icc_profile"]
    if pil in ("JPEG", "WEBP"):
        kw["quality"] = quality
    if pil == "JPEG":
        kw["optimize"] = True
    if pil == "PNG":
        kw["optimize"] = optimize
    if pil == "TIFF":
        kw["compression"] = "tiff_adobe_deflate"
    out = output_path(src, task, out_dir, ext)
    try:
        im.save(out, pil, **kw)
    except PermissionError:
        raise FileLockedError() from None
    return out


def edit_image(
    src: Path, fn: Callable[[Image.Image], Image.Image], task: str, out_dir: Path | None = None, optimize: bool = False
) -> Path:
    """그림에 fn을 적용해 save_like로 저장한다. 움직이는 GIF면 프레임마다 적용해 움직임(시간·반복)을 살린다."""
    try:
        with Image.open(src) as anim:
            animated = anim.format == "GIF" and getattr(anim, "is_animated", False)
            if animated:
                frames, durations = [], []
                for frame in ImageSequence.Iterator(anim):  # Pillow가 프레임을 겹쳐 온전한 한 장으로 준다
                    frames.append(fn(frame.convert("RGBA")))
                    durations.append(frame.info.get("duration", 100))
                loop = anim.info.get("loop", 0)
    except (UnidentifiedImageError, OSError, ValueError):
        animated = False  # HEIC·깨진 파일은 open_image가 열거나 알맞은 오류를 낸다
    if not animated:
        im = open_image(src)
        return save_like(fn(im), im, src, task, out_dir)
    out = output_path(src, task, out_dir, ".gif")
    try:
        frames[0].save(out, "GIF", save_all=True, append_images=frames[1:], duration=durations, loop=loop,
                       disposal=2, optimize=optimize)
    except PermissionError:
        raise FileLockedError() from None
    return out


def save_like(im: Image.Image, orig: Image.Image, src: Path, task: str, out_dir: Path | None = None) -> Path:
    """편집한 그림을 원본(orig)의 형식·EXIF·색 프로필 그대로 저장한다(편집하면 그 정보가 빠진다)."""
    im.info = orig.info
    im.getexif().update(orig.getexif())
    return save_image(im, src, task, out_dir, source_format(src, orig))
