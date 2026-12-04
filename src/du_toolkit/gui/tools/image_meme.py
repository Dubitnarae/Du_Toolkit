"""'밈 만들기' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLineEdit

from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.core.image_watermark import apply_meme, meme_image
from du_toolkit.gui.image_preview import ImagePreview
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool
from du_toolkit.gui.tools.image_resize import _spin


class MemePanel(OptionsPanel):
    """위·아래 글자와 글자 크기. 글자는 그림마다 달라 크기만 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        self.top = QLineEdit()
        self.top.setPlaceholderText("위에 넣을 글자")
        self.bottom = QLineEdit()
        self.bottom.setPlaceholderText("아래에 넣을 글자")
        self.size = _spin(3, 40, int(settings().value("meme/size", 12)), " % (그림 높이 대비)")
        form = QFormLayout()
        form.addRow("위:", self.top)
        form.addRow("아래:", self.bottom)
        form.addRow("글자 크기:", self.size)
        self.preview = ImagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(form, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에
        for w in (self.top, self.bottom):
            w.textChanged.connect(self._update)
        self.size.valueChanged.connect(self._update)
        self._update()

    def _opts(self) -> dict[str, Any]:
        return {"top": self.top.text(), "bottom": self.bottom.text(), "size": self.size.value()}

    def _update(self) -> None:
        opts = self._opts()
        # 글자가 비어 있으면 원본만 보여 준다(오류 문구 대신)
        self.preview.set_draw(lambda im, _s: apply_meme(im, opts) if (opts["top"] + opts["bottom"]).strip() else im)

    def set_files(self, files: list[Path]) -> None:
        self.preview.set_source(files[0] if files else None)

    def options(self) -> dict[str, Any]:
        settings().setValue("meme/size", self.size.value())
        return self._opts()


def _run(path, out_dir, options, progress, cancel):
    return meme_image(path, options, out_dir, progress, cancel)


TOOL = Tool(name="밈 만들기", category="편집", extensions=IMAGE_IN, run=_run,
            make_panel=MemePanel, order=70, group="이미지")
