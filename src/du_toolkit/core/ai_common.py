"""AI 이미지 도구 공통: 모델 파일 내려받기(처음 한 번, SHA256 확인)와 불러오기.

네트워크 예외(CLAUDE.md, 2026-12-04): 이 저장소의 GitHub 릴리스 `models` 태그에서 모델 파일만 받는다.
보내는 것은 User-Agent의 버전뿐이고 이미지는 절대 보내지 않는다. 처리는 모두 PC 안(onnxruntime, CPU).
인터넷이 막힌 PC는 모델 파일을 직접 models 폴더에 넣어도 된다(해시가 맞으면 그대로 씀).
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from du_toolkit import APP_NAME, GITHUB_REPO
from du_toolkit.core.common import CancelledError, Progress, ToolkitError


@dataclass(frozen=True)
class Model:
    """모델 파일 하나."""

    file: str
    size: int
    sha256: str
    title: str  # 화면에 보일 이름
    license: str


MODELS = {
    "face": Model("face_yunet_2023mar.onnx", 232589,
                  "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
                  "YuNet 얼굴 찾기 (OpenCV Zoo)", "MIT"),
    "background": Model("bg_isnet-general-use.onnx", 178648008,
                        "60920e99c45464f2ba57bee2ad08c919a52bbf852739e96947fbb4358c0d964a",
                        "ISNet 배경 제거 (DIS)", "Apache-2.0"),
    "upscale": Model("upscale_realesr-general-x4v3.onnx", 4866396,
                     "3439a9e4cd26c4cdfff28f82f00411a7a4f06e7f72a1efdc664479f1e2bf0690",
                     "Real-ESRGAN general x4v3", "BSD-3-Clause"),
}
_sessions: dict[str, object] = {}
_lock = threading.Lock()


def models_dir() -> Path:
    """모델 파일을 두는 폴더(%LOCALAPPDATA%\Du_Toolkit\models)."""
    if env := os.environ.get("DU_TOOLKIT_MODEL_DIR"):
        return Path(env)
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / APP_NAME / "models"


def model_url(m: Model) -> str:
    """내려받을 주소. 시험 때는 DU_TOOLKIT_MODEL_URL(폴더 경로도 됨)로 바꾼다."""
    base = os.environ.get("DU_TOOLKIT_MODEL_URL", f"https://github.com/{GITHUB_REPO}/releases/download/models")
    return f"{base.rstrip('/')}/{m.file}"


def size_mb(key: str) -> str:
    """'170MB'처럼."""
    return f"{max(1, round(MODELS[key].size / 1024 / 1024))}MB"


def has_model(key: str) -> bool:
    """이미 받아 둔 모델인지(크기로 빠르게 본다. 해시는 받을 때 확인)."""
    p = models_dir() / MODELS[key].file
    return p.is_file() and p.stat().st_size == MODELS[key].size


def ensure_model(key: str, progress: Progress | None = None, cancel: threading.Event | None = None) -> Path:
    """모델 파일 경로. 없으면 GitHub에서 받아 SHA256을 확인한다. progress(받은 KB, 전체 KB)."""
    m = MODELS[key]
    path = models_dir() / m.file
    if has_model(key):
        return path
    from du_toolkit.updater import USER_AGENT

    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    h = hashlib.sha256()
    url = model_url(m)
    try:
        if re.match(r"^https?://", url, re.I):
            src = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=30)
        else:
            src = open(url, "rb")
        done = 0
        with src, open(part, "wb") as f:
            while chunk := src.read(1 << 16):
                if cancel is not None and cancel.is_set():
                    raise CancelledError()
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done // 1024, m.size // 1024)
    except CancelledError:
        part.unlink(missing_ok=True)
        raise
    except OSError as e:
        part.unlink(missing_ok=True)
        raise ToolkitError(
            f"AI 모델({m.title}, {size_mb(key)})을 받지 못했습니다: {getattr(e, 'reason', e)}\n"
            f"인터넷 연결을 확인하거나, 모델 파일 {m.file}을(를) {path.parent} 에 직접 넣으세요."
        ) from None
    if h.hexdigest() != m.sha256:
        part.unlink(missing_ok=True)
        raise ToolkitError("내려받은 모델 파일이 손상되었습니다(SHA256 불일치). 다시 실행해 주세요.")
    os.replace(part, path)
    return path


def session(key: str, progress: Progress | None = None, cancel: threading.Event | None = None):
    """모델을 불러온 onnxruntime 세션(한 번 만들어 두고 같이 쓴다. run은 여러 스레드에서 써도 됨)."""
    path = ensure_model(key, progress, cancel)
    with _lock:
        if key not in _sessions:
            import onnxruntime as ort

            try:
                _sessions[key] = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
            except Exception:
                path.unlink(missing_ok=True)  # 깨진 파일은 다음에 다시 받게
                raise ToolkitError(f"AI 모델 파일을 열 수 없습니다: {path.name} — 다시 실행하면 새로 받습니다.") from None
        return _sessions[key]
