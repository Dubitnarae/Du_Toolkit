"""도구 등록. 이 폴더의 모듈이 TOOL = Tool(...)을 선언하면 메인 창 목록에 나온다."""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from PySide6.QtWidgets import QWidget


class OptionsPanel(QWidget):
    """옵션 패널 기본형. 도구마다 상속해 options()를 돌려준다."""

    def options(self) -> dict[str, Any]:
        """실행 함수에 넘길 옵션."""
        return {}

    def set_files(self, files: list[Any]) -> None:
        """파일 목록이 바뀌면 메인 창이 부른다. 목록 내용이 필요한 도구만 다시 쓴다."""


@dataclass(frozen=True)
class Tool:
    """도구 하나의 선언.

    run(대상, 저장 폴더 또는 None, 옵션, 진행률 콜백, 취소 Event) -> 만든 파일 경로.
    per_file=True면 대상은 파일 하나(Path), False면 목록 전체(list[Path]).
    """

    name: str
    category: str
    extensions: tuple[str, ...]
    run: Callable[..., Any]
    make_panel: Callable[[], OptionsPanel] = field(default=OptionsPanel)
    per_file: bool = True
    order: int = 100
    group: str = "PDF"  # 메인 창 탭 이름
    unit: str = ""  # 진행 막대에 "3/12쪽"처럼 보일 단위(비우면 %만)
    batch: bool = True  # 작업 묶음에 넣을 수 있는지(비밀번호·파일마다 직접 고르는 값이 있으면 False)


def all_tools() -> list[Tool]:
    """이 폴더의 모듈을 모두 읽어 등록된 도구를 순서대로 돌려준다."""
    tools: list[Tool] = []
    for info in pkgutil.iter_modules(__path__, __name__ + "."):
        tool = getattr(importlib.import_module(info.name), "TOOL", None)
        if isinstance(tool, Tool):
            tools.append(tool)
    return sorted(tools, key=lambda t: (t.order, t.name))


GROUPS = ("PDF", "이미지", "한글", "묶음")  # 탭 순서


def group_order(tools: list[Tool]) -> list[str]:
    """도구들이 쓰는 탭 이름을 탭 순서대로."""
    used = {t.group for t in tools}
    return [g for g in GROUPS if g in used] + sorted(used - set(GROUPS))
