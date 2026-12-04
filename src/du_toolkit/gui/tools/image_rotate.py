"""'회전·뒤집기' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QRadioButton, QVBoxLayout

from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.core.image_transform import TURNS, rotate_image, turn
from du_toolkit.gui.image_preview import ImagePreview
from du_toolkit.gui.tools import OptionsPanel, Tool


class RotatePanel(OptionsPanel):
    """돌릴 방향 하나 + 첫 그림 미리보기."""

    def __init__(self) -> None:
        super().__init__()
        self.buttons: dict[str, QRadioButton] = {}
        group = QButtonGroup(self)
        col = QVBoxLayout()
        for how in TURNS:
            b = QRadioButton(how)
            group.addButton(b)
            col.addWidget(b)
            self.buttons[how] = b
            b.toggled.connect(self._update)
        col.addStretch(1)
        self.preview = ImagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(col, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에
        next(iter(self.buttons.values())).setChecked(True)

    def _how(self) -> str:
        return next(h for h, b in self.buttons.items() if b.isChecked())

    def _update(self) -> None:
        how = self._how()
        self.preview.set_draw(lambda im, _s: turn(im, how))

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        return {"how": self._how()}


def _run(path, out_dir, options, progress, cancel):
    return rotate_image(path, options["how"], out_dir, progress, cancel)


TOOL = Tool(name="회전·뒤집기", category="편집", extensions=IMAGE_IN, run=_run,
            make_panel=RotatePanel, order=50, group="이미지")
