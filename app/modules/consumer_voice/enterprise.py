import csv
import io
import json
import secrets
import urllib.request
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Request, Form, Query
from fastapi.responses import JSONResponse, StreamingResponse, HTMLResponse
from sqlmodel import Session, select
from app.core.db import get_session as get_db
from app.core.guards import get_current_user
from app.core.models import User
from .router import fetch_google_news, classify_lexicon, get_combined_feedback
from .enterprise_models import PulseTracker, PulseTeamMember, PulseAuditLog, PulseAlert, PulseWebhook, PulseApiKey

router = APIRouter(prefix="/voice", tags=["Consumer Pulse Enterprise"])

# --- FIX: router returns "content" + lowercase sentiment, not "text" + "POSITIVE" ---
def _f_text(f):
    return (f.get("text") or f.get("content") or "")
def _f_sentiment(f):
    return (f.get("sentiment") or "").upper()
def _f_platform(f):
    return (f.get("platform") or f.get("source") or "")

def _audit(db: Session, user_id, action: str, detail: str = ""):
    try:
        db.add(PulseAuditLog(user_id=user_id, action=action, detail=detail[:500]))
        db.commit()
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

def _role(db: Session, owner_id: int, member_id: int) -> str:
    if owner_id == member_id:
        return "admin"
    m = db.exec(select(PulseTeamMember).where(
        PulseTeamMember.owner_user_id == owner_id,
        PulseTeamMember.member_user_id == member_id
    )).first()
    return m.role if m else "viewer"

def _require_role(db, owner_id, member_id, allowed):
    role = _role(db, owner_id, member_id)
    return role in allowed

def _filter_by_date(feedback, start: str = None, end: str = None):
    if start:
        try:
            sd = datetime.fromisoformat(start)
            feedback = [f for f in feedback if (f.get("created_at") or datetime.min) >= sd]
        except Exception:
            pass
    if end:
        try:
            ed = datetime.fromisoformat(end)
            feedback = [f for f in feedback if (f.get("created_at") or datetime.max) <= ed]
        except Exception:
            pass
    return feedback

# --- 1. MULTI-BRAND / MULTI-COUNTRY ---
@router.post("/trackers")
def create_tracker(name: str = Form(...), keywords: str = Form(...), countries: str = Form("KE"), language: str = Form("all"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = PulseTracker(user_id=user.id, name=name, keywords=keywords, countries=countries, language=language)
    db.add(t); db.commit(); db.refresh(t)
    _audit(db, user.id, "tracker_created", f"{name} | {keywords} | {countries}")
    return {"ok": True, "tracker": {"id": t.id, "name": t.name, "keywords": t.keywords, "countries": t.countries, "language": t.language}}

@router.get("/trackers")
def list_trackers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.exec(select(PulseTracker).where(PulseTracker.user_id == user.id).order_by(PulseTracker.id.desc())).all()
    return {"trackers": [{"id": r.id, "name": r.name, "keywords": r.keywords, "countries": r.countries, "language": r.language} for r in rows]}

@router.get("/compare")
def compare_trackers(tracker_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    t = db.exec(select(PulseTracker).where(PulseTracker.id == tracker_id)).first()
    if not t:
        return JSONResponse({"ok": False, "error": "Tracker not found"}, status_code=404)
    keywords = [k.strip() for k in (t.keywords or "").split(",") if k.strip()]
    countries = [c.strip().upper() for c in (t.countries or "KE").split(",") if c.strip()]
    lang = (t.language or "all").lower()
    result = {}
    for kw in keywords:
        for country in countries:
            items = fetch_google_news(f"{kw}", limit=10, country=country, language=lang)
            pos = sum(1 for i in items if (i.get("sentiment") or "").upper() == "POSITIVE")
            neg = sum(1 for i in items if (i.get("sentiment") or "").upper() == "NEGATIVE")
            neu = sum(1 for i in items if (i.get("sentiment") or "").upper() == "NEUTRAL")
            result[f"{kw} | {country}"] = {"keyword": kw, "country": country, "language": lang, "positive": pos, "neutral": neu, "negative": neg, "total": len(items), "items": items[:3]}
    _audit(db, user.id, "compare_view", f"tracker {tracker_id}")
    return {"tracker": t.name, "compare": result}

# --- 2. TEAMS + PERMISSIONS ---
@router.post("/team/add")
def add_team_member(member_user_id: int = Form(...), role: str = Form("viewer"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if role not in ("admin", "analyst", "viewer"):
        return JSONResponse({"ok": False, "error": "Role must be admin, analyst, viewer"}, status_code=400)
    m = PulseTeamMember(owner_user_id=user.id, member_user_id=member_user_id, role=role)
    db.add(m); db.commit()
    _audit(db, user.id, "team_add", f"member {member_user_id} as {role}")
    return {"ok": True, "role": role}

@router.get("/audit")
def audit_log(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.exec(select(PulseAuditLog).where(PulseAuditLog.user_id == user.id).order_by(PulseAuditLog.id.desc()).limit(100)).all()
    return {"audit": [{"action": r.action, "detail": r.detail, "created_at": r.created_at.isoformat() if r.created_at else ""} for r in rows]}

# --- 3. REPORTS: CSV + PDF + PPT + DATE RANGE + WHITE-LABEL ---
@router.get("/export/csv")
def export_csv(q: str = "Research", country: str = "KE", language: str = "all", start: str = Query(None), end: str = Query(None), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not _require_role(db, user.id, user.id, ("admin", "analyst")):
        return JSONResponse({"ok": False, "error": "Viewer cannot export"}, status_code=403)
    feedback = get_combined_feedback(db, None, None, q, country=country, language=language)
    feedback = _filter_by_date(feedback, start, end)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Date", "Country", "Language", "Platform", "Author", "Content", "Sentiment", "Source Link", "Data Quality", "Methodology"])
    for f in feedback:
        w.writerow([
            f.get("created_at"), country, language, _f_platform(f), f.get("author", ""), _f_text(f),
            _f_sentiment(f), f.get("url", ""),
            "Verified Source: Google News RSS" if _f_platform(f) == "Google News" else "User Submitted",
            "Rule-based lexicon: English + Swahili/Sheng, no LLM"
        ])
    _audit(db, user.id, "export_csv", f"q={q} country={country} lang={language} rows={len(feedback)}")
    return StreamingResponse(io.BytesIO(out.getvalue().encode()), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=pulse_{q}_{country}_{datetime.now().strftime('%Y-%m-%d')}.csv"})

@router.get("/export/pdf")
def export_pdf(q: str = "Research", country: str = "KE", language: str = "all", logo_url: str = Query(""), start: str = Query(None), end: str = Query(None), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not _require_role(db, user.id, user.id, ("admin", "analyst")):
        return JSONResponse({"ok": False, "error": "Viewer cannot export"}, status_code=403)
    feedback = get_combined_feedback(db, None, None, q, country=country, language=language)
    feedback = _filter_by_date(feedback, start, end)
    pos = sum(1 for f in feedback if _f_sentiment(f) == "POSITIVE")
    neg = sum(1 for f in feedback if _f_sentiment(f) == "NEGATIVE")
    neu = sum(1 for f in feedback if _f_sentiment(f) == "NEUTRAL")
    logo_html = f'<img src="{logo_url}" style="height:40px">' if logo_url else f'<h2 style="color:#0A1F44">Weekly Pulse Report - {q} ({country})</h2>'
    items_html = "".join([f'<li><b>[{_f_sentiment(f)}]</b> {_f_text(f)[:200]} - <a href="{f.get("url","")}">Source</a> ({_f_platform(f)})</li>' for f in feedback[:20]])
    html_doc = f"""
    <html><body style="font-family:Arial;padding:30px">
    {logo_html}
    <p>Date: {datetime.now().strftime('%Y-%m-%d')} | Country: {country} | Language: {language} | Total: {len(feedback)} | Positive: {pos} | Neutral: {neu} | Negative: {neg}</p>
    <h3>Top Mentions</h3><ul>{items_html}</ul>
    <h3>Methodology</h3>
    <p>Sentiment is rule-based lexicon: English + Swahili/Sheng word lists (poa, safi, mbaya, expensive, fair). No LLM on every load. Sources: Google News RSS (Verified) + User Submitted Market Reports. If 0 mentions, we show 0 - we never invent data.</p>
    <p>Data Quality: Every mention has source link, date, platform, author. Verified = Google News RSS. User Submitted = crowdsourced form.</p>
    </body></html>
    """
    _audit(db, user.id, "export_pdf", f"q={q} country={country} rows={len(feedback)}")
    return HTMLResponse(html_doc)

@router.get("/export/ppt")
def export_ppt(q: str = "Research", country: str = "KE", language: str = "all", logo_url: str = Query(""), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        from pptx import Presentation
        from pptx.util import Inches
    except ImportError:
        return JSONResponse({"ok": False, "error": "python-pptx not installed. Add python-pptx to requirements.txt"}, status_code=500)
    if not _require_role(db, user.id, user.id, ("admin", "analyst")):
        return JSONResponse({"ok": False, "error": "Viewer cannot export"}, status_code=403)
    feedback = get_combined_feedback(db, None, None, q, country=country, language=language)
    pos = sum(1 for f in feedback if _f_sentiment(f) == "POSITIVE")
    neg = sum(1 for f in feedback if _f_sentiment(f) == "NEGATIVE")
    neu = sum(1 for f in feedback if _f_sentiment(f) == "NEUTRAL")
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = f"Weekly Pulse Report - {q} ({country})"
    slide.placeholders[1].text = f"{datetime.now().strftime('%Y-%m-%d')} | Language: {language} | Total: {len(feedback)} | Positive: {pos} | Neutral: {neu} | Negative: {neg}\n\nMethodology: Rule-based lexicon English + Swahili/Sheng. Sources: Google News RSS (Verified) + User Submitted. If 0 mentions, we show 0."
    if logo_url:
        slide.shapes.add_textbox(Inches(0.5), Inches(5.5), Inches(5), Inches(0.5)).text_frame.text = f"Logo: {logo_url}"
    slide2 = prs.slides.add_slide(prs.slide_layouts[1])
    slide2.shapes.title.text = "Sentiment Breakdown"
    slide2.placeholders[1].text = f"Positive: {pos}\nNeutral: {neu}\nNegative: {neg}\nTotal: {len(feedback)}\n\nPositive %: {round(pos/max(len(feedback),1)*100)}% | Negative %: {round(neg/max(len(feedback),1)*100)}%"
    slide3 = prs.slides.add_slide(prs.slide_layouts[1])
    slide3.shapes.title.text = "Top Mentions - With Proof"
    bullets = "\n".join([f"[{_f_sentiment(f)}] {_f_text(f)[:150]} - {f.get('url','')} ({_f_platform(f)})" for f in feedback[:10]])
    slide3.placeholders[1].text = bullets or "No mentions - we show 0, we never invent data."
    out = io.BytesIO()
    prs.save(out)
    out.seek(0)
    _audit(db, user.id, "export_ppt", f"q={q} country={country} rows={len(feedback)}")
    return StreamingResponse(out, media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation", headers={"Content-Disposition": f"attachment; filename=pulse_{q}_{country}_{datetime.now().strftime('%Y-%m-%d')}.pptx"})

# --- 4. ALERTS + CRISIS DETECTION - FIXED ---
CRISIS_WORDS = {"boycott", "scam", "poison", "outage", "dead", "killed", "fraud", "fake", "recall", "contaminated"}
@router.get("/alerts/check")
def check_alerts(q: str = "Research", country: str = "KE", language: str = "all", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = (q or "Research").strip() or "Research"
    country = (country or "KE").upper()
    feedback = get_combined_feedback(db, None, None, q, country=country, language=language)
    clean = []
    for f in feedback:
        plat = _f_platform(f).lower()
        auth = str(f.get("author") or "")
        txt_l = _f_text(f).lower()
        if auth == "Kenya Consumer": continue
        if plat in ("facebook", "x", "twitter"): continue
        if "new supermarket opening in nyeri" in txt_l: continue
        if "milk prices up in nairobi" in txt_l: continue
        if "maize prices in nyeri are fair" in txt_l: continue
        clean.append(f)
    feedback = clean
    alerts = []
    pos = sum(1 for f in feedback if _f_sentiment(f) == "POSITIVE")
    neg = sum(1 for f in feedback if _f_sentiment(f) == "NEGATIVE")
    total = len(feedback)
    neg_pct = round(neg / total * 100, 1) if total else 0
    if total >= 3 and neg_pct > 50:
        msg = f"SPIKE: Negative mentions for {q} ({country}) are {neg}/{total} ({neg_pct}%) - possible crisis"
        alerts.append(msg)
        try:
            db.add(PulseAlert(user_id=user.id, alert_type="spike", keyword=q, message=msg))
            db.commit()
        except Exception as e:
            print(f"Alert save spike failed: {e}")
            try: db.rollback()
            except: pass
    all_text = " ".join([_f_text(f) for f in feedback]).lower() + " " + q.lower()
    found = [w for w in CRISIS_WORDS if w in all_text]
    for w in found:
        example = next((_f_text(f)[:120] for f in feedback if w in _f_text(f).lower()), f"Search term '{q}'")
        msg = f"KEYWORD ALERT: '{w}' found in: {example} - {country}"
        if msg not in alerts:
            alerts.append(msg)
            try:
                db.add(PulseAlert(user_id=user.id, alert_type="keyword", keyword=w, message=msg))
                db.commit()
            except Exception as e:
                print(f"Alert save keyword failed: {e}")
                try: db.rollback()
                except: pass
    if alerts:
        webhooks = db.exec(select(PulseWebhook).where(PulseWebhook.user_id == user.id, PulseWebhook.is_active == True)).all()
        for wh in webhooks:
            try:
                payload = json.dumps({"text": f"EvidLens Pulse Alert for {q} ({country}):\n" + "\n".join(alerts[:5])}).encode()
                req = urllib.request.Request(wh.url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
                urllib.request.urlopen(req, timeout=5)
            except Exception as e:
                print(f"Webhook failed: {e}")
        _audit(db, user.id, "alert_sent", f"q={q} country={country} alerts={len(alerts)}")
    return {"ok": True, "alerts": alerts, "total": total, "positive": pos, "negative": neg, "negative_pct": neg_pct, "country": country, "language": language, "q": q}

@router.get("/alerts")
def list_alerts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.exec(select(PulseAlert).where(PulseAlert.user_id == user.id).order_by(PulseAlert.id.desc()).limit(50)).all()
    return {"alerts": [{"type": r.alert_type, "keyword": r.keyword, "message": r.message, "created_at": r.created_at.isoformat() if r.created_at else ""} for r in rows]}

# --- 6. API + INTEGRATIONS ---
@router.post("/api-keys")
def create_api_key(name: str = Form("PowerBI"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    key = "ev_" + secrets.token_urlsafe(32)
    db.add(PulseApiKey(user_id=user.id, key=key, name=name))
    db.commit()
    _audit(db, user.id, "api_key_created", name)
    return {"ok": True, "key": key, "name": name, "usage": "GET /voice/api/v1/pulse?keyword=coffee&country=KE with header X-API-Key: your_key"}

@router.get("/api/v1/pulse")
def api_v1_pulse(keyword: str = "coffee", country: str = "KE", language: str = "all", start: str = Query(None), end: str = Query(None), db: Session = Depends(get_db), request: Request = None):
    api_key = request.headers.get("X-API-Key", "") if request else ""
    if not api_key:
        return JSONResponse({"ok": False, "error": "Missing X-API-Key header"}, status_code=401)
    k = db.exec(select(PulseApiKey).where(PulseApiKey.key == api_key, PulseApiKey.is_active == True)).first()
    if not k:
        return JSONResponse({"ok": False, "error": "Invalid API key"}, status_code=403)
    feedback = get_combined_feedback(db, None, None, keyword, country=country, language=language)
    feedback = _filter_by_date(feedback, start, end)
    pos = sum(1 for f in feedback if _f_sentiment(f) == "POSITIVE")
    neg = sum(1 for f in feedback if _f_sentiment(f) == "NEGATIVE")
    neu = sum(1 for f in feedback if _f_sentiment(f) == "NEUTRAL")
    _audit(db, k.user_id, "api_call", f"keyword={keyword} country={country} lang={language}")
    return {
        "keyword": keyword, "country": country, "language": language,
        "counts": {"positive": pos, "neutral": neu, "negative": neg, "total": len(feedback)},
        "methodology": "Rule-based lexicon English+Swahili/Sheng, sources: Google News RSS (Verified) + User Submitted",
        "items": [{"date": str(f.get("created_at")), "platform": _f_platform(f), "author": f.get("author"), "content": _f_text(f), "sentiment": _f_sentiment(f), "source_link": f.get("url"), "country": country, "data_quality": "Verified Source: Google News RSS" if _f_platform(f) == "Google News" else "User Submitted"} for f in feedback]
    }

@router.post("/webhooks")
def add_webhook(url: str = Form(...), channel: str = Form("slack"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    w = PulseWebhook(user_id=user.id, url=url, channel=channel)
    db.add(w); db.commit()
    _audit(db, user.id, "webhook_added", f"{channel} {url[:40]}")
    return {"ok": True, "channel": channel}
