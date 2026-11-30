"""HTML report rendering engine using Jinja2."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Optional
from jinja2 import Environment, FileSystemLoader

from src.config import REPORTS_DIR, TEMPLATES_DIR
from src.models import ProcurementReport

logger = logging.getLogger(__name__)


def render_html_report(
    report: ProcurementReport,
    output_filename: Optional[str] = None,
) -> Path:
    """Render ProcurementReport Pydantic model to a standalone HTML deliverable."""
    # Ensure reports directory exists
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Initialize Jinja2 environment
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=True,
    )

    template = env.get_template("procurement_report.html")
    html_content = template.render(report=report)

    # Generate filename if not provided
    if not output_filename:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        safe_company = report.company.name.lower().replace(" ", "_")
        safe_category = report.request.product_category.lower().replace(" ", "_")
        output_filename = f"procurement_report_{safe_company}_{safe_category}_{timestamp}.html"

    target_path = REPORTS_DIR / output_filename
    target_path.write_text(html_content, encoding="utf-8")
    logger.info("Procurement report successfully written to %s", target_path)

    return target_path
