"""Unit tests for HTML report generation."""

from pathlib import Path
from src.config import get_company_context, get_procurement_request
from src.crew import ProcureAtlasCrew
from src.report import render_html_report


def test_render_html_report_file_creation():
    """Verify that render_html_report renders a valid standalone HTML file."""
    crew_orchestrator = ProcureAtlasCrew()
    report = crew_orchestrator.run(force_offline=True)

    out_path = render_html_report(report, output_filename="test_report.html")

    assert out_path.exists()
    assert out_path.is_file()

    content = out_path.read_text(encoding="utf-8")

    # Check key sections are rendered in HTML
    assert "ProcureAtlas" in content
    assert report.company.name in content
    assert report.request.product_category in content
    assert "Executive Summary" in content
    assert "Product Comparison & Value Scoring Matrix" in content

    # Check top recommendation details
    assert report.top_recommendation.offer.brand in content
    assert "{:,.0f}".format(report.top_recommendation.offer.price) in content

    # Check table structure
    assert "<th>Unit Price</th>" in content
    assert "<th>RAM / Storage</th>" in content
    assert "badge-eligible" in content

    # Cleanup test artifact
    try:
        out_path.unlink()
    except Exception:
        pass
