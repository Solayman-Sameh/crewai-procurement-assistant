"""Unit tests for Gradio application interface."""

from src.app import create_app, run_procurement_workflow


def test_create_app_structure():
    """Verify that the Gradio app builds with expected blocks and components."""
    demo = create_app()
    assert demo is not None
    # Verify title
    assert "ProcureAtlas" in demo.title


def test_run_procurement_workflow_offline():
    """Verify that the workflow handler executed through the app produces all outputs."""
    status, summary, html_preview, file_path = run_procurement_workflow(
        category="Laptop",
        intended_use="Software development",
        quantity=5,
        max_budget=35000,
        currency="EGP",
        mandatory_ram=16,
        mandatory_storage=512,
        storage_type="SSD",
        preferred_ram=32,
        preferred_storage=1024,
        offline_mode=True,
    )

    assert "Research Phase" in status
    assert "Deterministic Ranking" in status
    assert "Top Recommendation" in summary
    assert "Dell Vostro" in summary or "ThinkPad" in summary
    assert "<iframe" in html_preview or "<!DOCTYPE html>" in html_preview
    assert file_path is not None
    assert file_path.endswith(".html")
