"""Gradio web application for ProcureAtlas."""

from __future__ import annotations

import html
import inspect
import logging
import os
from pathlib import Path
import sys
from typing import Any, Optional, Tuple

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

# Ensure project root is always in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import gradio as gr

from src.config import get_company_context
from src.crew import ProcureAtlasCrew
from src.models import ProcurementRequest
from src.report import render_html_report

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Guided laptop-only options tailored to Egyptian hardware procurement
LAPTOP_CATEGORIES = [
    "Laptop",
    "Business Laptop",
    "Developer Laptop",
    "Workstation Laptop",
    "Ultrabook",
]

INTENDED_USE_OPTIONS = [
    "Software development",
    "General Office & Admin",
    "Data Science & AI",
    "Design & Creative",
    "Executive & Travel",
]

RAM_CHOICES = [
    ("8 GB", 8),
    ("16 GB", 16),
    ("32 GB", 32),
    ("64 GB", 64),
]

PREFERRED_RAM_CHOICES = [
    ("16 GB", 16),
    ("32 GB", 32),
    ("64 GB", 64),
]

STORAGE_CHOICES = [
    ("256 GB", 256),
    ("512 GB", 512),
    ("1 TB (1024 GB)", 1024),
    ("2 TB (2048 GB)", 2048),
]

PREFERRED_STORAGE_CHOICES = [
    ("512 GB", 512),
    ("1 TB (1024 GB)", 1024),
    ("2 TB (2048 GB)", 2048),
]

STORAGE_TYPE_CHOICES = ["SSD", "HDD"]

# Quick-start presets: populate the form so visitors can tweak before running
PRESET_SCENARIOS = {
    "dev_team": (
        "Laptop",
        "Software development",
        5,
        35000,
        16,
        512,
        "SSD",
        32,
        1024,
    ),
    "office_fleet": (
        "Business Laptop",
        "General Office & Admin",
        10,
        26000,
        8,
        256,
        "SSD",
        16,
        512,
    ),
    "engineering": (
        "Workstation Laptop",
        "Data Science & AI",
        3,
        45000,
        16,
        1024,
        "SSD",
        32,
        1024,
    ),
}

FONT_HEAD = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Google+Sans+Flex:opsz,wght@6..144,400..700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<link href="https://fonts.cdnfonts.com/css/google-sans" rel="stylesheet">
"""

CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Google+Sans+Flex:opsz,wght@6..144,400..700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
@import url('https://fonts.cdnfonts.com/css/google-sans');

:root, body, .gradio-container {
    --font: 'Google Sans Flex', 'Google Sans', 'Product Sans', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    --body-text-font: var(--font);
    font-family: var(--font) !important;
    -webkit-font-smoothing: antialiased;
}

.gradio-container {
    width: 100% !important;
    max-width: 1200px !important;
    margin: 0 auto !important;
}

footer,
button[aria-label="Reset"],
button[title="Reset"] {
    display: none !important;
}

input[type="number"]::-webkit-outer-spin-button,
input[type="number"]::-webkit-inner-spin-button {
    -webkit-appearance: none !important;
    margin: 0 !important;
}
input[type="number"] {
    -moz-appearance: textfield !important;
}

.gradio-container *,
button, input, textarea, select, label, .prose, h1, h2, h3, h4, span, p, li {
    font-family: 'Google Sans Flex', 'Google Sans', 'Product Sans', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
}

.pa-hero {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    color: #ffffff;
    padding: 24px 28px;
    border-radius: 14px;
    margin-bottom: 12px;
}

.pa-hero h1 {
    margin: 0 0 6px 0;
    font-size: 26px;
    font-weight: 700;
    letter-spacing: -0.02em;
    color: #ffffff !important;
    display: flex;
    align-items: center;
    gap: 10px;
}

.pa-hero .pa-badge {
    background: #0d9488;
    color: #ffffff !important;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: 4px 10px;
    border-radius: 999px;
}

.pa-hero p {
    margin: 0;
    font-size: 14px;
    color: #cbd5e1 !important;
}

.pa-preset-label {
    font-size: 13px;
    font-weight: 600;
    color: #475569;
    margin-bottom: 4px;
}

.pa-preset-btn {
    font-size: 13px !important;
    font-weight: 500 !important;
}

.pa-empty-preview {
    padding: 36px 24px;
    text-align: center;
    color: #64748b;
    background: #f8fafc;
    border: 1px dashed #cbd5e1;
    border-radius: 12px;
    font-size: 14px;
}
"""


def _parse_int(value: Any, default: int) -> int:
    """Safely coerce numeric or labeled values (e.g. 16 or '16 GB') to int."""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return int(value)
    digits = "".join(ch for ch in str(value) if ch.isdigit())
    return int(digits) if digits else default


def _apply_preset(preset_key: str) -> Tuple[str, str, int, int, int, int, str, int, int]:
    """Return guided form values for the chosen quick-start scenario."""
    return PRESET_SCENARIOS[preset_key]


def run_procurement_workflow(
    category: str,
    intended_use: str,
    quantity: int,
    max_budget: float,
    currency: str,
    mandatory_ram: int,
    mandatory_storage: int,
    storage_type: str,
    preferred_ram: int,
    preferred_storage: int,
    offline_mode: bool,
) -> Tuple[str, str, str, Optional[str]]:
    """
    Execute the multi-agent procurement process and return:
    (status_log, exec_summary, html_preview_iframe, download_file_path)
    """
    try:
        company = get_company_context()

        mand_ram_val = _parse_int(mandatory_ram, 16)
        mand_storage_val = _parse_int(mandatory_storage, 512)
        pref_ram_val = max(mand_ram_val, _parse_int(preferred_ram, 32))
        pref_storage_val = max(mand_storage_val, _parse_int(preferred_storage, 1024))

        req = ProcurementRequest(
            product_category=(category or "").strip() or "Laptop",
            intended_use=(intended_use or "").strip() or "Software development",
            quantity=max(1, _parse_int(quantity, 5)),
            max_unit_price=float(max_budget),
            currency=(currency or "").strip() or "EGP",
            market="Egypt",
            mandatory={
                "ram_gb": mand_ram_val,
                "storage_gb": mand_storage_val,
                "storage_type": (storage_type or "").strip() or "SSD",
            },
            preferred={
                "ram_gb": pref_ram_val,
                "storage_gb": pref_storage_val,
            },
        )

        logger.info("Starting procurement execution for %s...", req.product_category)
        crew = ProcureAtlasCrew(request=req, company=company)
        report = crew.run(force_offline=bool(offline_mode))

        # Render HTML report
        out_path = render_html_report(report)
        raw_html = out_path.read_text(encoding="utf-8")

        # Wrap in isolated iframe to prevent Gradio CSS bleed
        escaped_html = html.escape(raw_html)
        html_preview = (
            f'<iframe srcdoc="{escaped_html}" '
            f'style="width: 100%; height: 950px; border: 1px solid #cbd5e1; '
            f'border-radius: 12px; box-shadow: 0 4px 16px rgba(0,0,0,0.06); background: #ffffff;"></iframe>'
        )

        if report.top_recommendation:
            top = report.top_recommendation
            summary_text = (
                f"### Top Recommendation: {top.offer.brand} {top.offer.model}\n\n"
                f"**Unit Price:** {top.offer.price:,.0f} {top.offer.currency} | "
                f"**Total ({report.request.quantity} units):** "
                f"{top.estimated_total_cost:,.0f} {top.offer.currency} | "
                f"**Value Score:** {top.value_score} / 100\n\n"
                f"{report.executive_summary}"
            )
        else:
            summary_text = (
                "### No Matching Laptops Found\n\n"
                "None of the evaluated listings met both your budget ceiling and minimum specs. "
                "Try raising the max budget or lowering the minimum RAM/storage."
            )

        status_log = (
            f"✓ Research Phase: Found {report.research_overview.listings_found} retailer listings.\n"
            f"✓ Data Verification: Verified {report.research_overview.offers_verified} product pages.\n"
            f"✓ Normalization: Normalized specs and removed duplicate listings.\n"
            f"✓ Deterministic Ranking: Scored {report.research_overview.eligible_count} eligible laptops.\n"
            f"✓ Report ready: {out_path.name}"
        )

        return status_log, summary_text, html_preview, str(out_path)

    except Exception as e:
        logger.exception("Error in procurement workflow: %s", e)
        error_msg = f"Workflow Error: {str(e)}"
        return (
            error_msg,
            "Something went wrong while running the procurement search.",
            f"<p style='color:#dc2626; padding:16px;'>{html.escape(error_msg)}</p>",
            None,
        )


def _build_theme() -> gr.Theme:
    """Create a clean slate-and-teal theme with Google Sans Flex."""
    return gr.themes.Soft(
        primary_hue="teal",
        secondary_hue="slate",
        neutral_hue="slate",
        font=[
            gr.themes.GoogleFont("Google Sans Flex"),
            gr.themes.GoogleFont("Plus Jakarta Sans"),
        ],
    )


def create_app() -> gr.Blocks:
    """Build the ProcureAtlas Gradio Interface."""
    theme = _build_theme()

    # Pass theme/css/head to gr.Blocks when supported (Gradio 4/5);
    # Gradio 6 accepts them in launch() instead.
    blocks_params = inspect.signature(gr.Blocks.__init__).parameters
    blocks_kwargs: dict[str, Any] = {
        "title": "ProcureAtlas — AI Laptop Procurement Assistant",
    }
    if "theme" in blocks_params:
        blocks_kwargs["theme"] = theme
    if "css" in blocks_params:
        blocks_kwargs["css"] = CUSTOM_CSS
    if "head" in blocks_params:
        blocks_kwargs["head"] = FONT_HEAD

    with gr.Blocks(**blocks_kwargs) as demo:
        gr.HTML(
            """
            <div class="pa-hero">
                <h1>ProcureAtlas <span class="pa-badge">Egypt Market Demo</span></h1>
                <p>Pick a ready-made scenario or adjust the laptop specs below — five AI agents compare Egyptian retailers, check eligibility, and build a downloadable buying report.</p>
            </div>
            """
        )

        with gr.Row(equal_height=False):
            # Left Panel: Guided Requirements Form
            with gr.Column(scale=5):
                gr.Markdown("### 1. Choose a Scenario or Customize")
                gr.HTML('<div class="pa-preset-label">Quick-fill presets (click to populate, then tweak if you like):</div>')
                with gr.Row():
                    preset_dev_btn = gr.Button(
                        "💻 Software Dev Team",
                        variant="secondary",
                        size="sm",
                        elem_classes=["pa-preset-btn"],
                    )
                    preset_office_btn = gr.Button(
                        "💼 Budget Office Fleet",
                        variant="secondary",
                        size="sm",
                        elem_classes=["pa-preset-btn"],
                    )
                    preset_eng_btn = gr.Button(
                        "🚀 Heavy Engineering",
                        variant="secondary",
                        size="sm",
                        elem_classes=["pa-preset-btn"],
                    )

                with gr.Row():
                    category_in = gr.Dropdown(
                        label="Laptop Type",
                        choices=LAPTOP_CATEGORIES,
                        value="Laptop",
                        allow_custom_value=False,
                        scale=2,
                    )
                    intended_use_in = gr.Dropdown(
                        label="Team / Intended Use",
                        choices=INTENDED_USE_OPTIONS,
                        value="Software development",
                        allow_custom_value=False,
                        scale=3,
                    )

                with gr.Row():
                    quantity_in = gr.Slider(
                        label="Quantity (Laptops)",
                        minimum=1,
                        maximum=50,
                        step=1,
                        value=5,
                        scale=2,
                        buttons=[],
                    )
                    max_budget_in = gr.Slider(
                        label="Max Budget per Laptop (EGP)",
                        minimum=15000,
                        maximum=80000,
                        step=1000,
                        value=35000,
                        scale=3,
                        buttons=[],
                    )

                gr.Markdown("#### Minimum Hardware Requirements")
                with gr.Row():
                    mand_ram_in = gr.Dropdown(
                        label="Minimum RAM",
                        choices=RAM_CHOICES,
                        value=16,
                        scale=1,
                    )
                    mand_storage_in = gr.Dropdown(
                        label="Minimum Storage",
                        choices=STORAGE_CHOICES,
                        value=512,
                        scale=1,
                    )
                    storage_type_in = gr.Dropdown(
                        label="Storage Type",
                        choices=STORAGE_TYPE_CHOICES,
                        value="SSD",
                        scale=1,
                    )

                with gr.Accordion("Advanced Options (Nice-to-Have Specs & Data Source)", open=False):
                    with gr.Row():
                        pref_ram_in = gr.Dropdown(
                            label="Preferred RAM (Bonus Score)",
                            choices=PREFERRED_RAM_CHOICES,
                            value=32,
                            scale=1,
                        )
                        pref_storage_in = gr.Dropdown(
                            label="Preferred Storage (Bonus Score)",
                            choices=PREFERRED_STORAGE_CHOICES,
                            value=1024,
                            scale=1,
                        )
                    currency_in = gr.Dropdown(
                        label="Market Currency",
                        choices=["EGP"],
                        value="EGP",
                        interactive=False,
                        info="Locked to Egyptian Pounds (EGP) to match Egyptian retailer listings.",
                    )
                    offline_toggle = gr.Checkbox(
                        label="Use Sample Data (Instant Demo Mode)",
                        value=True,
                        info="Evaluates built-in Egyptian laptop listings immediately. Uncheck to run live web search via Tavily.",
                    )

                submit_btn = gr.Button(
                    "Find Best Laptops",
                    variant="primary",
                    size="lg",
                )

            # Right Panel: Results & Download
            with gr.Column(scale=5):
                gr.Markdown("### 2. Results & Executive Summary")
                status_box = gr.Textbox(
                    label="Progress",
                    lines=5,
                    interactive=False,
                    placeholder="Click 'Find Best Laptops' to run the 5-agent comparison...",
                )
                summary_box = gr.Markdown()
                download_btn = gr.File(
                    label="Download Full Report (.html)",
                    height=100,
                )

        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### 3. Full Report Preview")
                preview_html = gr.HTML(
                    value=(
                        "<div class='pa-empty-preview'>"
                        "Your full comparison report will appear here once the search completes."
                        "</div>"
                    )
                )

        # Wire up preset buttons to fill the guided controls (no auto-run)
        preset_outputs = [
            category_in,
            intended_use_in,
            quantity_in,
            max_budget_in,
            mand_ram_in,
            mand_storage_in,
            storage_type_in,
            pref_ram_in,
            pref_storage_in,
        ]
        preset_dev_btn.click(
            fn=lambda: _apply_preset("dev_team"),
            inputs=[],
            outputs=preset_outputs,
        )
        preset_office_btn.click(
            fn=lambda: _apply_preset("office_fleet"),
            inputs=[],
            outputs=preset_outputs,
        )
        preset_eng_btn.click(
            fn=lambda: _apply_preset("engineering"),
            inputs=[],
            outputs=preset_outputs,
        )

        # Primary run action
        submit_btn.click(
            fn=run_procurement_workflow,
            inputs=[
                category_in,
                intended_use_in,
                quantity_in,
                max_budget_in,
                currency_in,
                mand_ram_in,
                mand_storage_in,
                storage_type_in,
                pref_ram_in,
                pref_storage_in,
                offline_toggle,
            ],
            outputs=[
                status_box,
                summary_box,
                preview_html,
                download_btn,
            ],
        )

    return demo


if __name__ == "__main__":
    app = create_app()
    launch_params = inspect.signature(app.launch).parameters
    launch_kwargs: dict[str, Any] = {
        "server_name": "127.0.0.1",
        "server_port": int(os.getenv("GRADIO_SERVER_PORT", "7860")),
        "share": False,
    }
    if "footer_links" in launch_params:
        launch_kwargs["footer_links"] = []
    if "theme" in launch_params:
        launch_kwargs["theme"] = _build_theme()
    if "css" in launch_params:
        launch_kwargs["css"] = CUSTOM_CSS
    if "head" in launch_params:
        launch_kwargs["head"] = FONT_HEAD

    app.launch(**launch_kwargs)
