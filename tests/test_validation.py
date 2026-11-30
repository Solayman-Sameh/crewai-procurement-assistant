"""Unit tests for validation and normalization module."""

from src.models import ProcurementRequest, ProductOffer
from src.validation import (
    check_eligibility,
    deduplicate_offers,
    normalize_offer,
    normalize_specs,
)


def test_normalize_specs():
    raw = {
        "ram": "16GB DDR4",
        "storage": "512GB NVMe SSD",
    }
    normalized = normalize_specs(raw)
    assert normalized.get("ram_gb") == 16
    assert normalized.get("storage_gb") == 512
    assert normalized.get("storage_type") == "SSD"


def test_normalize_specs_tb():
    raw = {"storage": "1TB SSD"}
    normalized = normalize_specs(raw)
    assert normalized.get("storage_gb") == 1024


def test_deduplicate_offers():
    offer1 = ProductOffer(
        candidate_id="P001",
        brand="Dell",
        model="Vostro 3520",
        price=28000.0,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512},
        availability="in_stock",
        source_url="https://store.com/item1?ref=abc",
    )
    # Duplicate URL with query param
    offer2 = ProductOffer(
        candidate_id="P002",
        brand="Dell",
        model="Vostro 3520",
        price=28000.0,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512},
        availability="in_stock",
        source_url="https://store.com/item1?ref=xyz",
    )
    offer3 = ProductOffer(
        candidate_id="P003",
        brand="HP",
        model="ProBook",
        price=32000.0,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512},
        availability="in_stock",
        source_url="https://store2.com/item2",
    )
    unique = deduplicate_offers([offer1, offer2, offer3])
    assert len(unique) == 2
    assert unique[0].brand == "Dell"
    assert unique[1].brand == "HP"


def test_check_eligibility_scenarios():
    request = ProcurementRequest(
        product_category="Laptop",
        intended_use="Coding",
        quantity=5,
        max_unit_price=35000.0,
        currency="EGP",
        mandatory={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
    )

    # 1. Perfectly compliant offer
    valid_offer = ProductOffer(
        candidate_id="P001",
        brand="Dell",
        model="Vostro",
        price=29000.0,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
        availability="in_stock",
        source_url="https://store.com/dell",
    )
    eligible, reason = check_eligibility(valid_offer, request)
    assert eligible is True
    assert reason is None

    # 2. Over budget offer
    expensive_offer = ProductOffer(
        candidate_id="P002",
        brand="Apple",
        model="MacBook Pro",
        price=55000.0,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
        availability="in_stock",
        source_url="https://store.com/macbook",
    )
    eligible, reason = check_eligibility(expensive_offer, request)
    assert eligible is False
    assert "exceeds maximum unit budget" in reason

    # 3. Under-spec RAM offer (8GB instead of 16GB)
    low_ram_offer = ProductOffer(
        candidate_id="P003",
        brand="Acer",
        model="Aspire",
        price=22000.0,
        currency="EGP",
        specifications={"ram_gb": 8, "storage_gb": 512, "storage_type": "SSD"},
        availability="in_stock",
        source_url="https://store.com/acer",
    )
    eligible, reason = check_eligibility(low_ram_offer, request)
    assert eligible is False
    assert "Insufficient RAM" in reason

    # 4. Out of stock offer
    out_of_stock_offer = ProductOffer(
        candidate_id="P004",
        brand="Lenovo",
        model="ThinkPad",
        price=31000.0,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512, "storage_type": "SSD"},
        availability="out_of_stock",
        source_url="https://store.com/thinkpad",
    )
    eligible, reason = check_eligibility(out_of_stock_offer, request)
    assert eligible is False
    assert "out of stock" in reason

    # 5. Missing price offer
    no_price_offer = ProductOffer(
        candidate_id="P005",
        brand="HP",
        model="Envy",
        price=None,
        currency="EGP",
        specifications={"ram_gb": 16, "storage_gb": 512},
        availability="in_stock",
        source_url="https://store.com/hp",
    )
    eligible, reason = check_eligibility(no_price_offer, request)
    assert eligible is False
    assert "Price could not be verified" in reason
