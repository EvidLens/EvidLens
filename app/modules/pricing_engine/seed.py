"""
EvidLens Price Oracle - Seed
Idempotent seed for first run / dev / demo.
Run once: seed_core_data(db) + seed_prices(db)
Safe to run twice - checks exists before insert.
live.py falls back to SEED_PRICES when KAMIS / CROWD are down.
"""
from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session
from .models import (
    Commodity, Market, QualityGrade, CommodityCategory,
    PricePoint, Supplier, PriceStage, SourceType,
)

# ------------------------------------------------------------------
# SEED_PRICES - used by live.py as last-resort fallback
# Shape matches collectors.py normalised row.
# Prices are realistic Dec 2026 Kenya wholesale, per bag unless noted.
# ------------------------------------------------------------------
SEED_PRICES: list[dict] = [
    # Maize 90kg bag
    {"product": "maize", "county": "Nyeri", "market": "Karatina", "price": 5400, "unit": "bag", "unit_qty_kg": 90.0},
    {"product": "maize", "county": "Nairobi", "market": "Marikiti", "price": 6200, "unit": "bag", "unit_qty_kg": 90.0},
    {"product": "maize", "county": "Nakuru", "market": "Nakuru Main", "price": 5000, "unit": "bag", "unit_qty_kg": 90.0},
    {"product": "maize", "county": "Uasin Gishu", "market": "Eldoret Main", "price": 4800, "unit": "bag", "unit_qty_kg": 90.0},
    {"product": "maize", "county": "Mombasa", "market": "Kongowea", "price": 6500, "unit": "bag", "unit_qty_kg": 90.0},
    {"product": "maize", "county": "Kitui", "market": "Kitui Main", "price": 5600, "unit": "bag", "unit_qty_kg": 90.0},
    # Beans 90kg
    {"product": "beans", "county": "Nyeri", "market": "Karatina", "price": 10800, "unit": "bag", "unit_qty_kg": 90.0},
    {"product": "beans", "county": "Nairobi", "market": "Marikiti", "price": 12600, "unit": "bag", "unit_qty_kg": 90.0},
    {"product": "beans", "county": "Nakuru", "market": "Nakuru Main", "price": 9900, "unit": "bag", "unit_qty_kg": 90.0},
    # Rice 50kg
    {"product": "rice", "county": "Nairobi", "market": "Marikiti", "price": 6500, "unit": "bag", "unit_qty_kg": 50.0},
    {"product": "rice", "county": "Nyeri", "market": "Karatina", "price": 6200, "unit": "bag", "unit_qty_kg": 50.0},
    {"product": "rice", "county": "Mombasa", "market": "Kongowea", "price": 6800, "unit": "bag", "unit_qty_kg": 50.0},
    # Tomato crate ~25kg
    {"product": "tomato", "county": "Nyeri", "market": "Karatina", "price": 1800, "unit": "crate", "unit_qty_kg": 25.0},
    {"product": "tomato", "county": "Nairobi", "market": "Marikiti", "price": 2500, "unit": "crate", "unit_qty_kg": 25.0},
    {"product": "tomato", "county": "Nakuru", "market": "Nakuru Main", "price": 2000, "unit": "crate", "unit_qty_kg": 25.0},
    # Onion 50kg
    {"product": "onion", "county": "Nairobi", "market": "Marikiti", "price": 4500, "unit": "bag", "unit_qty_kg": 50.0},
    {"product": "onion", "county": "Nyeri", "market": "Karatina", "price": 4200, "unit": "bag", "unit_qty_kg": 50.0},
    # Broiler per head
    {"product": "broiler", "county": "Nyeri", "market": "Karatina", "price": 450, "unit": "head", "unit_qty_kg": 1.8},
    {"product": "broiler", "county": "Nairobi", "market": "Marikiti", "price": 520, "unit": "head", "unit_qty_kg": 1.8},
    # Eggs per tray (30)
    {"product": "egg", "county": "Nyeri", "market": "Karatina", "price": 420, "unit": "tray", "unit_qty_kg": 1.8},
    {"product": "egg", "county": "Nairobi", "market": "Marikiti", "price": 480, "unit": "tray", "unit_qty_kg": 1.8},
    # Milk per litre
    {"product": "milk", "county": "Nyeri", "market": "Karatina", "price": 60, "unit": "litre", "unit_qty_kg": 1.0},
    {"product": "milk", "county": "Nairobi", "market": "Marikiti", "price": 75, "unit": "litre", "unit_qty_kg": 1.0},
    # Dairy cattle per head
    {"product": "dairy_cattle", "county": "Nyeri", "market": "Karatina", "price": 95000, "unit": "head", "unit_qty_kg": 400.0},
    # Potato 50kg, Cabbage, Kale - common basket
    {"product": "potato", "county": "Nyeri", "market": "Karatina", "price": 3200, "unit": "bag", "unit_qty_kg": 50.0},
    {"product": "potato", "county": "Nairobi", "market": "Marikiti", "price": 4000, "unit": "bag", "unit_qty_kg": 50.0},
    {"product": "cabbage", "county": "Nyeri", "market": "Karatina", "price": 80, "unit": "head", "unit_qty_kg": 2.5},
    {"product": "kale", "county": "Nyeri", "market": "Karatina", "price": 50, "unit": "bunch", "unit_qty_kg": 1.0},
]

def seed_core_data(db: Session):
    """Idempotent seed for development / first run."""
    commodities = [
        ("maize", "Maize", CommodityCategory.CROPS, "bag_90kg"),
        ("beans", "Beans", CommodityCategory.CROPS, "bag_90kg"),
        ("rice", "Rice", CommodityCategory.CROPS, "bag_50kg"),
        ("tomato", "Tomato", CommodityCategory.CROPS, "crate"),
        ("onion", "Onion", CommodityCategory.CROPS, "bag_50kg"),
        ("potato", "Potato", CommodityCategory.CROPS, "bag_50kg"),
        ("cabbage", "Cabbage", CommodityCategory.CROPS, "head"),
        ("kale", "Kale (Sukuma)", CommodityCategory.CROPS, "bunch"),
        ("broiler", "Broiler Chicken", CommodityCategory.LIVESTOCK, "head"),
        ("egg", "Eggs", CommodityCategory.LIVESTOCK, "tray"),
        ("milk", "Milk", CommodityCategory.LIVESTOCK, "litre_milk"),
        ("dairy_cattle", "Dairy Cattle", CommodityCategory.LIVESTOCK, "head"),
        ("beef", "Beef", CommodityCategory.LIVESTOCK, "kg"),
        ("goat", "Goat", CommodityCategory.LIVESTOCK, "head"),
        ("fertilizer", "Fertilizer DAP", CommodityCategory.INPUTS, "bag_50kg"),
        ("feed", "Dairy Meal", CommodityCategory.INPUTS, "bag_70kg"),
    ]
    for code, name, cat, unit in commodities:
        exists = db.query(Commodity).filter(Commodity.code == code).first()
        if not exists:
            db.add(Commodity(code=code, name=name, category=cat, default_unit=unit))
    db.commit()

    markets = [
        ("nyeri_karatina", "Karatina", "Nyeri"),
        ("nyeri_othaya", "Othaya", "Nyeri"),
        ("nairobi_marikiti", "Marikiti", "Nairobi"),
        ("nairobi_gikomba", "Gikomba", "Nairobi"),
        ("mombasa_kongowea", "Kongowea", "Mombasa"),
        ("eldoret_main", "Eldoret Main", "Uasin Gishu"),
        ("nakuru_main", "Nakuru Main", "Nakuru"),
        ("kitui_main", "Kitui Main", "Kitui"),
        ("kisumu_kibuye", "Kibuye", "Kisumu"),
        ("meru_gakoromone", "Gakoromone", "Meru"),
    ]
    for code, name, county in markets:
        exists = db.query(Market).filter(Market.code == code).first()
        if not exists:
            db.add(Market(code=code, name=name, county=county))
    db.commit()

    # Grades: A/B/C for every commodity (sort_order = quality rank)
    grades = [("A", "Grade A - Premium", 1, 1.0), ("B", "Grade B - Standard", 2, 0.92), ("C", "Grade C - Fair", 3, 0.85)]
    for com in db.query(Commodity).all():
        for code, name, sort_order, factor in grades:
            exists = db.query(QualityGrade).filter(
                QualityGrade.commodity_id == com.id, QualityGrade.code == code
            ).first()
            if not exists:
                db.add(QualityGrade(commodity_id=com.id, code=code, name=name, sort_order=sort_order, price_factor=factor))
    db.commit()
    print("Price Oracle core data seeded.")

def seed_prices(db: Session, days: int = 14):
    """Seed 14 days of PricePoint history so oracle / forecast / charts work on first run."""
    if db.query(PricePoint).count() > 0:
        print("PricePoint already seeded, skipping.")
        return
    for row in SEED_PRICES:
        com = db.query(Commodity).filter(Commodity.code == row["product"]).first()
        mkt = db.query(Market).filter(Market.name == row["market"]).first()
        # 14 days, small daily drift so trend / forecast is not flat
        for d in range(days):
            pdate = date.today() - timedelta(days=days - 1 - d)
            drift = 1.0 + (d - days // 2) * 0.003  # -2% to +2% drift
            price = round(row["price"] * drift, 2)
            db.add(PricePoint(
                commodity_id=com.id if com else None,
                commodity_code=row["product"], commodity_name=row["product"],
                market_id=mkt.id if mkt else None,
                market_code=mkt.code if mkt else "",
                market_name=row["market"], county=row["county"],
                grade_code="A", stage=PriceStage.WHOLESALE,
                price_date=pdate, unit=row["unit"], unit_qty_kg=row["unit_qty_kg"],
                price=price, price_per_kg=round(price / row["unit_qty_kg"], 2),
                source_name="SEED", source_type=SourceType.OFFICIAL,
                is_verified=True, confidence=0.5, freshness="STALE" if d < days - 1 else "FRESH",
                collected_at=datetime.utcnow(),
            ))
    db.commit()
    print(f"Seeded {len(SEED_PRICES) * days} PricePoint rows.")

def seed_suppliers(db: Session):
    """Demo suppliers for Nyeri / Nairobi so supplier_score works."""
    demo = [
        ("Karatina Maize Traders", "Nyeri", "Karatina", "0722-000-001", 92.0, 88.0, 2.5),
        ("Nyeri Dairy Coop", "Nyeri", "Othaya", "0722-000-002", 95.0, 90.0, 1.0),
        ("Marikiti Wholesalers", "Nairobi", "Marikiti", "0722-000-003", 85.0, 80.0, 5.0),
    ]
    for name, county, market, phone, on_time, quality, delta in demo:
        exists = db.query(Supplier).filter(Supplier.name == name).first()
        if not exists:
            db.add(Supplier(name=name, county=county, market=market, phone=phone,
                            rating_on_time=on_time, rating_quality=quality,
                            avg_price_delta_pct=delta, is_verified=True))
    db.commit()
    print("Suppliers seeded.")

def seed_all(db: Session):
    seed_core_data(db)
    seed_prices(db)
    seed_suppliers(db)
    print("Price Oracle fully seeded.")
