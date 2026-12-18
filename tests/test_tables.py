"""PDF 표 → Excel·CSV."""

from __future__ import annotations

import csv

import pymupdf
import pytest
from openpyxl import load_workbook

from du_toolkit.core.tables import NoTableError, _cell, tables_to_file

ROWS = [["품목", "수량", "금액"], ["사과", "3", "1,200"], ["코드", "007", "12.5"]]


def _table_pdf(path, tables_per_page: list[int]) -> None:
    """선으로 칸을 나눈 3×3 표를 쪽마다 정한 개수만큼 그린다."""
    doc = pymupdf.open()
    for n in tables_per_page:
        page = doc.new_page()
        for t in range(n):
            top = 72 + t * 200
            for r, row in enumerate(ROWS):
                for c, text in enumerate(row):
                    rect = pymupdf.Rect(72 + c * 120, top + r * 30, 192 + c * 120, top + 30 + r * 30)
                    page.draw_rect(rect, color=(0, 0, 0), width=1)
                    page.insert_text((rect.x0 + 5, rect.y1 - 9), text, fontname="korea", fontsize=11)
    doc.save(path)
    doc.close()


@pytest.mark.parametrize("text, want", [("1,234", 1234), ("-12.5", -12.5), ("0.3", 0.3), ("007", "007"),
                                        ("010-1234", "010-1234"), ("1234567890123456", "1234567890123456"),
                                        (None, ""), ("  사과 ", "사과")])
def test_cell(text, want):
    assert _cell(text) == want and type(_cell(text)) is type(want)


def test_xlsx_sheet_per_table(tmp_path):
    src = tmp_path / "견적 표.pdf"
    _table_pdf(src, [2, 1])
    out, n = tables_to_file(src)
    assert n == 3 and out == tmp_path / "견적 표_표.xlsx"
    wb = load_workbook(out)
    assert wb.sheetnames == ["1쪽 표1", "1쪽 표2", "2쪽 표1"]
    assert [[c.value for c in row] for row in wb["2쪽 표1"].iter_rows()] == [
        ["품목", "수량", "금액"], ["사과", 3, 1200], ["코드", "007", 12.5]]


def test_csv_tables_separated(tmp_path):
    src = tmp_path / "a.pdf"
    _table_pdf(src, [1, 1])
    out, n = tables_to_file(src, "csv")
    rows = list(csv.reader(out.open(encoding="utf-8-sig")))
    assert n == 2 and rows[0] == ["[1쪽 표1]"] and rows[1] == ROWS[0] and rows[4] == [] and rows[5] == ["[2쪽 표1]"]


def test_no_table(plain_pdf, tmp_path):
    with pytest.raises(NoTableError, match="표를 찾지 못했습니다"):
        tables_to_file(plain_pdf, out_dir=tmp_path)


def test_scanned_says_ocr(tmp_path):
    src = tmp_path / "scan.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(src)
    with pytest.raises(NoTableError, match="OCR"):
        tables_to_file(src)


def test_panel(qtbot):
    from du_toolkit.gui.tools.tables import TablesPanel

    panel = TablesPanel()
    qtbot.addWidget(panel)
    assert panel.options()["format"] in ("xlsx", "csv")
