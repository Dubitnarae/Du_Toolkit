"""이미지 도구 옆 미리보기: 축소본에 실제 저장과 같은 함수를 적용해 그린다. 끌어서 상자도 그릴 수 있다."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image
from PySide6.QtCore import QCoreApplication, QThread, Signal
from PySide6.QtGui import QImage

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
        self._loading: Path | None = None

    def thumb(self, path: Path) -> tuple[Image.Image, float]:
        """미리보기 크기 축소본과 배율(한 번 만들어 둔다)."""
        if self._thumb is None or self._thumb[0] != path:
            self._thumb = (path, *_make_thumb(path))
        return self._thumb[1].copy(), self._thumb[2]

    def _load(self, path: Path) -> None:
        """원본 디코딩(큰 HEIC은 몇 초)을 화면 뒤에서 하고, 끝나면 다시 그린다."""
        if self._loading == path:
            return
        self._loading = path
        self.show_image(None, "이미지를 여는 중…")
        job = PathJob(path, _make_thumb)
        job.done.connect(self._on_loaded)
        job.start()

    def _on_loaded(self, path: str, result: Any, error: str) -> None:
        self._loading = None
        if self.source is None or str(self.source) != path:  # 그사이 다른 그림으로 바뀜
            if self.source is not None:
                self._render()
            return
        if error:
            return self.show_image(None, error)
        self._thumb = (self.source, *result)
        self._render()

    def _render(self) -> None:
        self.serial += 1
        if self.source is None:
            self.show_image(None, "이미지를 넣으면 미리보기가 나옵니다.")
            self.noted.emit("")
            return
        if self._thumb is None or self._thumb[0] != self.source:
            return self._load(self.source)
        try:
            out = self.draw(*self.thumb(self.source)).convert("RGBA")
        except ToolkitError as e:
            return self.show_image(None, str(e))
        except Exception as e:  # 미리보기 실패가 창을 멈추게 하지 않게
            return self.show_image(None, f"미리보기를 그리지 못했습니다: {e}")
        img = QImage(out.tobytes(), out.width, out.height, out.width * 4, QImage.Format.Format_RGBA8888).copy()
        self.show_image(img)


def _make_thumb(path: Path) -> tuple[Image.Image, float]:
    """원본을 열어 미리보기 크기 축소본과 배율을 만든다."""
    im = open_image(path)
    scale = min(1.0, SIZE / max(im.size))
    return im.convert("RGBA").resize((max(1, round(im.width * scale)), max(1, round(im.height * scale)))), scale


_alive: set[QThread] = set()  # 패널이 먼저 지워져도 스레드가 끝날 때까지 살아 있게


class PathJob(QThread):
    """첫 그림에 오래 걸리는 계산(AI 모델)을 따로 돌린다. done(경로, 결과, 오류 문구)."""

    done = Signal(str, object, str)

    def __init__(self, path: Path, fn: Callable[[Path], Any]) -> None:
        super().__init__()
        self.path, self.fn = path, fn
        _alive.add(self)
        # finished 신호는 스레드가 아직 끝나는 중에 올 수 있다: 다 끝난 뒤 놓아야 Qt가 프로그램을 강제 종료하지 않음
        self.finished.connect(lambda: (self.wait(), _alive.discard(self)))
        QCoreApplication.instance().aboutToQuit.connect(self.wait)  # 끝날 때 도는 스레드를 두고 나가지 않게

    def run(self) -> None:
        try:
            self.done.emit(str(self.path), self.fn(self.path), "")
        except Exception as e:  # 미리보기 실패가 창을 멈추게 하지 않게
            self.done.emit(str(self.path), None, str(e))
