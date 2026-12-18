"""'표 → Excel' 도구 패널."""

from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from du_toolkit.core.tables import tables_to_file
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


class TablesPanel(OptionsPanel):
    """저장 형식(Excel·CSV) 고르기."""

    def __init__(self) -> None:
        super().__init__()
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.xlsx = QRadioButton("Excel (.xlsx, 표마다 시트 하나)")
        self.csv = QRadioButton("CSV (표 사이에 빈 줄)")
        (self.csv if settings().value("tables/format", "xlsx") == "csv" else self.xlsx).setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.xlsx)
        group.addButton(self.csv)
        row = QHBoxLayout()
        row.addWidget(QLabel("저장 형식:"))
        row.addWidget(self.xlsx)
        row.addWidget(self.csv)
        row.addStretch(1)
        box.addLayout(row)
        note = QLabel(
            "PDF 안의 표를 찾아 칸 그대로 옮깁니다. 1,234 같은 숫자는 숫자로, 앞에 0이 붙은 번호는 글자로 둡니다.\n"
            "스캔한 PDF는 먼저 'OCR (글자 인식)'을 하세요. 선이 없는 표는 칸이 어긋날 수 있으니 결과를 확인해 주세요."
        )
        note.setWordWrap(True)
        box.addWidget(note)

    def options(self) -> dict[str, Any]:
        fmt = "csv" if self.csv.isChecked() else "xlsx"
        settings().setValue("tables/format", fmt)
        return {"format": fmt}


def _run(path, out_dir, options, progress, cancel):
    out, n = tables_to_file(path, options["format"], out_dir, progress, cancel)
    return f"{out}  (표 {n}개)"


TOOL = Tool(name="표 → Excel", category="변환", extensions=(".pdf",), run=_run, make_panel=TablesPanel, order=54)
