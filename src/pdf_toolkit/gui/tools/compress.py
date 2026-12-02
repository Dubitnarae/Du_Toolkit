"""'압축' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton

from pdf_toolkit.core.compress import PRESETS, compress_pdf, size_text
from pdf_toolkit.gui.main_window import settings
from pdf_toolkit.gui.tools import OptionsPanel, Tool


class CompressPanel(OptionsPanel):
    """강/중/약 선택. 마지막 선택을 기억한다."""

    def __init__(self) -> None:
        super().__init__()
        saved = str(settings().value("compress/preset", "중"))
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QLabel("압축 강도:"))
        self.buttons: dict[str, QRadioButton] = {}
        group = QButtonGroup(self)
        for name, (dpi, q) in PRESETS.items():
            b = QRadioButton(f"{name} ({dpi} dpi, 품질 {q})")
            b.setChecked(name == saved)
            group.addButton(b)
            row.addWidget(b)
            self.buttons[name] = b
        row.addStretch(1)

    def options(self) -> dict[str, Any]:
        preset = next((n for n, b in self.buttons.items() if b.isChecked()), "중")
        settings().setValue("compress/preset", preset)
        return {"preset": preset}


def _run(path, out_dir, options, progress, cancel):
    out = compress_pdf(path, options["preset"], out_dir, progress, cancel)
    before, after = path.stat().st_size, out.stat().st_size
    return f"{out}  ({size_text(before)} → {size_text(after)}, {100 - after * 100 // before}% 감소)"


TOOL = Tool(name="압축", category="정리", extensions=(".pdf",), run=_run, make_panel=CompressPanel, order=60)
