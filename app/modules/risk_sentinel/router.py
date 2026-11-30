import json
from datetime import date, datetime
from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from app.modules.database import get_session as get_db
from app.modules.risk_sentinel.models import Risk, RiskAudit
from app.modules.risk_sentinel.service import calculate_risk, generate_risk_id, RISK_TYPES, RISK_STATUSES

router = APIRouter()
templates = Jinja2Templates(directory="app/templates", auto_reload=True)

def _wid_for(request=None) -> str:
    try:
        from app.core.workspace_context import get_current_workspace_id
        return str(get_current_workspace_id(request, None) or "public")
    except Exception:
        return "public"

def _workspace_clause(model, wid: str):
    if not wid or str(wid) == "public":
        return None
    col = getattr(model, "workspace_id", None)
    if col is None:
        col = getattr(model, "tenant_id", None)
    if col is None:
        return None
    try:
        from sqlalchemy import or_
        return or_(col == str(wid), col == "default", col == "public", col.is_(None), col == "")
    except Exception:
        return col == str(wid)

def _apply_ws(stmt, model, wid: str):
    clause = _workspace_clause(model, wid)
    if clause is not None:
        return stmt.where(clause)
    return stmt

def _set_ws(obj, wid: str):
    # New rows created in a workspace belong to that workspace.
    # Global / public rows keep their existing value.
    if wid and str(wid) != "public":
        if hasattr(obj, "workspace_id"):
            try:
                obj.workspace_id = str(wid)
            except Exception:
                pass
        elif hasattr(obj, "tenant_id"):
            try:
                obj.tenant_id = str(wid)
            except Exception:
                pass
    return obj

def _actor(request: Request):
    # Uses same cookie pattern as your main.py get_current_user_optional
    return request.cookies.get("user_id") or "System"

def _parse_evidence(raw: str):
    if not raw or not raw.strip():
        return []
    try:
        data = json.loads(raw)
        return data if isinstance(data, list) else []
    except Exception:
        return []

def _attach_evidence(risk: Risk):
    # FIX: don't do risk.evidence = ... on SQLModel, use __dict__
    try:
        evidence = json.loads(risk.evidence_json or "[]")
        if not isinstance(evidence, list):
            evidence = []
    except Exception:
        evidence = []
    risk.__dict__["evidence"] = evidence
    return risk

# ---------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------

@router.get("/market/risk", response_class=HTMLResponse)
def risk_dashboard(request: Request, db: Session = Depends(get_db)):
    wid = _wid_for(request)
    stmt = _apply_ws(select(Risk).order_by(Risk.risk_score.desc()), Risk, wid)
    risks = db.exec(stmt).all()
    total = len(risks)
    critical = sum(1 for r in risks if r.severity == "Critical")
    high = sum(1 for r in risks if r.severity == "High")
    medium = sum(1 for r in risks if r.severity == "Medium")
    low = sum(1 for r in risks if r.severity == "Low")
    open_statuses = ["New", "Under Review", "Monitoring", "Mitigation in Progress"]
    open_count = sum(1 for r in risks if r.status in open_statuses)
    mitigated = sum(1 for r in risks if r.status == "Mitigated")
    closed = sum(1 for r in risks if r.status == "Closed")
    today = date.today().isoformat()
    overdue = sum(1 for r in risks if r.next_review_date and r.next_review_date < today and r.status not in ("Mitigated", "Closed"))
    return templates.TemplateResponse("market_risk.html", {
        "request": request, "risks": risks, "total": total,
        "critical": critical, "high": high, "medium": medium, "low": low,
        "open_count": open_count, "mitigated": mitigated, "closed": closed,
        "overdue": overdue, "risk_types": RISK_TYPES, "risk_statuses": RISK_STATUSES, "today": today,
    })

# ---------------------------------------------------------
# CREATE - MUST be before /{risk_id}
# ---------------------------------------------------------

@router.get("/market/risk/new", response_class=HTMLResponse)
def risk_new_form(request: Request):
    # FIX: market_forms.html, not risk_form.html
    return templates.TemplateResponse("market_forms.html", {
        "request": request, "risk": None, "form_data": {}, "risk_types": RISK_TYPES, "risk_statuses": RISK_STATUSES,
    })

@router.post("/market/risk/new")
def risk_new(
    request: Request,
    title: str = Form(...),
    risk_type: str = Form(...),
    likelihood: int = Form(...),
    impact: int = Form(...),
    description: str = Form(""), category: str = Form(""), affected_sector: str = Form(""),
    geographic_exposure: str = Form(""), country: str = Form("Kenya"), county: str = Form(""),
    market: str = Form(""), potential_consequences: str = Form(""), recommended_action: str = Form(""),
    owner: str = Form(""), department: str = Form(""), status: str = Form("New"),
    mitigation_plan: str = Form(""), mitigation_notes: str = Form(""),
    identified_date: str = Form(""), next_review_date: str = Form(""),
    source_name: str = Form(""), source_url: str = Form(""), evidence: str = Form("[]"),
    db: Session = Depends(get_db),
):
    if risk_type not in RISK_TYPES:
        return RedirectResponse("/market/risk/new", status_code=302)
    score, severity = calculate_risk(likelihood, impact)
    now = datetime.utcnow()
    risk_id = generate_risk_id()
    risk = Risk(
        risk_id=risk_id, title=title.strip(), description=description, risk_type=risk_type,
        category=category, affected_sector=affected_sector, geographic_exposure=geographic_exposure,
        country=country or "Kenya", county=county, market=market,
        likelihood=likelihood, impact=impact, risk_score=score, severity=severity,
        potential_consequences=potential_consequences, recommended_action=recommended_action,
        owner=owner, department=department, status=status if status in RISK_STATUSES else "New",
        mitigation_plan=mitigation_plan, mitigation_notes=mitigation_notes,
        identified_date=identified_date or None, next_review_date=next_review_date or None,
        last_reviewed=now.isoformat(), source_name=source_name, source_url=source_url,
        evidence_json=json.dumps(_parse_evidence(evidence)),
        created_at=now, updated_at=now, created_by=_actor(request), updated_by=_actor(request),
    )
    _set_ws(risk, _wid_for(request))
    db.add(risk)
    audit = RiskAudit(risk_id=risk_id, action="Risk created", changed_by=_actor(request), notes="Initial risk register entry.")
    _set_ws(audit, _wid_for(request))
    db.add(audit)
    db.commit()
    return RedirectResponse(f"/market/risk/{risk_id}", status_code=302)

# ---------------------------------------------------------
# EXPORT - MUST be before /{risk_id}, otherwise /export = risk_id="export"
# ---------------------------------------------------------

@router.get("/market/risk/export")
def risk_export(request: Request, db: Session = Depends(get_db)):
    import csv, io
    wid = _wid_for(request)
    stmt = _apply_ws(select(Risk).order_by(Risk.risk_score.desc()), Risk, wid)
    risks = db.exec(stmt).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["risk_id", "title", "risk_type", "category", "affected_sector", "country", "county", "market", "likelihood", "impact", "risk_score", "severity", "status", "owner", "department", "next_review_date", "created_at"])
    for r in risks:
        writer.writerow([r.risk_id, r.title, r.risk_type, r.category, r.affected_sector, r.country, r.county, r.market, r.likelihood, r.impact, r.risk_score, r.severity, r.status, r.owner, r.department, r.next_review_date, r.created_at])
    return PlainTextResponse(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=evidlens_risk_register.csv"})

# ---------------------------------------------------------
# API - also before /{risk_id} to be safe
# ---------------------------------------------------------

@router.post("/market/api/risk-score")
def api_risk_score(payload: dict):
    try:
        score, severity = calculate_risk(payload.get("likelihood"), payload.get("impact"))
    except Exception as e:
        return {"success": False, "error": str(e)}
    return {"success": True, "risk_score": score, "severity": severity}

# ---------------------------------------------------------
# DETAIL / EDIT / STATUS / REVIEW - all AFTER static routes above
# ---------------------------------------------------------

@router.get("/market/risk/{risk_id}", response_class=HTMLResponse)
def risk_detail(risk_id: str, request: Request, db: Session = Depends(get_db)):
    wid = _wid_for(request)
    stmt = _apply_ws(select(Risk).where(Risk.risk_id == risk_id), Risk, wid)
    risk = db.exec(stmt).first()
    if not risk:
        return HTMLResponse("Risk not found", status_code=404)
    hist_stmt = _apply_ws(select(RiskAudit).where(RiskAudit.risk_id == risk_id).order_by(RiskAudit.changed_at.desc()).limit(100), RiskAudit, wid)
    history = db.exec(hist_stmt).all()
    _attach_evidence(risk)
    # FIX: market_details.html, not risk_detail.html
    return templates.TemplateResponse("market_details.html", {"request": request, "risk": risk, "history": history, "risk_statuses": RISK_STATUSES})

@router.get("/market/risk/{risk_id}/edit", response_class=HTMLResponse)
def risk_edit_form(risk_id: str, request: Request, db: Session = Depends(get_db)):
    wid = _wid_for(request)
    stmt = _apply_ws(select(Risk).where(Risk.risk_id == risk_id), Risk, wid)
    risk = db.exec(stmt).first()
    if not risk:
        return HTMLResponse("Risk not found", status_code=404)
    _attach_evidence(risk)
    # FIX: market_forms.html, not risk_form.html
    return templates.TemplateResponse("market_forms.html", {"request": request, "risk": risk, "form_data": {}, "risk_types": RISK_TYPES, "risk_statuses": RISK_STATUSES})

@router.post("/market/risk/{risk_id}/edit")
def risk_edit(
    risk_id: str, request: Request,
    title: str = Form(...), risk_type: str = Form(...), likelihood: int = Form(...), impact: int = Form(...),
    description: str = Form(""), category: str = Form(""), affected_sector: str = Form(""),
    geographic_exposure: str = Form(""), country: str = Form("Kenya"), county: str = Form(""),
    market: str = Form(""), potential_consequences: str = Form(""), recommended_action: str = Form(""),
    owner: str = Form(""), department: str = Form(""), status: str = Form("New"),
    mitigation_plan: str = Form(""), mitigation_notes: str = Form(""),
    identified_date: str = Form(""), next_review_date: str = Form(""),
    source_name: str = Form(""), source_url: str = Form(""), evidence: str = Form("[]"),
    db: Session = Depends(get_db),
):
    wid = _wid_for(request)
    stmt = _apply_ws(select(Risk).where(Risk.risk_id == risk_id), Risk, wid)
    risk = db.exec(stmt).first()
    if not risk:
        return HTMLResponse("Risk not found", status_code=404)
    old_status = risk.status
    score, severity = calculate_risk(likelihood, impact)
    risk.title = title.strip(); risk.description = description; risk.risk_type = risk_type
    risk.category = category; risk.affected_sector = affected_sector; risk.geographic_exposure = geographic_exposure
    risk.country = country or "Kenya"; risk.county = county; risk.market = market
    risk.likelihood = likelihood; risk.impact = impact; risk.risk_score = score; risk.severity = severity
    risk.potential_consequences = potential_consequences; risk.recommended_action = recommended_action
    risk.owner = owner; risk.department = department; risk.status = status if status in RISK_STATUSES else risk.status
    risk.mitigation_plan = mitigation_plan; risk.mitigation_notes = mitigation_notes
    risk.identified_date = identified_date or None; risk.next_review_date = next_review_date or None
    risk.source_name = source_name; risk.source_url = source_url
    risk.evidence_json = json.dumps(_parse_evidence(evidence))
    risk.updated_at = datetime.utcnow(); risk.updated_by = _actor(request); risk.last_reviewed = datetime.utcnow().isoformat()
    db.add(risk)
    if old_status != risk.status:
        audit = RiskAudit(risk_id=risk_id, action="Status changed", field_name="status", old_value=old_status, new_value=risk.status, changed_by=_actor(request))
    else:
        audit = RiskAudit(risk_id=risk_id, action="Risk updated", changed_by=_actor(request))
    _set_ws(audit, wid)
    db.add(audit)
    db.commit()
    return RedirectResponse(f"/market/risk/{risk_id}", status_code=302)

@router.post("/market/risk/{risk_id}/status")
def risk_update_status(risk_id: str, request: Request, status: str = Form(...), notes: str = Form(""), db: Session = Depends(get_db)):
    wid = _wid_for(request)
    stmt = _apply_ws(select(Risk).where(Risk.risk_id == risk_id), Risk, wid)
    risk = db.exec(stmt).first()
    if not risk:
        return HTMLResponse("Risk not found", status_code=404)
    if status not in RISK_STATUSES:
        return RedirectResponse(f"/market/risk/{risk_id}", status_code=302)
    old = risk.status
    risk.status = status; risk.updated_at = datetime.utcnow(); risk.updated_by = _actor(request)
    db.add(risk)
    audit = RiskAudit(risk_id=risk_id, action="Status changed", field_name="status", old_value=old, new_value=status, changed_by=_actor(request), notes=notes)
    _set_ws(audit, wid)
    db.add(audit)
    db.commit()
    return RedirectResponse(f"/market/risk/{risk_id}", status_code=302)

@router.post("/market/risk/{risk_id}/review")
def risk_review(risk_id: str, request: Request, notes: str = Form(...), db: Session = Depends(get_db)):
    wid = _wid_for(request)
    stmt = _apply_ws(select(Risk).where(Risk.risk_id == risk_id), Risk, wid)
    risk = db.exec(stmt).first()
    if not risk:
        return HTMLResponse("Risk not found", status_code=404)
    risk.last_reviewed = datetime.utcnow().isoformat(); risk.updated_at = datetime.utcnow(); risk.updated_by = _actor(request)
    db.add(risk)
    audit = RiskAudit(risk_id=risk_id, action="Risk reviewed", changed_by=_actor(request), notes=notes)
    _set_ws(audit, wid)
    db.add(audit)
    db.commit()
    return RedirectResponse(f"/market/risk/{risk_id}", status_code=302)
