"""Unit test for report template recognition — Sprint 2 Task 2.4.

The template recognizer scans an Excel file and returns a {cell_address: field_name}
map. The label cells are typically in the leftmost column (or top row);
the data cells are to the right (or below).
"""
import pytest
from openpyxl import Workbook

from app.modules.parser.template import TemplateRecognizer


def _build_report_template(tmp_path, *, name="template.xlsx",
                          header_row_labels=("省份", "MAU", "ARPU"),
                          left_col_labels=("全国", "广东", "江苏", "浙江")) -> str:
    wb = Workbook(); ws = wb.active; ws.title = "KPI"
    # Header row
    for c, label in enumerate(header_row_labels, start=1):
        ws.cell(row=1, column=c, value=label)
    # Left column + data
    for r, label in enumerate(left_col_labels, start=2):
        ws.cell(row=r, column=1, value=label)
    p = tmp_path / name; wb.save(p)
    return str(p)


def test_recognize_returns_cell_address_to_field_map(tmp_path):
    p = _build_report_template(tmp_path)
    reader_map = TemplateRecognizer(path=p).recognize()
    # Header row → column anchors
    assert reader_map["A1"] == "省份"
    assert reader_map["B1"] == "MAU"
    assert reader_map["C1"] == "ARPU"
    # Left column → row anchors
    assert reader_map["A2"] == "全国"
    assert reader_map["A3"] == "广东"
    # Data cells are NOT anchors (they get filled, not labeled)
    assert "B2" not in reader_map
    assert "C3" not in reader_map


def test_recognize_detects_label_in_first_row_and_first_column(tmp_path):
    """Most common layout: labels in row 1 + col A; data fills the rest."""
    p = _build_report_template(tmp_path)
    reader = TemplateRecognizer(path=p)
    layout = reader.layout()
    assert layout["header_row"] == 1
    assert layout["label_column"] == 1
    assert layout["data_start_row"] == 2
    assert layout["data_start_col"] == 2


def test_recognize_handles_transposed_layout(tmp_path):
    """Labels in row 1 only (no left column) — fully horizontal template."""
    wb = Workbook(); ws = wb.active
    for c, label in enumerate(["指标", "1月", "2月", "3月"], start=1):
        ws.cell(row=1, column=c, value=label)
    for c, value in enumerate([100, 200, 300], start=2):
        ws.cell(row=2, column=c, value=value)
    p = tmp_path / "transposed.xlsx"; wb.save(p)
    reader = TemplateRecognizer(path=str(p))
    layout = reader.layout()
    assert layout["header_row"] == 1
    # No left column → data_start_row == 1 (no row dim)
    # OR it's still 2 (data starts after header) — implementer's choice.
    # We assert just that header_row is detected.
    reader_map = reader.recognize()
    assert reader_map["A1"] == "指标"
    assert reader_map["B1"] == "1月"


def test_recognize_handles_empty_sheet(tmp_path):
    wb = Workbook(); ws = wb.active
    p = tmp_path / "empty.xlsx"; wb.save(p)
    reader = TemplateRecognizer(path=str(p))
    assert reader.recognize() == {}
    assert reader.layout()["header_row"] is None


def test_recognize_lists_sheets(tmp_path):
    wb = Workbook(); ws = wb.active; ws["A1"] = "X"
    ws2 = wb.create_sheet("Notes"); ws2["A1"] = "Y"
    p = tmp_path / "multi.xlsx"; wb.save(p)
    reader = TemplateRecognizer(path=str(p))
    assert "Sheet" in reader.sheet_names()
    assert "Notes" in reader.sheet_names()


def test_recognize_works_with_merged_header_cells(tmp_path):
    """A merged header like 'Q1' spanning 3 columns should still register as 1 anchor."""
    wb = Workbook(); ws = wb.active
    ws.cell(row=1, column=1, value="省份")
    ws.merge_cells("B1:D1")
    ws.cell(row=1, column=2, value="Q1")  # top-left of merged
    ws.cell(row=1, column=5, value="Q2")
    ws.cell(row=2, column=1, value="广东")
    p = tmp_path / "merged.xlsx"; wb.save(p)
    reader = TemplateRecognizer(path=str(p))
    reader_map = reader.recognize()
    assert reader_map["A1"] == "省份"
    assert reader_map["B1"] == "Q1"     # top-left of merged
    # B2/B3 are inside the merged range → not separate anchors
    assert "B2" not in reader_map
    assert "B3" not in reader_map


def test_recognize_uses_first_sheet_by_default(tmp_path):
    wb = Workbook(); ws = wb.active; ws["A1"] = "全国"
    wb.create_sheet("Data")["A1"] = "其他"
    p = tmp_path / "first.xlsx"; wb.save(p)
    reader = TemplateRecognizer(path=str(p))
    reader_map = reader.recognize()
    # First sheet wins
    assert reader_map["A1"] == "全国"
