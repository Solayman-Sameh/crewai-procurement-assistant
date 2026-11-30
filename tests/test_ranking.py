"""Unit tests for deterministic ranking and scoring engine."""

from src.config import get_company_context, get_procurement_request
from src.models import ProductOffer
from src.ranking import (
    calculate_price_score,
    calculate_spec_score,
    rank_products,
)


def test_calculate_price_score():
    # Lowest eligible price is 25000
    min_p = 25000.0
    # Lowest price gets 100
    assert calculate_price_score(25000.0, min_p) == 100.0
    # Higher price gets inversely proportional score: (25000 / 30000) * 100 = 83.3
    assert calculate_price_score(30000.0, min_p) == 83.3
    # Double the price gets 50
    assert calculate_price_score(50000.0, min_p) == 50.0


def test_calculate_spec_score():
    req = get_procurement_request()  # mandatory: 16GB, 512GB; preferred: 32GB, 1024GB
    # Base mandatory specs
    base_specs = {"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"}
    assert calculate_spec_score(base_specs, req) == 70.0

    # Preferred RAM bonus (+15)
    pref_ram_specs = {"ram_gb": 32, "storage_gb": 512, "storage_type": "SSD"}
    assert calculate_spec_score(pref_ram_specs, req) == 85.0

    # Preferred RAM (+15) and Preferred Storage (+15) = 100.0
    top_specs = {"ram_gb": 32, "storage_gb": 1024, "storage_type": "SSD"}
    assert calculate_spec_score(top_specs, req) == 100.0


def test_rank_products_ordering():
    company = get_company_context()  # price: 0.45, spec: 0.55
    req = get_procurement_request()  # max: 35000, 16GB, 512GB

    offers = [
        # Eligible: Dell 28,499 EGP, 16GB, 512GB
        ProductOffer(
            candidate_id="P001",
            brand="Dell",
            model="Vostro 3520",
            price=28499.0,
            currency="EGP",
            specifications={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
            availability="in_stock",
            source_url="https://2b.com.eg/dell",
        ),
        # Eligible: Lenovo 31,500 EGP, 16GB, 512GB
        ProductOffer(
            candidate_id="P002",
            brand="Lenovo",
            model="ThinkPad E15",
            price=31500.0,
            currency="EGP",
            specifications={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
            availability="in_stock",
            source_url="https://btech.com/lenovo",
        ),
        # Disqualified: Over budget 38,500 EGP
        ProductOffer(
            candidate_id="P003",
            brand="ASUS",
            model="ExpertBook",
            price=38500.0,
            currency="EGP",
            specifications={"ram_gb": 16, "storage_gb": 1024, "storage_type": "SSD"},
            availability="in_stock",
            source_url="https://store.com/asus",
        ),
        # Disqualified: Insufficient RAM (8GB)
        ProductOffer(
            candidate_id="P004",
            brand="Acer",
            model="Aspire 5",
            price=22000.0,
            currency="EGP",
            specifications={"ram_gb": 8, "storage_gb": 512, "storage_type": "SSD"},
            availability="in_stock",
            source_url="https://store.com/acer",
        ),
    ]

    ranked = rank_products(offers, req, company)
    assert len(ranked) == 4

    # Top product must be eligible and Dell (cheapest among identical specs)
    top = ranked[0]
    assert top.eligible is True
    assert top.offer.brand == "Dell"
    assert top.price_score == 100.0
    assert top.value_score > ranked[1].value_score

    # Second product must be Lenovo (eligible, higher price)
    second = ranked[1]
    assert second.eligible is True
    assert second.offer.brand == "Lenovo"

    # Ineligible products must be placed at the end with reason
    assert ranked[2].eligible is False
    assert ranked[3].eligible is False
    disqualifications = [ranked[2].disqualification_reason, ranked[3].disqualification_reason]
    assert any("budget" in d for d in disqualifications)
    assert any("RAM" in d for d in disqualifications)
