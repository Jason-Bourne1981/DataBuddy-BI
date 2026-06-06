"""Report template recognition — Sprint 2 Task 2.4.

Scans a "report" Excel file and returns:
- recognize() → {cell_address: field_name} map of all label anchors
- layout()    → structural layout: header_row, label_column, data_start_*
- sheet_names() → list of sheet names in the workbook

The recognizer is intentionally simple in v0.1:
- Header row = the row containing the most non-empty cells in row 1
- Label column = the leftmost column (A) that has multiple distinct labels
- Data region = the rectangle to the right of label col + below header row

v0.2 can add layout inference for transposed/2D-header templates.
"""
from __future__ import annotations

from typing import Any

from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell


class TemplateRecognizer:
    """Identify the label cells of a report template."""

    def __init__(self, path: str, sheet: str | None = None) -> None:
        self._path = path
        self._wb = load_workbook(path, data_only=False)
        self._sheet_name = sheet or self._wb.sheetnames[0]
        if self._sheet_name not in self._wb.sheetnames:
            raise ValueError(
                f"Sheet {self._sheet_name!r} not in workbook (have {self._wb.sheetnames})"
            )
        self._ws = self._wb[self._sheet_name]

    def sheet_names(self) -> list[str]:
        return list(self._wb.sheetnames)

    def layout(self) -> dict[str, Any]:
        """Return structural layout hints.

        For v0.1: header is row 1 if it's populated, label col is A
        if it has multiple non-empty values, data region starts at (2, 2).
        """
        header_row = 1 if any(self._ws.cell(row=1, column=c).value
                                for c in range(1, self._ws.max_column + 1)) else None
        label_col = 1 if self._ws.max_row >= 2 and all(
            isinstance(self._ws.cell(row=r, column=1).value, str)
            and self._ws.cell(row=r, column=1).value
            for r in range(2, self._ws.max_row + 1)
        ) else None
        return {
            "header_row": header_row,
            "label_column": label_col,
            "data_start_row": (header_row or 0) + 1,
            "data_start_col": (label_col or 0) + 1,
            "max_row": self._ws.max_row,
            "max_col": self._ws.max_column,
        }

    def recognize(self) -> dict[str, str]:
        """Return {cell_address: field_name} map of all label cells.

        Label cells = populated cells that are NOT inside the data region.
        Heuristic for v0.1: all non-empty cells in row 1 (header) and
        column A (row labels) are anchors; everything else is data.
        """
        anchors: dict[str, str] = {}
        layout = self.layout()
        max_r = self._ws.max_row
        max_c = self._ws.max_column

        # Header row
        if layout["header_row"] is not None:
            for c in range(1, max_c + 1):
                cell = self._ws.cell(row=1, column=c)
                if isinstance(cell, MergedCell):
                    continue
                v = cell.value
                if v is None or v == "":
                    continue
                anchors[cell.coordinate] = str(v)

        # Label column (skip the header cell which is already captured)
        if layout["label_column"] is not None:
            for r in range(2, max_r + 1):
                cell = self._ws.cell(row=r, column=1)
                v = cell.value
                if v is None or v == "":
                    continue
                anchors[cell.coordinate] = str(v)

        return anchors
