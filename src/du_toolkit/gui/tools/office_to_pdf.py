"""'문서 → PDF' 도구 패널 (Word·Excel·PowerPoint·한글)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from du_toolkit.core.office import HWP_MODULE_HELP, OFFICE_EXTENSIONS, available_programs, hwp_module_path, office_to_pdf
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool


class OfficePanel(OptionsPanel):
    """프로그램별 사용 가능 여부와 Excel 시트 선택."""

    def __init__(self) -> None:
        super().__init__()
        found = available_programs()
        no_module = found["한글"] and hwp_module_path() is None
        parts = []
        for name, ok in found.items():
            if name == "한글" and no_module:
                parts.append("한글 ✗ 보안 모듈 없음")
            else:
                parts.append(f"{name} {'✓' if ok else '✗ 사용 불가'}")
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.status = QLabel("이 PC: " + "    ".join(parts))
        box.addWidget(self.status)
        if no_module:
            help_label = QLabel(HWP_MODULE_HELP)
            help_label.setWordWrap(True)
            help_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)  # 경로를 복사할 수 있게
            box.addWidget(help_label)

        self.all_sheets = QRadioButton("전체 시트")
        self.active_sheet = QRadioButton("활성 시트(마지막에 저장할 때 보던 시트)")
        saved = str(settings().value("office/sheets", "all"))
        (self.active_sheet if saved == "active" else self.all_sheets).setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.all_sheets)
        group.addButton(self.active_sheet)
        row = QHBoxLayout()
        row.addWidget(QLabel("Excel:"))
        row.addWidget(self.all_sheets)
        row.addWidget(self.active_sheet)
        row.addStretch(1)
        box.addLayout(row)
        note = QLabel("파일마다 해당 프로그램을 몰래 띄웠다 닫으므로 한 개에 몇 초 걸립니다. 열어 둔 창은 건드리지 않습니다. "
            "한 파일이 5분을 넘기거나 취소를 누르면 이번에 띄운 프로그램을 끝냅니다.")
        note.setWordWrap(True)
        box.addWidget(note)

    def options(self) -> dict[str, Any]:
        sheets = "active" if self.active_sheet.isChecked() else "all"
        settings().setValue("office/sheets", sheets)
        return {"sheets": sheets}


def _run(path, out_dir, options, progress, cancel):
    return office_to_pdf(path, options["sheets"], out_dir, progress, cancel)


TOOL = Tool(
    name="문서 → PDF", category="변환", extensions=OFFICE_EXTENSIONS, run=_run, make_panel=OfficePanel, order=52
)
