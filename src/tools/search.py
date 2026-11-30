"""Search tool integration using Tavily Search API with offline fallback."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Optional, Type
from urllib.parse import urlparse

from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from tavily import TavilyClient

from src.config import load_env
from src.models import ProductCandidate

logger = logging.getLogger(__name__)

# Egyptian and global retailer domain mapping
RETAILER_MAPPINGS = {
    "btech.com": "B.TECH Egypt",
    "2b.com.eg": "2B Egypt",
    "amazon.eg": "Amazon Egypt",
    "jumia.com.eg": "Jumia Egypt",
    "egyptlaptop.com": "EgyptLaptop",
    "elbadrgroupeg.store": "ElBadr Group",
    "raya-shop.com": "RayaShop",
    "compumarts.com": "CompuMarts",
    "technologyvalley.com.eg": "Technology Valley",
    "sharafdg.com": "Sharaf DG",
}


def extract_retailer_name(url: str) -> str:
    """Extract a friendly retailer name from a URL domain."""
    try:
        domain = urlparse(url).netloc.lower()
        # Remove www.
        if domain.startswith("www."):
            domain = domain[4:]
        for key, name in RETAILER_MAPPINGS.items():
            if key in domain:
                return name
        parts = domain.split(".")
        return parts[0].capitalize() if parts else "Unknown Retailer"
    except Exception:
        return "Unknown Retailer"


def _get_offline_mock_candidates(query: str, market: str = "Egypt") -> list[ProductCandidate]:
    """Provide realistic mock candidates when Tavily key is absent or offline mode is requested."""
    return [
        ProductCandidate(
            id="P001",
            product_name="Lenovo ThinkPad E15 Gen 4 (Core i5, 16GB RAM, 512GB SSD)",
            retailer="B.TECH Egypt",
            url="https://btech.com/en/lenovo-thinkpad-e15-gen-4-intel-core-i5-16gb-ram-512gb-ssd.html",
            snippet="Lenovo ThinkPad E15 Gen 4 Intel Core i5-1235U, 16GB RAM, 512GB SSD, 15.6 FHD, DOS - Black. EGP 31,500.",
        ),
        ProductCandidate(
            id="P002",
            product_name="Dell Vostro 3520 Laptop (12th Gen Intel Core i5, 16GB RAM, 512GB SSD)",
            retailer="2B Egypt",
            url="https://2b.com.eg/en/dell-vostro-3520-intel-core-i5-1235u-16gb-ram-512gb-ssd.html",
            snippet="Dell Vostro 3520 - 15.6 Inch FHD 120Hz, Intel Core i5-1235U, 16GB DDR4, 512GB NVMe SSD, Intel Iris Xe Graphics. EGP 28,499.",
        ),
        ProductCandidate(
            id="P003",
            product_name="HP ProBook 450 G9 (Intel Core i5-1235U, 16GB RAM, 512GB SSD)",
            retailer="Amazon Egypt",
            url="https://www.amazon.eg/dp/B0BPMM7K4L",
            snippet="HP ProBook 450 G9 Laptop 15.6 FHD, Intel Core i5 12th Gen, 16GB RAM, 512GB SSD PCIe NVMe, FreeDOS, Pike Silver. EGP 32,900.",
        ),
        ProductCandidate(
            id="P004",
            product_name="Acer Aspire 5 A515 (Intel Core i5-1235U, 8GB RAM, 512GB SSD)",
            retailer="RayaShop",
            url="https://www.raya-shop.com/acer-aspire-5-a515-intel-core-i5-8gb-512gb.html",
            snippet="Acer Aspire 5 A515-57 - Core i5 1235U, 8GB RAM, 512GB SSD, 15.6 FHD, Intel Iris Xe Graphics, DOS. EGP 22,000.",
        ),
        ProductCandidate(
            id="P005",
            product_name="ASUS ExpertBook B1 B1502 (Intel Core i7-1255U, 16GB RAM, 1TB SSD)",
            retailer="EgyptLaptop",
            url="https://egyptlaptop.com/asus-expertbook-b1502-i7-16gb-1tb.html",
            snippet="ASUS ExpertBook B1 B1502CBA-EJ0476, Intel Core i7-1255U, 16GB RAM, 1TB SSD, 15.6 FHD, Star Black. EGP 38,500.",
        ),
    ]


def search_product_candidates(
    query: str,
    market: str = "Egypt",
    max_results: int = 6,
    force_offline: bool = False,
) -> list[ProductCandidate]:
    """Execute Tavily search or fallback to offline fixture candidates."""
    load_env()
    api_key = os.getenv("TAVILY_API_KEY", "").strip()

    if force_offline or not api_key:
        logger.info("Tavily API key not found or force_offline=True; using mock candidates.")
        return _get_offline_mock_candidates(query, market)[:max_results]

    try:
        client = TavilyClient(api_key=api_key)
        # Refine query with market if not present
        full_query = query if market.lower() in query.lower() else f"{query} in {market}"
        response = client.search(
            query=full_query,
            search_depth="basic",
            max_results=max_results,
        )
        raw_results = response.get("results", [])
        candidates = []
        for i, res in enumerate(raw_results, 1):
            url = res.get("url", "")
            retailer = extract_retailer_name(url)
            candidate = ProductCandidate(
                id=f"P{i:03d}",
                product_name=res.get("title", f"Candidate {i}"),
                retailer=retailer,
                url=url,
                snippet=res.get("content", ""),
            )
            candidates.append(candidate)
        return candidates if candidates else _get_offline_mock_candidates(query, market)[:max_results]
    except Exception as e:
        logger.warning("Tavily search failed: %s. Falling back to mock candidates.", e)
        return _get_offline_mock_candidates(query, market)[:max_results]


class SearchInput(BaseModel):
    """Input schema for Tavily search tool."""
    query: str = Field(..., description="Product search query, e.g. 'Laptop Intel Core i5 16GB RAM Egypt'")


class TavilySearchTool(BaseTool):
    """CrewAI tool for discovering product listings across retailers."""
    name: str = "tavily_search_tool"
    description: str = (
        "Search online retailers for candidate products. "
        "Input should be a targeted search query string including specs and market."
    )
    args_schema: Type[BaseModel] = SearchInput

    def _run(self, query: str) -> str:
        candidates = search_product_candidates(query)
        candidate_dicts = [c.model_dump() for c in candidates]
        return json.dumps({"candidates": candidate_dicts}, indent=2)
