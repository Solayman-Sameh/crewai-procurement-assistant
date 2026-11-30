"""Unit tests for search tool."""

import json
from src.tools.search import (
    TavilySearchTool,
    search_product_candidates,
    extract_retailer_name,
)


def test_extract_retailer_name():
    assert extract_retailer_name("https://btech.com/en/laptop.html") == "B.TECH Egypt"
    assert extract_retailer_name("https://www.amazon.eg/dp/B0BPMM7K4L") == "Amazon Egypt"
    assert extract_retailer_name("https://2b.com.eg/dell-vostro.html") == "2B Egypt"
    assert extract_retailer_name("https://example.com/product") == "Example"


def test_search_product_candidates_mock():
    candidates = search_product_candidates("laptop 16GB RAM", force_offline=True)
    assert len(candidates) >= 3
    assert candidates[0].id == "P001"
    assert "ThinkPad" in candidates[0].product_name
    assert candidates[0].retailer == "B.TECH Egypt"


def test_tavily_search_tool_run():
    tool = TavilySearchTool()
    raw_output = tool._run(query="Laptops Egypt")
    data = json.loads(raw_output)
    assert "candidates" in data
    assert len(data["candidates"]) > 0
    first = data["candidates"][0]
    assert "id" in first
    assert "url" in first
