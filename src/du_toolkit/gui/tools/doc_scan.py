"""'문서 사진 펴기' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from du_toolkit.core.doc_scan import LOOKS, flatten_page, scan_photo
from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.gui.image_preview import ImagePreview
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


def _radios(names: tuple[str, ...], saved: str, col: QVBoxLayout, panel: OptionsPanel) -> dict[str, QRadioButton]:
    """이름마다 라디오 버튼을 만들고 저장된 것을 고른다."""
    group = QButtonGroup(panel)
    buttons = {}
    for name in names:
        b = QRadioButton(name)
        group.addButton(b)
        col.addWidget(b)
        buttons[name] = b
    buttons.get(saved, buttons[names[0]]).setChecked(True)
    return buttons


class ScanPanel(OptionsPanel):
    """모양(컬러·회색·흑백)과 저장 형식 + 첫 사진을 편 미리보기."""

    def __init__(self) -> None:
        super().__init__()
        s = settings()
        col = QVBoxLayout()
        col.addWidget(QLabel("모양"))
        self.looks = _radios(LOOKS, str(s.value("scan/look", "컬러")), col, self)
        col.addWidget(QLabel("저장"))
        self.fmts = _radios(("PDF", "그림(원본 형식)"), str(s.value("scan/fmt", "PDF")), col, self)
        note = QLabel("종이와 다른 색 바닥에 놓고\n네 모서리가 다 나오게 찍은\n사진이 잘 됩니다.")
        col.addWidget(note)
        col.addStretch(1)
        self.preview = ImagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(col, 1)
        row.addWidget(self.preview, 2)
        for b in self.looks.values():
            b.toggled.connect(self._update)
        self._update()

    def _look(self) -> str:
        return next(n for n, b in self.looks.items() if b.isChecked())

    def _update(self) -> None:
        look = self._look()
        self.preview.set_draw(lambda im, _s: flatten_page(im, look))

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        fmt = next(n for n, b in self.fmts.items() if b.isChecked())
        s = settings()
        s.setValue("scan/look", self._look())
        s.setValue("scan/fmt", fmt)
        return {"look": self._look(), "fmt": "PDF" if fmt == "PDF" else "image"}


def _run(path, out_dir, options, progress, cancel):
    return scan_photo(path, options["look"], options["fmt"], out_dir, progress, cancel)


TOOL = Tool(name="문서 사진 펴기", category="편집", extensions=IMAGE_IN, run=_run,
            make_panel=ScanPanel, order=55, group="이미지")
