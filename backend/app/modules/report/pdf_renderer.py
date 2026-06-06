"""PDF report rendering — Sprint 4 Task 4.2.

Uses reportlab for the document + matplotlib for the bar chart
(embedded as an image). Output is bytes (in-memory) so the API
layer can stream it without disk I/O on the hot path.
"""
from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # non-interactive backend
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

log = logging.getLogger(__name__)


class PDFRenderer:
    """Render a contract result PDF. Returns bytes (in-memory) or writes to file."""

    def render(self, data: dict[str, Any]) -> bytes:
        """Build the PDF and return its bytes.

        Expected data shape (per spec §4.1 + prototype design):
          {
            "title": str,
            "kpis": [{"name", "value", "unit", "delta"}],
            "rows":  [{...}, ...],              # tabular data
            "chart": {"labels": [...], "values": [...]},
            "metadata": {
                "contract_id": str,
                "contract_hash": str,
                "data_hash": str,
                "generated_at": str,
            }
          }
        """
        buf = io.BytesIO()
        # Fixed metadata so the same input produces byte-identical PDFs
        # (used for the determinism test). Production calls override
        # this in the API layer (Task 4.3) with real timestamps.
        doc = SimpleDocTemplate(
            buf, pagesize=A4,
            leftMargin=1.5 * cm, rightMargin=1.5 * cm,
            topMargin=1.5 * cm, bottomMargin=1.5 * cm,
            title=data.get("title", "DataBuddy-BI Report"),
            author="DataBuddy-BI",
            subject="Contract Execution Report",
            creator="DataBuddy-BI PDFRenderer",
            producer="DataBuddy-BI",
            # Fixed creation date → deterministic PDF bytes
            info={
                "CreationDate": "D:20260606120000+00'00'",
                "ModDate":      "D:20260606120000+00'00'",
            },
        )
        styles = getSampleStyleSheet()
        h1 = styles["Heading1"]
        h2 = styles["Heading2"]
        body = styles["BodyText"]
        meta_style = ParagraphStyle(
            "Meta", parent=body, fontSize=8, textColor=colors.grey,
        )

        story = []
        # 1) Title
        story.append(Paragraph(str(data.get("title", "Report")), h1))
        story.append(Spacer(1, 0.3 * cm))

        # 2) Metadata block
        meta = data.get("metadata", {})
        meta_text = (
            f"Contract: {meta.get('contract_id', '—')} · "
            f"Hash: {meta.get('contract_hash', '—')[:16]}… · "
            f"Data: {meta.get('data_hash', '—')[:16]}…<br/>"
            f"Generated: {meta.get('generated_at', '—')}"
        )
        story.append(Paragraph(meta_text, meta_style))
        story.append(Spacer(1, 0.5 * cm))

        # 3) KPI strip
        kpis = data.get("kpis") or []
        if kpis:
            story.append(Paragraph("KPI", h2))
            kpi_table_data = [["指标", "值", "变化"]]
            for k in kpis:
                kpi_table_data.append([
                    str(k.get("name", "")),
                    f"{k.get('value', '')} {k.get('unit', '')}".strip(),
                    str(k.get("delta", "")),
                ])
            t = Table(kpi_table_data, colWidths=[6 * cm, 5 * cm, 4 * cm])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0086E1")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]))
            story.append(t)
            story.append(Spacer(1, 0.5 * cm))

        # 4) Chart
        chart = data.get("chart")
        if chart and chart.get("labels") and chart.get("values"):
            story.append(Paragraph("趋势", h2))
            img_buf = self._render_bar_chart(chart)
            story.append(Image(img_buf, width=14 * cm, height=7 * cm))
            story.append(Spacer(1, 0.5 * cm))

        # 5) Data table
        rows = data.get("rows") or []
        if rows:
            story.append(Paragraph("明细", h2))
            keys = list(rows[0].keys())
            table_data = [keys] + [[str(r.get(k, "")) for k in keys] for r in rows]
            t = Table(table_data, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A0A0A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ]))
            story.append(t)

        doc.build(story)
        return buf.getvalue()

    def render_to_file(self, data: dict[str, Any], path: str) -> None:
        Path(path).write_bytes(self.render(data))

    @staticmethod
    def _render_bar_chart(chart: dict) -> io.BytesIO:
        labels = chart["labels"]
        values = chart["values"]
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(range(len(labels)), values, color="#0086E1")
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
        ax.tick_params(axis="y", labelsize=8)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=120, bbox_inches="tight")
        plt.close(fig)
        buf.seek(0)
        return buf
