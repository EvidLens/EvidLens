"""
EvidLens Price Oracle - Exports
CSV / PDF / Excel for prices, decisions, supplier scorecards.
Buyer: "Send me this as CSV for my co-op" / "PDF for the bank".
"""
from io import BytesIO
from datetime import date, datetime
import csv
import json

from fastapi.responses import StreamingResponse

def _get(obj, key, default=""):
    """Works for both SQLAlchemy objects (p.commodity.code) and dicts."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)

def _price_row(p) -> list:
    if isinstance(p, dict):
        return [
            p.get("product") or p.get("commodity") or "",
            p.get("market") or "",
            p.get("county") or "",
            str(p.get("price_date") or p.get("date") or ""),
            p.get("unit") or "",
            p.get("price") or p.get("price_per_unit") or "",
            p.get("source") or p.get("source_name") or "",
            p.get("is_verified") or p.get("verified") or "",
            p.get("confidence") or "",
        ]
    # SQLAlchemy PricePoint
    commodity = getattr(p, "commodity", None)
    market = getattr(p, "market", None)
    return [
        getattr(commodity, "code", "") if commodity else getattr(p, "commodity_code", "") or getattr(p, "product", ""),
        getattr(market, "name", "") if market else getattr(p, "market_name", "") or "",
        getattr(market, "county", "") if market else getattr(p, "county", "") or "",
        getattr(p, "price_date", "") .isoformat() if hasattr(getattr(p, "price_date", ""), "isoformat") else getattr(p, "price_date", ""),
        getattr(p, "unit", ""),
        getattr(p, "price", ""),
        getattr(p, "source_name", "") or getattr(p, "source", ""),
        getattr(p, "is_verified", ""),
        getattr(p, "confidence", ""),
    ]

def export_prices_csv(prices: list) -> StreamingResponse:
    buffer = BytesIO()
    # csv needs text, not bytes - write to StringIO then encode
    from io import StringIO
    text = StringIO()
    writer = csv.writer(text)
    writer.writerow([
        "commodity", "market", "county", "date", "unit", "price",
        "source", "verified", "confidence",
    ])
    for p in prices:
        writer.writerow(_price_row(p))
    buffer.write(text.getvalue().encode("utf-8"))
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=prices_{date.today()}.csv"},
    )

def export_prices_excel(prices: list) -> StreamingResponse:
    """Excel via openpyxl if installed, else fallback to CSV."""
    try:
        from openpyxl import Workbook
    except ImportError:
        return export_prices_csv(prices)
    wb = Workbook()
    ws = wb.active
    ws.title = "Prices"
    ws.append(["Commodity", "Market", "County", "Date", "Unit", "Price", "Source", "Verified", "Confidence"])
    for p in prices:
        ws.append(_price_row(p))
    # Auto-width
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 18
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=prices_{date.today()}.xlsx"},
    )

def export_decisions_csv(decisions: list) -> StreamingResponse:
    from io import StringIO
    text = StringIO()
    writer = csv.writer(text)
    writer.writerow(["id", "product", "county", "question", "recommendation", "outcome", "created_at"])
    for d in decisions:
        if isinstance(d, dict):
            writer.writerow([d.get("id", ""), d.get("product", ""), d.get("county", ""), d.get("question", ""), d.get("recommendation", ""), d.get("outcome", ""), d.get("created_at", "")])
        else:
            writer.writerow([getattr(d, "id", ""), getattr(d, "product", ""), getattr(d, "county", ""), getattr(d, "question", ""), getattr(d, "recommendation", ""), getattr(d, "outcome", ""), str(getattr(d, "created_at", ""))])
    buf = BytesIO()
    buf.write(text.getvalue().encode("utf-8"))
    buf.seek(0)
    return StreamingResponse(buf, media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=decisions_{date.today()}.csv"})

def export_suppliers_csv(suppliers: list[dict]) -> StreamingResponse:
    from io import StringIO
    text = StringIO()
    writer = csv.writer(text)
    writer.writerow(["id", "name", "county", "on_time_pct", "quality_score", "avg_price_delta_pct", "overall_score", "recommendation"])
    for s in suppliers:
        writer.writerow([s.get("id", ""), s.get("name", ""), s.get("county", ""), s.get("on_time_pct", ""), s.get("quality_score", ""), s.get("avg_price_delta_pct", ""), s.get("overall_score", ""), s.get("recommendation", "")])
    buf = BytesIO()
    buf.write(text.getvalue().encode("utf-8"))
    buf.seek(0)
    return StreamingResponse(buf, media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=suppliers_{date.today()}.csv"})

def export_quote_pdf(quote: dict) -> StreamingResponse:
    """Simple PDF via reportlab if installed, else plain-text fallback."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        # Fallback: return quote as text file
        buf = BytesIO()
        buf.write(json.dumps(quote, indent=2, default=str).encode("utf-8"))
        buf.seek(0)
        return StreamingResponse(buf, media_type="text/plain",
            headers={"Content-Disposition": f"attachment; filename=quote_{date.today()}.txt"})
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, y, "EvidLens Price Oracle - Quote")
    y -= 30
    c.setFont("Helvetica", 11)
    lines = [
        f"Product: {quote.get('product', '')}",
        f"County: {quote.get('county', '')}",
        f"Market: {quote.get('market', '')}",
        f"Price: KES {quote.get('price', quote.get('median_price', ''))} / {quote.get('unit', '')}",
        f"Range: {quote.get('price_range', '')}",
        f"Confidence: {quote.get('confidence', '')}",
        f"Recommendation: {quote.get('recommendation', quote.get('verdict', ''))}",
        f"Why: {quote.get('why', '')}",
        f"Date: {date.today()}",
    ]
    for line in lines:
        c.drawString(50, y, str(line)[:110])
        y -= 22
    c.setFont("Helvetica", 8)
    c.drawString(50, 50, "EvidLens - Check Price Oracle before buying. Prices are market medians, not guarantees.")
    c.save()
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=quote_{date.today()}.pdf"})
