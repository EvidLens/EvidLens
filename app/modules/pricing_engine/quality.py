"""
EvidLens Price Oracle - Quality & Grade
Quality-adjusted fair price: moisture, aflatoxin, grade, purity, size.
A bag at 18% moisture is NOT the same price as a bag at 13%.
"""
from sqlalchemy.orm import Session
from .models import QualityGrade, Commodity, QualityReport
from datetime import datetime

# ------------------------------------------------------------------
# DB helpers (your original functions, kept)
# ------------------------------------------------------------------
def get_grades_for_commodity(db: Session, commodity_code: str) -> list[QualityGrade]:
    commodity = db.query(Commodity).filter(Commodity.code == commodity_code).first()
    if not commodity:
        return []
    return (
        db.query(QualityGrade)
        .filter(QualityGrade.commodity_id == commodity.id)
        .order_by(QualityGrade.sort_order)
        .all()
    )

def resolve_grade_id(db: Session, commodity_id: int, grade_code: str | None) -> int | None:
    if not grade_code:
        return None
    grade = (
        db.query(QualityGrade)
        .filter(
            QualityGrade.commodity_id == commodity_id,
            QualityGrade.code == grade_code
        )
        .first()
    )
    return grade.id if grade else None

# ------------------------------------------------------------------
# Quality-adjusted price - used by Fair Price Engine + Tender Benchmark
# ------------------------------------------------------------------
GRADE_FACTOR = {"A": 1.0, "GRADE_1": 1.0, "1": 1.0, "B": 0.92, "GRADE_2": 0.92, "2": 0.92,
                "C": 0.85, "GRADE_3": 0.85, "3": 0.85, "D": 0.75}

def quality_adjusted_price(base_price: float, moisture_pct: float = 14.0,
                           aflatoxin_ppb: float = 10.0, grade: str = "A") -> dict:
    """
    Returns {base, adjusted, discount_pct, reason}.
    Rules (conservative, explainable):
    - Moisture >14% -> -5%, >16% -> -10% total (mould / aflatoxin risk)
    - Aflatoxin >20ppb -> -15% (unsafe for school feeding / processors)
    - Grade B -> -8%, Grade C -> -15%
    """
    adj = float(base_price or 0)
    reasons: list[str] = []
    if moisture_pct > 16:
        adj *= 0.90
        reasons.append(f"Moisture {moisture_pct}% >16% (-10%)")
    elif moisture_pct > 14:
        adj *= 0.95
        reasons.append(f"Moisture {moisture_pct}% >14% (-5%)")
    if aflatoxin_ppb > 20:
        adj *= 0.85
        reasons.append(f"Aflatoxin {aflatoxin_ppb}ppb >20ppb (-15%)")
    g = str(grade or "A").upper().strip()
    factor = GRADE_FACTOR.get(g, 1.0)
    if factor < 1.0:
        adj *= factor
        reasons.append(f"Grade {g} (-{round((1-factor)*100)}%)")
    adj = round(adj, 2)
    discount = round((base_price - adj) / base_price * 100, 1) if base_price else 0.0
    return {
        "base": float(base_price),
        "adjusted": adj,
        "discount_pct": discount,
        "reason": "; ".join(reasons) if reasons else f"Moisture {moisture_pct}%, Aflatoxin {aflatoxin_ppb}ppb, Grade {grade} - no discount",
    }

def grade_label(grade_code: str | None) -> str:
    if not grade_code:
        return "Standard"
    return str(grade_code).replace("GRADE_", "Grade ").replace("_", " ").title()

def quality_verdict(moisture_pct: float | None = None, aflatoxin_ppb: float | None = None,
                    grade: str = "A") -> str:
    """One-line verdict for buyer: BUY / CAUTION / REJECT."""
    if aflatoxin_ppb is not None and aflatoxin_ppb > 20:
        return "REJECT - aflatoxin above safe limit for school feeding / processors"
    if moisture_pct is not None and moisture_pct > 16:
        return "CAUTION - dry to <14% before storage, aflatoxin risk"
    if str(grade).upper() in ("C", "D", "GRADE_3"):
        return "CAUTION - low grade, discount price"
    return "BUY - quality acceptable"

def save_quality_report(db: Session, product: str, county: str, moisture_pct=None,
                        aflatoxin_ppb=None, grade: str = "A", reported_by: str = "",
                        market: str = "") -> QualityReport:
    r = QualityReport(
        product=product, county=county, market=market,
        moisture_pct=moisture_pct, aflatoxin_ppb=aflatoxin_ppb,
        grade=grade, reported_by=reported_by, created_at=datetime.utcnow(),
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return r

def latest_quality(db: Session, product: str, county: str) -> QualityReport | None:
    return (
        db.query(QualityReport)
        .filter(QualityReport.product == product, QualityReport.county == county)
        .order_by(QualityReport.created_at.desc())
        .first()
    )
