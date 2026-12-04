"""이미지 도구 옆 미리보기: 축소본에 실제 저장과 같은 함수를 적용해 그린다. 끌어서 상자도 그릴 수 있다."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage, QPixmap

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.image_common import open_image
from du_toolkit.gui.preview import SIZE, BoxPreview

# (축소본, 축소 배율) -> 그릴 그림
ImageDraw = Callable[[Image.Image, float], Image.Image]


class ImagePreview(BoxPreview):
    """set_source()로 이미지를, set_draw()로 적용할 편집을 정한다. boxed 신호는 그림 비율(0~1) 상자."""

    def __init__(self) -> None:
        super().__init__()
        self.setText("이미지를 넣으면 미리보기가 나옵니다.")
        self.draw = lambda im, scale: im  # type: ignore[assignment]
        self._thumb: tuple[Path, Image.Image, float] | None = None

    def thumb(self, path: Path) -> tuple[Image.Image, float]:
        """미리보기 크기 축소본과 배율(한 번 만들어 둔다)."""
        # shortcut: 원본 디코딩을 화면 스레드에서 한다(큰 HEIC은 잠깐 멈춤), 느리다는 말이 나오면 스레드로
        if self._thumb is None or self._thumb[0] != path:
            im = open_image(path)
            scale = min(1.0, SIZE / max(im.size))
            small = im.convert("RGBA").resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))))
            self._thumb = (path, small, scale)
        return self._thumb[1].copy(), self._thumb[2]

    def _render(self) -> None:
        self.serial += 1
        if self.source is None:
            self.clear()
            self.setText("이미지를 넣으면 미리보기가 나옵니다.")
            self.noted.emit("")
            return
        try:
            out = self.draw(*self.thumb(self.source)).convert("RGBA")
        except ToolkitError as e:
            self.clear()
            self.setText(str(e))
            return
        except Exception as e:  # 미리보기 실패가 창을 멈추게 하지 않게
            self.clear()
            self.setText(f"미리보기를 그리지 못했습니다: {e}")
            return
        img = QImage(out.tobytes(), out.width, out.height, out.width * 4, QImage.Format.Format_RGBA8888).copy()
        self.setPixmap(QPixmap.fromImage(img))


_alive: set[QThread] = set()  # 패널이 먼저 지워져도 스레드가 끝날 때까지 살아 있게


class PathJob(QThread):
    """첫 그림에 오래 걸리는 계산(AI 모델)을 따로 돌린다. done(경로, 결과, 오류 문구)."""

    done = Signal(str, object, str)

    def __init__(self, path: Path, fn: Callable[[Path], Any]) -> None:
        super().__init__()
        self.path, self.fn = path, fn
        _alive.add(self)
        self.finished.connect(lambda: _alive.discard(self))

    def run(self) -> None:
        try:
            self.done.emit(str(self.path), self.fn(self.path), "")
        except Exception as e:  # 미리보기 실패가 창을 멈추게 하지 않게
            self.done.emit(str(self.path), None, str(e))
