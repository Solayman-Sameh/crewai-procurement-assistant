"""Unit tests for Step 1: models and config."""

import json
from pathlib import Path
import pytest
from src.models import (
    CompanyContext,
    ProcurementRequest,
    ProductCandidate,
    ProductCandidateList,
    ProductOffer,
    ProductOfferList,
    ProductComparison,
    ProcurementReport,
    ResearchOverview,
)
from src.config import (
    PROJECT_ROOT,
    CONFIG_DIR,
    get_company_context,
    get_procurement_request,
    get_app_config,
)


def test_company_context_loading():
    """Verify loading real company.yaml matching Vertex Technologies."""
    company = get_company_context()
    assert company.name == "Vertex Technologies"
    assert company.currency == "EGP"
    assert company.ranking.price_weight == 0.45
    assert company.ranking.specification_weight == 0.55


def test_procurement_request_loading():
    """Verify loading real example_request.json."""
    req = get_procurement_request()
    assert req.product_category == "Laptop"
    assert req.quantity == 5
    assert req.max_unit_price == 35000.0
    assert req.mandatory.get("ram_gb") == 16
    assert req.mandatory.get("storage_gb") == 512
    assert req.preferred.get("ram_gb") == 32


def test_models_instantiation_and_validation():
    """Verify Candidate, Offer, Comparison and Report schemas."""
    candidate = ProductCandidate(
        id="P001",
        product_name="Dell Vostro 3520 Laptop",
        retailer="B.TECH",
        url="https://btech.com/dell-vostro-3520",
        snippet="Dell Core i5 16GB 512GB SSD",
    )
    assert candidate.id == "P001"
    cand_list = ProductCandidateList(candidates=[candidate])
    assert len(cand_list.candidates) == 1

    offer = ProductOffer(
        candidate_id="P001",
        brand="Dell",
        model="Vostro 3520",
        price=28500.0,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
        availability="in_stock",
        source_url="https://btech.com/dell-vostro-3520",
    )
    assert offer.price == 28500.0

    comp = ProductComparison(
        offer=offer,
        eligible=True,
        price_score=100.0,
        spec_score=90.0,
        value_score=94.5,
        estimated_total_cost=offer.price * 5,
    )
    assert comp.value_score == 94.5
    assert comp.estimated_total_cost == 142500.0

    company = get_company_context()
    req = get_procurement_request()
    report = ProcurementReport(
        request=req,
        company=company,
        research_overview=ResearchOverview(
            listings_found=1,
            retailers_investigated=1,
            offers_verified=1,
            eligible_count=1,
        ),
        shortlisted_products=[comp],
        all_evaluated_products=[comp],
        top_recommendation=comp,
        executive_summary="Dell Vostro 3520 offers the best overall value.",
    )
    assert report.top_recommendation.offer.brand == "Dell"
    assert report.research_overview.eligible_count == 1
