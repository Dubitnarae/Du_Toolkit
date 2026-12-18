"""Office·한글 문서 → PDF. 이 PC에 설치된 Word·Excel·PowerPoint·한글을 COM으로 불러 변환한다."""

from __future__ import annotations

import csv
import os
import signal
import subprocess
import threading
import time
import winreg
from collections.abc import Callable
from pathlib import Path
from typing import Any

from du_toolkit.core.common import CancelledError, Progress, ToolkitError, check_cancel, output_path

# 확장자 → 프로그램 이름
PROGRAMS = {
    ".doc": "Word", ".docx": "Word",
    ".xls": "Excel", ".xlsx": "Excel",
    ".ppt": "PowerPoint", ".pptx": "PowerPoint",
    ".hwp": "한글", ".hwpx": "한글",
}
OFFICE_EXTENSIONS = tuple(PROGRAMS)
PROG_IDS = {
    "Word": "Word.Application",
    "Excel": "Excel.Application",
    "PowerPoint": "PowerPoint.Application",
    "한글": "HWPFrame.HwpObject",
}
HWP_MODULE_KEY = r"Software\HNC\HwpAutomation\Modules"
HWP_MODULE_NAME = "FilePathCheckerModule"
HWP_MODULE_HELP = (
    "한글 보안 승인 모듈이 등록되어 있지 않아 한글 문서를 변환할 수 없습니다. "
    "한컴디벨로퍼(developer.hancom.com) 자료실에서 보안 모듈(FilePathCheckerModule)을 내려받아 압축을 풀고, "
    "레지스트리 HKEY_CURRENT_USER\\Software\\HNC\\HwpAutomation\\Modules 에 "
    "문자열 값 이름 FilePathCheckerModule, 값 = DLL 파일 전체 경로를 만든 뒤 다시 실행하세요."
)
# 암호 걸린 문서에서 비밀번호 창이 숨은 채 떠 멈추지 않도록 일부러 틀린 비밀번호를 넘긴다(암호 없는 문서는 무시됨)
WRONG_PASSWORD = "\u0001du_toolkit\u0001"
MSO_FORCE_DISABLE_MACROS = 3
EXE_NAMES = {"Word": "WINWORD.EXE", "Excel": "EXCEL.EXE", "PowerPoint": "POWERPNT.EXE", "한글": "Hwp.exe"}
TIMEOUT_SEC = 300  # 문서 하나 변환 한도(숨은 창·멈춤 대비)


def available_programs() -> dict[str, bool]:
    """프로그램을 띄우지 않고 레지스트리만 보고 설치 여부를 돌려준다."""
    found: dict[str, bool] = {}
    for name, progid in PROG_IDS.items():
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, progid + r"\CLSID"))
            found[name] = True
        except OSError:
            found[name] = False
    return found


def hwp_module_path() -> Path | None:
    """등록된 한글 보안 승인 모듈 DLL 경로. 등록이 없거나 파일이 없으면 None."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, HWP_MODULE_KEY) as key:
            value, _ = winreg.QueryValueEx(key, HWP_MODULE_NAME)
    except OSError:
        return None
    path = Path(str(value))
    return path if path.is_file() else None


def _dispatch(progid: str) -> Any:
    """사용자가 열어 둔 창과 따로 새 인스턴스를 띄운다(테스트는 이 함수를 가짜로 바꾼다)."""
    import win32com.client

    return win32com.client.DispatchEx(progid)


def _pids(exe: str) -> set[int]:
    """지금 떠 있는 exe 프로세스 번호들."""
    out = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH", "/FI", f"IMAGENAME eq {exe}"], capture_output=True, text=True,
        errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout
    return {int(row[1]) for row in csv.reader(out.splitlines()) if len(row) > 1 and row[1].isdigit()}


def _kill(pid: int) -> None:
    """프로세스를 강제로 끝낸다(이미 끝났으면 무시)."""
    try:
        os.kill(pid, signal.SIGTERM)  # Windows에서는 TerminateProcess
    except OSError:
        pass


class _Watchdog:
    """변환이 한도를 넘거나 취소되면 이번에 띄운 프로그램 프로세스만 끝낸다(멈춘 COM 호출이 오류로 풀림)."""

    def __init__(self, exe: str, cancel: threading.Event | None, timeout: float) -> None:
        self.exe, self.cancel, self.timeout = exe, cancel, timeout
        self.before = _pids(exe)
        self.ours: set[int] = set()
        self.reason = ""
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def mark(self) -> None:
        """프로그램을 띄운 직후 불러 새로 생긴 프로세스를 우리 것으로 기억한다."""
        # PowerPoint처럼 사용자 인스턴스를 받아 쓰면 새 프로세스가 없음 → 끄지 않는다
        self.ours = _pids(self.exe) - self.before
        self._thread.start()

    def _run(self) -> None:
        deadline = time.monotonic() + self.timeout
        while not self._done.wait(0.5):
            if self.cancel is not None and self.cancel.is_set():
                self.reason = "cancel"
            elif time.monotonic() > deadline:
                self.reason = "timeout"
            else:
                continue
            for pid in self.ours:
                _kill(pid)
            return

    def stop(self) -> None:
        self._done.set()


def _reason(e: Exception) -> str:
    """COM 오류에서 프로그램이 알려 준 설명을 꺼낸다."""
    info = getattr(e, "excepinfo", None)
    if info and len(info) > 2 and info[2]:
        return str(info[2]).strip()
    return str(e) or type(e).__name__


def _open(fn: Callable[[], Any], src: Path) -> Any:
    """문서를 연다. 실패하면 암호·손상 가능성을 알리는 오류로 바꾼다."""
    try:
        doc = fn()
    except Exception as e:
        raise ToolkitError(
            f"문서를 열지 못했습니다(암호가 걸렸거나 손상된 문서일 수 있음): {src.name} — {_reason(e)}"
        ) from None
    if not doc:
        raise ToolkitError(f"문서를 열지 못했습니다(암호가 걸렸거나 손상된 문서일 수 있음): {src.name}")
    return doc


def _word(app: Any, src: Path, out: Path, _sheets: str) -> None:
    """Word 문서를 PDF로 내보낸다."""
    doc = None
    try:
        app.Visible = False
        app.DisplayAlerts = 0
        app.AutomationSecurity = MSO_FORCE_DISABLE_MACROS
        doc = _open(lambda: app.Documents.Open(
            FileName=str(src), ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False,
            PasswordDocument=WRONG_PASSWORD, Visible=False,
        ), src)
        doc.ExportAsFixedFormat(OutputFileName=str(out), ExportFormat=17)  # 17 = PDF
    finally:
        try:
            if doc is not None:
                doc.Close(SaveChanges=0)
        finally:
            app.Quit(SaveChanges=0)
            app = doc = None  # 오류 기록이 COM 객체를 붙잡지 않게(CoUninitialize 전에 놓음)


def _excel(app: Any, src: Path, out: Path, sheets: str) -> None:
    """Excel 통합 문서(전체 시트 또는 활성 시트)를 PDF로 내보낸다."""
    wb = None
    try:
        app.Visible = False
        app.DisplayAlerts = False
        app.AutomationSecurity = MSO_FORCE_DISABLE_MACROS
        wb = _open(lambda: app.Workbooks.Open(
            Filename=str(src), UpdateLinks=0, ReadOnly=True, Password=WRONG_PASSWORD,
            IgnoreReadOnlyRecommended=True, AddToMru=False,
        ), src)
        target = wb if sheets == "all" else wb.ActiveSheet
        target.ExportAsFixedFormat(Type=0, Filename=str(out))  # 0 = PDF
    finally:
        try:
            if wb is not None:
                wb.Close(SaveChanges=False)
        finally:
            app.Quit()
            app = wb = None


def _powerpoint(app: Any, src: Path, out: Path, _sheets: str) -> None:
    """PowerPoint 프레젠테이션을 PDF로 저장한다."""
    # PowerPoint는 인스턴스가 하나뿐이라 DispatchEx도 사용자가 띄운 것을 받는다 → 그때는 끄지 않는다
    pres = None
    try:
        app.DisplayAlerts = 1  # ppAlertsNone
        app.AutomationSecurity = MSO_FORCE_DISABLE_MACROS
        # '파일::암호::' 로 틀린 암호를 넘기면 암호 걸린 문서는 창 대신 오류가 난다(암호 없는 문서는 무시)
        pres = _open(lambda: app.Presentations.Open(
            FileName=f"{src}::{WRONG_PASSWORD}::", ReadOnly=True, Untitled=False, WithWindow=False,
        ), src)
        pres.SaveAs(FileName=str(out), FileFormat=32)  # 32 = PDF
    finally:
        try:
            if pres is not None:
                pres.Close()
        finally:
            if app.Presentations.Count == 0:
                app.Quit()
            app = pres = None


def _hwp(hwp: Any, src: Path, out: Path, _sheets: str) -> None:
    """한글 문서를 PDF로 저장한다."""
    try:
        if not hwp.RegisterModule("FilePathCheckDLL", HWP_MODULE_NAME):
            raise ToolkitError(HWP_MODULE_HELP)
        try:
            hwp.XHwpWindows.Item(0).Visible = False
        except Exception:
            pass  # 판에 따라 창 숨기기가 없음 — 변환에는 지장 없음
        opened = _open(
            lambda: hwp.Open(str(src), "", "forceopen:true;suspendpassword:true;versionwarning:false"), src
        )
        if opened and not hwp.SaveAs(str(out), "PDF"):
            raise ToolkitError(f"한글이 PDF로 저장하지 못했습니다: {src.name}")
    finally:
        try:
            hwp.Clear(1)  # 1 = 저장하지 않고 닫기
        finally:
            hwp.Quit()
            hwp = None


_CONVERTERS: dict[str, Callable[[Any, Path, Path, str], None]] = {
    "Word": _word, "Excel": _excel, "PowerPoint": _powerpoint, "한글": _hwp,
}


def office_to_pdf(
    src: Path,
    sheets: str = "all",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """Word·Excel·PowerPoint·한글 문서를 '원본이름_PDF.pdf'로 바꾼다. sheets는 Excel용 'all' 또는 'active'."""
    program = PROGRAMS.get(src.suffix.lower())
    if program is None:
        raise ToolkitError(f"지원하지 않는 형식입니다: {src.name}")
    if not available_programs()[program]:
        raise ToolkitError(f"이 PC에 {program}이(가) 설치되어 있지 않아 변환할 수 없습니다: {src.name}")
    if program == "한글" and hwp_module_path() is None:
        raise ToolkitError(HWP_MODULE_HELP)
    check_cancel(cancel)
    out = output_path(src, "PDF", out_dir).resolve()

    import pythoncom

    watchdog = _Watchdog(EXE_NAMES[program], cancel, TIMEOUT_SEC)
    pythoncom.CoInitialize()
    try:
        app = _dispatch(PROG_IDS[program])
        watchdog.mark()
        _CONVERTERS[program](app, src.resolve(), out, sheets)
    except ToolkitError:
        out.unlink(missing_ok=True)
        raise
    except Exception as e:
        out.unlink(missing_ok=True)
        if watchdog.reason == "cancel":
            raise CancelledError() from None
        if watchdog.reason == "timeout":
            raise ToolkitError(
                f"{program} 변환이 {TIMEOUT_SEC // 60}분 안에 끝나지 않아 멈췄습니다"
                f"(암호 창이 숨어 떴거나 문서가 너무 큼): {src.name}"
            ) from None
        raise ToolkitError(f"{program} 변환에 실패했습니다: {src.name} — {_reason(e)}") from None
    finally:
        watchdog.stop()
        app = None  # noqa: F841 — CoUninitialize 전에 COM 객체를 놓음
        pythoncom.CoUninitialize()
    if not out.is_file():
        raise ToolkitError(f"{program}이(가) PDF 파일을 만들지 않았습니다: {src.name}")
    if progress:
        progress(1, 1)
    return out
