"""창 열림, 파일 목록, worker 완료 신호 확인."""

import shutil

from du_toolkit import __version__
from du_toolkit.core.common import ToolkitError, output_path
from du_toolkit.gui.main_window import MainWindow
from du_toolkit.gui.tools import Tool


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


def test_file_list_expands_folders(qtbot, plain_pdf, tmp_path):
    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    win.select_tool("복사")
    sub = tmp_path / "자료 폴더" / "하위"
    sub.mkdir(parents=True)
    (tmp_path / "자료 폴더" / "b.pdf").write_bytes(plain_pdf.read_bytes())
    (sub / "a.pdf").write_bytes(plain_pdf.read_bytes())
    (sub / "memo.txt").write_text("x")
    assert win.files.add_paths([tmp_path / "자료 폴더"]) == 2
    assert [p.name for p in win.files.paths()] == ["b.pdf", "a.pdf"]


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
    assert win.last_output == tmp_path / "plain_복사.pdf" and win.open_btn.isEnabled() and win.folder_btn.isEnabled()


def test_result_buttons_off_before_run(qtbot):
    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    assert not win.open_btn.isEnabled() and not win.folder_btn.isEnabled()


def test_open_args_selects_tool_and_adds_files(qtbot, plain_pdf, tmp_path):
    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    txt = tmp_path / "memo.txt"
    txt.write_text("x")
    win.open_args(["--tool", "복사", str(plain_pdf), str(txt)])
    assert win.tool is COPY_TOOL
    assert win.files.paths() == [plain_pdf]
    assert "1개는" in win.log.toPlainText()


def test_tabs_split_tools_and_follow_selection(qtbot, tmp_path):
    img_tool = Tool(name="그림복사", category="시험", extensions=(".png",), run=_copy, group="이미지")
    both = Tool(name="그림→PDF", category="시험", extensions=(".png",), run=_copy)
    win = MainWindow(tools=[COPY_TOOL, both, img_tool])
    qtbot.addWidget(win)
    assert win.groups == ["PDF", "이미지"]

    def shown():
        return [win.tool_list.item(i).text().strip() for i in range(win.tool_list.count())
                if isinstance(win.tool_list.item(i).data(0x0100), Tool)]

    win.select_group("PDF")
    assert shown() == ["복사", "그림→PDF"]
    win.select_tool("그림복사")  # 다른 탭 도구 → 탭도 바뀜
    assert win.current_group() == "이미지" and win.tool is img_tool and shown() == ["그림복사"]

    win2 = MainWindow(tools=[COPY_TOOL, both, img_tool])
    qtbot.addWidget(win2)
    win2.select_group("PDF")
    png = tmp_path / "a.png"
    png.write_bytes(b"x")
    win2.open_args([str(png)])  # 도구 없이 이미지 → 이미지 탭
    assert win2.current_group() == "이미지"


def test_last_output_strips_note(qtbot, tmp_path):
    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    win._results = []
    win._on_file_done("a.pdf", True, f"{tmp_path / 'a_압축.pdf'}  (1 MB → 0.5 MB, 50% 감소)")
    assert win.last_output == tmp_path / "a_압축.pdf"


def test_worker_reports_units(qtbot, plain_pdf, tmp_path):
    from dataclasses import replace

    from du_toolkit.gui.worker import Worker

    worker = Worker(replace(COPY_TOOL, unit="쪽"), [plain_pdf], tmp_path, {})
    seen = []
    worker.status.connect(seen.append)
    with qtbot.waitSignal(worker.finished, timeout=10000):
        worker.start()
    worker.wait()
    qtbot.waitUntil(lambda: bool(seen), timeout=3000)
    assert seen[-1] == "plain.pdf: 1/1쪽"


def test_copy_markdown_result(qtbot, tmp_path):
    from PySide6.QtWidgets import QApplication

    win = MainWindow(tools=[COPY_TOOL])
    qtbot.addWidget(win)
    assert win.copy_btn.isHidden()
    md = tmp_path / "결과_MD.md"
    md.write_text("# 제목\n\n| 로트 | 판정 |\n", encoding="utf-8")
    win.last_output = md
    win._set_running(False)
    assert not win.copy_btn.isHidden()
    win.copy_result()
    assert QApplication.clipboard().text() == md.read_text(encoding="utf-8")
