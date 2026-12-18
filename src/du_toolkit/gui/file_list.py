"""드래그&드롭 파일 목록과 추가/제거/이동 버튼."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class _DropList(QListWidget):
    """탐색기에서 끌어 온 파일을 받고, 목록 안에서는 끌어서 순서를 바꾼다."""

    def __init__(self, owner: FileList) -> None:
        super().__init__()
        self._owner = owner
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, e: QDragEnterEvent) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragEnterEvent(e)

    def dragMoveEvent(self, e: QDragMoveEvent) -> None:
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
        else:
            super().dragMoveEvent(e)

    def dropEvent(self, e: QDropEvent) -> None:
        if e.mimeData().hasUrls():
            self._owner.add_paths(Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile())
            e.acceptProposedAction()
        else:
            super().dropEvent(e)


def _expand(paths) -> list[Path]:
    """폴더는 안의 파일(하위 폴더 포함, 이름순)로 펼친다."""
    out: list[Path] = []
    for p in map(Path, paths):
        # shortcut: 아주 큰 폴더(드라이브 통째)는 펼치는 동안 창이 멈춤, 그런 일이 생기면 스레드로
        out.extend(sorted(q for q in p.rglob("*") if q.is_file()) if p.is_dir() else [p])
    return out


class FileList(QWidget):
    """처리할 파일 목록. 받는 확장자는 도구마다 set_extensions()로 바꾼다."""

    def __init__(self) -> None:
        super().__init__()
        self.extensions: tuple[str, ...] = ()
        self.list = _DropList(self)
        self.list.setToolTip("파일을 여기에 끌어 넣으세요. 목록 안에서 끌어서 순서를 바꿀 수 있습니다.")

        buttons = QVBoxLayout()
        for text, slot in (
            ("추가…", self._browse),
            ("폴더 추가…", self._browse_folder),
            ("제거", self.remove_selected),
            ("위로", lambda: self.move_selected(-1)),
            ("아래로", lambda: self.move_selected(1)),
            ("모두 지우기", self.list.clear),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            buttons.addWidget(b)
        buttons.addStretch()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.list, 1)
        layout.addLayout(buttons)

    def set_extensions(self, extensions: tuple[str, ...]) -> None:
        """받을 확장자(소문자, 점 포함)를 정한다."""
        self.extensions = extensions

    def add_paths(self, paths) -> int:
        """파일을 목록에 넣는다(폴더는 하위 폴더까지 펼침). 확장자가 안 맞거나 이미 있는 파일은 빼고, 넣은 개수를 돌려준다."""
        have = set(self.paths())
        added = 0
        for p in _expand(paths):
            if not p.is_file() or p in have:
                continue
            if self.extensions and p.suffix.lower() not in self.extensions:
                continue
            item = QListWidgetItem(p.name)
            item.setData(Qt.ItemDataRole.UserRole, str(p))
            item.setToolTip(str(p))
            self.list.addItem(item)
            have.add(p)
            added += 1
        return added

    def paths(self) -> list[Path]:
        """목록 순서대로 파일 경로."""
        return [Path(self.list.item(i).data(Qt.ItemDataRole.UserRole)) for i in range(self.list.count())]

    def remove_selected(self) -> None:
        """선택한 파일을 목록에서 뺀다."""
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))

    def move_selected(self, step: int) -> None:
        """선택한 파일을 위(-1)나 아래(+1)로 한 칸 옮긴다."""
        rows = sorted((self.list.row(i) for i in self.list.selectedItems()), reverse=step > 0)
        limit = 0 if step < 0 else self.list.count() - 1
        if not rows or rows[0] == limit:
            return
        for r in rows:
            self.list.insertItem(r + step, self.list.takeItem(r))
            self.list.item(r + step).setSelected(True)

    def _browse_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "폴더 추가(하위 폴더 포함)")
        if folder:
            self.add_paths([folder])

    def _browse(self) -> None:
        pattern = " ".join(f"*{e}" for e in self.extensions) or "*"
        files, _ = QFileDialog.getOpenFileNames(self, "파일 추가", "", f"받는 파일 ({pattern})")
        self.add_paths(files)
