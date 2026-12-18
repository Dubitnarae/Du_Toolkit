"""'OCR' 도구 패널."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout

from du_toolkit.core.ocr import ocr_pdf
from du_toolkit.gui.tools import OptionsPanel, Tool


class OcrPanel(OptionsPanel):
    """옵션 없음, 안내만."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel(
            "스캔한 쪽(글자가 없는 쪽)만 한국어·영어로 인식해 보이지 않는 글자를 덮습니다. 보이는 모양은 그대로입니다.\n"
            "결과 PDF에서 검색·복사가 되고 '가리기' 도구를 쓸 수 있습니다. 쪽마다 1~3초 걸립니다."
        ))


def _run(path, out_dir, options, progress, cancel):
    out, pages = ocr_pdf(path, out_dir, progress, cancel)
    return f"{out}  ({pages}쪽 인식)"


TOOL = Tool(name="OCR (글자 인식)", category="변환", extensions=(".pdf",), run=_run, make_panel=OcrPanel, order=53, unit="쪽")
