# app/modules/core_os/router.py
# Funding Radar — owned by core_os
# Routes: /reports/funding (page) + /api/funding/* (API)
# Must be included in main.py BEFORE reports_router

from fastapi import APIRouter, Request, Depends, Query
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session
from typing import Optional

from app.modules.database import get_session as get_db
from app.modules.core_os.service import (
    get_funders,
    get_funder_by_id,
    get_stats,
    get_filter_options,
    match_funders,
    cheapest_loans,
    free_money,
)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates", auto_reload=True)

# ---------- PAGE ----------
@router.get("/reports/funding", response_class=HTMLResponse)
def funding_page(
    request: Request,
    q: str = "",
    type: str = "",
    sector: str = "",
    county: str = "",
    db: Session = Depends(get_db),
):
    funders = get_funders(db, q=q, type_filter=type, sector=sector, county=county)
    stats = get_stats(db)
    options = get_filter_options(db)
    return templates.TemplateResponse(
        "core_os/funding.html",
        {
            "request": request,
            "funders": funders,
            "stats": stats,
            "options": options,
            "q": q,
            "type": type,
            "sector": sector,
            "county": county,
            "total": stats["total"],
        },
    )

@router.get("/reports/funding/{funder_id}", response_class=HTMLResponse)
def funding_detail_page(
    request: Request, funder_id: int, db: Session = Depends(get_db)
):
    funder = get_funder_by_id(db, funder_id)
    if not funder:
        return templates.TemplateResponse(
            "core_os/funding.html",
            {
                "request": request,
                "funders": get_funders(db),
                "stats": get_stats(db),
                "total": get_stats(db)["total"],
                "error": "Funder not found",
            },
            status_code=404,
        )
    return templates.TemplateResponse(
        "core_os/funding_detail.html",
        {"request": request, "funder": funder},
    )

# ---------- API ----------
@router.get("/api/funding")
def api_funding(
    q: str = "",
    type: str = "",
    sector: str = "",
    county: str = "",
    max_rate: Optional[float] = None,
    min_amount: Optional[float] = None,
    db: Session = Depends(get_db),
):
    funders = get_funders(
        db, q=q, type_filter=type, sector=sector, county=county,
        max_rate=max_rate, min_amount=min_amount,
    )
    return {"total": len(funders), "funders": [f.model_dump() for f in funders]}

@router.get("/api/funding/stats")
def api_stats(db: Session = Depends(get_db)):
    return get_stats(db)

@router.get("/api/funding/match")
def api_match(
    amount: float = Query(100000),
    sector: str = "All Sectors",
    need_type: str = "All",
    county: str = "All Counties",
    db: Session = Depends(get_db),
):
    matched = match_funders(db, amount=amount, sector=sector, need_type=need_type, county=county)
    return {
        "amount": amount,
        "sector": sector,
        "need_type": need_type,
        "total": len(matched),
        "funders": [f.model_dump() for f in matched],
    }

@router.get("/api/funding/cheapest")
def api_cheapest(limit: int = 10, db: Session = Depends(get_db)):
    rows = cheapest_loans(db, limit=limit)
    return {"total": len(rows), "funders": [f.model_dump() for f in rows]}

@router.get("/api/funding/free")
def api_free(limit: int = 50, db: Session = Depends(get_db)):
    rows = free_money(db, limit=limit)
    return {"total": len(rows), "funders": [f.model_dump() for f in rows]}

@router.get("/api/funding/{funder_id}")
def api_funder_detail(funder_id: int, db: Session = Depends(get_db)):
    funder = get_funder_by_id(db, funder_id)
    if not funder:
        return {"error": "Funder not found"}
    return funder.model_dump()

# ---------- ADMIN / SELF-HEAL ----------
@router.post("/api/funding/reseed")
def api_reseed():
    from app.modules.core_os.seed import ensure_core_os_seed
    return ensure_core_os_seed()
