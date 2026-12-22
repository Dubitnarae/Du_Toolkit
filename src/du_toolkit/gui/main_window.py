"""메인 창: 왼쪽 도구 목록 + 오른쪽 작업 영역."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSplitter,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from du_toolkit import APP_NAME, AUTHOR, GITHUB_REPO, LEGACY_NAME, __version__, shell, updater
from du_toolkit.gui import single_instance
from du_toolkit.gui.file_list import FileList
from du_toolkit.gui.preview import PagePreview
from du_toolkit.gui.tools import OptionsPanel, Tool, all_tools, group_order
from du_toolkit.gui.update_worker import UpdateCheckWorker, UpdateDownloadWorker
from du_toolkit.gui.worker import Worker

LIBRARIES = (
    ("PySide6 (Qt 6)", "LGPL-3.0"),
    ("pikepdf (qpdf)", "MPL-2.0"),
    ("PyMuPDF", "AGPL-3.0"),
    ("pywin32", "PSF-2.0"),
    ("Pillow", "MIT-CMU"),
    ("onnxruntime", "MIT"),
    ("openpyxl", "MIT"),
    ("OpenCV (opencv-python-headless)", "Apache-2.0"),
    ("AI 모델(처음 쓸 때 받음): YuNet 얼굴 찾기", "MIT"),
    ("AI 모델: ISNet 배경 제거(DIS)", "Apache-2.0"),
    ("AI 모델: Real-ESRGAN general x4v3", "BSD-3-Clause"),
    ("pillow-heif (libheif·libde265 LGPL-3.0, x265 GPL-2.0+)", "BSD-3-Clause"),
    ("Tesseract 언어 데이터 (tessdata_fast kor·eng)", "Apache-2.0"),
    ("kordoc (한글·PDF·Office → Markdown)", "MIT"),
    ("Node.js (kordoc 실행, 인터넷 차단 모드)", "MIT"),
    ("MarkItDown (PowerPoint·HTML·CSV → Markdown)", "MIT"),
    ("python-pptx · magika", "MIT · Apache-2.0"),
)


def settings() -> QSettings:
    """프로그램 설정 저장소."""
    return QSettings("Dubitnarae", "Du_Toolkit")


def migrate_settings(old: QSettings | None = None, new: QSettings | None = None) -> None:
    """v1.x(PDF_Toolkit) 설정을 처음 한 번 새 이름 설정으로 옮긴다."""
    old = old or QSettings("Dubitnarae", LEGACY_NAME)
    new = new or settings()
    if new.allKeys() or not old.allKeys():
        return
    for k in old.allKeys():
        new.setValue(k, old.value(k))


class MainWindow(QMainWindow):
    """도구를 고르고, 파일을 넣고, 실행하는 창."""

    def __init__(self, tools: list[Tool] | None = None) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        self.resize(1200, 820)
        self.tools = all_tools() if tools is None else tools
        self.tool: Tool | None = None
        self.panel: OptionsPanel | None = None
        self.worker: Worker | None = None
        self._results: list[tuple[str, bool, str]] = []
        self._update_check: UpdateCheckWorker | None = None
        self._update_dl: UpdateDownloadWorker | None = None

        # 왼쪽: 탭(PDF·이미지) + 도구 목록 (분류 제목 + 도구)
        self.groups = group_order(self.tools)
        self.tabs = QTabBar()
        for g in self.groups:
            self.tabs.addTab(g)
        self.tabs.setVisible(len(self.groups) > 1)
        self.tool_list = QListWidget()
        self.tool_list.currentItemChanged.connect(self._on_tool_changed)
        last = settings().value("tab", "", str)
        if last in self.groups:
            self.tabs.setCurrentIndex(self.groups.index(last))
        self._fill_tools()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        left = QWidget()
        left.setMaximumWidth(220)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(self.tabs)
        ll.addWidget(self.tool_list)

        # 오른쪽: 작업 영역
        self.title = QLabel("왼쪽에서 도구를 고르세요." if self.tools else "아직 등록된 도구가 없습니다.")
        tf = self.title.font()
        tf.setPointSize(tf.pointSize() + 4)
        tf.setBold(True)
        self.title.setFont(tf)

        self.files = FileList()
        # 목록 변화를 모아 한 번만 알린다(위·아래 이동 중 잠깐 빠진 상태는 넘긴다)
        self._files_timer = QTimer(self)
        self._files_timer.setSingleShot(True)
        self._files_timer.setInterval(0)
        self._files_timer.timeout.connect(self._notify_files)
        model = self.files.list.model()
        for sig in (model.rowsInserted, model.rowsRemoved, model.rowsMoved, model.modelReset):
            sig.connect(self._files_timer.start)
        self.options_box = QGroupBox("옵션")
        self.options_layout = QVBoxLayout(self.options_box)

        self.same_dir = QRadioButton("원본과 같은 폴더")
        self.other_dir = QRadioButton("지정 폴더:")
        group = QButtonGroup(self)
        group.addButton(self.same_dir)
        group.addButton(self.other_dir)
        self.dir_edit = QLineEdit(settings().value("out_dir", "", str))
        browse = QPushButton("찾아보기…")
        browse.clicked.connect(self._browse_dir)
        (self.other_dir if settings().value("use_out_dir", False, bool) else self.same_dir).setChecked(True)
        out_box = QGroupBox("저장 위치")
        out_row = QHBoxLayout(out_box)
        out_row.addWidget(self.same_dir)
        out_row.addWidget(self.other_dir)
        out_row.addWidget(self.dir_edit, 1)
        out_row.addWidget(browse)

        self.run_btn = QPushButton("실행")
        self.cancel_btn = QPushButton("취소")
        self.run_btn.clicked.connect(self.start)
        self.cancel_btn.clicked.connect(self.cancel)
        self.open_btn = QPushButton("결과 열기")
        self.folder_btn = QPushButton("폴더 열기")
        self.open_btn.setToolTip("마지막으로 만든 결과 파일을 엽니다.")
        self.folder_btn.setToolTip("마지막으로 만든 결과가 있는 폴더를 열고 그 파일을 골라 둡니다.")
        self.copy_btn = QPushButton("결과 복사")
        self.copy_btn.setToolTip("마지막으로 만든 Markdown(.md) 글을 클립보드로 복사합니다(AI 채팅에 붙여 넣기).")
        self.copy_btn.clicked.connect(self.copy_result)
        self.copy_btn.setVisible(False)
        self.open_btn.clicked.connect(self.open_result)
        self.folder_btn.clicked.connect(self.open_result_folder)
        self.last_output: Path | None = None
        self.progress = QProgressBar()
        run_row = QHBoxLayout()
        run_row.addWidget(self.progress, 1)
        run_row.addWidget(self.run_btn)
        run_row.addWidget(self.cancel_btn)
        run_row.addWidget(self.copy_btn)
        run_row.addWidget(self.open_btn)
        run_row.addWidget(self.folder_btn)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("결과가 여기에 표시됩니다.")

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.addWidget(self.title)
        rl.addWidget(self.files, 3)
        rl.addWidget(self.options_box)
        self.right_layout = rl
        rl.addWidget(out_box)
        rl.addLayout(run_row)
        rl.addWidget(self.log, 2)

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)

        about = QAction("정보", self)
        about.triggered.connect(self.show_about)
        check_update = QAction("업데이트 확인", self)
        check_update.triggered.connect(lambda: self.check_updates(silent=False))
        self.sendto_act = QAction("보내기 메뉴에 추가", self, checkable=True)
        self.sendto_act.setChecked(shell.sendto_link().exists())
        self.sendto_act.toggled.connect(self._toggle_sendto)
        self.context_act = QAction("우클릭 메뉴 등록", self, checkable=True)
        self.context_act.setChecked(shell.context_menu_registered())
        self.context_act.toggled.connect(self._toggle_context_menu)
        settings_menu = self.menuBar().addMenu("설정")
        settings_menu.addAction(self.sendto_act)
        settings_menu.addAction(self.context_act)
        help_menu = self.menuBar().addMenu("도움말")
        help_menu.addAction(check_update)
        help_menu.addAction(about)

        self._set_running(False)

    # ---- 탭·도구 선택 ----
    def current_group(self) -> str:
        """지금 고른 탭 이름."""
        return self.groups[self.tabs.currentIndex()] if self.groups else ""

    def _fill_tools(self) -> None:
        """지금 탭의 도구로 목록을 채운다."""
        group = self.current_group()
        self.tool_list.blockSignals(True)
        self.tool_list.clear()
        category = None
        for tool in self.tools:
            if tool.group != group:
                continue
            if tool.category != category:
                category = tool.category
                header = QListWidgetItem(category)
                header.setFlags(Qt.ItemFlag.NoItemFlags)
                f = header.font()
                f.setBold(True)
                header.setFont(f)
                self.tool_list.addItem(header)
            item = QListWidgetItem("  " + tool.name)
            item.setData(Qt.ItemDataRole.UserRole, tool)
            self.tool_list.addItem(item)
            if tool is self.tool:
                self.tool_list.setCurrentItem(item)
        self.tool_list.blockSignals(False)

    def _on_tab_changed(self, _index: int) -> None:
        settings().setValue("tab", self.current_group())
        self._fill_tools()

    def select_group(self, group: str) -> None:
        """이름으로 탭을 고른다."""
        if group in self.groups:
            self.tabs.setCurrentIndex(self.groups.index(group))

    def _on_tool_changed(self, item: QListWidgetItem | None, _prev: QListWidgetItem | None = None) -> None:
        tool = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not isinstance(tool, Tool):
            return
        self.tool = tool
        self.title.setText(tool.name)
        self.files.set_extensions(tool.extensions)
        if self.panel is not None:
            self.panel.deleteLater()
        self.panel = tool.make_panel()
        self.options_layout.addWidget(self.panel)
        # 미리보기가 있는 도구는 옵션 칸이 세로로 넓게(파일 목록은 조금 줄임)
        has_preview = self.panel.findChild(PagePreview) is not None
        self.right_layout.setStretchFactor(self.options_box, 6 if has_preview else 0)
        self.right_layout.setStretchFactor(self.files, 1 if has_preview else 3)
        self.right_layout.setStretchFactor(self.log, 1 if has_preview else 2)
        self._notify_files()
        self._set_running(False)

    def _notify_files(self) -> None:
        if self.panel is not None:
            self.panel.set_files(self.files.paths())

    def select_tool(self, name: str) -> None:
        """이름으로 도구를 고른다(다른 탭 도구면 탭도 바꾼다)."""
        tool = next((t for t in self.tools if t.name == name), None)
        if tool is None:
            return
        self.select_group(tool.group)
        for i in range(self.tool_list.count()):
            t = self.tool_list.item(i).data(Qt.ItemDataRole.UserRole)
            if isinstance(t, Tool) and t.name == name:
                self.tool_list.setCurrentRow(i)
                return

    def open_args(self, args: list[str]) -> None:
        """실행 인자(탐색기 보내기·우클릭 메뉴)를 받는다: [--tool 도구이름] 파일…"""
        args = list(args)
        if len(args) >= 2 and args[0] == "--tool":
            self.select_tool(args[1])
            args = args[2:]
        if not args:
            return
        if self.tool is None:  # 도구를 안 골랐으면 파일을 받는 탭으로 (이미지는 PDF 탭에도 있어 뒤쪽 탭 우선)
            ext = Path(args[0]).suffix.lower()
            hit = [g for g in self.groups if any(t.group == g and ext in t.extensions for t in self.tools)]
            if hit:
                self.select_group(hit[-1])
        added = self.files.add_paths(args)
        if added < len(args):
            self.log.appendPlainText(f"받은 파일 {len(args)}개 중 {len(args) - added}개는 이 도구에 맞지 않거나 이미 있어 뺐습니다.")
        self.raise_()
        self.activateWindow()

    # ---- 탐색기 연동 ----
    def tools_by_ext(self) -> dict[str, list[str]]:
        """확장자마다 그 파일을 받는 도구 이름(우클릭 메뉴용)."""
        by_ext: dict[str, list[str]] = {}
        for t in self.tools:
            for e in t.extensions:
                by_ext.setdefault(e, []).append(t.name)
        return by_ext

    def _toggle_sendto(self, on: bool) -> None:
        self._shell_change(self.sendto_act, on, lambda: shell.add_sendto() if on else shell.remove_sendto(),
                           "보내기 메뉴에 넣었습니다. 파일 우클릭 → 보내기 → Du_Toolkit" if on else "보내기 메뉴에서 뺐습니다.")

    def _toggle_context_menu(self, on: bool) -> None:
        by_ext = self.tools_by_ext()
        self._shell_change(
            self.context_act, on,
            lambda: shell.register_context_menu(by_ext) if on else shell.unregister_context_menu(list(by_ext)),
            "우클릭 메뉴를 등록했습니다. 파일 우클릭 → Du_Toolkit ▸ 도구 (Windows 11은 '더 많은 옵션 표시' 안)"
            if on else "우클릭 메뉴를 지웠습니다.",
        )

    def _shell_change(self, act: QAction, on: bool, do, done_msg: str) -> None:
        try:
            do()
        except Exception as e:  # 레지스트리·바로가기 실패는 체크 표시만 되돌리고 알린다
            act.blockSignals(True)
            act.setChecked(not on)
            act.blockSignals(False)
            QMessageBox.warning(self, APP_NAME, f"바꾸지 못했습니다: {e}")
            return
        self.log.appendPlainText(done_msg)

    # ---- 저장 위치 ----
    def _browse_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "저장 폴더 고르기", self.dir_edit.text())
        if d:
            self.dir_edit.setText(d)
            self.other_dir.setChecked(True)

    def out_dir(self) -> Path | None:
        """저장 폴더. 원본과 같은 폴더면 None."""
        if self.same_dir.isChecked():
            return None
        return Path(self.dir_edit.text())

    # ---- 실행 ----
    def start(self) -> None:
        """선택한 도구로 목록의 파일을 처리한다."""
        if self.tool is None or self.panel is None:
            return
        files = self.files.paths()
        if not files:
            QMessageBox.information(self, APP_NAME, "처리할 파일을 넣어 주세요.")
            return
        out = self.out_dir()
        if out is not None and not out.is_dir():
            QMessageBox.warning(self, APP_NAME, "저장 폴더가 없습니다. 폴더를 다시 골라 주세요.")
            return
        s = settings()
        s.setValue("use_out_dir", out is not None)
        s.setValue("out_dir", self.dir_edit.text())

        self._results = []
        self.log.appendPlainText(f"── {self.tool.name}: 파일 {len(files)}개 시작")
        self.worker = Worker(self.tool, files, out, self.panel.options())
        self.worker.progress.connect(lambda done, total: (self.progress.setMaximum(total), self.progress.setValue(done)))
        self.worker.file_done.connect(self._on_file_done)
        self.worker.status.connect(lambda text: self.progress.setFormat(f"%p%   {text}"))
        self.progress.setFormat("%p%")
        self.worker.finished.connect(self._on_finished)
        self._set_running(True)
        self.worker.start()

    def cancel(self) -> None:
        """실행 중인 작업에 취소를 요청한다."""
        if self.worker is not None:
            self.worker.cancel()

    def _on_file_done(self, name: str, ok: bool, detail: str) -> None:
        self._results.append((name, ok, detail))
        if ok:
            self.last_output = Path(detail.split("  (", 1)[0])  # 도구가 붙인 '  (설명)'은 뗀다
        self.log.appendPlainText(f"{'성공' if ok else '실패'}  {name}  →  {detail}")

    def _on_finished(self) -> None:
        ok = sum(1 for r in self._results if r[1])
        self.log.appendPlainText(f"── 끝: 성공 {ok}개, 실패 {len(self._results) - ok}개\n")
        if self.worker is not None:
            self.worker.wait()  # 스레드가 다 끝난 뒤 놓는다(끝나는 중에 지우면 Qt가 강제 종료)
        self.progress.setFormat("%p%")
        self.worker = None
        self._set_running(False)

    def _set_running(self, running: bool) -> None:
        self.run_btn.setEnabled(not running and self.tool is not None)
        self.cancel_btn.setEnabled(running)
        has_result = not running and self.last_output is not None and self.last_output.exists()
        self.open_btn.setEnabled(has_result)
        self.folder_btn.setEnabled(has_result)
        self.copy_btn.setVisible(has_result and self.last_output.suffix.lower() == ".md")
        self.tool_list.setEnabled(not running)
        self.tabs.setEnabled(not running)

    def open_result(self) -> None:
        """마지막 결과 파일(또는 폴더)을 연결된 프로그램으로 연다."""
        if self.last_output is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_output)))

    def copy_result(self) -> None:
        """마지막 결과 Markdown 을 클립보드로 복사한다."""
        if self.last_output is not None and self.last_output.suffix.lower() == ".md":
            text = self.last_output.read_text(encoding="utf-8")
            QApplication.clipboard().setText(text)
            self.log.appendPlainText(f"클립보드에 복사했습니다({len(text):,}자): {self.last_output.name}")

    def open_result_folder(self) -> None:
        """탐색기에서 마지막 결과를 골라 둔 채로 연다."""
        if self.last_output is not None:
            subprocess.Popen(["explorer", f"/select,{self.last_output}"])

    # ---- 정보 ----
    def about_text(self) -> str:
        """정보 창 내용."""
        libs = "".join(f"<li>{n} — {lic}</li>" for n, lic in LIBRARIES)
        url = f"https://github.com/{GITHUB_REPO}"
        return (
            f"<h3>{APP_NAME} v{__version__}</h3>"
            f"<p>회사 문서를 외부 사이트에 올리지 않고 PC 안에서 처리하는 PDF·이미지 도구</p>"
            f"<p>개발자: {AUTHOR}</p>"
            f"<p>이 프로그램은 GNU AGPL-3.0 라이선스로 배포됩니다.<br>"
            f"소스 코드: <a href='{url}'>{url}</a></p>"
            f"<p>사용 라이브러리</p><ul>{libs}</ul>"
        )

    def show_about(self) -> None:
        """도움말 > 정보 창을 띄운다."""
        QMessageBox.about(self, f"{APP_NAME} 정보", self.about_text())

    # ---- 업데이트 ----
    def check_updates(self, silent: bool) -> None:
        """새 버전 확인. silent: 시작할 때 자동 확인 — 실패하거나 최신이면 아무것도 띄우지 않는다."""
        if self._update_check is not None and self._update_check.isRunning():
            return
        w = UpdateCheckWorker(self)
        w.found.connect(lambda rel: self._on_update_found(rel, silent))
        w.failed.connect(lambda msg: None if silent else QMessageBox.warning(self, "업데이트", msg))
        self._update_check = w
        w.start()

    def _on_update_found(self, rel, silent: bool) -> None:
        if rel is None:
            if not silent:
                QMessageBox.information(self, "업데이트", f"지금 쓰는 v{__version__}이 최신 버전입니다.")
            return
        if silent and settings().value("update/skip_version") == rel.version:
            return
        box = QMessageBox(self)
        box.setWindowTitle("업데이트")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"새 버전 <b>v{rel.version}</b>이 있습니다(지금 v{__version__}).<br>지금 업데이트할까요?")
        box.setInformativeText("업데이트하면 프로그램을 닫고 새 버전으로 바꾼 뒤 다시 엽니다. 설정은 그대로입니다.")
        if rel.notes:
            box.setDetailedText(rel.notes)
        b_now = box.addButton("지금 업데이트", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("나중에", QMessageBox.ButtonRole.RejectRole)
        b_skip = box.addButton("이 버전 건너뛰기", QMessageBox.ButtonRole.DestructiveRole) if silent else None
        box.exec()
        if box.clickedButton() is b_now:
            self.start_update(rel)
        elif b_skip is not None and box.clickedButton() is b_skip:
            settings().setValue("update/skip_version", rel.version)

    def start_update(self, rel) -> None:
        """새 버전을 내려받아 설치하고 프로그램을 다시 연다."""
        ok, why = updater.can_self_update()
        if not ok:
            if QMessageBox.question(self, "업데이트", why + "\n\n릴리스 페이지를 열까요?") == QMessageBox.StandardButton.Yes:
                QDesktopServices.openUrl(QUrl(rel.page_url or f"https://github.com/{GITHUB_REPO}/releases"))
            return
        if self.worker is not None:
            QMessageBox.information(self, "업데이트", "작업이 끝난 뒤 다시 업데이트해 주세요.")
            return
        dlg = QProgressDialog(f"v{rel.version} 내려받는 중…", "취소", 0, 0, self)
        dlg.setWindowTitle("업데이트")
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(0)
        w = UpdateDownloadWorker(rel, self)
        self._update_dl = w
        cancelled: list[bool] = []

        def on_progress(done_kb: int, total_kb: int) -> None:
            if total_kb and not cancelled:
                dlg.setMaximum(total_kb)
                dlg.setValue(min(done_kb, total_kb))
                dlg.setLabelText(f"v{rel.version} 내려받는 중… {done_kb / 1024:.0f} / {total_kb / 1024:.0f} MB")

        def finish() -> None:
            dlg.canceled.disconnect()  # 진행 창은 닫힐 때도 canceled를 내보내 '취소'로 잘못 처리됐다
            dlg.close()

        def on_ready(app_dir: str) -> None:
            finish()
            if cancelled:
                return
            QMessageBox.information(self, "업데이트",
                                    f"v{rel.version}을 설치합니다. 프로그램이 잠시 닫혔다가 새 버전으로 다시 열립니다.")
            updater.launch_apply(Path(app_dir), updater.install_dir())
            self.close()
            QApplication.quit()

        def on_failed(msg: str) -> None:
            finish()
            if not cancelled:
                QMessageBox.warning(self, "업데이트", msg)

        w.progress.connect(on_progress)
        w.ready.connect(on_ready)
        w.failed.connect(on_failed)
        dlg.canceled.connect(lambda: cancelled.append(True))
        w.start()

    def closeEvent(self, e) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait()
        for w in (self._update_check, self._update_dl):
            if w is not None:
                w.wait(3000)  # 업데이트 확인은 8초 안에 끝난다
        super().closeEvent(e)


def main() -> int:
    """GUI를 실행한다."""
    app = QApplication(sys.argv)
    args = sys.argv[1:]
    lock = single_instance.claim()
    if lock is None and args and single_instance.send(args):
        return 0  # 떠 있는 창에 넘김
    font = QFont(app.font())
    font.setFamilies(["Pretendard", "Noto Sans KR", "Malgun Gothic"])
    app.setFont(font)
    icon = Path(__file__).resolve().parents[1] / "icon.ico"
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    updater.cleanup()  # 지난 업데이트의 임시·백업 폴더
    migrate_settings()
    win = MainWindow()
    if getattr(sys, "frozen", False):  # 폴더를 옮겼거나 업데이트로 도구가 늘었을 때 경로·목록을 새로 맞춘다
        try:
            had_menu, had_send = shell.remove_legacy(list(win.tools_by_ext()))  # v1.x 이름 메뉴는 새 이름으로
            if had_menu or shell.context_menu_registered():
                shell.register_context_menu(win.tools_by_ext())
            if had_send or shell.sendto_link().exists():
                shell.add_sendto()
        except Exception:
            pass
    receiver = single_instance.Receiver(win.open_args) if lock else None  # noqa: F841 (창이 닫힐 때까지 쥐고 있음)
    win.open_args(args)
    win.show()
    win.check_updates(silent=True)
    return app.exec()
