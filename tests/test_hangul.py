"""한글 탭 도구 테스트. kordoc 이 준비돼 있어야 돈다(build.ps1 이 먼저 준비함). HWP 바이너리 견본은 커밋하지 않는다."""

from __future__ import annotations

from pathlib import Path

import pytest

from du_toolkit.core.common import ToolkitError
from du_toolkit.core.hangul import compare_documents, hwp_to_hwpx, lint_document, markdown_to_hwpx, redact_hangul
from du_toolkit.core.kordoc import kordoc_dir
from du_toolkit.core.markdown import convert

pytestmark = pytest.mark.skipif(not (kordoc_dir() / "node.exe").is_file(), reason="kordoc 준비 안 됨(prepare_kordoc.ps1)")

BODY = "# 분말 시험 결과 보고\n\n## 목적\n\n- 미분급 분말 입도 확인\n\n| 로트 | 판정 |\n|---|---|\n| M1-1218 | {verdict} |\n\n{extra}\n"


def _hwpx(folder: Path, name: str, verdict: str = "합격", extra: str = "끝") -> Path:
    md = folder / f"{name}.md"
    md.write_text(BODY.format(verdict=verdict, extra=extra), encoding="utf-8")
    out, _ = markdown_to_hwpx(md)
    return out


def test_markdown_to_hwpx(tmp_path: Path) -> None:
    src = tmp_path / "보고서 초안.txt"
    src.write_bytes(BODY.format(verdict="합격", extra="2026.12.22 작성").encode("cp949"))  # 메모장 ANSI
    (tmp_path / "out").mkdir()
    out, warn = markdown_to_hwpx(src, tmp_path / "out", preset="기안문", approval="담당,팀장", org="개발팀")
    assert out == tmp_path / "out" / "보고서 초안.hwpx"
    assert warn >= 1  # 2026.12.22 는 띄어 써야 함
    text = convert(out)
    assert "분말 시험 결과 보고" in text and "| M1-1218 | 합격 |" in text


def test_hwp_to_hwpx_rejects_fake(tmp_path: Path) -> None:
    fake = tmp_path / "가짜.hwp"
    fake.write_bytes(b"not a hwp file")
    with pytest.raises(ToolkitError):
        hwp_to_hwpx(fake)
    assert not (tmp_path / "가짜.hwpx").exists()


def test_compare(tmp_path: Path) -> None:
    old = _hwpx(tmp_path, "옛", "합격", "옛 문단")
    new = _hwpx(tmp_path, "새", "불합격", "새 문단")
    out, stats = compare_documents([old, new])
    assert out.name == "새_비교.md"
    text = out.read_text(encoding="utf-8")
    assert "2열: 합격 → 불합격" in text and "| 변경 | 1 | 옛 문단 | 새 문단 |" in text
    assert stats["modified"] == 2


def test_compare_needs_two(tmp_path: Path) -> None:
    with pytest.raises(ToolkitError, match="2개"):
        compare_documents([_hwpx(tmp_path, "하나")])


def test_redact(tmp_path: Path) -> None:
    src = _hwpx(tmp_path, "명단", extra="담당 010-1234-5678 주민번호 900101-1234567 대표번호 02-123-4567")
    out, hits, _ = redact_hangul(src, keep=["02-123-4567"])
    assert out.name == "명단_가림.hwpx" and hits == 2
    text = convert(out)
    assert "1234-5678" not in text and "1234567" not in text.replace("02-123-4567", "")
    assert "02-123-4567" in text  # 남길 글
    assert "010-1234-5678" in convert(src)  # 원본은 그대로


def test_redact_nothing_found(tmp_path: Path) -> None:
    with pytest.raises(ToolkitError, match="찾지 못해"):
        redact_hangul(_hwpx(tmp_path, "깨끗"))


def test_redact_needs_rule(tmp_path: Path) -> None:
    with pytest.raises(ToolkitError, match="하나 이상"):
        redact_hangul(_hwpx(tmp_path, "a"), rules=[])


def test_lint(tmp_path: Path) -> None:
    md = tmp_path / "초안.md"
    md.write_text("# 보고\n\n- 획기적으로 향상될 것으로 기대된다.\n\n2026.12.22 기준\n", encoding="utf-8")
    out, errors, warnings = lint_document(md, munche=True, slop=True)
    text = out.read_text(encoding="utf-8")
    assert out.name == "초안_검사.md" and errors >= 2
    assert "2026.12.22" in text and "| 문체 |" in text and "| 윤문 |" in text
