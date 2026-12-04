"""'해상도 올리기' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from du_toolkit.core.ai_common import has_model, size_mb
from du_toolkit.core.ai_upscale import FACTORS, MAX_PIXELS, upscale_image
from du_toolkit.core.image_common import IMAGE_IN
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool

PX_PER_SEC = 45_000  # 이 노트북 CPU에서 잰 처리 속도(원본 화소/초) — 예상 시간 안내용


class UpscalePanel(OptionsPanel):
    """2배/4배 + 첫 그림의 결과 크기와 예상 시간."""

    def __init__(self) -> None:
        super().__init__()
        saved = int(settings().value("upscale/factor", 2))
        self.buttons: dict[int, QRadioButton] = {}
        group = QButtonGroup(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("배율:"))
        for f in FACTORS:
            b = QRadioButton(f"{f}배")
            b.setChecked(f == saved)
            b.toggled.connect(self._update)
            group.addButton(b)
            row.addWidget(b)
            self.buttons[f] = b
        row.addStretch(1)
        self.info = QLabel()
        self.info.setWordWrap(True)
        note = QLabel("작은 사진·흐린 사진을 선명하게 키웁니다. 없는 내용을 그려 넣는 것은 아니라서 아주 작은 글자는 못 살립니다. "
                      "CPU로 처리해 시간이 걸립니다(취소 가능).")
        note.setWordWrap(True)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.addLayout(row)
        col.addWidget(self.info)
        col.addWidget(note)
        self.size: tuple[int, int] | None = None
        self._update()

    def factor(self) -> int:
        return next((f for f, b in self.buttons.items() if b.isChecked()), 2)

    def set_files(self, files: list[Path]) -> None:
        self.size = None
        if files:
            try:
                with Image.open(files[0]) as im:  # 크기만 읽는다(HEIC은 못 읽으면 안내 생략)
                    self.size = im.size
            except Exception:
                pass
        self._update()

    def _update(self) -> None:
        lines = []
        if not has_model("upscale"):
            lines.append(f"해상도 올리기 모델({size_mb('upscale')})이 아직 없습니다. 실행하면 GitHub에서 한 번 받습니다.")
        if self.size:
            w, h = self.size
            f = self.factor()
            sec = max(1, w * h // PX_PER_SEC)
            too_big = w * f * h * f > MAX_PIXELS
            lines.append(f"첫 그림: {w}×{h} → {w * f}×{h * f}px"
                         + (" — 너무 커서 처리하지 않습니다. 먼저 줄이세요." if too_big else f", 약 {sec}초"))
        self.info.setText("\n".join(lines))

    def options(self) -> dict[str, Any]:
        settings().setValue("upscale/factor", self.factor())
        return {"factor": self.factor()}


def _run(path, out_dir, options, progress, cancel):
    return upscale_image(path, options, out_dir, progress, cancel)


TOOL = Tool(name="해상도 올리기", category="AI", extensions=IMAGE_IN, run=_run,
            make_panel=UpscalePanel, order=82, group="이미지")
