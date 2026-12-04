"""'얼굴 흐림' 도구 패널: 찾은 얼굴을 미리보기에서 누르면 빼기/넣기, 끌면 상자 추가(첫 그림)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from du_toolkit.core.ai_common import has_model, size_mb
from du_toolkit.core.ai_face import STYLES, blur_boxes, blur_faces_image, chosen_boxes, detect_faces
from du_toolkit.core.image_common import IMAGE_IN, open_image
from du_toolkit.gui.image_preview import ImagePreview
from du_toolkit.gui.main_window import settings
from du_toolkit.gui.tools import OptionsPanel, Tool

_alive: set[QThread] = set()  # 패널이 먼저 지워져도 스레드가 끝날 때까지 살아 있게


class _Detect(QThread):
    """첫 그림에서 얼굴을 찾는다(큰 사진은 1~2초)."""

    done = Signal(str, list, tuple, str)  # 경로, 상자들, 그림 크기, 오류

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = path
        _alive.add(self)
        self.finished.connect(lambda: _alive.discard(self))

    def run(self) -> None:
        try:
            im = open_image(self.path)
            self.done.emit(str(self.path), detect_faces(im), im.size, "")
        except Exception as e:  # 미리보기 실패가 창을 멈추게 하지 않게
            self.done.emit(str(self.path), [], (1, 1), str(e))


def _inside(pt: tuple[float, float], box) -> bool:
    return box[0] <= pt[0] <= box[2] and box[1] <= pt[1] <= box[3]


class FaceBlurPanel(OptionsPanel):
    """흐림/모자이크 + 미리보기. 고친 내용(뺀 얼굴·더한 상자)은 첫 그림에만 적용."""

    def __init__(self) -> None:
        super().__init__()
        saved = str(settings().value("face/style", "흐림"))
        self.buttons: dict[str, QRadioButton] = {}
        group = QButtonGroup(self)
        style_row = QHBoxLayout()
        style_row.addWidget(QLabel("가리는 방식:"))
        for name in STYLES:
            b = QRadioButton(name)
            b.setChecked(name == saved)
            b.toggled.connect(self._update)
            group.addButton(b)
            style_row.addWidget(b)
            self.buttons[name] = b
        style_row.addStretch(1)
        self.status = QLabel()
        self.status.setWordWrap(True)
        help_ = QLabel("미리보기에서 얼굴을 누르면 빼기/넣기(빨간 테두리 = 안 가림), 놓친 얼굴은 끌어서 상자를 그리세요. "
                       "이렇게 고친 것은 목록의 첫 그림에만 적용되고, 나머지 그림은 찾은 얼굴을 모두 가립니다.")
        help_.setWordWrap(True)
        left = QVBoxLayout()
        left.addLayout(style_row)
        left.addWidget(self.status)
        left.addWidget(help_)
        left.addStretch(1)
        self.preview = ImagePreview()
        self.preview.clicked.connect(self._on_click)
        self.preview.boxed.connect(self._on_box)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addLayout(left, 1)
        row.addWidget(self.preview)
        self.first: Path | None = None
        self.found: list = []
        self.size: tuple[int, int] = (1, 1)
        self.skip: set[int] = set()
        self.add: list[tuple] = []
        self._job: _Detect | None = None
        self._update()

    def style(self) -> str:
        return next((n for n, b in self.buttons.items() if b.isChecked()), "흐림")

    def set_files(self, files: list[Path]) -> None:
        first = files[0] if files else None
        if first == self.first:
            return
        self.first, self.found, self.skip, self.add = first, [], set(), []
        self.preview.set_source(first)
        if first is None:
            self.status.setText("")
        elif not has_model("face"):
            self.status.setText(f"얼굴 찾기 모델({size_mb('face')})이 아직 없습니다. 실행하면 GitHub에서 한 번 받습니다.")
        else:
            self.status.setText("얼굴을 찾는 중…")
            self._job = _Detect(first)
            self._job.done.connect(self._on_found)
            self._job.start()
        self._update()

    def _on_found(self, path: str, found: list, size: tuple, error: str) -> None:
        if self.first is None or path != str(self.first):
            return  # 그사이 목록이 바뀜
        self.found, self.size = found, size
        self.status.setText(error or f"첫 그림에서 얼굴 {len(found)}개를 찾았습니다.")
        self._update()

    def _on_click(self, frac: tuple) -> None:
        pt = (frac[0] * self.size[0], frac[1] * self.size[1])
        for i, b in enumerate(self.add):
            if _inside(frac, b):  # 더한 상자를 누르면 지운다
                del self.add[i]
                return self._update()
        for i, b in enumerate(self.found):
            if _inside(pt, b):
                self.skip ^= {i}
                return self._update()

    def _on_box(self, box: tuple) -> None:
        self.add.append(box)
        self._update()

    def _update(self) -> None:
        style, found = self.style(), list(self.found)
        edit = {"skip": set(self.skip), "add": list(self.add)}

        def draw(im: Image.Image, scale: float) -> Image.Image:
            full = (im.width / scale, im.height / scale)  # 원본 크기
            shown = [tuple(v * scale for v in b) for b in chosen_boxes(found, full, edit)]
            out = blur_boxes(im.convert("RGB"), shown, style)
            d = ImageDraw.Draw(out)
            for b in shown:
                d.rectangle(b, outline=(0, 200, 0), width=2)
            for i in edit["skip"]:
                d.rectangle(tuple(v * scale for v in found[i]), outline=(230, 0, 0), width=2)
            return out

        self.preview.set_draw(draw)

    def options(self) -> dict[str, Any]:
        settings().setValue("face/style", self.style())
        edits = {str(self.first): {"skip": sorted(self.skip), "add": list(self.add)}} if self.first else {}
        return {"style": self.style(), "edits": edits}


def _run(path, out_dir, options, progress, cancel):
    out, n = blur_faces_image(path, options, out_dir, progress, cancel)
    return f"{out}  (얼굴 {n}개 가림)" if n else f"{out}  (가린 얼굴 없음 — 확인해 주세요)"


TOOL = Tool(name="얼굴 흐림", category="AI", extensions=IMAGE_IN, run=_run,
            make_panel=FaceBlurPanel, order=80, group="이미지")
