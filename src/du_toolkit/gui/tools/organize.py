"""'쪽 정리' 도구 패널: 썸네일 격자에서 회전·삭제·순서 변경·추출."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import pymupdf
from PySide6.QtCore import QCoreApplication, QSize, Qt, QThread, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap, QTransform
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from du_toolkit.core.common import ToolkitError, open_doc
from du_toolkit.core.organize import organize_pages
from du_toolkit.gui.tools import OptionsPanel, Tool

THUMB = 150  # 썸네일 긴 변(px)
IDX, ROT = Qt.ItemDataRole.UserRole, Qt.ItemDataRole.UserRole + 1
_alive: set[QThread] = set()  # 패널이 먼저 지워져도 스레드 객체가 끝날 때까지 살아 있게


class ThumbLoader(QThread):
    """한 쪽씩 저해상도로 그려 알린다. 문서는 이 스레드에서 열고 닫는다."""

    opened = Signal(int)  # 전체 쪽 수
    page = Signal(int, QImage)
    failed = Signal(str)

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = path
        self.stop = threading.Event()
        _alive.add(self)
        # finished 신호는 스레드가 아직 끝나는 중에 올 수 있다: 다 끝난 뒤 놓아야 Qt가 프로그램을 강제 종료하지 않음
        self.finished.connect(lambda: (self.wait(), _alive.discard(self)))
        QCoreApplication.instance().aboutToQuit.connect(self.halt)

    def halt(self) -> None:
        """그리기를 멈추고 끝날 때까지 기다린다."""
        self.stop.set()
        self.wait()

    def run(self) -> None:
        try:
            doc = open_doc(self.path)
        except ToolkitError as e:
            self.failed.emit(str(e))
            return
        with doc:
            self.opened.emit(doc.page_count)
            for i, p in enumerate(doc):
                if self.stop.is_set():
                    return
                pix = p.get_pixmap(matrix=pymupdf.Matrix(THUMB / max(p.rect.width, p.rect.height)), alpha=False)
                img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
                self.page.emit(i, img)


class OrganizePanel(OptionsPanel):
    """목록의 첫 번째 PDF를 썸네일로 보여 주고, 실행하면 지금 격자 상태대로 새 파일을 만든다."""

    def __init__(self) -> None:
        super().__init__()
        self.source: Path | None = None
        self.loader: ThumbLoader | None = None
        self.images: dict[int, QImage] = {}
        self.items: dict[int, QListWidgetItem] = {}
        self.page_count = 0
        self.loaded = 0

        self.grid = QListWidget()
        # 아이콘 보기는 끌어 옮기면 순서가 아니라 자리만 바뀌어서, 목록 보기를 가로로 감아 쓴다
        self.grid.setViewMode(QListView.ViewMode.ListMode)
        self.grid.setFlow(QListView.Flow.LeftToRight)
        self.grid.setWrapping(True)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setIconSize(QSize(THUMB, THUMB))
        self.grid.setSpacing(6)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.grid.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.grid.setMinimumHeight(THUMB * 2 + 40)
        self.grid.setStyleSheet("QListWidget { background: #dcdce2; }")  # 흰 쪽의 경계가 보이게

        self.status = QLabel("목록의 첫 번째 PDF를 썸네일로 보여 줍니다.")
        self.extract = QCheckBox("선택한 쪽만 저장(추출)")
        buttons = QHBoxLayout()
        for text, slot in (
            ("⟲ 왼쪽 90°", lambda: self.rotate(-90)),
            ("⟳ 오른쪽 90°", lambda: self.rotate(90)),
            ("삭제", self.delete_selected),
            ("처음 상태로", self.reset),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            buttons.addWidget(b)
        buttons.addWidget(self.extract)
        buttons.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.status)
        layout.addWidget(QLabel("끌어서 순서를 바꾸고, Ctrl·Shift로 여러 쪽을 고릅니다. 실행하면 이 상태대로 새 파일을 만듭니다."))
        layout.addLayout(buttons)
        layout.addWidget(self.grid, 1)

    # ---- 파일 읽기 ----
    def set_files(self, files: list[Path]) -> None:
        first = files[0] if files else None
        if first == self.source:
            return
        if self.loader is not None:
            self.loader.stop.set()
            self.loader = None
        self.source = first
        self.images.clear()
        self.page_count = self.loaded = 0
        self.reset()
        if first is None:
            self.status.setText("PDF를 넣으면 썸네일이 나옵니다.")
            return
        self.status.setText(f"{first.name} 읽는 중…")
        loader = ThumbLoader(first)
        loader.opened.connect(self._on_opened)
        loader.page.connect(self._on_page)
        loader.failed.connect(self.status.setText)
        self.destroyed.connect(loader.stop.set)  # 패널이 지워지면 그리기를 멈춘다
        self.loader = loader
        loader.start()

    def _on_opened(self, count: int) -> None:
        if self.sender() is self.loader:
            self.page_count = count
            self.reset()

    def _on_page(self, idx: int, img: QImage) -> None:
        if self.sender() is not self.loader:  # 예전 파일의 늦게 온 그림
            return
        self.images[idx] = img
        self.loaded += 1
        more = "" if self.loaded == self.page_count else f" (썸네일 {self.loaded}쪽 읽음)"
        self.status.setText(f"{self.source.name}: {self.page_count}쪽{more}")
        item = self.items.get(idx)
        if item is not None:
            self._paint(item)

    # ---- 편집 ----
    def _paint(self, item: QListWidgetItem) -> None:
        img = self.images.get(item.data(IDX))
        if img is not None:
            item.setIcon(QIcon(QPixmap.fromImage(img).transformed(QTransform().rotate(item.data(ROT)))))

    def reset(self) -> None:
        """처음 상태(원래 순서, 회전 없음)로 되돌린다."""
        self.grid.clear()
        self.items.clear()
        for i in range(self.page_count):
            item = QListWidgetItem(str(i + 1))
            item.setData(IDX, i)
            item.setData(ROT, 0)
            item.setSizeHint(QSize(THUMB + 40, THUMB + 12))
            self.grid.addItem(item)
            self.items[i] = item
            self._paint(item)

    def rotate(self, angle: int) -> None:
        """선택한 쪽을 돌린다."""
        for item in self.grid.selectedItems():
            item.setData(ROT, (item.data(ROT) + angle) % 360)
            self._paint(item)

    def delete_selected(self) -> None:
        """선택한 쪽을 뺀다."""
        for item in self.grid.selectedItems():
            self.items.pop(item.data(IDX), None)
            self.grid.takeItem(self.grid.row(item))

    def options(self) -> dict[str, Any]:
        extract = self.extract.isChecked()
        items = [self.grid.item(r) for r in range(self.grid.count())]
        if extract:
            items = [i for i in items if i.isSelected()]
        return {
            "source": self.source,
            "ready": self.page_count > 0,
            "pages": [(i.data(IDX), i.data(ROT)) for i in items],
            "task": "추출" if extract else "쪽정리",
        }


def _run(files, out_dir, options, progress, cancel):
    if not options["ready"] or not files or files[0] != options["source"]:
        raise ToolkitError("쪽 목록을 아직 읽지 못했습니다. 썸네일이 나온 뒤 실행하세요.")
    return organize_pages(files[0], options["pages"], options["task"], out_dir, progress, cancel)


TOOL = Tool(
    name="쪽 정리", category="정리", extensions=(".pdf",), run=_run, make_panel=OrganizePanel, per_file=False, order=55
)
