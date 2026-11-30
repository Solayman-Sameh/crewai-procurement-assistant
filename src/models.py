"""Pydantic v2 data models for ProcureAtlas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from pydantic import BaseModel, Field, HttpUrl


class RankingWeights(BaseModel):
    """Configurable weights for deterministic scoring."""
    price_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    specification_weight: float = Field(default=0.55, ge=0.0, le=1.0)


class CompanyContext(BaseModel):
    """Company profile and procurement context."""
    name: str
    industry: str
    department: str
    location: str
    market: str = "Egypt"
    currency: str = "EGP"
    condition: str = "new"
    ranking: RankingWeights = Field(default_factory=RankingWeights)


class ProcurementRequest(BaseModel):
    """User procurement requirements and constraints."""
    product_category: str
    intended_use: str
    quantity: int = Field(default=1, gt=0)
    max_unit_price: float = Field(gt=0)
    currency: str = "EGP"
    market: str = "Egypt"
    condition: str = "new"
    mandatory: dict[str, Any] = Field(default_factory=dict)
    preferred: dict[str, Any] = Field(default_factory=dict)


class ProductCandidate(BaseModel):
    """Discovered candidate listing from web search."""
    id: str
    product_name: str
    retailer: str
    url: str
    snippet: Optional[str] = ""


class ProductCandidateList(BaseModel):
    """Collection of candidate listings output by research agent."""
    candidates: list[ProductCandidate] = Field(default_factory=list)


class ProductOffer(BaseModel):
    """Extracted and validated product data from a retailer page."""
    candidate_id: str
    brand: str = "Unknown"
    model: str = "Unknown"
    price: Optional[float] = None
    currency: str = "EGP"
    specifications: dict[str, Any] = Field(default_factory=dict)
    availability: str = "unknown"  # in_stock, out_of_stock, unknown
    source_url: str
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProductOfferList(BaseModel):
    """Collection of extracted product offers."""
    offers: list[ProductOffer] = Field(default_factory=list)


class ProductComparison(BaseModel):
    """Evaluation, scoring, and eligibility of a product offer."""
    offer: ProductOffer
    eligible: bool = True
    disqualification_reason: Optional[str] = None
    price_score: Optional[float] = None
    spec_score: Optional[float] = None
    value_score: Optional[float] = None
    estimated_total_cost: Optional[float] = None
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    notes: Optional[str] = ""


class ResearchOverview(BaseModel):
    """Overview statistics for the procurement research phase."""
    listings_found: int = 0
    retailers_investigated: int = 0
    offers_verified: int = 0
    eligible_count: int = 0


class ProcurementReport(BaseModel):
    """Final structured report ready for presentation and rendering."""
    request: ProcurementRequest
    company: CompanyContext
    research_overview: ResearchOverview
    shortlisted_products: list[ProductComparison] = Field(default_factory=list)
    all_evaluated_products: list[ProductComparison] = Field(default_factory=list)
    top_recommendation: Optional[ProductComparison] = None
    alternative_recommendation: Optional[ProductComparison] = None
    cheapest_eligible: Optional[ProductComparison] = None
    executive_summary: str = ""
    analysis_narrative: str = ""
    limitations: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
