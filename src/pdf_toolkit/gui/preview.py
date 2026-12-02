"""편집 도구 옆의 쪽 미리보기. 실제 저장과 같은 core 함수를 메모리의 사본에 적용해 그린다."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pymupdf
from PySide6.QtCore import QCoreApplication, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel

from pdf_toolkit.core.common import ToolkitError, open_doc

# 문서(메모리에서만 고침)를 받아 고치고, 보여 줄 쪽 번호(0부터) 또는 (쪽 번호, 알림 문구)를 돌려준다
Draw = Callable[[pymupdf.Document], int | tuple[int, str]]
SIZE = 300  # 미리보기 긴 변(px)
_alive: set[QThread] = set()  # 패널이 먼저 지워져도 스레드 객체가 끝날 때까지 살아 있게


class _Render(QThread):
    """문서를 이 스레드에서 열어 draw를 적용하고 한 쪽을 그린다."""

    done = Signal(int, QImage, str, str)  # 순번, 그림, 오류 문구, 알림 문구

    def __init__(self, serial: int, path: Path, draw: Draw) -> None:
        super().__init__()
        self.serial, self.path, self.draw = serial, path, draw
        _alive.add(self)
        self.finished.connect(lambda: _alive.discard(self))
        QCoreApplication.instance().aboutToQuit.connect(self.wait)

    def run(self) -> None:
        try:
            with open_doc(self.path) as doc:
                shown = self.draw(doc)
                index, note = shown if isinstance(shown, tuple) else (shown, "")
                page = doc[index]
                pix = page.get_pixmap(matrix=pymupdf.Matrix(SIZE / max(page.rect.width, page.rect.height)), alpha=False)
                img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
            self.done.emit(self.serial, img, "", note)
        except ToolkitError as e:
            self.done.emit(self.serial, QImage(), str(e), "")
        except Exception as e:  # 미리보기 실패가 창을 멈추게 하지 않게
            self.done.emit(self.serial, QImage(), f"미리보기를 그리지 못했습니다: {e}", "")


class PagePreview(QLabel):
    """set_source()로 PDF를, set_draw()로 적용할 편집을 정하면 잠시 뒤 다시 그린다."""

    noted = Signal(str)  # draw가 돌려준 알림 문구(오류면 빈 문구)

    def __init__(self) -> None:
        super().__init__("PDF를 넣으면 미리보기가 나옵니다.")
        self.setFixedSize(SIZE + 8, SIZE + 8)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setStyleSheet("QLabel { background: #dcdce2; color: #444; }")  # 흰 쪽의 경계가 보이게
        self.source: Path | None = None
        self.draw: Draw = lambda doc: 0
        self.serial = 0
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(300)  # 옵션을 연달아 바꿀 때 한 번만 그린다
        self.timer.timeout.connect(self._render)

    def set_source(self, path: Path | None) -> None:
        """미리 볼 PDF(None이면 비움)."""
        if path != self.source:
            self.source = path
            self.timer.start()

    def set_draw(self, draw: Draw) -> None:
        """적용할 편집을 바꾼다."""
        self.draw = draw
        self.timer.start()

    def _render(self) -> None:
        self.serial += 1
        if self.source is None:
            self.clear()
            self.setText("PDF를 넣으면 미리보기가 나옵니다.")
            self.noted.emit("")
            return
        job = _Render(self.serial, self.source, self.draw)
        job.done.connect(self._on_done)
        job.start()

    def _on_done(self, serial: int, img: QImage, error: str, note: str) -> None:
        if serial != self.serial:  # 그사이 옵션이 바뀐 옛 결과는 버린다
            return
        self.noted.emit(note)
        if error:
            self.clear()
            self.setText(error)
        else:
            self.setPixmap(QPixmap.fromImage(img))
