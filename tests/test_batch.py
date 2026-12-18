"""작업 묶음: 단계를 이어 돌리기·저장."""

from __future__ import annotations

import pytest

from du_toolkit.core.common import ToolkitError
from du_toolkit.gui.tools import all_tools
from du_toolkit.gui.tools.batch import BatchPanel, batch_tools, load_recipes, resolve, run_chain


def _tool(name):
    return next(t for t in all_tools() if t.name == name)


def test_batch_tools_exclude_password_and_manual():
    names = {t.name for t in batch_tools()}
    assert {"압축", "워터마크", "이미지 압축", "문서 사진 펴기"} <= names
    assert not names & {"암호 해제", "암호 설정", "쪽 정리", "가리기", "얼굴 흐림", "병합", "PDF 비교", "작업 묶음"}


def test_chain_pdf_steps(plain_pdf, tmp_path):
    out = tmp_path / "결과"
    out.mkdir()
    marks = {"kind": "텍스트", "text": "대외비", "image": "", "size": 30, "color": "회색", "opacity": 30,
             "angle": 45, "layout": "가운데", "scale": 50, "pages": ""}
    nums = {"position": "아래 가운데", "format": "1 / 10", "start": 1, "size": 10, "margin": 10, "pages": ""}
    steps = [(_tool("워터마크"), marks), (_tool("쪽 번호"), nums)]
    done = []
    result = run_chain(steps, plain_pdf, out, lambda d, t: done.append((d, t)))
    assert result == str(out / "plain_워터마크_쪽번호.pdf") and list(out.iterdir()) == [out / "plain_워터마크_쪽번호.pdf"]
    assert done[-1] == (200, 200)


def test_chain_rejects_wrong_input(plain_pdf):
    with pytest.raises(ToolkitError, match="1단계 '이미지 압축'은\\(는\\) .pdf"):
        run_chain([(_tool("이미지 압축"), {"level": "중"})], plain_pdf)


def test_folder_result_must_be_last(plain_pdf, tmp_path):
    to_images = (_tool("PDF → 이미지"), {"fmt": "png", "dpi": 50, "pages": ""})
    with pytest.raises(ToolkitError, match="마지막 단계로"):
        run_chain([to_images, (_tool("압축"), {})], plain_pdf, tmp_path)


def test_resolve_unknown_and_empty():
    with pytest.raises(ToolkitError, match="쓸 수 없습니다"):
        resolve([["없는 도구", {}]])
    with pytest.raises(ToolkitError, match="단계가 없습니다"):
        resolve([])


def test_panel_saves_recipe(qtbot, monkeypatch):
    from du_toolkit.gui.tools import batch

    store = {}
    monkeypatch.setattr(batch, "settings", lambda: type("S", (), {
        "value": lambda self, k, d=None: store.get(k, d), "setValue": lambda self, k, v: store.__setitem__(k, v)})())
    monkeypatch.setattr(batch.QInputDialog, "getText", lambda *a, **k: ("월말 정리", True))
    panel = BatchPanel()
    qtbot.addWidget(panel)
    panel.new_recipe()
    panel.add_step_with(_tool("압축"), {"level": "중"})
    panel.add_step_with(_tool("쪽 번호"), {"start": 1})
    panel.steps.setCurrentRow(1)
    panel.move_step(-1)
    assert load_recipes() == {"월말 정리": [["쪽 번호", {"start": 1}], ["압축", {"level": "중"}]]}
    assert panel.options()["steps"][0][0] == "쪽 번호"
    panel.remove_step()
    assert panel.steps.count() == 1
