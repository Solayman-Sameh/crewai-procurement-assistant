"""Validation, normalization, and deduplication module for product offers."""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from src.models import ProcurementRequest, ProductOffer

logger = logging.getLogger(__name__)


def normalize_specs(raw_specs: dict[str, Any]) -> dict[str, Any]:
    """Standardize specifications dictionary to common units and keys."""
    normalized: dict[str, Any] = {}

    for k, v in raw_specs.items():
        key = k.lower().strip()
        val_str = str(v).strip()

        # RAM normalization
        if "ram" in key or "memory" in key:
            match = re.search(r"(\d+)", val_str)
            if match:
                normalized["ram_gb"] = int(match.group(1))
            continue

        # Storage normalization
        if "storage" in key or "ssd" in key or "hdd" in key:
            match = re.search(r"(\d+)", val_str)
            if match:
                gb_val = int(match.group(1))
                if "tb" in val_str.lower():
                    gb_val *= 1024
                normalized["storage_gb"] = gb_val
                normalized["storage_type"] = (
                    "SSD" if "ssd" in val_str.lower() or "nvme" in val_str.lower() else "HDD"
                )
            continue

        # Keep other attributes
        normalized[key] = v

    # Fallbacks from existing keys if present
    if "ram_gb" in raw_specs:
        normalized["ram_gb"] = int(raw_specs["ram_gb"])
    if "storage_gb" in raw_specs:
        normalized["storage_gb"] = int(raw_specs["storage_gb"])
    if "storage_type" in raw_specs:
        normalized["storage_type"] = str(raw_specs["storage_type"]).upper()

    return normalized


def normalize_offer(offer: ProductOffer) -> ProductOffer:
    """Clean and normalize a ProductOffer instance."""
    clean_specs = normalize_specs(offer.specifications)

    # Clean availability
    avail = offer.availability.lower().strip()
    if any(s in avail for s in ["in_stock", "in stock", "available", "متوفر"]):
        clean_avail = "in_stock"
    elif any(s in avail for s in ["out_of_stock", "out of stock", "unavailable", "غير متوفر"]):
        clean_avail = "out_of_stock"
    else:
        clean_avail = "unknown"

    # Clean currency
    currency = offer.currency.upper().strip() if offer.currency else "EGP"
    if currency in ["LE", "L.E.", "E£", "ج.م"]:
        currency = "EGP"

    return ProductOffer(
        candidate_id=offer.candidate_id,
        brand=offer.brand.strip(),
        model=offer.model.strip(),
        price=offer.price,
        currency=currency,
        specifications=clean_specs,
        availability=clean_avail,
        source_url=offer.source_url.strip(),
        retrieved_at=offer.retrieved_at,
    )


def deduplicate_offers(offers: list[ProductOffer]) -> list[ProductOffer]:
    """Remove redundant offers based on URL and product signature."""
    seen_urls: set[str] = set()
    seen_signatures: set[str] = set()
    unique_offers: list[ProductOffer] = []

    for raw in offers:
        offer = normalize_offer(raw)
        # Check URL uniqueness
        clean_url = offer.source_url.split("?")[0].rstrip("/").lower()
        if clean_url in seen_urls:
            continue
        seen_urls.add(clean_url)

        # Signature: Brand + Model prefix + RAM + Storage
        ram = offer.specifications.get("ram_gb", "unk")
        storage = offer.specifications.get("storage_gb", "unk")
        sig = f"{offer.brand.lower()}_{offer.model.lower()[:20]}_{ram}_{storage}_{offer.price}"
        if sig in seen_signatures:
            continue
        seen_signatures.add(sig)

        unique_offers.append(offer)

    return unique_offers


def check_eligibility(
    offer: ProductOffer,
    request: ProcurementRequest,
) -> tuple[bool, Optional[str]]:
    """Determine whether an offer satisfies all mandatory requirements."""
    # 1. Price verification
    if offer.price is None or offer.price <= 0:
        return False, "Price could not be verified or is missing from listing"

    # 2. Maximum unit budget check
    if offer.price > request.max_unit_price:
        return (
            False,
            f"Price ({offer.price:,.0f} {offer.currency}) exceeds maximum unit budget of {request.max_unit_price:,.0f} {request.currency}",
        )

    # 3. Currency check
    if offer.currency != request.currency:
        return (
            False,
            f"Currency mismatch ({offer.currency} vs expected {request.currency})",
        )

    # 4. Availability check
    if offer.availability == "out_of_stock":
        return False, "Product is currently marked as out of stock"

    # 5. Mandatory specs
    mandatory = request.mandatory
    specs = offer.specifications

    # RAM requirement
    req_ram = mandatory.get("ram_gb")
    if req_ram:
        offer_ram = specs.get("ram_gb")
        if offer_ram is None:
            return False, f"Mandatory RAM ({req_ram} GB) could not be verified in specifications"
        if offer_ram < req_ram:
            return False, f"Insufficient RAM ({offer_ram} GB < {req_ram} GB mandatory)"

    # Storage requirement
    req_storage = mandatory.get("storage_gb")
    if req_storage:
        offer_storage = specs.get("storage_gb")
        if offer_storage is None:
            return False, f"Mandatory storage ({req_storage} GB) could not be verified"
        if offer_storage < req_storage:
            return False, f"Insufficient storage ({offer_storage} GB < {req_storage} GB mandatory)"

    # Storage type (e.g. SSD)
    req_storage_type = mandatory.get("storage_type")
    if req_storage_type:
        offer_storage_type = specs.get("storage_type", "").upper()
        if offer_storage_type and req_storage_type.upper() not in offer_storage_type:
            return False, f"Storage type is {offer_storage_type}, requires {req_storage_type}"

    return True, None
