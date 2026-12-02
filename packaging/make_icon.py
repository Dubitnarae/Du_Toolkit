"""프로그램 아이콘(src/pdf_toolkit/icon.ico)을 PySide6로 그린다. 한 번만 실행: uv run python packaging/make_icon.py"""

import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath

OUT = Path(__file__).resolve().parents[1] / "src" / "pdf_toolkit" / "icon.ico"


def draw(size: int) -> QImage:
    """빨간 접힌 종이 위에 'PDF' 글자."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 256
    page = QPainterPath()
    page.moveTo(40 * s, 16 * s)
    page.lineTo(168 * s, 16 * s)
    page.lineTo(216 * s, 64 * s)
    page.lineTo(216 * s, 240 * s)
    page.lineTo(40 * s, 240 * s)
    page.closeSubpath()
    p.fillPath(page, QColor("#E5484D"))
    fold = QPainterPath()
    fold.moveTo(168 * s, 16 * s)
    fold.lineTo(168 * s, 64 * s)
    fold.lineTo(216 * s, 64 * s)
    fold.closeSubpath()
    p.fillPath(fold, QColor("#F59A9C"))
    f = QFont("Segoe UI", 1, QFont.Weight.Black)
    f.setPixelSize(int(62 * s))
    p.setFont(f)
    p.setPen(QColor("white"))
    p.drawText(QRectF(40 * s, 110 * s, 176 * s, 90 * s), Qt.AlignmentFlag.AlignCenter, "PDF")
    p.end()
    return img


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    # Qt ICO 쓰기는 이미지 한 장만 담으므로 256px 하나로 만든다(Windows가 작은 크기는 줄여 쓴다)
    if not draw(256).save(str(OUT), "ICO"):
        sys.exit("아이콘 저장 실패")
    print(OUT)
