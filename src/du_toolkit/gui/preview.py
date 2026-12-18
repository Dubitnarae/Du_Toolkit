"""편집 도구 옆의 쪽 미리보기. 실제 저장과 같은 core 함수를 메모리의 사본에 적용해 그린다."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pymupdf
from PySide6.QtCore import QCoreApplication, QPoint, QRect, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QImage, QMouseEvent, QPixmap
from PySide6.QtWidgets import QLabel, QRubberBand, QSizePolicy

from du_toolkit.core.common import ToolkitError, open_doc

# 문서(메모리에서만 고침)를 받아 고치고, 보여 줄 쪽 번호(0부터) 또는 (쪽 번호, 알림 문구)를 돌려준다
Draw = Callable[[pymupdf.Document], int | tuple[int, str]]
SIZE = 900  # 미리보기를 그리는 긴 변(px). 화면에는 칸 크기에 맞춰 줄여 보인다
MIN = 300  # 미리보기 칸 최소 크기
_alive: set[QThread] = set()  # 패널이 먼저 지워져도 스레드 객체가 끝날 때까지 살아 있게


class _Render(QThread):
    """문서를 이 스레드에서 열어 draw를 적용하고 한 쪽을 그린다."""

    done = Signal(int, QImage, str, str)  # 순번, 그림, 오류 문구, 알림 문구

    def __init__(self, serial: int, path: Path, draw: Draw) -> None:
        super().__init__()
        self.serial, self.path, self.draw = serial, path, draw
        _alive.add(self)
        # finished 신호는 스레드가 아직 끝나는 중에 올 수 있다: 다 끝난 뒤 놓아야 Qt가 프로그램을 강제 종료하지 않음
        self.finished.connect(lambda: (self.wait(), _alive.discard(self)))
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
        self.setMinimumSize(MIN + 8, MIN + 8)
        # 칸이 늘면 같이 커진다(그림 크기가 칸 크기를 밀어 올리지 않게 Ignored)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.image: QImage | None = None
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
            self.show_image(None, "PDF를 넣으면 미리보기가 나옵니다.")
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
            self.show_image(None, error)
        else:
            self.show_image(img)

    def show_image(self, img: QImage | None, text: str = "") -> None:
        """그린 그림(또는 안내 문구)을 칸 크기에 맞춰 보인다."""
        self.image = img
        if img is None:
            self.clear()
            self.setText(text)
            return
        self.setPixmap(QPixmap.fromImage(img).scaled(
            self.width() - 8, self.height() - 8, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self.image is not None:
            self.show_image(self.image)


class BoxPreview(PagePreview):
    """끌어서 상자를 그리면 쪽 비율(0~1) 상자를 알린다."""

    boxed = Signal(tuple)
    clicked = Signal(tuple)  # 끌지 않고 누른 자리(그림 비율 0~1)

    def __init__(self) -> None:
        super().__init__()
        self.band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self.origin: QPoint | None = None

    def page_area(self) -> QRect | None:
        """위젯 안에서 쪽 그림이 그려진 자리(가운데 맞춤)."""
        pm = self.pixmap()
        if pm is None or pm.isNull():
            return None
        return QRect(QPoint((self.width() - pm.width()) // 2, (self.height() - pm.height()) // 2), pm.size())

    def mousePressEvent(self, e: QMouseEvent) -> None:
        area = self.page_area()
        if area is not None and area.contains(e.position().toPoint()):
            self.origin = e.position().toPoint()
            self.band.setGeometry(QRect(self.origin, QSize()))
            self.band.show()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        if self.origin is not None:
            self.band.setGeometry(QRect(self.origin, e.position().toPoint()).normalized())

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        area = self.page_area()
        if self.origin is None or area is None:
            return
        rect = QRect(self.origin, e.position().toPoint()).normalized().intersected(area)
        self.origin = None
        self.band.hide()
        w, h = area.width(), area.height()
        if rect.width() < 3 or rect.height() < 3:  # 끌지 않고 누르기만 함
            p = e.position().toPoint()
            if area.contains(p):
                self.clicked.emit(((p.x() - area.left()) / w, (p.y() - area.top()) / h))
            return
        self.boxed.emit((
            (rect.left() - area.left()) / w,
            (rect.top() - area.top()) / h,
            (rect.right() + 1 - area.left()) / w,
            (rect.bottom() + 1 - area.top()) / h,
        ))  # fmt: skip
