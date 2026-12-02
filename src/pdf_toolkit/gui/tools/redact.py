"""'가리기' 도구 패널: 검색어 + 미리보기에서 끌어 그린 상자."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
from PySide6.QtCore import QPoint, QRect, QSize, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRubberBand,
    QVBoxLayout,
)

from pdf_toolkit.core.page_numbers import target_pages
from pdf_toolkit.core.redact import Box, apply_page, clean_terms, count_marks, mark_page, redact_pdf
from pdf_toolkit.gui.preview import PagePreview
from pdf_toolkit.gui.tools import OptionsPanel, Tool


class BoxPreview(PagePreview):
    """끌어서 상자를 그리면 쪽 비율(0~1) 상자를 알린다."""

    boxed = Signal(tuple)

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
        if rect.width() < 3 or rect.height() < 3:  # 클릭만 한 것은 무시
            return
        w, h = area.width(), area.height()
        self.boxed.emit((
            (rect.left() - area.left()) / w,
            (rect.top() - area.top()) / h,
            (rect.right() + 1 - area.left()) / w,
            (rect.bottom() + 1 - area.top()) / h,
        ))  # fmt: skip


class RedactPanel(OptionsPanel):
    """검색어(줄마다 하나)와 상자, 적용할 쪽. 검색어는 민감할 수 있어 저장하지 않는다."""

    def __init__(self) -> None:
        super().__init__()
        self.boxes: list[Box] = []
        self.terms = QPlainTextEdit()
        self.terms.setPlaceholderText("한 줄에 하나씩. 예:\n홍길동\n010-1234-5678")
        self.terms.setFixedHeight(80)
        self.pages = QLineEdit()
        self.pages.setPlaceholderText("비우면 전체. 미리보기는 첫 쪽")
        self.box_label = QLabel()
        undo = QPushButton("마지막 상자 빼기")
        undo.clicked.connect(lambda: self._set_boxes(self.boxes[:-1]))
        clear = QPushButton("상자 모두 빼기")
        clear.clicked.connect(lambda: self._set_boxes([]))
        box_row = QHBoxLayout()
        box_row.addWidget(self.box_label)
        box_row.addWidget(undo)
        box_row.addWidget(clear)
        box_row.addStretch(1)
        self.count = QLabel()
        hint = QLabel(
            "미리보기에서 끌어 상자를 그리면 그 자리도 지웁니다(적용할 쪽마다 같은 자리). "
            "지운 곳의 글자·그림은 파일에서 실제로 없어지고 검게 칠해집니다."
        )
        hint.setWordWrap(True)
        form = QFormLayout()
        form.addRow("검색어:", self.terms)
        form.addRow("상자:", box_row)
        form.addRow("적용할 쪽:", self.pages)
        left = QVBoxLayout()
        left.addLayout(form)
        left.addWidget(self.count)
        left.addWidget(hint)
        left.addStretch(1)
        self.preview = BoxPreview()
        self.preview.boxed.connect(lambda box: self._set_boxes([*self.boxes, box]))
        self.preview.noted.connect(self.count.setText)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(left, 1)
        row.addWidget(self.preview)
        self.terms.textChanged.connect(self._update)
        self.pages.textChanged.connect(self._update)
        self._set_boxes([])

    def _set_boxes(self, boxes: list[Box]) -> None:
        self.boxes = boxes
        self.box_label.setText(f"{len(boxes)}개")
        self._update()

    def _opts(self) -> dict[str, Any]:
        return {"terms": self.terms.toPlainText().splitlines(), "boxes": list(self.boxes), "pages": self.pages.text()}

    def _update(self) -> None:
        opts = self._opts()

        def draw(doc: pymupdf.Document) -> tuple[int, str]:
            places, pages = count_marks(doc, opts)
            first = target_pages(doc.page_count, opts["pages"])[0]
            if mark_page(doc[first], clean_terms(opts["terms"]), opts["boxes"]):
                apply_page(doc[first])  # 미리보기도 실제로 지운 결과
            return first, f"지울 곳: {places}곳 ({pages}쪽)" if places else "지울 곳: 없음"

        self.preview.set_draw(draw)

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        return self._opts()


def _run(path, out_dir, options, progress, cancel):
    out, total, leftovers = redact_pdf(path, options, out_dir, progress, cancel)
    warn = f"  ※ 검색어가 {'·'.join(leftovers)}에 남아 있음 — '문서 정보' 도구나 다른 프로그램으로 지우세요" if leftovers else ""
    return f"{out}  ({total}곳 지움){warn}"


TOOL = Tool(name="가리기", category="보안", extensions=(".pdf",), run=_run, make_panel=RedactPanel, order=19)
