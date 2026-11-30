"""Deterministic comparison and value ranking engine for ProcureAtlas."""

from __future__ import annotations

import logging
from typing import Any, Optional

from src.models import (
    CompanyContext,
    ProcurementRequest,
    ProductComparison,
    ProductOffer,
)
from src.validation import check_eligibility, normalize_offer

logger = logging.getLogger(__name__)


def calculate_price_score(price: float, min_eligible_price: float) -> float:
    """Compute price score relative to lowest eligible offer (100 = lowest price)."""
    if price <= 0:
        return 0.0
    score = (min_eligible_price / price) * 100.0
    return round(min(max(score, 0.0), 100.0), 1)


def calculate_spec_score(
    specs: dict[str, Any],
    request: ProcurementRequest,
) -> float:
    """Compute specification suitability score (70 base for mandatory, +30 for preferred)."""
    # Base score for fulfilling all mandatory specifications
    score = 70.0

    mandatory = request.mandatory
    preferred = request.preferred

    # Bonus for exceeding mandatory RAM / meeting preferred RAM
    pref_ram = preferred.get("ram_gb")
    mand_ram = mandatory.get("ram_gb", 0)
    offer_ram = specs.get("ram_gb", 0)

    if pref_ram and offer_ram >= pref_ram:
        score += 15.0
    elif mand_ram and offer_ram > mand_ram:
        score += 8.0

    # Bonus for exceeding mandatory Storage / meeting preferred Storage
    pref_storage = preferred.get("storage_gb")
    mand_storage = mandatory.get("storage_gb", 0)
    offer_storage = specs.get("storage_gb", 0)

    if pref_storage and offer_storage >= pref_storage:
        score += 15.0
    elif mand_storage and offer_storage > mand_storage:
        score += 8.0

    return round(min(score, 100.0), 1)


def evaluate_strengths_and_weaknesses(
    offer: ProductOffer,
    request: ProcurementRequest,
    is_eligible: bool,
    price_score: Optional[float],
) -> tuple[list[str], list[str]]:
    """Generate factual, evidence-based strengths and trade-offs."""
    strengths: list[str] = []
    weaknesses: list[str] = []

    specs = offer.specifications
    ram = specs.get("ram_gb")
    storage = specs.get("storage_gb")
    storage_type = specs.get("storage_type", "SSD")

    if is_eligible and offer.price is not None:
        savings = request.max_unit_price - offer.price
        savings_pct = (savings / request.max_unit_price) * 100.0
        if savings > 0:
            strengths.append(f"Price is {savings_pct:.1f}% below maximum budget limit ({savings:,.0f} EGP savings/unit)")
        else:
            weaknesses.append("Priced exactly at the budget ceiling")

        if ram and ram >= request.mandatory.get("ram_gb", 0):
            strengths.append(f"Satisfies mandatory RAM ({ram} GB)")
        if storage and storage >= request.mandatory.get("storage_gb", 0):
            strengths.append(f"Satisfies mandatory {storage_type} storage ({storage} GB)")

        if ram and ram >= request.preferred.get("ram_gb", 999):
            strengths.append(f"Matches preferred RAM specification ({ram} GB)")
        if storage and storage >= request.preferred.get("storage_gb", 999):
            strengths.append(f"Matches preferred storage capacity ({storage} GB)")

        if price_score and price_score < 80.0:
            weaknesses.append("Higher unit price relative to alternative eligible options")
    else:
        weaknesses.append("Does not meet procurement eligibility criteria")

    return strengths, weaknesses


def rank_products(
    offers: list[ProductOffer],
    request: ProcurementRequest,
    company: CompanyContext,
) -> list[ProductComparison]:
    """Execute deterministic evaluation and ranking on verified offers."""
    normalized_offers = [normalize_offer(o) for o in offers]

    # Step 1: Check eligibility for all offers
    pre_evals: list[tuple[ProductOffer, bool, Optional[str]]] = []
    for offer in normalized_offers:
        eligible, reason = check_eligibility(offer, request)
        pre_evals.append((offer, eligible, reason))

    # Step 2: Find lowest eligible price
    eligible_prices = [
        offer.price for offer, eligible, _ in pre_evals if eligible and offer.price is not None
    ]
    min_price = min(eligible_prices) if eligible_prices else 0.0

    w_price = company.ranking.price_weight
    w_spec = company.ranking.specification_weight

    comparisons: list[ProductComparison] = []

    for offer, eligible, reason in pre_evals:
        if eligible and offer.price is not None and min_price > 0:
            p_score = calculate_price_score(offer.price, min_price)
            s_score = calculate_spec_score(offer.specifications, request)
            v_score = round(w_price * p_score + w_spec * s_score, 1)
            total_cost = round(offer.price * request.quantity, 2)
            strengths, weaknesses = evaluate_strengths_and_weaknesses(
                offer, request, True, p_score
            )
            comp = ProductComparison(
                offer=offer,
                eligible=True,
                price_score=p_score,
                spec_score=s_score,
                value_score=v_score,
                estimated_total_cost=total_cost,
                strengths=strengths,
                weaknesses=weaknesses,
                notes=f"Value score {v_score}/100 (Price: {p_score}, Specs: {s_score})",
            )
        else:
            _, weaknesses = evaluate_strengths_and_weaknesses(
                offer, request, False, None
            )
            if reason:
                weaknesses.insert(0, reason)
            comp = ProductComparison(
                offer=offer,
                eligible=False,
                disqualification_reason=reason,
                price_score=None,
                spec_score=None,
                value_score=None,
                estimated_total_cost=(
                    round(offer.price * request.quantity, 2) if offer.price else None
                ),
                strengths=[],
                weaknesses=weaknesses,
                notes=f"Disqualified: {reason}",
            )
        comparisons.append(comp)

    # Step 3: Sort by eligible first, then value_score descending, then price ascending
    def sort_key(c: ProductComparison):
        return (
            1 if c.eligible else 0,
            c.value_score if c.value_score is not None else -1.0,
            -(c.offer.price or 9999999.0),
        )

    comparisons.sort(key=sort_key, reverse=True)
    return comparisons
