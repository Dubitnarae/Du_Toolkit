"""자동 업데이트: 버전 비교, SHA256 확인, 압축 풀기, 파일 교체. 네트워크는 쓰지 않는다."""

import hashlib
import zipfile
from pathlib import Path

import pytest

from du_toolkit import updater
from du_toolkit.updater import Release, UpdateError


def test_is_newer():
    assert updater.is_newer("0.2", "0.1.0")
    assert updater.is_newer("v0.1.1", "0.1")
    assert not updater.is_newer("0.1", "0.1.0")
    assert not updater.is_newer("0.0.9", "0.1.0")
    assert updater.is_newer("0.10.0", "0.9.0")  # 글자 비교가 아니라 숫자 비교


def test_zip_name_pattern():
    assert updater.ZIP_RE.match("Du_Toolkit_v0.1.0.zip").group(1) == "0.1.0"
    assert updater.ZIP_RE.match("Du_Toolkit_v0.1.0.zip.sha256") is None
    assert updater.ZIP_RE.match("Du_Toolkit_v2.0.zip").group(1) == "2.0"


def test_latest_release_picks_highest(monkeypatch):
    """옛 이름 다리 zip(v1.3)과 새 이름 zip(v2.0)이 같이 있으면 v2.0을 고른다."""
    import json

    names = ("PDF_Toolkit_v1.3.zip", "PDF_Toolkit_v1.3.zip.sha256", "Du_Toolkit_v2.0.zip", "Du_Toolkit_v2.0.zip.sha256")
    assets = [{"name": n, "browser_download_url": "u/" + n} for n in names]
    monkeypatch.setattr(updater, "_get", lambda *a: json.dumps({"assets": assets}).encode())
    rel = updater.latest_release()
    assert (rel.version, rel.zip_name, rel.sha256_url) == ("2.0", "Du_Toolkit_v2.0.zip", "u/Du_Toolkit_v2.0.zip.sha256")


def test_extract_new_name(tmp_path):
    zp, _ = _release_zip(tmp_path, {"Du_Toolkit/Du_Toolkit.exe": b"exe"})
    assert updater.extract(zp, tmp_path / "out").name == "Du_Toolkit"


def _release_zip(tmp_path: Path, members: dict[str, bytes]) -> tuple[Path, Path]:
    """zip과 그 .sha256 파일을 만든다."""
    zp = tmp_path / "Du_Toolkit_v9.9.9.zip"
    with zipfile.ZipFile(zp, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    sha = zp.with_name(zp.name + ".sha256")
    sha.write_text(f"{hashlib.sha256(zp.read_bytes()).hexdigest()}  {zp.name}\n", encoding="ascii")
    return zp, sha


def test_download_and_extract(tmp_path):
    zp, sha = _release_zip(tmp_path, {"Du_Toolkit/Du_Toolkit.exe": b"exe", "Du_Toolkit/_internal/a.dll": b"dll"})
    rel = Release("9.9.9", zp.name, str(zp), str(sha))
    seen = []
    got = updater.download(rel, tmp_path / "dl", lambda d, t: seen.append((d, t)))
    assert got.read_bytes() == zp.read_bytes() and seen[-1][0] == seen[-1][1]
    app = updater.extract(got, tmp_path / "app")
    assert (app / "Du_Toolkit.exe").read_bytes() == b"exe"


def test_download_rejects_wrong_sha(tmp_path):
    zp, sha = _release_zip(tmp_path, {"Du_Toolkit/Du_Toolkit.exe": b"exe"})
    sha.write_text("0" * 64, encoding="ascii")
    with pytest.raises(UpdateError, match="SHA256이 맞지 않습니다"):
        updater.download(Release("9.9.9", zp.name, str(zp), str(sha)), tmp_path / "dl")
    assert not (tmp_path / "dl" / zp.name).exists()  # 맞지 않는 파일은 남기지 않는다


def test_download_requires_sha(tmp_path):
    zp, _ = _release_zip(tmp_path, {"Du_Toolkit/Du_Toolkit.exe": b"exe"})
    with pytest.raises(UpdateError, match="SHA256 파일이 없어"):
        updater.download(Release("9.9.9", zp.name, str(zp), None), tmp_path / "dl")


def test_extract_rejects_path_escape(tmp_path):
    zp, _ = _release_zip(tmp_path, {"Du_Toolkit/Du_Toolkit.exe": b"exe", "../evil.txt": b"x"})
    with pytest.raises(UpdateError, match="잘못된 경로"):
        updater.extract(zp, tmp_path / "app")
    assert not (tmp_path / "evil.txt").exists()


def test_extract_requires_exe(tmp_path):
    zp, _ = _release_zip(tmp_path, {"Other/readme.txt": b"x"})
    with pytest.raises(UpdateError, match="Du_Toolkit.exe"):
        updater.extract(zp, tmp_path / "app")


def test_replace_files_keeps_user_files(tmp_path):
    src, dst = tmp_path / "new", tmp_path / "inst"
    (src / "_internal").mkdir(parents=True)
    (src / "Du_Toolkit.exe").write_bytes(b"new")
    (src / "_internal" / "a.dll").write_bytes(b"new")
    (dst / "_internal").mkdir(parents=True)
    (dst / "Du_Toolkit.exe").write_bytes(b"old")
    (dst / "_internal" / "old.dll").write_bytes(b"old")
    (dst / "내 파일.pdf").write_bytes(b"user")
    updater.replace_files(src, dst, tmp_path / "backup")
    assert (dst / "Du_Toolkit.exe").read_bytes() == b"new"
    assert not (dst / "_internal" / "old.dll").exists()  # 옛 프로그램 폴더는 통째로 바뀐다
    assert (dst / "내 파일.pdf").read_bytes() == b"user"  # 사용자 파일은 그대로


def test_replace_files_rolls_back(tmp_path, monkeypatch):
    src, dst = tmp_path / "new", tmp_path / "inst"
    src.mkdir()
    dst.mkdir()
    (src / "Du_Toolkit.exe").write_bytes(b"new")
    (dst / "Du_Toolkit.exe").write_bytes(b"old")

    def broken_copy(*_a, **_k):
        raise OSError("디스크 가득 참")

    monkeypatch.setattr(updater.shutil, "copy2", broken_copy)
    with pytest.raises(OSError):
        updater.replace_files(src, dst, tmp_path / "backup")
    assert (dst / "Du_Toolkit.exe").read_bytes() == b"old"  # 실패하면 옛 버전 그대로


def test_window_has_update_menu(qtbot):
    from du_toolkit.gui.main_window import MainWindow

    w = MainWindow(tools=[])
    qtbot.addWidget(w)
    actions = [a.text() for m in w.menuBar().actions() for a in m.menu().actions()]
    assert "업데이트 확인" in actions


def test_selftest_passes():
    from du_toolkit.selftest import run

    assert run() == 0


def test_window_update_installs_after_download(qtbot, tmp_path, monkeypatch):
    """내려받기가 끝나면 진행 창을 닫아도 '취소'로 보지 않고 설치로 넘어간다(v0.1의 버그)."""
    from du_toolkit.gui import main_window as mw

    launched = []
    monkeypatch.setattr(updater, "can_self_update", lambda: (True, ""))
    monkeypatch.setattr(updater, "prepare", lambda rel, progress=None: tmp_path)
    monkeypatch.setattr(updater, "install_dir", lambda: tmp_path / "설치")
    monkeypatch.setattr(updater, "launch_apply", lambda new, target: launched.append((new, target)))
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a, **k: None)
    monkeypatch.setattr(mw.QApplication, "quit", lambda *a: None)
    win = mw.MainWindow()
    qtbot.addWidget(win)
    rel = Release("9.9.9", "", "", "", "")
    win.start_update(rel)
    qtbot.waitUntil(lambda: bool(launched), timeout=5000)
    assert launched == [(tmp_path, tmp_path / "설치")]


def test_extract_legacy_name(tmp_path):
    """다리 버전(v1.3) zip의 옛 이름 폴더도 받는다."""
    zp, _ = _release_zip(tmp_path, {"PDF_Toolkit/PDF_Toolkit.exe": b"exe"})
    assert updater.extract(zp, tmp_path / "out").name == "PDF_Toolkit"


def test_new_home():
    assert updater.new_home(Path("C:/Du/PDF_Toolkit")) == Path("C:/Du/Du_Toolkit")
    assert updater.new_home(Path("C:/Du/내 도구")) == Path("C:/Du/내 도구")


def test_retire_legacy_keeps_user_files(tmp_path):
    """옛 폴더의 프로그램 파일은 치우고 사용자 파일은 남긴다. 비면 폴더도 지운다."""
    old, new = tmp_path / "PDF_Toolkit", tmp_path / "Du_Toolkit"
    (old / "_internal").mkdir(parents=True)
    (old / "PDF_Toolkit.exe").write_bytes(b"old")
    (old / "내 메모.txt").write_text("x", encoding="utf-8")
    updater.retire_legacy(old, new, tmp_path / "legacy")
    assert [p.name for p in old.iterdir()] == ["내 메모.txt"]
    assert (tmp_path / "legacy" / "PDF_Toolkit.exe").is_file()
    (old / "내 메모.txt").unlink()
    updater.retire_legacy(old, new, tmp_path / "legacy2")
    assert not old.exists()


def test_apply_update_moves_to_new_folder(tmp_path, monkeypatch):
    """v1.x 폴더(…/PDF_Toolkit)에 업데이트하면 …/Du_Toolkit 에 깔리고 옛 폴더는 치워진다."""
    src, old = tmp_path / "new", tmp_path / "PDF_Toolkit"
    (src / "_internal").mkdir(parents=True)
    (src / "Du_Toolkit.exe").write_bytes(b"new")
    (old / "_internal").mkdir(parents=True)
    (old / "PDF_Toolkit.exe").write_bytes(b"old")
    launched = []
    monkeypatch.setattr(updater, "update_root", lambda: tmp_path / "upd")
    monkeypatch.setattr(updater.subprocess, "Popen", lambda args, **k: launched.append(args))
    assert updater.apply_update_main([str(old), "0", str(src)]) == 0
    assert (tmp_path / "Du_Toolkit" / "Du_Toolkit.exe").read_bytes() == b"new"
    assert not old.exists()
    assert launched == [[str(tmp_path / "Du_Toolkit" / "Du_Toolkit.exe")]]
