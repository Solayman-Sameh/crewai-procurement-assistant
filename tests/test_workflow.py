"""End-to-End integration test for the entire ProcureAtlas workflow."""

import json
from pathlib import Path
from src.config import get_company_context, get_procurement_request
from src.crew import ProcureAtlasCrew
from src.models import (
    ProductCandidate,
    ProductOffer,
    ProcurementReport,
)
from src.ranking import rank_products
from src.report import render_html_report
from src.validation import deduplicate_offers


def test_full_workflow_with_fixtures():
    """Verify the complete 5-stage procurement pipeline end-to-end using fixtures."""
    fixtures_dir = Path(__file__).parent / "fixtures"

    # Stage 1: Load candidates
    with open(fixtures_dir / "candidates.json", "r", encoding="utf-8") as f:
        cand_data = json.load(f)
    candidates = [ProductCandidate(**c) for c in cand_data]
    assert len(candidates) == 5

    # Stage 2: Load offers
    with open(fixtures_dir / "offers.json", "r", encoding="utf-8") as f:
        offer_data = json.load(f)
    offers = [ProductOffer(**o) for o in offer_data]
    assert len(offers) == 5

    # Stage 3: Normalization & Deduplication
    unique_offers = deduplicate_offers(offers)
    assert len(unique_offers) == 5

    # Stage 4: Deterministic Ranking
    company = get_company_context()
    request = get_procurement_request()
    ranked = rank_products(unique_offers, request, company)

    # 3 eligible (Dell, Lenovo, HP), 2 disqualified (ASUS over budget, Acer low RAM)
    eligible = [p for p in ranked if p.eligible]
    disqualified = [p for p in ranked if not p.eligible]

    assert len(eligible) == 3
    assert len(disqualified) == 2

    # Verify winning product is Dell Vostro 3520 (lowest price among identical specs)
    winner = eligible[0]
    assert winner.offer.brand == "Dell"
    assert winner.offer.price == 28499.0
    assert winner.price_score == 100.0

    # Verify disqualified reasons
    asus = next(p for p in disqualified if p.offer.brand == "ASUS")
    acer = next(p for p in disqualified if p.offer.brand == "Acer")
    assert "budget" in asus.disqualification_reason.lower()
    assert "ram" in acer.disqualification_reason.lower()

    # Stage 5: Execution via ProcureAtlasCrew and Report Rendering
    crew = ProcureAtlasCrew(request=request, company=company)
    report = crew.run(force_offline=True)

    assert isinstance(report, ProcurementReport)
    assert report.top_recommendation.offer.brand == "Dell"
    assert report.research_overview.eligible_count == 3

    # Stage 6: HTML Deliverable Rendering
    out_file = render_html_report(report, output_filename="e2e_verified_report.html")
    assert out_file.exists()
    html_text = out_file.read_text(encoding="utf-8")

    assert "Dell Vostro 3520" in html_text
    assert "28,499" in html_text
    assert "Primary Recommendation" in html_text
    assert "ProcureAtlas" in html_text

    # Cleanup
    try:
        out_file.unlink()
    except Exception:
        pass
