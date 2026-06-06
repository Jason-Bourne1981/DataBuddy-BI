"""openpyxl-based Excel reader.

Sprint 2 Task 2.1.

Returns a flat list of `CellRef` (sheet, address, value) for every populated
cell. We intentionally filter out `None` values (which openpyxl returns for
cells inside a merged range, except for the top-left).

The raw openpyxl `Cell` is also reachable via `ExcelReader.cell(sheet, address)`
for downstream tasks that need style / merged-region info (Task 2.4).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from openpyxl import load_workbook
from openpyxl.cell.cell import Cell


@dataclass(frozen=True)
class CellRef:
    """A reference to a single non-empty cell in a workbook."""
    sheet: str
    address: str
    value: Any


class ExcelReader:
    """Thin wrapper over openpyxl's `load_workbook`.

    Always loads with `data_only=False` so formulas (='SUM(A1:A2)') are
    preserved as strings — Task 4.1 (Excel back-fill) needs the original
    formula text, not the evaluated value.
    """

    def __init__(self, path: str) -> None:
        self._path = path
        self._wb = load_workbook(path, data_only=False)

    def read_cells(self) -> list[CellRef]:
        """Return a flat list of all populated cells across all sheets."""
        out: list[CellRef] = []
        for ws in self._wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if c.value is None:
                        continue
                    out.append(CellRef(
                        sheet=ws.title,
                        address=c.coordinate,
                        value=c.value,
                    ))
        return out

    def cell(self, sheet: str, address: str) -> Cell | None:
        """Return the raw openpyxl cell (for style/merged-range access)."""
        if sheet not in self._wb.sheetnames:
            return None
        return self._wb[sheet][address]

    def sheet_names(self) -> list[str]:
        return list(self._wb.sheetnames)

    @property
    def workbook(self):
        """Direct access for advanced consumers (Task 2.4 template recognizer)."""
        return self._wb
