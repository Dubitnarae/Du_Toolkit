"""PDF 표 → Excel(.xlsx)·CSV. PyMuPDF find_tables로 선 있는 표·줄 맞춘 표를 찾는다(글자 있는 PDF만)."""

from __future__ import annotations

import csv
import re
import threading
from pathlib import Path

from du_toolkit.core.common import Progress, ToolkitError, check_cancel, open_doc, output_path

# 1,234 / -12.5 / 0.3 은 숫자로, 007·010-1234 같은 번호는 글자로 둔다
_NUMBER = re.compile(r"-?(0|[1-9]\d{0,2}(,\d{3})+|[1-9]\d*)(\.\d+)?")


class NoTableError(ToolkitError):
    """표를 하나도 못 찾음."""


def _cell(value: str | None) -> str | int | float:
    """칸 글자를 다듬고, 숫자 모양이면 숫자로 바꾼다."""
    text = (value or "").strip()
    plain = text.replace(",", "")
    # Excel은 15자리까지만 정확 → 긴 번호(계좌·주문번호)는 글자로
    if _NUMBER.fullmatch(text) and sum(ch.isdigit() for ch in plain) <= 15:
        return float(plain) if "." in plain else int(plain)
    return text


def find_tables(
    src: Path, progress: Progress | None = None, cancel: threading.Event | None = None
) -> list[tuple[int, list[list[str | int | float]]]]:
    """쪽마다 표를 찾아 (쪽 번호(1부터), 행 목록) 목록으로 돌려준다."""
    doc = open_doc(src)
    try:
        found = []
        for page in doc:
            check_cancel(cancel)
            for table in page.find_tables().tables:
                rows = [[_cell(c) for c in row] for row in table.extract()]
                if any(c != "" for row in rows for c in row):
                    found.append((page.number + 1, rows))
            if progress:
                progress(page.number + 1, doc.page_count)
        if not found and not any(p.get_text().strip() for p in doc):
            raise NoTableError("글자가 없는(스캔) PDF라 표를 읽을 수 없습니다. 먼저 'OCR (글자 인식)'을 해 보세요.")
        if not found:
            raise NoTableError("표를 찾지 못했습니다(칸을 나누는 선이나 줄 맞춤이 없는 표는 못 찾을 수 있음).")
        return found
    finally:
        doc.close()


def tables_to_file(
    src: Path,
    fmt: str = "xlsx",
    out_dir: Path | None = None,
    progress: Progress | None = None,
    cancel: threading.Event | None = None,
) -> tuple[Path, int]:
    """표를 '원본이름_표.xlsx'(표마다 시트) 또는 '_표.csv'(표 사이 빈 줄)로 저장하고 (경로, 표 수)를 돌려준다."""
    tables = find_tables(src, progress, cancel)
    out = output_path(src, "표", out_dir, suffix="." + fmt)
    count: dict[int, int] = {}
    titles = []
    for pno, _ in tables:
        count[pno] = count.get(pno, 0) + 1
        titles.append(f"{pno}쪽 표{count[pno]}")
    if fmt == "csv":
        with open(out, "w", encoding="utf-8-sig", newline="") as f:  # BOM이 있어야 Excel이 한글을 바로 읽음
            w = csv.writer(f)
            for i, (title, (_, rows)) in enumerate(zip(titles, tables)):
                if i:
                    w.writerow([])
                w.writerow([f"[{title}]"])
                w.writerows(rows)
    else:
        from openpyxl import Workbook

        wb = Workbook()
        wb.remove(wb.active)
        for title, (_, rows) in zip(titles, tables):
            ws = wb.create_sheet(title)
            for row in rows:
                ws.append(row)
        wb.save(out)
    return out, len(tables)
