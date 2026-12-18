"""Office·한글 → PDF. 이 PC에 프로그램이 없어도 돌도록 가짜 COM 객체로 시험한다."""

from __future__ import annotations

import pytest

from du_toolkit.core import office
from du_toolkit.core.common import ToolkitError


class FakeCom:
    """부른 메서드 이름을 log에 남기는 가짜 COM 객체. fail에 든 이름을 부르면 오류를 낸다."""

    def __init__(self, log: list[str], fail: set[str], name: str = "", count: int = 0) -> None:
        self.__dict__.update(_log=log, _fail=fail, _name=name, Count=count)

    def __getattr__(self, attr: str) -> FakeCom:
        return FakeCom(self._log, self._fail, f"{self._name}.{attr}".lstrip("."), self.Count)

    def __call__(self, *args, **kwargs) -> FakeCom:
        method = self._name.rsplit(".", 1)[-1]
        self._log.append(method)
        if method in self._fail:
            raise RuntimeError(f"가짜 오류: {method}")
        for v in (*args, *kwargs.values()):  # PDF로 저장하는 호출이면 파일을 만든다
            if isinstance(v, str) and v.lower().endswith(".pdf"):
                open(v, "wb").write(b"%PDF-1.7 fake")
        return self


@pytest.fixture
def fake(monkeypatch):
    """모든 프로그램이 설치된 것처럼 꾸미고 (log, fail, 열린 프레젠테이션 수)를 돌려준다."""
    log: list[str] = []
    fail: set[str] = set()
    state = {"count": 0}
    monkeypatch.setattr(office, "available_programs", lambda: dict.fromkeys(office.PROG_IDS, True))
    monkeypatch.setattr(office, "hwp_module_path", lambda: office.Path("모듈.dll"))
    monkeypatch.setattr(office, "_dispatch", lambda progid: FakeCom(log, fail, count=state["count"]))
    monkeypatch.setattr(office, "_pids", lambda exe: set())
    return log, fail, state


@pytest.fixture
def hang(fake, monkeypatch):
    """변환이 멈추는 상황: 새 프로세스 99번이 생기고, 그것을 끌 때까지 저장 호출이 멈춘다."""
    killed = office.threading.Event()
    calls = iter([{1}, {1, 99}])
    monkeypatch.setattr(office, "_pids", lambda exe: next(calls))
    monkeypatch.setattr(office, "_kill", lambda pid: killed.set() if pid == 99 else pytest.fail("남의 프로세스"))
    orig_call = FakeCom.__call__

    def call(self, *args, **kwargs):
        if self._name.endswith("ExportAsFixedFormat"):
            assert killed.wait(5), "끄지 않음"
            raise RuntimeError("RPC 서버를 사용할 수 없습니다")
        return orig_call(self, *args, **kwargs)

    monkeypatch.setattr(FakeCom, "__call__", call)
    return killed


@pytest.mark.parametrize("name", ["보고서 초안.docx", "옛문서.doc", "표.xlsx", "발표.pptx", "공문.hwp", "공문.hwpx"])
def test_converts_each_format(fake, tmp_path, name):
    log, _, _ = fake
    src = tmp_path / name
    src.write_bytes(b"x")
    out = office.office_to_pdf(src)
    assert out == tmp_path / f"{src.stem}_PDF.pdf" and out.is_file()
    assert log[-1] == "Quit"


@pytest.mark.parametrize("name, export", [("a.docx", "ExportAsFixedFormat"), ("a.xlsx", "ExportAsFixedFormat"),
                                          ("a.pptx", "SaveAs"), ("a.hwp", "SaveAs")])
def test_closes_and_quits_on_failure(fake, tmp_path, name, export):
    log, fail, _ = fake
    fail.add(export)
    src = tmp_path / name
    src.write_bytes(b"x")
    with pytest.raises(ToolkitError, match="변환에 실패"):
        office.office_to_pdf(src)
    assert log[-2:] in (["Close", "Quit"], ["Clear", "Quit"])
    assert not list(tmp_path.glob("*.pdf"))


def test_open_failure_says_maybe_password(fake, tmp_path):
    log, fail, _ = fake
    fail.add("Open")
    src = tmp_path / "암호.docx"
    src.write_bytes(b"x")
    with pytest.raises(ToolkitError, match="암호가 걸렸거나"):
        office.office_to_pdf(src)
    assert log[-1] == "Quit" and "Close" not in log


def test_quit_failure_still_reports(fake, tmp_path):
    _, fail, _ = fake
    fail.add("Close")
    src = tmp_path / "a.xlsx"
    src.write_bytes(b"x")
    with pytest.raises(ToolkitError):
        office.office_to_pdf(src)


def test_excel_active_sheet(fake, tmp_path):
    log, _, _ = fake
    src = tmp_path / "a.xlsx"
    src.write_bytes(b"x")
    office.office_to_pdf(src, sheets="active")
    assert "ExportAsFixedFormat" in log


def test_powerpoint_left_open_when_user_has_it(fake, tmp_path):
    log, _, state = fake
    state["count"] = 1  # 사용자가 열어 둔 프레젠테이션이 있음
    src = tmp_path / "a.pptx"
    src.write_bytes(b"x")
    office.office_to_pdf(src)
    assert "Close" in log and "Quit" not in log


def test_not_installed(monkeypatch, tmp_path):
    monkeypatch.setattr(office, "available_programs", lambda: dict.fromkeys(office.PROG_IDS, False))
    monkeypatch.setattr(office, "_dispatch", lambda progid: pytest.fail("띄우면 안 됨"))
    src = tmp_path / "a.docx"
    src.write_bytes(b"x")
    with pytest.raises(ToolkitError, match="Word이\\(가\\) 설치되어 있지 않아"):
        office.office_to_pdf(src)


def test_hwp_module_missing(fake, monkeypatch, tmp_path):
    monkeypatch.setattr(office, "hwp_module_path", lambda: None)
    src = tmp_path / "a.hwp"
    src.write_bytes(b"x")
    with pytest.raises(ToolkitError, match="보안 승인 모듈"):
        office.office_to_pdf(src)


def test_unsupported(tmp_path):
    src = tmp_path / "a.txt"
    src.write_bytes(b"x")
    with pytest.raises(ToolkitError, match="지원하지 않는"):
        office.office_to_pdf(src)


def test_available_programs_reads_registry():
    found = office.available_programs()
    assert set(found) == set(office.PROG_IDS) and all(isinstance(v, bool) for v in found.values())


def test_panel_opens(qtbot):
    from du_toolkit.gui.tools.office_to_pdf import OfficePanel

    panel = OfficePanel()
    qtbot.addWidget(panel)
    assert "Word" in panel.status.text() and "한글" in panel.status.text()
    assert panel.options()["sheets"] in ("all", "active")


def test_timeout_kills_only_our_process(hang, monkeypatch, tmp_path):
    monkeypatch.setattr(office, "TIMEOUT_SEC", 0.2)
    src = tmp_path / "큰 문서.docx"
    src.write_bytes(b"x")
    with pytest.raises(ToolkitError, match="끝나지 않아 멈췄습니다"):
        office.office_to_pdf(src)
    assert hang.is_set() and not list(tmp_path.glob("*.pdf"))


def test_cancel_kills_conversion(hang, tmp_path):
    from du_toolkit.core.common import CancelledError

    cancel = office.threading.Event()
    office.threading.Timer(0.2, cancel.set).start()
    src = tmp_path / "a.xlsx"
    src.write_bytes(b"x")
    with pytest.raises(CancelledError):
        office.office_to_pdf(src, cancel=cancel)


def test_powerpoint_gets_wrong_password(fake, monkeypatch, tmp_path):
    seen = []
    orig = FakeCom.__call__
    monkeypatch.setattr(FakeCom, "__call__", lambda self, *a, **k: (seen.append(k.get("FileName")), orig(self, *a, **k))[1])
    src = tmp_path / "암호.pptx"
    src.write_bytes(b"x")
    office.office_to_pdf(src)
    assert f"{src}::{office.WRONG_PASSWORD}::" in seen


def test_pids_reads_tasklist():
    assert office._pids("du_toolkit_없는_프로그램.exe") == set()
