"""프로그램 아이콘(src/du_toolkit/icon.ico)을 그린다. 바꿀 때만 실행: uv run python packaging/make_icon.py [미리보기.png]

파랑→보라 둥근 사각형 위에 흰 문서(PDF)와 앞쪽 사진 카드(이미지). 작은 크기도 또렷하게 크기마다 따로 그린다.
"""

import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen

OUT = Path(__file__).resolve().parents[1] / "src" / "du_toolkit" / "icon.ico"
SIZES = (16, 24, 32, 48, 64, 128, 256)


def draw(size: int) -> QImage:
    """256 기준 좌표로 그린다. 작은 크기는 선을 빼고 모양을 굵게."""
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256, size / 256)
    small = size <= 32

    # 바탕: 둥근 사각형, 파랑 → 보라
    g = QLinearGradient(QPointF(0, 0), QPointF(256, 256))
    g.setColorAt(0, QColor("#3B82F6"))
    g.setColorAt(1, QColor("#7C3AED"))
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(8, 8, 240, 240), 56, 56)
    p.fillPath(bg, g)

    # 문서: 왼쪽 위, 접힌 모서리
    page = QPainterPath()
    page.moveTo(52, 40)
    page.lineTo(150, 40)
    page.lineTo(186, 76)
    page.lineTo(186, 200)
    page.quadTo(186, 212, 174, 212)
    page.lineTo(64, 212)
    page.quadTo(52, 212, 52, 200)
    page.closeSubpath()
    p.fillPath(page, QColor("white"))
    fold = QPainterPath()
    fold.moveTo(150, 40)
    fold.lineTo(150, 76)
    fold.lineTo(186, 76)
    fold.closeSubpath()
    p.fillPath(fold, QColor("#C7D2FE"))
    if not small:  # 글줄
        p.setPen(QPen(QColor("#A5B4FC"), 12, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for y in (92, 118):
            p.drawLine(QPointF(76, y), QPointF(150 if y == 92 else 132, y))

    # 사진 카드: 오른쪽 아래, 문서를 덮음(바탕색 테두리로 떼어 보이게)
    card = QRectF(104, 116, 124, 104)
    edge = QPainterPath()
    edge.addRoundedRect(card.adjusted(-10, -10, 10, 10), 26, 26)
    p.fillPath(edge, QColor("#5B5BF0"))
    face = QPainterPath()
    face.addRoundedRect(card, 18, 18)
    p.fillPath(face, QColor("#FFFFFF"))
    p.save()
    p.setClipPath(face)
    hill = QPainterPath()  # 산 두 개
    hill.moveTo(card.left() - 4, card.bottom() + 4)
    hill.lineTo(card.left() + 44, card.top() + 44)
    hill.lineTo(card.left() + 72, card.top() + 72)
    hill.lineTo(card.left() + 92, card.top() + 54)
    hill.lineTo(card.right() + 4, card.bottom() + 4)
    hill.closeSubpath()
    p.fillPath(hill, QColor("#10B981"))
    p.restore()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#F59E0B"))
    r = 18 if not small else 22
    p.drawEllipse(QPointF(card.right() - 32, card.top() + 30), r, r)
    p.end()
    return img


def to_pil(img: QImage) -> Image.Image:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    return Image.frombytes("RGBA", (img.width(), img.height()), bytes(img.constBits()))


if __name__ == "__main__":
    app = QGuiApplication(sys.argv)
    imgs = [to_pil(draw(s)) for s in SIZES]
    imgs[-1].save(OUT, format="ICO", sizes=[(s, s) for s in SIZES], append_images=imgs[:-1])
    if len(sys.argv) > 1:  # 크기별 미리보기(실제 크기 + 4배 확대)
        sheet = Image.new("RGBA", (sum(SIZES) + 10 * len(SIZES) + 4 * 32 + 20, 256), (240, 240, 240, 255))
        x = 0
        for im in imgs:
            sheet.alpha_composite(im, (x, 0))
            x += im.width + 10
        sheet.alpha_composite(imgs[2].resize((128, 128), Image.Resampling.NEAREST), (x, 0))
        sheet.save(sys.argv[1])
    print(OUT)
