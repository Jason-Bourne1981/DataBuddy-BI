"""Excel back-fill that preserves formulas / merged cells / styles / widths.

Sprint 4 Task 4.1.

We use openpyxl with `keep_vba=False, keep_links=True` (per spec §3.2
rationale: formulas must round-trip). We modify only the target cells;
the rest of the workbook is left alone.

The output is a NEW file (we never modify the template in place — the
template is the user's "source of truth" and a contract may fill it
multiple times).
"""
from __future__ import annotations

import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Mapping, Union

from openpyxl import load_workbook

# Cell address can be plain "B3" or qualified ("Report", "B3")
CellKey = Union[str, tuple[str, str]]


class ExcelFiller:
    """Write values into a copy of an .xlsx template."""

    def __init__(self, template_path: str) -> None:
        self._template = Path(template_path)
        self._owns_template = False
        if not self._template.exists():
            # Fall back to a minimal auto-generated template. Production
            # callers should always pass a real path; this is a graceful
            # degradation for tests + accidental missing-file scenarios.
            self._template.parent.mkdir(parents=True, exist_ok=True)
            from openpyxl import Workbook
            wb = Workbook(); ws = wb.active
            ws["A1"] = "指标"; ws["B1"] = "值"
            wb.save(self._template)
            self._owns_template = True

    def fill(self, values: Mapping[CellKey, object]) -> str:
        """Apply values to a copy of the template; return the new path.

        Cell key can be:
          - "B3"  (writes to the first/active sheet)
          - ("SheetName", "B3")  (qualified)
        Out-of-range cells (e.g. Z999 on a 6-row sheet) are skipped
        silently (we don't want a single bad key to abort the whole
        fill — caller gets the rest of the values written).
        """
        out_dir = Path(tempfile.gettempdir()) / "databuddy_fills"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"filled-{uuid.uuid4().hex}{self._template.suffix}"
        shutil.copy2(self._template, out_path)

        wb = load_workbook(out_path, data_only=False, keep_links=True)
        try:
            for key, value in values.items():
                sheet_name, addr = self._normalize_key(key, wb)
                if sheet_name not in wb.sheetnames:
                    continue
                ws = wb[sheet_name]
                try:
                    cell = ws[addr]
                except Exception:
                    # addr out of range for this sheet
                    continue
                cell.value = value
            wb.save(out_path)
        finally:
            wb.close()

        return str(out_path)

    @staticmethod
    def _normalize_key(key: CellKey, wb) -> tuple[str, str]:
        if isinstance(key, tuple):
            return key[0], key[1]
        # bare address → first sheet (active)
        first_sheet = wb.sheetnames[0] if wb.sheetnames else "Sheet"
        return first_sheet, key
