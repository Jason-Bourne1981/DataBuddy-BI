"""Unit test for openpyxl-based Excel reader — Sprint 2 Task 2.1.

Validates CellRef dataclass and ExcelReader.read_cells() basic behavior
on a programmatically-built xlsx.
"""
import pytest
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from app.modules.parser.reader import CellRef, ExcelReader


def _write_sample_xlsx(tmp_path, *, name="sample.xlsx") -> str:
    wb = Workbook()
    ws = wb.active
    ws.title = "KPI"
    ws["A1"] = "指标"
    ws["B1"] = "口径"
    ws["A2"] = "MAU"
    ws["B2"] = "去重登录用户"
    ws["A3"] = "ARPU"
    ws["B3"] = "总出账 / 总活跃"
    # Sheet 2 with merged cells
    ws2 = wb.create_sheet("Report")
    ws2["A1"] = "省份"
    ws2["B1"] = "5月"
    ws2["A2"] = "广东"
    ws2.merge_cells("A3:A4")
    ws2["A3"] = "全国"
    p = tmp_path / name
    wb.save(p)
    return str(p)


def test_cellref_is_a_dataclass_with_required_fields():
    ref = CellRef(sheet="S1", address="B2", value="hello")
    assert ref.sheet == "S1"
    assert ref.address == "B2"
    assert ref.value == "hello"


def test_read_cells_returns_only_nonempty(tmp_path):
    p = _write_sample_xlsx(tmp_path)
    reader = ExcelReader(path=p)
    cells = reader.read_cells()
    # 6 populated cells in sheet 1 + 4 in sheet 2 (merged still has A3 = "全国", A4 empty)
    assert len(cells) >= 9
    for c in cells:
        assert c.sheet in ("KPI", "Report")
        assert c.address  # not empty
        assert c.value is not None


def test_read_cells_preserves_sheet_and_address(tmp_path):
    p = _write_sample_xlsx(tmp_path)
    reader = ExcelReader(path=p)
    by_addr = {(c.sheet, c.address): c.value for c in reader.read_cells()}
    assert by_addr[("KPI", "A1")] == "指标"
    assert by_addr[("KPI", "B2")] == "去重登录用户"
    assert by_addr[("Report", "A2")] == "广东"
    assert by_addr[("Report", "A3")] == "全国"


def test_read_cells_preserves_formula_strings(tmp_path):
    """openpyxl with data_only=False keeps formulas as '=' strings, not evaluated values."""
    wb = Workbook(); ws = wb.active
    ws["A1"] = 10
    ws["A2"] = 20
    ws["A3"] = "=SUM(A1:A2)"
    p = tmp_path / "formula.xlsx"; wb.save(p)
    reader = ExcelReader(path=p)
    cells = {c.address: c.value for c in reader.read_cells()}
    assert cells["A3"] == "=SUM(A1:A2)"  # formula, not 30


def test_read_cells_preserves_merged_cell_label(tmp_path):
    """Merged cell range: only the top-left carries the value; others are None.
    We must keep only the populated top-left (e.g. A3='全国', A4=None) → reader filters None."""
    p = _write_sample_xlsx(tmp_path)
    reader = ExcelReader(path=p)
    by_addr = {(c.sheet, c.address) for c in reader.read_cells()}
    # A4 is in merged range, value is None → filtered
    assert ("Report", "A4") not in by_addr
    assert ("Report", "A3") in by_addr


def test_excel_reader_raises_on_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        ExcelReader(path=str(tmp_path / "no-such.xlsx"))


def test_read_cells_preserves_styles_via_optional_accessor(tmp_path):
    """If reader exposes cell.style or .font, it should be accessible for downstream
    template-back-fill use cases (Task 2.4). For now we only need to verify the
    openpyxl cell is reachable, not parse styles into a typed object."""
    wb = Workbook(); ws = wb.active
    ws["A1"] = "bold"
    ws["A1"].font = Font(bold=True)
    ws["A1"].fill = PatternFill("solid", fgColor="FFFF00")
    p = tmp_path / "styled.xlsx"; wb.save(p)
    reader = ExcelReader(path=p)
    cells = reader.read_cells()
    assert len(cells) == 1
    # raw openpyxl cell is accessible for downstream code
    raw = reader.cell(sheet="Sheet", address="A1")
    assert raw is not None
    assert raw.font.bold is True
    assert raw.fill.fgColor.rgb in ("00FFFF00", "FFFFFF00", "FFFF00")
