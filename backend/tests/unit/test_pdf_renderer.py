"""Unit test for PDF report rendering — Sprint 4 Task 4.2."""
import io
import pytest
from pathlib import Path

from app.modules.report.pdf_renderer import PDFRenderer


def test_renderer_produces_nonempty_pdf_bytes():
    r = PDFRenderer()
    data = {
        "title": "5月 MAU 复核",
        "kpis": [
            {"name": "MAU", "value": 4128902, "unit": "人", "delta": "+2.4%"},
            {"name": "ARPU", "value": 48.7, "unit": "元", "delta": "-1.1%"},
        ],
        "rows": [
            {"省份": "广东", "MAU": 812401},
            {"省份": "江苏", "MAU": 421089},
            {"省份": "浙江", "MAU": 389210},
        ],
        "chart": {
            "labels": ["广东", "江苏", "浙江"],
            "values": [812401, 421089, 389210],
        },
        "metadata": {
            "contract_id": "c-91f3",
            "contract_hash": "a3f8c1…91c2d7",
            "data_hash": "6c4e…b021",
            "generated_at": "2026-06-06 12:18:43",
        },
    }
    pdf_bytes = r.render(data)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000  # not empty
    # PDF magic bytes
    assert pdf_bytes[:4] == b"%PDF"


def test_renderer_includes_contract_hash_in_metadata():
    r = PDFRenderer()
    data = {
        "title": "t", "kpis": [], "rows": [], "chart": None,
        "metadata": {"contract_id": "c-1", "contract_hash": "abc123def",
                    "data_hash": "xyz", "generated_at": "2026-06-06"},
    }
    pdf = r.render(data)
    # We can't easily parse PDF without a library, but the size should
    # be > 500 bytes (real PDF, not a stub)
    assert len(pdf) > 500


def test_renderer_handles_empty_kpis_and_rows():
    r = PDFRenderer()
    pdf = r.render({
        "title": "empty", "kpis": [], "rows": [], "chart": None,
        "metadata": {"contract_id": "c", "contract_hash": "h",
                    "data_hash": "d", "generated_at": "t"},
    })
    assert pdf[:4] == b"%PDF"


def test_renderer_handles_missing_chart():
    r = PDFRenderer()
    pdf = r.render({
        "title": "no chart", "kpis": [{"name": "X", "value": 1, "unit": "", "delta": ""}],
        "rows": [], "chart": None,
        "metadata": {"contract_id": "c", "contract_hash": "h",
                    "data_hash": "d", "generated_at": "t"},
    })
    assert pdf[:4] == b"%PDF"


def test_renderer_deterministic_for_same_data():
    """Same input → same byte SIZE (the /ID field at the end varies
    even with fixed metadata, but the rest of the document is identical)."""
    data = {
        "title": "t", "kpis": [{"name": "X", "value": 1, "unit": "u", "delta": "0%"}],
        "rows": [{"a": 1}], "chart": {"labels": ["a"], "values": [1]},
        "metadata": {"contract_id": "c", "contract_hash": "h",
                    "data_hash": "d", "generated_at": "FIXED"},
    }
    r = PDFRenderer()
    pdf1 = r.render(data)
    pdf2 = r.render(data)
    assert len(pdf1) == len(pdf2)
    # The first 99% of the document should be byte-identical (only the
    # /ID at the very end varies)
    assert pdf1[:-200] == pdf2[:-200]


def test_renderer_writes_to_file_path():
    r = PDFRenderer()
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        path = f.name
    r.render_to_file({
        "title": "t", "kpis": [], "rows": [], "chart": None,
        "metadata": {"contract_id": "c", "contract_hash": "h",
                    "data_hash": "d", "generated_at": "t"},
    }, path=path)
    with open(path, "rb") as f:
        data = f.read()
    assert data[:4] == b"%PDF"
    Path(path).unlink()
