"""
Savvytch - Pydantic Schemas (Aligned with new SQL Schema)
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict
from decimal import Decimal


# ── Category ──────────────────────────────────────────────────
class CategoryOut(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


# ── Platform ──────────────────────────────────────────────────
class PlatformOut(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


# ── Canonical Product ─────────────────────────────────────────
class CanonicalProductOut(BaseModel):
    id: int
    name: str
    model_config = ConfigDict(from_attributes=True)


# ── Product Variant ───────────────────────────────────────────
class ProductVariantOut(BaseModel):
    id: int
    variant_name: str
    extra_price: Decimal
    model_config = ConfigDict(from_attributes=True)


# ── Price ─────────────────────────────────────────────────────
class PriceOut(BaseModel):
    id: int
    platform: PlatformOut
    price: Decimal
    delivery_charge: Decimal
    total_price: Decimal
    rating: Optional[Decimal] = None
    discount_percent: Optional[int] = None
    in_stock: bool = True
    product_url: Optional[str] = None
    last_updated: datetime

    model_config = ConfigDict(from_attributes=True)


# ── Product ───────────────────────────────────────────────────
class ProductOut(BaseModel):
    id: int
    name: str
    brand: Optional[str] = None
    gender: Optional[str] = None
    category: Optional[CategoryOut] = None
    canonical_product: Optional[CanonicalProductOut] = None
    variants: List[ProductVariantOut] = []
    prices: List[PriceOut] = []
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ── Search ────────────────────────────────────────────────────
class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500, description="Product search query")
    category_id: Optional[int] = None


class SearchResultItem(BaseModel):
    product_name: str
    platform_name: str
    price: Decimal
    delivery_charge: Decimal
    total_price: Decimal
    rating: Optional[Decimal] = None
    discount_percent: Optional[int] = None
    product_url: str
    in_stock: bool = True
    brand: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class SearchResponse(BaseModel):
    query: str
    total_results: int
    results: List[SearchResultItem]


# ── Compare ───────────────────────────────────────────────────
class CompareRequest(BaseModel):
    product_id: int


class CompareResponse(BaseModel):
    product: ProductOut
    best_deal: Optional[PriceOut] = None


# ── Price History ─────────────────────────────────────────────
class PriceHistorySnapshot(BaseModel):
    price: Decimal
    recorded_at: datetime
    model_config = ConfigDict(from_attributes=True)


class PriceHistoryResponse(BaseModel):
    product_id: int
    platform_id: int
    history: List[PriceHistorySnapshot]


# ── Scrape Task ───────────────────────────────────────────────
class ScrapeTaskRequest(BaseModel):
    query: str
    platforms: Optional[List[str]] = None  # scraper_key list; None = all


class ScrapeTaskResponse(BaseModel):
    task_id: str
    status: str = "queued"
    message: str = "Scraping tasks dispatched"


# ── Aliases for backward compatibility ───────────────────────
PriceSnapshotOut = PriceOut
ProductLinkOut = PriceOut
