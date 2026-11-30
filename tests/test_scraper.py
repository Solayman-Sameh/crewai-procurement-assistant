"""Unit tests for product scraper tool."""

import json
from src.tools.scraper import (
    ProductScraperTool,
    scrape_product_page,
    extract_specs_from_text,
    extract_brand_and_model,
)


def test_extract_specs_from_text():
    sample = "Dell Vostro 3520 Intel Core i5 16GB RAM 512GB SSD NVMe FHD"
    specs = extract_specs_from_text(sample)
    assert specs.get("ram_gb") == 16
    assert specs.get("storage_gb") == 512
    assert specs.get("storage_type") == "SSD"


def test_extract_brand_and_model():
    brand, model = extract_brand_and_model("Lenovo ThinkPad E15 Gen 4 15.6 Inch Laptop")
    assert brand == "Lenovo"
    assert "ThinkPad" in model


def test_scrape_product_page_mock():
    offer = scrape_product_page("P001", "https://btech.com/lenovo-thinkpad.html", force_mock=True)
    assert offer.candidate_id == "P001"
    assert offer.brand == "Lenovo"
    assert offer.price == 31500.0
    assert offer.specifications.get("ram_gb") == 16
    assert offer.availability == "in_stock"


def test_scrape_product_page_graceful_failure():
    # Attempt invalid URL; must not raise exception, but return availability='unknown'
    offer = scrape_product_page("P999", "https://invalid-non-existent-domain-12345.com/item")
    assert offer.candidate_id == "P999"
    assert offer.availability == "unknown"
    assert offer.price is None


def test_product_scraper_tool_run():
    tool = ProductScraperTool()
    raw_output = tool._run(candidate_id="P002", url="https://2b.com.eg/dell-vostro-3520.html")
    data = json.loads(raw_output)
    assert data["candidate_id"] == "P002"
    assert data["brand"] == "Dell"
    assert data["price"] == 28499.0
