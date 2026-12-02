"""Office·한글 문서 → PDF. 이 PC에 설치된 Word·Excel·PowerPoint·한글을 COM으로 불러 변환한다."""

from __future__ import annotations

import threading
import winreg
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pdf_toolkit.core.common import Progress, ToolkitError, check_cancel, output_path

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
WRONG_PASSWORD = "\u0001pdf_toolkit\u0001"
MSO_FORCE_DISABLE_MACROS = 3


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


def _word(src: Path, out: Path, _sheets: str) -> None:
    """Word 문서를 PDF로 내보낸다."""
    app = _dispatch(PROG_IDS["Word"])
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


def _excel(src: Path, out: Path, sheets: str) -> None:
    """Excel 통합 문서(전체 시트 또는 활성 시트)를 PDF로 내보낸다."""
    app = _dispatch(PROG_IDS["Excel"])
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


def _powerpoint(src: Path, out: Path, _sheets: str) -> None:
    """PowerPoint 프레젠테이션을 PDF로 저장한다."""
    # PowerPoint는 인스턴스가 하나뿐이라 DispatchEx도 사용자가 띄운 것을 받는다 → 그때는 끄지 않는다
    app = _dispatch(PROG_IDS["PowerPoint"])
    pres = None
    try:
        app.DisplayAlerts = 1  # ppAlertsNone
        app.AutomationSecurity = MSO_FORCE_DISABLE_MACROS
        # shortcut: 암호 걸린 pptx는 비밀번호 창이 뜰 수 있음, 실제로 멈추면 'file::암호::' 방식 시험
        pres = _open(lambda: app.Presentations.Open(
            FileName=str(src), ReadOnly=True, Untitled=False, WithWindow=False,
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


def _hwp(src: Path, out: Path, _sheets: str) -> None:
    """한글 문서를 PDF로 저장한다."""
    hwp = _dispatch(PROG_IDS["한글"])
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


_CONVERTERS: dict[str, Callable[[Path, Path, str], None]] = {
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
    check_cancel(cancel)  # 변환이 시작되면 프로그램 안이라 중간에 멈출 수 없다
    out = output_path(src, "PDF", out_dir).resolve()

    import pythoncom

    pythoncom.CoInitialize()
    try:
        _CONVERTERS[program](src.resolve(), out, sheets)
    except ToolkitError:
        out.unlink(missing_ok=True)
        raise
    except Exception as e:
        out.unlink(missing_ok=True)
        raise ToolkitError(f"{program} 변환에 실패했습니다: {src.name} — {_reason(e)}") from None
    finally:
        pythoncom.CoUninitialize()
    if not out.is_file():
        raise ToolkitError(f"{program}이(가) PDF 파일을 만들지 않았습니다: {src.name}")
    if progress:
        progress(1, 1)
    return out
