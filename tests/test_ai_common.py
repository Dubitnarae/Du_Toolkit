"""AI 모델 내려받기 테스트(가짜 작은 모델 파일로)."""

import hashlib
import threading

import pytest

from du_toolkit.core import ai_common
from du_toolkit.core.ai_common import Model, ensure_model, has_model
from du_toolkit.core.common import CancelledError, ToolkitError


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """서버 역할 폴더에 1MB 가짜 모델을 두고 models 폴더를 임시로."""
    server = tmp_path / "서버"
    server.mkdir()
    data = bytes(range(256)) * 4096
    (server / "fake.onnx").write_bytes(data)
    monkeypatch.setenv("DU_TOOLKIT_MODEL_URL", str(server))
    monkeypatch.setenv("DU_TOOLKIT_MODEL_DIR", str(tmp_path / "모델"))
    monkeypatch.setitem(ai_common.MODELS, "fake",
                        Model("fake.onnx", len(data), hashlib.sha256(data).hexdigest(), "가짜", "MIT"))
    return server


def test_download_once(fake):
    seen = []
    p = ensure_model("fake", lambda d, t: seen.append((d, t)))
    assert has_model("fake") and p.read_bytes() == (fake / "fake.onnx").read_bytes()
    assert seen[-1] == (1024, 1024)
    (fake / "fake.onnx").unlink()  # 두 번째는 받지 않는다
    assert ensure_model("fake") == p


def test_bad_hash_not_kept(fake):
    (fake / "fake.onnx").write_bytes(b"x" * (256 * 4096))
    with pytest.raises(ToolkitError, match="SHA256"):
        ensure_model("fake")
    assert not has_model("fake") and not list(ai_common.models_dir().glob("*.part"))


def test_offline_message(fake):
    (fake / "fake.onnx").unlink()
    with pytest.raises(ToolkitError, match="직접 넣으세요"):
        ensure_model("fake")


def test_cancel(fake):
    ev = threading.Event()
    ev.set()
    with pytest.raises(CancelledError):
        ensure_model("fake", cancel=ev)
    assert not list(ai_common.models_dir().glob("*"))
