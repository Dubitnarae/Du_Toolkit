"""한글 탭 도구(v2.9): Markdown → HWPX 보고서, HWP → HWPX, 문서 비교(신구대조표), 개인정보 가리기, 공문서 표기 검사.

모두 kordoc 하위 명령을 인터넷이 막힌 상태로, 원본을 복사한 임시 폴더 안에서만 돌린다(core/kordoc.py sandbox).
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from du_toolkit.core import kordoc
from du_toolkit.core.common import FileLockedError, Progress, ToolkitError, check_cancel, output_path
from du_toolkit.core.ebook import read_text

MD_EXTENSIONS = (".md", ".txt")
HWP_EXTENSIONS = (".hwp", ".hml")
REDACT_EXTENSIONS = (".hwp", ".hwpx")
COMPARE_EXTENSIONS = (".hwp", ".hwpx", ".hml", ".pdf", ".docx", ".odt")
LINT_EXTENSIONS = (".hwp", ".hwpx", ".hml", ".pdf", ".docx", ".md", ".txt")

PRESETS = {  # 화면 이름 → kordoc --preset
    "보고서": "report", "기안문": "official", "계획서": "plan", "개조식(표지·목차)": "gaejosik",
    "통지": "notice", "회의록": "minutes", "보도자료": "press",
}
FONTS = {"맑은 고딕": "gothic", "함초롬바탕": "myeongjo"}
REDACT_RULES = {  # kordoc --rules 이름 → 화면 이름. 앞 8개가 kordoc 기본, 뒤는 켜야 쓰임(인명·주소는 규칙 기반, 모델 없음)
    "rrn": "주민·외국인등록번호", "phone": "전화번호", "email": "이메일", "card": "카드번호", "account": "계좌번호",
    "brn": "사업자등록번호", "passport": "여권번호", "driver": "운전면허번호",
    "crn": "법인등록번호", "name": "인명", "address": "주소", "ip": "IP 주소",
}
DEFAULT_RULES = ("rrn", "phone", "email", "card", "account", "brn", "passport", "driver")


def _write(out: Path, lines: list[str]) -> Path:
    """Markdown 결과를 UTF-8 로 저장한다."""
    try:
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except PermissionError:
        raise FileLockedError() from None
    return out


def _done(progress: Progress | None) -> None:
    if progress:
        progress(1, 1)


def markdown_to_hwpx(
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
    preset: str = "보고서",
    font: str = "맑은 고딕",
    approval: str = "",
    org: str = "",
) -> tuple[Path, int]:
    """Markdown(또는 TXT)을 공문서 서식 '원본이름.hwpx' 로. (결과, 표기 지적 수)."""
    check_cancel(cancel)
    with kordoc.sandbox([]) as (d, _):
        md = d / "in.md"
        md.write_text(read_text(src), encoding="utf-8")  # 메모장 'ANSI'(CP949)도 받게 UTF-8 로 맞춘다
        args = ["generate", str(md), "-o", str(d / "out.hwpx"), "--preset", PRESETS.get(preset, "report"),
                "--font", FONTS.get(font, "gothic")]
        if approval.strip():
            args += ["--approval", approval.strip()]
        if org.strip():
            args += ["--org", org.strip()]
        res = kordoc.run_in(d, args, src.name, cancel)
        out = kordoc.move_out(d / "out.hwpx", output_path(src, "", out_dir, suffix=".hwpx"))
    _done(progress)
    return out, sum("⚠" in line for line in res.err.splitlines())


def hwp_to_hwpx(
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """HWP(5.x·3.x)를 '원본이름.hwpx' 로. 한글 프로그램 없이 서식을 옮긴다(3.x 는 글·표만)."""
    check_cancel(cancel)
    with kordoc.sandbox([src]) as (d, (copy,)):
        kordoc.run_in(d, ["to-hwpx", str(copy), "-o", str(d / "out.hwpx")], src.name, cancel)
        out = kordoc.move_out(d / "out.hwpx", output_path(src, "", out_dir, suffix=".hwpx"))
    _done(progress)
    return out


def _cell(text: str) -> str:
    """Markdown 표 칸에 넣을 글(| 와 줄바꿈을 바꾼다)."""
    return text.replace("|", "\\|").replace("\r", "").replace("\n", "<br>").strip() or " "


def _block_text(block: dict | None) -> str:
    """비교 결과 블록의 글. 표는 행마다 ' / ' 로 칸을 잇는다."""
    if not block:
        return ""
    table = block.get("table")
    if table:
        return "\n".join(" / ".join(c.get("text", "") for c in row) for row in table.get("cells", []))
    return block.get("text", "")


def _table_changes(before: dict, after: dict) -> str | None:
    """같은 모양의 표면 바뀐 칸만 '2행 3열: 합격 → 불합격' 으로. 모양이 다르면 None."""
    a, b = before.get("table") or {}, after.get("table") or {}
    ca, cb = a.get("cells", []), b.get("cells", [])
    if not ca or len(ca) != len(cb) or any(len(x) != len(y) for x, y in zip(ca, cb)):
        return None
    out = [f"{r + 1}행 {c + 1}열: {x.get('text', '')} → {y.get('text', '')}"
           for r, (ra, rb) in enumerate(zip(ca, cb)) for c, (x, y) in enumerate(zip(ra, rb))
           if x.get("text", "") != y.get("text", "")]
    return "\n".join(out) if out else None


def compare_documents(
    paths: list[Path],
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> tuple[Path, dict]:
    """옛 문서(위)·새 문서(아래)를 문단·표 단위로 비교해 신구대조표 '새이름_비교.md' 를 만든다. (결과, 개수)."""
    if len(paths) != 2:
        raise ToolkitError("문서를 2개 넣으세요(위: 옛 문서, 아래: 새 문서).")
    old, new = paths
    check_cancel(cancel)
    with kordoc.sandbox([old, new]) as (d, (a, b)):
        res = kordoc.run_in(d, ["compare", str(a), str(b), "--json"], f"{old.name} ↔ {new.name}", cancel, ok_codes=(0, 1))
    try:
        data = json.loads(res.out)
    except json.JSONDecodeError:
        raise ToolkitError("비교 결과를 읽지 못했습니다.") from None
    stats = data.get("stats", {})
    kinds = {"added": "추가", "removed": "삭제", "modified": "변경"}
    rows = []
    for diff in data.get("diffs", []):
        kind = diff.get("type")
        if kind not in kinds:
            continue
        before, after = diff.get("before"), diff.get("after")
        page = (after or before or {}).get("pageNumber", "")
        change = _table_changes(before, after) if kind == "modified" and (before or {}).get("table") else None
        if change is not None:
            rows.append(f"| 변경(표) | {page} | {_cell(change)} | |")
        else:
            rows.append(f"| {kinds[kind]} | {page} | {_cell(_block_text(before))} | {_cell(_block_text(after))} |")
    lines = [
        "# 신구대조표", "",
        f"- 옛 문서: {old.name}", f"- 새 문서: {new.name}",
        f"- 추가 {stats.get('added', 0)} · 삭제 {stats.get('removed', 0)} · 변경 {stats.get('modified', 0)} · 같음 {stats.get('unchanged', 0)}",
        "",
    ]
    if rows:
        lines += ["| 구분 | 쪽 | 옛 문서 | 새 문서 |", "| --- | --- | --- | --- |", *rows]
    else:
        lines.append("바뀐 곳이 없습니다.")
    out = _write(output_path(new, "비교", out_dir, suffix=".md"), lines)
    _done(progress)
    return out, stats


def redact_hangul(
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
    rules: list[str] | None = None,
    keep: list[str] | None = None,
) -> tuple[Path, int, int]:
    """개인정보를 서식 그대로 같은 길이의 ●로 가린 '원본이름_가림.hwp(x)'. (결과, 가린 곳, 확인 필요 경고 수)."""
    check_cancel(cancel)
    chosen = [r for r in (DEFAULT_RULES if rules is None else rules) if r in REDACT_RULES]
    if not chosen:
        raise ToolkitError("가릴 항목을 하나 이상 고르세요.")
    ext = src.suffix.lower()
    with kordoc.sandbox([src]) as (d, (copy,)):
        args = ["redact", str(copy), "-o", str(d / f"out{ext}"), "--json", "--silent", "--rules", ",".join(chosen)]
        for k in keep or []:
            if k.strip():
                args += ["--keep", k.strip()]
        res = kordoc.run_in(d, args, src.name, cancel)
        try:
            data = json.loads(res.out)
        except json.JSONDecodeError:
            raise ToolkitError(f"가리기 결과를 읽지 못했습니다: {src.name}") from None
        if not isinstance(data, dict):
            raise ToolkitError(f"처리하지 못했습니다({res.reason()}): {src.name}")
        if not data.get("hits") and not (d / f"out{ext}").is_file():  # 가릴 것이 없으면 kordoc 이 파일을 안 만든다
            raise ToolkitError(f"고른 항목의 개인정보를 찾지 못해 파일을 만들지 않았습니다(그림 속 글자는 못 찾음): {src.name}")
        out = kordoc.move_out(d / f"out{ext}", output_path(src, "가림", out_dir, suffix=ext))
    _done(progress)
    return out, len(data.get("hits", [])), len(data.get("residual", [])) + len(data.get("unscanned", []))


LINT_SECTIONS = {"findings": "표기", "munche": "문체", "slop": "윤문", "logic": "구성", "budget": "예산"}


def lint_document(
    src: Path,
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
    munche: bool = False,
    slop: bool = False,
    logic: bool = False,
    budget: bool = False,
) -> tuple[Path, int, int]:
    """행정업무운영 편람 표기법(+ 고른 검사)으로 검사해 '원본이름_검사.md' 를 만든다. (결과, 오류, 경고)."""
    check_cancel(cancel)
    flags = [f for f, on in (("--munche", munche), ("--slop", slop), ("--logic", logic), ("--budget", budget)) if on]
    with kordoc.sandbox([src]) as (d, (copy,)):
        if src.suffix.lower() == ".txt":  # kordoc 은 .md·.txt 를 UTF-8 로 읽는다
            copy.write_text(read_text(src), encoding="utf-8")
        res = kordoc.run_in(d, ["lint", str(copy), "--json", *flags], src.name, cancel, ok_codes=(0, 1))
    try:
        data = json.loads(res.out)
    except json.JSONDecodeError:
        raise ToolkitError(f"검사 결과를 읽지 못했습니다: {src.name}") from None
    rows, errors, warnings = [], 0, 0
    for key, label in LINT_SECTIONS.items():
        for f in data.get(key) or []:
            err = f.get("severity") == "error"
            errors += err
            warnings += not err
            rows.append(f"| {f.get('line', '')} | {label} | {'오류' if err else '확인'} | {_cell(str(f.get('match', '')))} | "
                        f"{_cell(str(f.get('message', '')))} | {_cell(str(f.get('suggest', '')))} |")
    lines = [f"# 공문서 표기 검사: {src.name}", "", f"- 오류 {errors}건 · 확인 {warnings}건", ""]
    if rows:
        lines += ["| 줄 | 검사 | 구분 | 찾은 글 | 내용 | 고치는 법 |", "| --- | --- | --- | --- | --- | --- |", *rows]
    else:
        lines.append("지적할 곳이 없습니다.")
    out = _write(output_path(src, "검사", out_dir, suffix=".md"), lines)
    _done(progress)
    return out, errors, warnings
