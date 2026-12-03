"""창 열림, 파일 목록, worker 완료 신호 확인."""

import shutil

from pdf_toolkit import __version__
from pdf_toolkit.core.common import ToolkitError, output_path
from pdf_toolkit.gui.main_window import MainWindow
from pdf_toolkit.gui.tools import Tool


def _copy(path, out_dir, options, progress, cancel):
    """테스트용 도구: 파일을 복사한다. 이름이 bad로 시작하면 실패."""
    if path.name.startswith("bad"):
        raise ToolkitError("일부러 실패")
    progress(1, 1)
    out = output_path(path, "복사", out_dir)
    shutil.copy(path, out)
    return out


COPY_TOOL = Tool(name="복사", category="시험", extensions=(".pdf",), run=_copy)


def test_window_opens(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.show()
    assert __version__ in win.windowTitle()
    assert "AGPL" in win.about_text() and "KIM YEONGDO" in win.about_text()


def test_file_list_filters_and_moves(qtbot, plain_pdf, korean_pdf, tmp_path):
    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    win.select_tool("복사")
    txt = tmp_path / "memo.txt"
    txt.write_text("x")
    assert win.files.add_paths([plain_pdf, korean_pdf, txt, plain_pdf]) == 2
    win.files.list.setCurrentRow(1)
    win.files.move_selected(-1)
    assert win.files.paths() == [korean_pdf, plain_pdf]


def test_worker_continues_after_failure(qtbot, plain_pdf, tmp_path):
    bad = tmp_path / "bad.pdf"
    shutil.copy(plain_pdf, bad)
    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    win.select_tool("복사")
    win.files.add_paths([bad, plain_pdf])
    win.same_dir.setChecked(True)  # 실제 설정의 저장 폴더와 상관없이
    win.start()
    qtbot.waitUntil(lambda: win.worker is None, timeout=10000)
    assert [(n, ok) for n, ok, _ in win._results] == [("bad.pdf", False), ("plain.pdf", True)]
    assert (tmp_path / "plain_복사.pdf").exists()
    assert win.progress.value() == win.progress.maximum()


def test_open_args_selects_tool_and_adds_files(qtbot, plain_pdf, tmp_path):
    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    txt = tmp_path / "memo.txt"
    txt.write_text("x")
    win.open_args(["--tool", "복사", str(plain_pdf), str(txt)])
    assert win.tool is COPY_TOOL
    assert win.files.paths() == [plain_pdf]
    assert "1개는" in win.log.toPlainText()
