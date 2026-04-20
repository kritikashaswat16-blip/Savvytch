"""
Savvytch – Real-Time Price Aggregator Website

A premium price comparison platform that aggregates products across 12+ Indian stores,
providing real-time search, fuzzy matching, and Best Deal Scoring.

Endpoints:
  GET  /                     → Website Home
  GET  /api/v1/platforms     → List available platforms
  POST /api/v1/search        → Real-time product search & scoring
  POST /api/v1/compare       → Product comparison across platforms
  GET  /api/v1/product/{id}/history  → Historical price tracking
  POST /api/v1/scrape        → Background scraping dispatch

Run locally:
  uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session

from config import get_settings
from database import engine, Base, get_db
from models import Platform, Product, CanonicalProduct, Price, PriceHistory, Category
from schemas import (
    SearchRequest, SearchResponse, SearchResultItem,
    CompareRequest, CompareResponse,
    PriceHistoryResponse, PriceHistorySnapshot,
    PlatformOut, ProductOut, PriceOut,
    ScrapeTaskRequest, ScrapeTaskResponse,
)
from engine.matcher import match_products
from engine.scorer import DealInput, rank_deals
from scrapers.base import SCRAPER_REGISTRY, ScrapedProduct

settings = get_settings()
logger = logging.getLogger("savvytch.api")

# ── Import scrapers so they auto-register ─────────────────────
import scrapers.amazon, scrapers.flipkart, scrapers.jiomart  # noqa
import scrapers.croma, scrapers.snapdeal, scrapers.meesho    # noqa
import scrapers.myntra, scrapers.ajio, scrapers.tatacliq      # noqa
import scrapers.reliancedigital, scrapers.paytmmall            # noqa
import scrapers.shopclues, scrapers.vijaysales, scrapers.nykaa  # noqa


# ── Lifespan (create tables on startup) ───────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables ensured.")
    except Exception as e:
        logger.warning("Could not create DB tables (DB may not be running): %s", e)
    _seed_platforms()
    yield


def _seed_platforms():
    """Insert platform rows if the DB is reachable and platforms table is empty."""
    try:
        from database import SessionLocal
        db = SessionLocal()
        if db.query(Platform).count() == 0:
            platforms_data = [
                ("Amazon India", "https://www.amazon.in", "amazon"),
                ("Flipkart", "https://www.flipkart.com", "flipkart"),
                ("JioMart", "https://www.jiomart.com", "jiomart"),
                ("Croma", "https://www.croma.com", "croma"),
                ("Snapdeal", "https://www.snapdeal.com", "snapdeal"),
                ("Meesho", "https://www.meesho.com", "meesho"),
                ("Myntra", "https://www.myntra.com", "myntra"),
                ("AJIO", "https://www.ajio.com", "ajio"),
                ("Tata CLiQ", "https://www.tatacliq.com", "tatacliq"),
                ("Reliance Digital", "https://www.reliancedigital.in", "reliancedigital"),
                ("Paytm Mall", "https://paytmmall.com", "paytmmall"),
                ("ShopClues", "https://www.shopclues.com", "shopclues"),
                ("Vijay Sales", "https://www.vijaysales.com", "vijaysales"),
                ("Nykaa", "https://www.nykaa.com", "nykaa"),
            ]
            for name, url, key in platforms_data:
                db.add(Platform(name=name, base_url=url, scraper_key=key))
            db.commit()
            logger.info("Seeded %d platforms.", len(platforms_data))
        db.close()
    except Exception as e:
        logger.warning("Platform seeding skipped (DB may not be running): %s", e)


# ── Savvytch Website App ──────────────────────────────────────
app = FastAPI(
    title="Savvytch | Shop Smarter, Save Faster",
    description=(
        "The ultimate price comparison engine for the Indian e-commerce market. "
        "Compare 12+ platforms in real-time with fuzzy matching and deal scoring."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Path Configuration ────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# Ensure static directory exists
if not STATIC_DIR.exists():
    logger.warning("Static directory not found at %s. Creating it...", STATIC_DIR)
    STATIC_DIR.mkdir(parents=True, exist_ok=True)


# ── Static Files ──────────────────────────────────────────────
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ── Health ────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def root():
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "platforms_registered": len(SCRAPER_REGISTRY),
    }

# ── Website Routes ────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def serve_website():
    """Serves the main frontend landing page."""
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return JSONResponse(
            status_code=404,
            content={"detail": "Website index.html not found"}
        )
    return FileResponse(index_file)


@app.get("/search", include_in_schema=False)
async def search_page(q: Optional[str] = Query(None)):
    """Serves the index page, which handles the 'q' query parameter via JS."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    """Serves the site favicon (using logo as fallback)."""
    # Try actual favicon.ico first, then logo
    fav = STATIC_DIR / "favicon.ico"
    if fav.exists():
        return FileResponse(fav)
    return FileResponse(STATIC_DIR / "assets" / "logo.png")


@app.exception_handler(404)
async def custom_404_handler(request: Request, __):
    """Redirects all 404 web requests back to the home page or serves index."""
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            status_code=404,
            content={"detail": "API endpoint not found"}
        )
    return FileResponse(STATIC_DIR / "index.html")


# ── List Platforms ────────────────────────────────────────────
@app.get("/api/v1/platforms", response_model=List[PlatformOut], tags=["Platforms"])
async def list_platforms(db: Session = Depends(get_db)):
    try:
        return db.query(Platform).filter(Platform.is_active == True).all()
    except Exception:
        # DB might not be running – return from registry instead
        return [
            PlatformOut(id=0, name=cls.platform_name, base_url=cls.base_url, is_active=True)
            for cls in SCRAPER_REGISTRY.values()
        ]


# ── Search ────────────────────────────────────────────────────
@app.post("/api/v1/search", response_model=SearchResponse, tags=["Search"])
async def search_products(req: SearchRequest):
    """
    Real-time search: scrapes all platforms concurrently, applies fuzzy
    matching, computes Best Deal Scores, and returns ranked results.
    """
    query = req.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query must not be empty")

    # Run all scrapers concurrently
    all_products: List[ScrapedProduct] = []

    async def _scrape(key: str):
        cls = SCRAPER_REGISTRY[key]
        scraper = cls()
        try:
            return await scraper.search(query)
        except Exception as e:
            logger.error("Scraper %s failed: %s", key, e)
            return []

    tasks = [_scrape(k) for k in SCRAPER_REGISTRY]
    results_per_platform = await asyncio.gather(*tasks, return_exceptions=True)

    for r in results_per_platform:
        if isinstance(r, list):
            all_products.extend(r)

    if not all_products:
        return SearchResponse(query=query, total_results=0, results=[])

    # ── Fuzzy match ───────────────────────────────────────────
    titles = [p.title for p in all_products]
    matches = match_products(query, titles, threshold=40.0)  # lenient for search

    matched_products = []
    match_scores = {}
    for idx, _title, score in matches:
        matched_products.append(all_products[idx])
        match_scores[idx] = score

    if not matched_products:
        # fall back to all products (no filtering)
        matched_products = all_products
        match_scores = {i: 50.0 for i in range(len(all_products))}

    # ── Deal scoring ──────────────────────────────────────────
    deal_inputs = []
    for p in matched_products:
        deal_inputs.append(DealInput(
            platform=p.platform,
            price=p.price,
            delivery_cost=p.delivery_cost,
            delivery_days=p.delivery_days,
            seller_rating=p.seller_rating,
            in_stock=p.in_stock,
        ))

    scored_deals = rank_deals(deal_inputs)

    # ── Build response ────────────────────────────────────────
    result_items: List[SearchResultItem] = []
    for sd in scored_deals:
        idx = deal_inputs.index(sd.deal)
        p = matched_products[idx]
        orig_idx = all_products.index(p)
        result_items.append(SearchResultItem(
            platform_name=p.platform,
            title=p.title,
            url=p.url,
            price=p.price,
            original_price=p.original_price,
            delivery_cost=p.delivery_cost,
            delivery_days=p.delivery_days,
            seller_rating=p.seller_rating,
            in_stock=p.in_stock,
            image_url=p.image_url,
            deal_score=sd.total_score,
            match_confidence=match_scores.get(orig_idx, 50.0),
        ))

    return SearchResponse(
        query=query,
        total_results=len(result_items),
        results=result_items,
    )


# ── Price History ─────────────────────────────────────────────
@app.get(
    "/api/v1/product/{product_id}/platform/{platform_id}/history",
    response_model=PriceHistoryResponse,
    tags=["Price History"],
)
async def price_history(product_id: int, platform_id: int, db: Session = Depends(get_db)):
    history = (
        db.query(PriceHistory)
        .filter(PriceHistory.product_id == product_id, PriceHistory.platform_id == platform_id)
        .order_by(PriceHistory.recorded_at.desc())
        .limit(500)
        .all()
    )

    if not history:
        raise HTTPException(status_code=404, detail="No price history found for this product/platform combo")

    return PriceHistoryResponse(
        product_id=product_id,
        platform_id=platform_id,
        history=[PriceHistorySnapshot.model_validate(h) for h in history],
    )


# ── Compare ───────────────────────────────────────────────────
@app.post("/api/v1/compare", response_model=CompareResponse, tags=["Compare"])
async def compare_product(req: CompareRequest, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == req.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    prices = db.query(Price).filter(Price.product_id == req.product_id).all()

    price_outs = []
    deal_inputs = []
    for price in prices:
        price_outs.append(PriceOut.model_validate(price))
        deal_inputs.append(DealInput(
            platform=price.platform.name,
            price=float(price.price),
            delivery_cost=float(price.delivery_charge or 0),
            delivery_days=0, # Not in new price schema
            seller_rating=float(price.rating or 0),
            in_stock=price.in_stock,
        ))

    # Score them
    scored = rank_deals(deal_inputs)
    
    best = None
    if scored:
        best_platform_name = scored[0].deal.platform
        for po in price_outs:
            if po.platform.name == best_platform_name:
                best = po
                break

    product_out = ProductOut.model_validate(product)
    # product_out.prices is already populated by relationship if configured, 
    # but we've explicitly fetched them.

    return CompareResponse(product=product_out, best_deal=best)


# ── Dispatch Scrape Tasks (Celery) ────────────────────────────
@app.post("/api/v1/scrape", response_model=ScrapeTaskResponse, tags=["Scrape"])
async def dispatch_scrape(req: ScrapeTaskRequest):
    """
    Dispatch background Celery scraping tasks.
    Requires Redis + Celery worker to be running.
    """
    try:
        from workers.tasks import process_full_search
        result = process_full_search.delay(req.query, req.platforms)
        return ScrapeTaskResponse(task_id=result.id, status="queued")
    except Exception as e:
        logger.warning("Celery dispatch failed (is Redis running?): %s", e)
        return ScrapeTaskResponse(
            task_id="none",
            status="fallback",
            message=(
                "Celery/Redis not available. Use /api/v1/search for real-time scraping instead."
            ),
        )
