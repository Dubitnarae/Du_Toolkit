"""'배경 제거' 도구 패널."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from du_toolkit.core.ai_background import BACKGROUNDS, apply_mask, find_mask, remove_background
from du_toolkit.core.ai_common import has_model, size_mb
from du_toolkit.core.image_common import IMAGE_IN, open_image
from du_toolkit.gui.image_preview import ImagePreview, PathJob
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool

CHECKER = 10  # 미리보기 바둑판(투명 표시) 칸 크기


def checker(size: tuple[int, int]) -> Image.Image:
    """투명한 부분을 보여 줄 회색 바둑판."""
    w, h = size
    small = Image.new("L", ((w + CHECKER - 1) // CHECKER, (h + CHECKER - 1) // CHECKER))
    small.putdata([200 if (x + y) % 2 else 240 for y in range(small.height) for x in range(small.width)])
    return small.resize((small.width * CHECKER, small.height * CHECKER), Image.Resampling.NEAREST).crop((0, 0, w, h)).convert("RGBA")


class BackgroundPanel(OptionsPanel):
    """배경 종류 + 첫 그림 미리보기(모델을 따로 돌려 둔다)."""

    def __init__(self) -> None:
        super().__init__()
        saved = str(settings().value("background/kind", "투명 (PNG)"))
        self.buttons: dict[str, QRadioButton] = {}
        group = QButtonGroup(self)
        bg_row = QHBoxLayout()
        bg_row.addWidget(QLabel("배경:"))
        for name in BACKGROUNDS:
            b = QRadioButton(name)
            b.setChecked(name == saved)
            b.toggled.connect(self._update)
            group.addButton(b)
            bg_row.addWidget(b)
            self.buttons[name] = b
        bg_row.addStretch(1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        note = QLabel("사람·물건이 뚜렷한 사진에서 잘 됩니다. 투명은 PNG로 저장합니다. 한 장에 몇 초 걸립니다.")
        note.setWordWrap(True)
        left = QVBoxLayout()
        left.addLayout(bg_row)
        left.addWidget(self.status)
        left.addWidget(note)
        left.addStretch(1)
        self.preview = ImagePreview()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(left, 1)
        row.addWidget(self.preview, 2)  # 남는 공간은 미리보기에
        self.first: Path | None = None
        self.mask: Image.Image | None = None
        self._job: PathJob | None = None
        self._update()

    def kind(self) -> str:
        return next((n for n, b in self.buttons.items() if b.isChecked()), "투명 (PNG)")

    def set_files(self, files: list[Path]) -> None:
        first = files[0] if files else None
        if first == self.first:
            return
        self.first, self.mask = first, None
        self.preview.set_source(first)
        if first is None:
            self.status.setText("")
        elif not has_model("background"):
            self.status.setText(f"배경 제거 모델({size_mb('background')})이 아직 없습니다. 실행하면 GitHub에서 한 번 받습니다.")
        else:
            self.status.setText("미리보기를 만드는 중…")
            self._job = PathJob(first, lambda p: find_mask(open_image(p)))
            self._job.done.connect(self._on_mask)
            self._job.start()
        self._update()

    def _on_mask(self, path: str, mask, error: str) -> None:
        if self.first is None or path != str(self.first):
            return
        self.mask = mask
        self.status.setText(error or "미리보기: 첫 그림")
        self._update()

    def _update(self) -> None:
        kind, mask = self.kind(), self.mask

        def draw(im: Image.Image, _scale: float) -> Image.Image:
            if mask is None:
                return im
            out = apply_mask(im, mask.resize(im.size), kind)
            return Image.alpha_composite(checker(im.size), out) if out.mode == "RGBA" else out

        self.preview.set_draw(draw)

    def options(self) -> dict[str, Any]:
        settings().setValue("background/kind", self.kind())
        return {"background": self.kind()}


def _run(path, out_dir, options, progress, cancel):
    return remove_background(path, options, out_dir, progress, cancel)


TOOL = Tool(name="배경 제거", category="AI", extensions=IMAGE_IN, run=_run,
            make_panel=BackgroundPanel, order=81, group="이미지")
