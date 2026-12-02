"""메인 창: 왼쪽 도구 목록 + 오른쪽 작업 영역."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QFont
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
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from pdf_toolkit import APP_NAME, AUTHOR, GITHUB_REPO, __version__
from pdf_toolkit.gui.file_list import FileList
from pdf_toolkit.gui.tools import OptionsPanel, Tool, all_tools
from pdf_toolkit.gui.worker import Worker

LIBRARIES = (
    ("PySide6 (Qt 6)", "LGPL-3.0"),
    ("pikepdf (qpdf)", "MPL-2.0"),
    ("PyMuPDF", "AGPL-3.0"),
)


def settings() -> QSettings:
    """프로그램 설정 저장소."""
    return QSettings("Dubitnarae", "PDF_Toolkit")


class MainWindow(QMainWindow):
    """도구를 고르고, 파일을 넣고, 실행하는 창."""

    def __init__(self, tools: list[Tool] | None = None) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        self.resize(1000, 680)
        self.tools = all_tools() if tools is None else tools
        self.tool: Tool | None = None
        self.panel: OptionsPanel | None = None
        self.worker: Worker | None = None
        self._results: list[tuple[str, bool, str]] = []

        # 왼쪽: 도구 목록 (분류 제목 + 도구)
        self.tool_list = QListWidget()
        self.tool_list.setMaximumWidth(220)
        category = None
        for tool in self.tools:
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
        self.tool_list.currentItemChanged.connect(self._on_tool_changed)

        # 오른쪽: 작업 영역
        self.title = QLabel("왼쪽에서 도구를 고르세요." if self.tools else "아직 등록된 도구가 없습니다.")
        tf = self.title.font()
        tf.setPointSize(tf.pointSize() + 4)
        tf.setBold(True)
        self.title.setFont(tf)

        self.files = FileList()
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
        self.progress = QProgressBar()
        run_row = QHBoxLayout()
        run_row.addWidget(self.progress, 1)
        run_row.addWidget(self.run_btn)
        run_row.addWidget(self.cancel_btn)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("결과가 여기에 표시됩니다.")

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.addWidget(self.title)
        rl.addWidget(self.files, 3)
        rl.addWidget(self.options_box)
        rl.addWidget(out_box)
        rl.addLayout(run_row)
        rl.addWidget(self.log, 2)

        splitter = QSplitter()
        splitter.addWidget(self.tool_list)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)

        about = QAction("정보", self)
        about.triggered.connect(self.show_about)
        self.menuBar().addMenu("도움말").addAction(about)

        self._set_running(False)

    # ---- 도구 선택 ----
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
        self._set_running(False)

    def select_tool(self, name: str) -> None:
        """이름으로 도구를 고른다."""
        for i in range(self.tool_list.count()):
            t = self.tool_list.item(i).data(Qt.ItemDataRole.UserRole)
            if isinstance(t, Tool) and t.name == name:
                self.tool_list.setCurrentRow(i)
                return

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
        self.worker.finished.connect(self._on_finished)
        self._set_running(True)
        self.worker.start()

    def cancel(self) -> None:
        """실행 중인 작업에 취소를 요청한다."""
        if self.worker is not None:
            self.worker.cancel()

    def _on_file_done(self, name: str, ok: bool, detail: str) -> None:
        self._results.append((name, ok, detail))
        self.log.appendPlainText(f"{'성공' if ok else '실패'}  {name}  →  {detail}")

    def _on_finished(self) -> None:
        ok = sum(1 for r in self._results if r[1])
        self.log.appendPlainText(f"── 끝: 성공 {ok}개, 실패 {len(self._results) - ok}개\n")
        self.worker = None
        self._set_running(False)

    def _set_running(self, running: bool) -> None:
        self.run_btn.setEnabled(not running and self.tool is not None)
        self.cancel_btn.setEnabled(running)
        self.tool_list.setEnabled(not running)

    # ---- 정보 ----
    def about_text(self) -> str:
        """정보 창 내용."""
        libs = "".join(f"<li>{n} — {lic}</li>" for n, lic in LIBRARIES)
        url = f"https://github.com/{GITHUB_REPO}"
        return (
            f"<h3>{APP_NAME} v{__version__}</h3>"
            f"<p>회사 문서를 외부 사이트에 올리지 않고 PC 안에서 처리하는 PDF 도구</p>"
            f"<p>개발자: {AUTHOR}</p>"
            f"<p>이 프로그램은 GNU AGPL-3.0 라이선스로 배포됩니다.<br>"
            f"소스 코드: <a href='{url}'>{url}</a></p>"
            f"<p>사용 라이브러리</p><ul>{libs}</ul>"
        )

    def show_about(self) -> None:
        """도움말 > 정보 창을 띄운다."""
        QMessageBox.about(self, f"{APP_NAME} 정보", self.about_text())

    def closeEvent(self, e) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait()
        super().closeEvent(e)


def main() -> int:
    """GUI를 실행한다."""
    app = QApplication(sys.argv)
    font = QFont(app.font())
    font.setFamilies(["Pretendard", "Noto Sans KR", "Malgun Gothic"])
    app.setFont(font)
    win = MainWindow()
    win.show()
    return app.exec()
