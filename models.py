"""
Savvytch - SQLAlchemy ORM Models (Aligned with savvytch_db.sql)
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Numeric, Boolean, DateTime,
    ForeignKey, Text, Index, UniqueConstraint, Computed
)
from sqlalchemy.orm import relationship
from database import Base


# ─────────────────────────────────────────────────────────────
# Category
# ─────────────────────────────────────────────────────────────
class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)

    products = relationship("Product", back_populates="category")


# ─────────────────────────────────────────────────────────────
# Platform
# ─────────────────────────────────────────────────────────────
class Platform(Base):
    __tablename__ = "platforms"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    base_url = Column(String(500))
    scraper_key = Column(String(50), unique=True)
    is_active = Column(Boolean, default=True)

    prices = relationship("Price", back_populates="platform")


# ─────────────────────────────────────────────────────────────
# Canonical Product
# ─────────────────────────────────────────────────────────────
class CanonicalProduct(Base):
    __tablename__ = "canonical_products"

    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)

    products = relationship("Product", back_populates="canonical_product")


# ─────────────────────────────────────────────────────────────
# Product (Platform-Specific Variants/Entries)
# ─────────────────────────────────────────────────────────────
class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    canonical_id = Column(Integer, ForeignKey("canonical_products.id"))
    name = Column(String(255))
    brand = Column(String(100))
    category_id = Column(Integer, ForeignKey("categories.id"))
    gender = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    canonical_product = relationship("CanonicalProduct", back_populates="products")
    category = relationship("Category", back_populates="products")
    variants = relationship("ProductVariant", back_populates="product")
    prices = relationship("Price", back_populates="product")


# ─────────────────────────────────────────────────────────────
# Product Variant
# ─────────────────────────────────────────────────────────────
class ProductVariant(Base):
    __tablename__ = "product_variants"

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"))
    variant_name = Column(String(100))
    extra_price = Column(Numeric(10, 2))

    product = relationship("Product", back_populates="variants")


# ─────────────────────────────────────────────────────────────
# Price (Current Prices on Platforms)
# ─────────────────────────────────────────────────────────────
class Price(Base):
    __tablename__ = "prices"
    __table_args__ = (
        UniqueConstraint("product_id", "platform_id", name="unique_product_platform"),
        Index("idx_product_platform", "product_id", "platform_id"),
        Index("idx_price_sort", "price"),
    )

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"))
    platform_id = Column(Integer, ForeignKey("platforms.id"))
    price = Column(Numeric(10, 2))
    delivery_charge = Column(Numeric(10, 2))
    rating = Column(Numeric(3, 2))
    discount_percent = Column(Integer)
    in_stock = Column(Boolean, default=True)
    product_url = Column(Text)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Generated column in SQL: ADD COLUMN total_price DECIMAL(10,2) GENERATED ALWAYS AS (price + delivery_charge) STORED;
    # We can model it with Computed for SQLAlchemy to know it's there
    total_price = Column(Numeric(10, 2), Computed("price + delivery_charge"))

    # Relationships
    product = relationship("Product", back_populates="prices")
    platform = relationship("Platform", back_populates="prices")


# ─────────────────────────────────────────────────────────────
# Price History
# ─────────────────────────────────────────────────────────────
class PriceHistory(Base):
    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer)
    platform_id = Column(Integer)
    price = Column(Numeric(10, 2))
    recorded_at = Column(DateTime, default=datetime.utcnow)
