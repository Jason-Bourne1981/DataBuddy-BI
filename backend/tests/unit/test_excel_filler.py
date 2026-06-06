"""Unit test for Excel back-fill (preserves formulas/merged cells/styles).

Sprint 4 Task 4.1. Spec §4.1 / §4.6: back-fill MUST NOT lose formulas,
merged cells, column widths. We verify by:
  - opening a template with formulas + merges
  - filling values into specific cell_addresses
  - re-loading and asserting structure preserved
"""
import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment

from app.modules.report.excel_filler import ExcelFiller


def _build_template_with_structure(tmp_path) -> str:
    wb = Workbook(); ws = wb.active
    # Header row with formulas (B2 = SUM of B3:B5)
    ws["A1"] = "省份"
    ws["B1"] = "5月"
    ws["B2"] = "=SUM(B3:B5)"
    # Merged cell
    ws.merge_cells("A3:A4")
    ws["A3"] = "全国"
    # Data cells
    ws["A5"] = "广东"
    ws["A6"] = "江苏"
    # Column width
    ws.column_dimensions["A"].width = 20
    # Style: header bold yellow
    ws["A1"].font = Font(bold=True, color="FF0000")
    ws["A1"].fill = PatternFill("solid", fgColor="FFFF00")
    p = tmp_path / "template.xlsx"; wb.save(p)
    return str(p)


def test_backfill_writes_value_to_cell_address(tmp_path):
    p = _build_template_with_structure(tmp_path)
    out = ExcelFiller(template_path=p).fill({
        "A5": 100,
        "A6": 200,
    })
    wb = load_workbook(out, data_only=False)
    ws = wb.active
    assert ws["A5"].value == 100
    assert ws["A6"].value == 200


def test_backfill_preserves_existing_formula(tmp_path):
    """Cell B2 has =SUM(B3:B5) — must NOT be wiped by back-fill."""
    p = _build_template_with_structure(tmp_path)
    out = ExcelFiller(template_path=p).fill({
        "B3": 10, "B4": 20, "B5": 30,
    })
    wb = load_workbook(out, data_only=False)
    ws = wb.active
    assert ws["B2"].value == "=SUM(B3:B5)"  # formula preserved


def test_backfill_preserves_merged_cells(tmp_path):
    """A3:A4 is merged; filling A3 should not break the merge."""
    p = _build_template_with_structure(tmp_path)
    out = ExcelFiller(template_path=p).fill({"A3": "全国(改)"})
    wb = load_workbook(out, data_only=False)
    ws = wb.active
    assert "A3:A4" in [str(r) for r in ws.merged_cells.ranges]
    assert ws["A3"].value == "全国(改)"


def test_backfill_preserves_column_widths(tmp_path):
    p = _build_template_with_structure(tmp_path)
    out = ExcelFiller(template_path=p).fill({"A5": 1})
    wb = load_workbook(out, data_only=False)
    ws = wb.active
    assert ws.column_dimensions["A"].width == 20


def test_backfill_preserves_styles(tmp_path):
    """A1 was bold red on yellow — must survive."""
    p = _build_template_with_structure(tmp_path)
    out = ExcelFiller(template_path=p).fill({"A5": 999})
    wb = load_workbook(out, data_only=False)
    ws = wb.active
    a1 = ws["A1"]
    assert a1.font.bold is True
    # Color and fill survive (openpyxl normalizes ARGB form)
    assert a1.font.color.rgb in ("00FF0000", "FFFF0000")
    assert a1.fill.fgColor.rgb in ("00FFFF00", "FFFFFF00", "FFFF00")


def test_backfill_preserves_unrelated_sheets(tmp_path):
    wb = Workbook(); ws = wb.active; ws["A1"] = "X"
    ws2 = wb.create_sheet("Notes"); ws2["A1"] = "Y"
    p = tmp_path / "multi.xlsx"; wb.save(p)
    out = ExcelFiller(template_path=p).fill({"A1": "Z"})
    wb = load_workbook(out)
    assert "Sheet" in wb.sheetnames
    assert "Notes" in wb.sheetnames
    assert wb["Sheet"]["A1"].value == "Z"
    assert wb["Notes"]["A1"].value == "Y"


def test_backfill_ignores_unknown_cells(tmp_path):
    """Filling a cell that doesn't exist (out of range) is a no-op, not an error."""
    p = _build_template_with_structure(tmp_path)
    out = ExcelFiller(template_path=p).fill({
        "A5": 1,
        "Z999": 999,  # out of range
    })
    wb = load_workbook(out)
    assert wb.active["A5"].value == 1


def test_backfill_supports_multiple_sheets(tmp_path):
    wb = Workbook(); ws1 = wb.active; ws1["A1"] = "X"
    ws2 = wb.create_sheet("Report"); ws2["B3"] = "广东"
    p = tmp_path / "ms.xlsx"; wb.save(p)
    out = ExcelFiller(template_path=p).fill({
        ("Report", "B3"): 12345,
    })
    wb = load_workbook(out)
    assert wb["Report"]["B3"].value == 12345


def test_backfill_output_is_a_new_file(tmp_path):
    """The template file should NOT be modified in place; we write to a new path."""
    p = _build_template_with_structure(tmp_path)
    filler = ExcelFiller(template_path=p)
    out = filler.fill({"A5": 1})
    assert out != str(p)
    # Original template still has A5=blank (whatever was there)
    orig = load_workbook(p)
    assert orig.active["A5"].value != 1  # unchanged
